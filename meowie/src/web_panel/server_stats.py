

# ===========================================================================
# SERVER RESOURCES   (cgroup + /proc, no extra dependency; works with cgroup v1 and v2)
# ===========================================================================
SYS_HIST: "collections.deque[dict]" = collections.deque(maxlen=100)      # one sample every 3 s (5 minutes)
SYS_INFO: Dict[str, Any] = {"boot": time.time(), "opt_at": 0.0, "opt_last": None, "lag": 0.0}


def _rd(path: str) -> Optional[str]:
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except Exception:
        return None


def _stat_val(text: Optional[str], key: str) -> int:
    """First number after `key` in 'key  123 kB' / 'key 123' lines (tabs or spaces)."""
    for ln in (text or "").splitlines():
        f = ln.split()
        if len(f) >= 2 and f[0] == key:
            try:
                return int(f[1])
            except ValueError:
                return 0
    return 0


def mem_stats() -> dict:
    """used = working set like `docker stats` (cache excluded) · limit = the container limit (0 = not limited)
    · rss = this process only."""
    used = limit = 0
    cur = _rd("/sys/fs/cgroup/memory.current")
    if cur and cur.isdigit():                                     # cgroup v2
        used = int(cur)
        mx = _rd("/sys/fs/cgroup/memory.max")
        limit = int(mx) if mx and mx.isdigit() else 0
        used = max(0, used - _stat_val(_rd("/sys/fs/cgroup/memory.stat"), "inactive_file"))
    else:                                                         # cgroup v1
        cur = _rd("/sys/fs/cgroup/memory/memory.usage_in_bytes")
        if cur and cur.isdigit():
            used = int(cur)
            lim = _rd("/sys/fs/cgroup/memory/memory.limit_in_bytes")
            limit = int(lim) if lim and lim.isdigit() and int(lim) < (1 << 60) else 0
            used = max(0, used - _stat_val(_rd("/sys/fs/cgroup/memory/memory.stat"), "total_inactive_file"))
    rss = _stat_val(_rd("/proc/self/status"), "VmRSS:") * 1024
    if not used:
        used = rss
    env = (os.environ.get("MEM_LIMIT_MB") or "").strip()            # the plan's RAM, when the host hides it
    if env.isdigit() and int(env) > 0:
        limit = int(env) << 20
    limited = bool(limit)
    if not limit:
        limit = _stat_val(_rd("/proc/meminfo"), "MemTotal:") * 1024
    return {"used": used, "limit": limit, "limited": limited, "rss": rss}


def _cpu_seconds() -> float:
    v2 = _rd("/sys/fs/cgroup/cpu.stat")
    if v2:
        us = _stat_val(v2, "usage_usec")
        if us:
            return us / 1e6
    v1 = _rd("/sys/fs/cgroup/cpuacct/cpuacct.usage") or _rd("/sys/fs/cgroup/cpu/cpuacct.usage")
    if v1 and v1.isdigit():
        return int(v1) / 1e9
    t = os.times()
    return t.user + t.system


def cpu_limit_pct() -> float:
    """0 = no limit.  25 = a quarter of one core (like the hosting panel's «25%»)."""
    try:
        cm = _rd("/sys/fs/cgroup/cpu.max")
        if cm:
            q, per = cm.split()
            return 0.0 if q == "max" else round(int(q) / int(per) * 100, 1)
        q, per = _rd("/sys/fs/cgroup/cpu/cpu.cfs_quota_us"), _rd("/sys/fs/cgroup/cpu/cpu.cfs_period_us")
        if q and per and int(q) > 0:
            return round(int(q) / int(per) * 100, 1)
    except Exception:
        pass
    return 0.0


def net_totals() -> Tuple[int, int]:
    rx = tx = 0
    for ln in (_rd("/proc/net/dev") or "").splitlines()[2:]:
        name, _, rest = ln.partition(":")
        f = rest.split()
        if name.strip() == "lo" or len(f) < 9:
            continue
        rx += int(f[0])
        tx += int(f[8])
    return rx, tx


