
# ===========================================================================
# CLUSTER   one primary panel + nodes. An account is connected on exactly ONE server.
# Only the primary calls the nodes (/api/node/sync). A node without a sync for CL_LEASE seconds
# disconnects everything; the primary takes accounts back only after CL_DEAD (> lease) seconds.
# ===========================================================================
CL_FILE = DATA_DIR / "cluster.json"
CL_EVERY, CL_LEASE, CL_DEAD = 10, 60, 180
BACKUP_DIR, BACKUP_KEEP = DATA_DIR / "backups", 14
_CL: dict = {"role": "primary", "key": "", "nodes": [], "at": {}}
_CL_HELD: set = set()        # node: accounts the primary gave us (empty after a restart, on purpose)
_CL_SEEN: dict = {}          # primary: state last reported by a node
_CL_OK: dict = {}            # url -> last good sync ; "" -> node: last time the primary called


def cl_save() -> None:
    tmp = CL_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_CL), encoding="utf-8")
    os.replace(tmp, CL_FILE)


def cl_init() -> None:
    if CL_FILE.exists():             # a broken file must stop the start: guessing could connect twice
        _CL.update(json.loads(CL_FILE.read_text(encoding="utf-8")))
    _CL["key"] = _CL["key"] or secrets.token_urlsafe(32)
    cl_save()
    for n in _CL["nodes"]:
        _CL_OK[n["url"]] = time.time()


def cluster_allows(uid: int) -> bool:
    return uid in _CL_HELD if _CL["role"] == "node" else not _CL["at"].get(str(uid))


async def cl_release(uid: int, force: bool = False) -> bool:
    """disconnect one account here; nothing is deleted"""
    if uid in _LOADING or (uid in HEIST_BUSY and not force):
        return False
    _CL_HELD.discard(uid)
    tasks = [t for t in (WORKERS.pop(uid, None), _G_TASKS.get(uid)) if t and not t.done()]
    for t in tasks:
        t.cancel()
    cancel_jail(uid)
    if tasks:
        await asyncio.wait(tasks, timeout=10)
    c = ACCOUNTS.pop(uid, None)
    if c is not None:
        save_user_session(uid, c)
        ust_save(uid)
        await c.disconnect()
    return True


def _cl_team_put(team: dict) -> None:
    task = _HS_TASKS.get(team["id"])
    if task and not task.done():
        return
    teams = hs_data()["teams"]
    teams[:] = [t for t in teams if t["id"] != team["id"] and not set(t["members"]) & set(team["members"])]
    teams.append(team)
    hs_save()


# ---------- node side ----------
async def h_node_sync(request: web.Request) -> web.Response:
    if not hmac.compare_digest(request.headers.get("X-Node-Key", "").encode(), _CL["key"].encode()):
        return fail("key", 401)
    d = await request.json()
    if _CL["role"] != "node":
        if list_stored_users() or _CL["nodes"]:
            return fail("نود باید نصب خالی باشد (بدون اکانت)", 409)
        _CL["role"] = "node"
        cl_save()
    _CL_OK[""] = time.time()
    CONFIG.update({k: v for k, v in d["config"].items() if not k.startswith("proxy_")})
    save_config()
    wanted = {int(a["uid"]): a for a in d["accounts"]}
    for uid in list(_CL_HELD):
        if uid not in wanted:
            await cl_release(uid)
    sem = asyncio.Semaphore(5)
    for uid, a in wanted.items():
        s = ust(uid)
        if uid not in _CL_HELD:
            s.update(a["state"])
            user_session_file(uid).write_text(a["session"], encoding="utf-8")
            _CL_HELD.add(uid)
        elif a.get("changed"):
            s.update(a["changed"])
            if uid in ACCOUNTS and s["running"]:
                start_worker(uid)
            wake(uid)
        ust_save(uid)
        if uid not in ACCOUNTS and uid not in _LOADING:
            spawn(_load_account(uid, sem), f"cl-load-{uid}")
    for t in d["teams"]:
        _cl_team_put(t)
    return okz(held=sorted(_CL_HELD), states={str(u): state_of(u) for u in _CL_HELD},
               online=[u for u in _CL_HELD if u in ACCOUNTS],
               teams=[t for t in hs_data()["teams"] if set(t["members"]) <= _CL_HELD])


