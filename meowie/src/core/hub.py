

# ===========================================================================
# COREs  (ارتباط / مدیریت / لاگ) — one hub that sees and supervises everything
# ===========================================================================
CORE_VERSIONS = {"comm": "1.0", "manage": "1.0", "log": "1.0"}
_CORE_RESTARTS = 0


def _core_loops() -> dict:
    return {"watchdog": (_watchdog, "watchdog"), "flusher": (_flusher, "flusher"),
            "garden": (garden_coordinator, "garden-coord")}


async def core_supervisor() -> None:
    """Management core: a main loop that died is started again."""
    global _CORE_RESTARTS
    while not RT.stop_evt.is_set():
        await asyncio.sleep(5)
        for attr, (fn, name) in _core_loops().items():
            t = getattr(RT, attr, None)
            if t is not None and t.done() and not RT.stop_evt.is_set():
                _CORE_RESTARTS += 1
                evt(0, "CORE", f"{name} had stopped -> restarted", logging.WARNING)
                setattr(RT, attr, spawn(fn(), name))


def core_snapshot() -> list:
    total = len(ACCOUNTS)
    online = sum(1 for c in list(ACCOUNTS.values()) if c.is_connected())
    dead = [a for a in _core_loops() if getattr(RT, a, None) is None or getattr(RT, a).done()]
    rows = list(LOGBUF)[-200:]
    lv = [str(r.get("lvl", "")).upper() for r in rows]
    errors = sum(x.startswith(("E", "C")) for x in lv)

    def core(key, title, state, lines):
        return {"key": key, "title": title, "state": state, "version": CORE_VERSIONS[key], "lines": lines}

    return [
        core("comm", "هسته‌ی ارتباط", "off" if total and not online else "warn" if online < total else "ok",
             [f"اکانت متصل: {online} از {total}", f"کلیک‌ها: {PERF['clicks']}", f"کلیک نگه‌داشته‌شده: {PERF['clicks_held']}"]),
        core("manage", "هسته‌ی مدیریت", "off" if dead else "ok",
             [f"کارهای فعال: {len(_TASKS)}", f"باغچه در حال کار: {len(_G_BUSY)}", f"راه‌اندازی دوباره: {_CORE_RESTARTS}"]),
        core("log", "هسته‌ی لاگ", "warn" if errors else "ok",
             [f"خط‌های اخیر: {len(rows)}", f"خطا: {errors}"]),
    ]


async def h_cores(request: web.Request) -> web.Response:
    rows = list(LOGBUF)
    last = rows[-1]["id"] if rows else 0
    flow = {"cm": PERF["clicks"],                                            # clicks: comm <-> manage
            "cl": max((r["id"] for r in rows if r["uid"]), default=0),       # account events: comm -> log
            "ml": max((r["id"] for r in rows if not r["uid"]), default=0)}   # system events: manage -> log
    return ok(cores=core_snapshot(), flow=flow, last=last)