# ---- smart limit for the heavy jobs (gift boxes, group scan) --------------------------------------------------------
MEM_STEPS = ((65, 50), (75, 12), (85, 4))      # (RAM % below this, heavy accounts allowed at the same moment)
MEM_GAP = 0.25                                 # s between two starts, so the meter sees one before the next


class MemGate:
    """`async with MEM_GATE:` — many accounts while RAM is free, few when it fills up. At least ONE always runs,
    so a job never freezes. Running accounts are never stopped; only new starts wait."""

    def __init__(self) -> None:
        self.active, self.last, self.cleaned = 0, 0.0, 0.0

    def cap(self) -> int:
        m = mem_stats()
        pct = m["used"] * 100 / m["limit"] if m["limit"] else 0
        for below, n in MEM_STEPS:
            if pct < below:
                return n
        if time.time() - self.cleaned > 60:
            self.cleaned = time.time()
            run_optimize("memory")
        return 1

    async def __aenter__(self) -> None:
        while True:
            now = time.monotonic()
            if now - self.last >= MEM_GAP and (self.active == 0 or self.active < self.cap()):
                self.active, self.last = self.active + 1, now
                return
            await asyncio.sleep(MEM_GAP)

    async def __aexit__(self, *exc: Any) -> None:
        self.active -= 1


MEM_GATE = MemGate()


def _malloc_trim() -> bool:
    try:
        import ctypes
        return bool(ctypes.CDLL("libc.so.6").malloc_trim(0))        # hands freed heap pages back to the OS
    except Exception:
        return False