# ---------- primary side ----------
def cl_plan() -> dict:
    """uid -> server ("" = primary). Heist teams stay together, accounts do not move without a reason."""
    uids = set(list_stored_users())
    uids = {u for u in uids if load_user_session(u)}
    servers = [""] + [n["url"] for n in _CL["nodes"] if time.time() - _CL_OK.get(n["url"], 0) < CL_DEAD]
    units = [t["members"] for t in hs_data()["teams"] if set(t["members"]) <= uids]
    units += [[u] for u in uids - {u for m in units for u in m}]
    cap, load, plan = -(-len(uids) // len(servers)), dict.fromkeys(servers, 0), {}
    for m in sorted(units, key=lambda m: (not any(map(is_owner, m)), -len(m), min(m))):
        cur = _CL["at"].get(str(m[0]), "")
        if any(map(is_owner, m)):
            to = ""
        elif cur in load and load[cur] + len(m) <= cap:
            to = cur
        else:
            to = min(servers, key=lambda s: load[s])
        load[to] += len(m)
        plan.update(dict.fromkeys(m, to))
    return plan


async def cl_sync(ses, node: dict, plan: dict) -> None:
    url, at = node["url"], _CL["at"]
    give = [u for u, to in plan.items() if to == url and at.get(str(u), "") == url]
    sent = {u: state_of(u) for u in give}
    body_ = {"config": dict(CONFIG), "accounts": [
        {"uid": u, "session": load_user_session(u), "state": sent[u],
         "changed": {k: v for k, v in sent[u].items() if u in _CL_SEEN and _CL_SEEN[u].get(k) != v}}
        for u in give], "teams": [t for t in hs_data()["teams"] if set(t["members"]) <= set(give)]}
    try:
        async with ses.post(url + "/api/node/sync", data=json.dumps(body_, default=str),
                            headers={"X-Node-Key": node["key"], "Content-Type": "application/json"}) as r:
            d = await r.json()
            if r.status != 200:
                raise PanelError(str(d)[:150])
    except Exception as e:
        node["error"] = f"{type(e).__name__}: {e}"[:150]
        return
    _CL_OK[url], node["error"] = time.time(), ""
    node["count"], node["online"] = len(d["held"]), len(d["online"])
    for k, st in d["states"].items():
        u, now_ = int(k), state_of(int(k))
        mine = {k2: v for k2, v in now_.items() if u in sent and sent[u].get(k2) != v}   # changed meanwhile
        ust(u).update({**st, **mine})
        _CL_SEEN[u] = st
        ust_save(u)
    for t in d["teams"]:
        _cl_team_put(t)
    for k, where in list(at.items()):           # released by the node -> free again
        if where == url and int(k) not in d["held"] and plan.get(int(k)) != url:
            at.pop(k)
            _CL_SEEN.pop(int(k), None)


async def cl_tick(ses) -> None:
    plan, at = cl_plan(), _CL["at"]
    alive = {n["url"] for n in _CL["nodes"] if time.time() - _CL_OK.get(n["url"], 0) < CL_DEAD}
    for k, where in list(at.items()):
        if where not in alive and any(n["url"] == where for n in _CL["nodes"]):  # silent longer than its lease: it has disconnected
            at.pop(k)
    for u, to in plan.items():
        if to and not at.get(str(u)):
            at[str(u)] = to                     # from now on it is not loaded here
            if not await cl_release(u):
                at.pop(str(u))
    cl_save()                                   # saved BEFORE a node learns about the account
    await asyncio.gather(*[cl_sync(ses, n, plan) for n in _CL["nodes"]])
    cl_save()
    for u in plan:
        if cluster_allows(u) and u not in ACCOUNTS and u not in _LOADING:
            spawn(_load_account(u, asyncio.Semaphore(1)), f"cl-load-{u}")


async def cluster_loop() -> None:
    import aiohttp
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as ses:
        while True:
            try:
                if _CL["role"] == "node":
                    if _CL_HELD and time.time() - _CL_OK.get("", 0) > CL_LEASE:
                        for u in list(_CL_HELD):
                            await cl_release(u, force=True)
                elif _CL["nodes"] or _CL["at"]:
                    await cl_tick(ses)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                evt(0, "CLUSTER", f"{type(e).__name__}: {e}", logging.ERROR)
            await asyncio.sleep(CL_EVERY if _CL["role"] != "node" else 3)


# ---------- full data backup ----------
def full_backup() -> Path:
    BACKUP_DIR.mkdir(exist_ok=True)
    for u, c in list(ACCOUNTS.items()):
        save_user_session(u, c)
        ust_save(u)
    flush_states()
    out = BACKUP_DIR / time.strftime("data-%Y%m%d-%H%M%S.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in DATA_DIR.rglob("*"):
            rel = p.relative_to(DATA_DIR)
            if p.is_file() and rel.parts[0] not in ("backups", "xray", "logs") and p.suffix != ".tmp":
                z.write(p, rel.as_posix())
    os.chmod(out, 0o600)
    for old in sorted(BACKUP_DIR.glob("data-*.zip"))[:-BACKUP_KEEP]:
        old.unlink()
    return out


async def backup_loop() -> None:
    while True:
        try:
            last = max((p.stat().st_mtime for p in BACKUP_DIR.glob("data-*.zip")), default=0)
            if _CL["role"] != "node" and time.time() - last > 6 * 3600:
                full_backup()
        except Exception as e:
            evt(0, "BACKUP", f"auto: {e}", logging.ERROR)
        await asyncio.sleep(600)


# ---------- page /nodes (owner only) ----------
NODES_HTML = """<!doctype html><html dir=rtl lang=fa><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>نودها</title><style>:root{color-scheme:light dark}body{font:15px system-ui;max-width:640px;margin:24px auto;padding:0 12px}
input,button{font:inherit;padding:8px;margin:4px 0}input{width:100%;box-sizing:border-box;direction:ltr}code{word-break:break-all}</style>
<h2>نودها</h2><p>API Key این سرور:<br><code id=k></code><p id=r></p><ul id=l></ul>
<input id=u placeholder="https://node2.example.com"><input id=a placeholder="API Key نود">
<button onclick="go({url:u.value,key:a.value})">اتصال نود</button> <button onclick="go({backup:1})">بکاپ کامل الان</button>
<script>async function go(b){let r=await fetch('/api/cluster',b?{method:'POST',headers:{'X-Panel':'1'},body:JSON.stringify(b)}:{});
let d=await r.json();if(!r.ok){alert(d.error||d.msg||r.status);return}k.textContent=d.key;
r_.textContent='نقش: '+d.role+' · اکانت‌های این سرور: '+d.local+' · آخرین بکاپ: '+(d.backup||'-');l.innerHTML='';
for(let n of d.nodes){let i=document.createElement('li');i.textContent=n.url+' — '+(n.online||0)+'/'+(n.count||0)+' آنلاین '+(n.error||'')+' ';
let x=document.createElement('button');x.textContent='حذف';x.onclick=()=>go({remove:n.url});i.append(x);l.append(i)}}
const r_=document.getElementById('r');go();setInterval(go,10000)</script>"""


async def h_nodes_page(request: web.Request) -> web.Response:
    return web.Response(text=NODES_HTML, content_type="text/html")


async def h_cluster(request: web.Request) -> web.Response:
    if role_of(request) != "owner":
        return fail("دسترسی ندارید", 403)
    if request.method == "POST":
        d = await body(request)
        if d.get("backup"):
            full_backup()
        elif d.get("remove"):                      # its accounts come back after CL_DEAD / a release
            _CL["nodes"] = [n for n in _CL["nodes"] if n["url"] != d["remove"]]
            _CL_OK[d["remove"]] = time.time()
            spawn(_cl_forget(d["remove"]), "cl-forget")
        else:
            url, key = str(d.get("url") or "").strip().rstrip("/"), str(d.get("key") or "").strip()
            if _CL["role"] == "node" or not key or not re.match(r"https://|http://(127\.0\.0\.1|localhost)", url):
                return fail("آدرس باید https باشد و کلید خالی نباشد (روی نود اضافه نمی‌شود)")
            _CL["nodes"] = [n for n in _CL["nodes"] if n["url"] != url] + [{"url": url, "key": key}]
            _CL_OK[url] = time.time()
        cl_save()
    names = sorted(p.name for p in BACKUP_DIR.glob("data-*.zip"))
    return okz(key=_CL["key"], role=_CL["role"], local=len(ACCOUNTS), backup=names[-1] if names else "",
               nodes=[{k: v for k, v in n.items() if k != "key"} for n in _CL["nodes"]])


async def _cl_forget(url: str) -> None:
    await asyncio.sleep(CL_DEAD)          # the removed node gets no sync: its lease ends long before this
    if all(n["url"] != url for n in _CL["nodes"]):
        for k in [k for k, w in _CL["at"].items() if w == url]:
            _CL["at"].pop(k)
        cl_save()