def _malloc_arenas(n: int = 2) -> None:
    """Fewer glibc arenas = far less RSS fragmentation when several threads allocate (best effort)."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").mallopt(-8, n)                      # M_ARENA_MAX
    except Exception:
        pass


def _gc_tune() -> None:
    """Far fewer garbage-collector pauses (CPU): the default runs after every 700 new objects."""
    import gc
    gc.set_threshold(20000, 20, 20)
    try:
        import ctypes
        libc = ctypes.CDLL("libc.so.6")
        libc.mallopt(-3, 128 * 1024)          # M_MMAP_THRESHOLD: big buffers go back to the OS when freed
        libc.mallopt(-1, 128 * 1024)          # M_TRIM_THRESHOLD
    except Exception:
        pass


def _prune_inbox() -> int:
    """remembered messages that are too old to matter, and everything of accounts that are gone"""
    gone, now = 0, time.time()
    for uid in list(INBOX):
        d = INBOX[uid]
        if uid not in ACCOUNTS:
            gone += len(INBOX.pop(uid))
            continue
        while d and now - d[0][0] > INBOX_TTL:
            d.popleft()
            gone += 1
    return gone


def _dedupe_entities() -> int:
    """Telethon keeps a new row whenever a name / username changes. One row per (id, access hash) is enough."""
    removed = 0
    for client in list(ACCOUNTS.values()):
        try:
            rows = client.session._entities
            best: dict = {}
            for row in rows:
                old = best.get(row[:2])
                if old is None or (row[2] and not old[2]):
                    best[row[:2]] = row
            if len(best) < len(rows):
                removed += len(rows) - len(best)
                client.session._entities = set(best.values())
        except Exception:
            continue
    return removed


def _drop_caches() -> int:
    """everything that is simply computed / read again when it is needed"""
    import importlib, linecache
    n = squash.cache_info().currsize + keepsp.cache_info().currsize
    squash.cache_clear()
    keepsp.cache_clear()
    for cache in (_LOG_SEEN, _CAL_CACHE, _FIND_LOG, _ADMIN_CACHE):
        n += len(cache)
        cache.clear()
    re.purge()
    linecache.clearcache()
    importlib.invalidate_caches()
    getattr(sys, "_clear_internal_caches", getattr(sys, "_clear_type_cache", lambda: None))()
    return n


def run_optimize(why: str = "manual") -> dict:
    """Frees what is safe to free: every rebuildable cache, old messages, duplicate Telegram entities, panel log
    history, dead Python objects and unused heap pages. Accounts, sessions and jobs are not touched.
    why="idle" is the light round that runs by itself (caches stay warm, nothing is logged)."""
    import gc
    light = why == "idle"
    before = mem_stats()
    t0 = time.time()
    dropped = caches = entities = 0
    inbox = _prune_inbox()
    if not light:
        while len(LOGBUF) > 200:
            LOGBUF.popleft()
            dropped += 1
        caches = _drop_caches()
        entities = _dedupe_entities()
    flush_states()
    gc.unfreeze()
    collected = gc.collect()
    gc.freeze()                       # what survived lives as long as the program: never scan it again (CPU)
    trimmed = _malloc_trim()
    after = mem_stats()
    res = {"at": time.time(), "why": why, "ms": int((time.time() - t0) * 1000), "objects": collected,
           "logs": dropped, "caches": caches, "inbox": inbox, "entities": entities, "trim": trimmed,
           "used_before": before["used"], "used_after": after["used"],
           "rss_before": before["rss"], "rss_after": after["rss"], "freed": max(0, before["rss"] - after["rss"])}
    if not light:
        SYS_INFO["opt_at"], SYS_INFO["opt_last"] = res["at"], res
        evt(0, "SYSTEM", f"بهینه‌سازی ({why}): پروسه {before['rss'] >> 20}MiB → {after['rss'] >> 20}MiB · {res['ms']}ms")
    return res


async def sys_sampler() -> None:
    prev = None
    _gc_tune()
    booted, idle_at = False, time.time()
    while True:
        t0 = time.monotonic()
        await asyncio.sleep(3.0)
        try:
            lag = max(0.0, (time.monotonic() - t0 - 3.0) * 1000)                # event-loop delay = the real «busy» meter
            now, cpu, (rx, tx), mem = time.time(), _cpu_seconds(), net_totals(), mem_stats()
            cp = rr = tr = 0.0
            if prev and now > prev[0]:
                dt = now - prev[0]
                cp, rr, tr = max(0.0, (cpu - prev[1]) / dt * 100), max(0.0, (rx - prev[2]) / dt), max(0.0, (tx - prev[3]) / dt)
            prev = (now, cpu, rx, tx)
            SYS_INFO["lag"] = lag
            SYS_HIST.append({"t": int(now), "cpu": round(cp, 1), "mem": mem["used"], "rx": int(rr), "tx": int(tr), "lag": int(lag)})
            if (CONFIG.get("auto_optimize") and mem["limited"] and now - SYS_INFO["opt_at"] > 120
                    and mem["used"] * 100 >= mem["limit"] * int(CONFIG.get("auto_opt_pct") or 85)):
                run_optimize("auto")
            if not booted and now - SYS_INFO["boot"] > 150:             # all accounts are loaded by now
                booted = True
                run_optimize("boot")
            elif now - idle_at > 600:
                idle_at = now
                run_optimize("idle")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.error(f"sys_sampler: {type(e).__name__}: {e}")


def sys_view() -> dict:
    mem, (rx, tx) = mem_stats(), net_totals()
    last = SYS_HIST[-1] if SYS_HIST else {}
    try:
        threads, fds = len(os.listdir("/proc/self/task")), len(os.listdir("/proc/self/fd"))
    except Exception:
        threads = fds = 0
    return {"cpu": last.get("cpu", 0.0), "cpu_limit": cpu_limit_pct(), "mem": mem, "rx_total": rx, "tx_total": tx,
            "rx_rate": last.get("rx", 0), "tx_rate": last.get("tx", 0), "lag": round(SYS_INFO["lag"]),
            "threads": threads, "fds": fds, "tasks": len(asyncio.all_tasks()), "accounts": len(ACCOUNTS),
            "workers": sum(1 for t in WORKERS.values() if t and not t.done()), "uptime": int(time.time() - SYS_INFO["boot"]),
            "logbuf": len(LOGBUF), "perf": perf_view(), "last_opt": SYS_INFO["opt_last"],
            "auto": {"enabled": bool(CONFIG.get("auto_optimize")), "pct": int(CONFIG.get("auto_opt_pct") or 85)},
            "hist": list(SYS_HIST)}


# ---- panel: WHERE the garden works ------------------------------------------------------------------------------
def _gw_view() -> dict:
    rows, cnt = [], {"own": 0, "main": 0, "wait": 0}
    for u in known_uids():
        s = ust(u)
        ok_, why = garden_ready(u)
        d = garden_dest(u)
        if s.get("garden_on"):
            cnt[d if ok_ else "wait"] += 1
        rows.append({"uid": u, "name": s.get("name") or str(u), "override": s.get("g_where") or "", "dest": d,
                     "ready": ok_, "why": why, "on": bool(s.get("garden_on")), "online": u in ACCOUNTS})
    return {"global": CONFIG.get("garden_where") if CONFIG.get("garden_where") in GARDEN_WHERE else "own",
            "rows": rows, "counts": cnt}


async def h_gw_get(request: web.Request) -> web.Response:
    return ok(**_gw_view())


async def h_gw_set(request: web.Request) -> web.Response:
    d = await body(request)
    changed: set = set()
    if "global" in d:
        g = str(d.get("global") or "")
        if g not in GARDEN_WHERE:
            return fail("مقدار نامعتبر است")
        if CONFIG.get("garden_where") != g:
            CONFIG["garden_where"] = g
            save_config()
            changed |= {u for u in known_uids() if not ust(u).get("g_where")}
    if "where" in d:
        w = str(d.get("where") or "")
        if w not in ("",) + GARDEN_WHERE:
            return fail("مقدار نامعتبر است")
        known = set(known_uids())
        raw = d.get("uids")
        try:
            uids = known if raw is None else {int(x) for x in raw} & known
        except (TypeError, ValueError):
            return fail("uid نامعتبر")
        for u in uids:
            st = ust(u)
            if (st.get("g_where") or "") != w:
                st["g_where"] = w
                ust_save(u)
                changed.add(u)
    for u in changed:                                  # start there right away, do not wait for the old schedule
        st = ust(u)
        st["g_at"] = min(float(st.get("g_at") or 0), time.time())
        ust_save(u)
    if changed:
        garden_evt().set()
        evt(0, "GARDEN", f"محل باغچه عوض شد ({len(changed)} اکانت)")
    return ok(changed=len(changed), **_gw_view())


async def h_system(request: web.Request) -> web.Response:
    return okz(**sys_view())


async def h_sys_optimize(request: web.Request) -> web.Response:
    last = SYS_INFO["opt_last"]
    if last and time.time() - last["at"] < 5:                       # double click / two tabs -> one run
        return ok(result=last, again=True)
    return ok(result=run_optimize("manual"), again=False)


async def h_sys_auto(request: web.Request) -> web.Response:
    d = await body(request)
    try:
        pct = int(d.get("pct", CONFIG.get("auto_opt_pct") or 85))
    except (TypeError, ValueError):
        return fail("درصد نامعتبر است")
    if not 50 <= pct <= 95:
        return fail("درصد باید بین 50 و 95 باشد")
    if "enabled" in d:
        CONFIG["auto_optimize"] = bool(d.get("enabled"))
    CONFIG["auto_opt_pct"] = pct
    save_config()
    return ok(auto={"enabled": bool(CONFIG.get("auto_optimize")), "pct": pct})
