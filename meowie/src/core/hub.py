# ===========================================================================
# COREs  (ارتباط / مدیریت / لاگ) — one hub that sees and supervises everything
# The API sends KEYS and numbers only; the text is translated in web/js/cores.js
# ===========================================================================
CORE_VERSION = "2.0"
CORE_LOG_WINDOW = 900          # errors / warnings older than this no longer mark the log core
_CORE_RESTARTS = 0
_CORE_BOOT = time.time()


def _core_loops() -> dict:
    return {"watchdog": (_watchdog, "watchdog"), "flusher": (_flusher, "flusher"),
            "garden": (garden_coordinator, "garden-coord")}


def _core_dead() -> list:
    return [a for a in _core_loops() if getattr(RT, a, None) is None or getattr(RT, a).done()]


async def core_supervisor() -> None:
    """Management core: a main loop that died is started again. The supervisor itself never dies on an error."""
    global _CORE_RESTARTS
    while not RT.stop_evt.is_set():
        await asyncio.sleep(5)
        try:
            for attr, (fn, name) in _core_loops().items():
                t = getattr(RT, attr, None)
                if t is not None and t.done() and not RT.stop_evt.is_set():
                    _CORE_RESTARTS += 1
                    evt(0, "CORE", f"{name} had stopped -> restarted", logging.WARNING)
                    setattr(RT, attr, spawn(fn(), name))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CORE", f"supervisor: {type(e).__name__}: {e}", logging.ERROR)


def core_snapshot() -> list:
    uids = known_uids()
    linked = [u for u in uids if u in ACCOUNTS or load_user_session(u)]
    total = len(linked)
    online = sum(1 for c in list(ACCOUNTS.values()) if c.is_connected())
    running = [u for u in uids if ust(u).get("running")]
    stuck = [u for u in running if u in ACCOUNTS and (WORKERS.get(u) is None or WORKERS[u].done())]
    dead = _core_dead()
    failing = len({u for (u, _), n in list(_FAILS.items()) if n >= 3})
    now = time.time()
    recent = [r for r in list(LOGBUF) if now - r["t"] <= CORE_LOG_WINDOW]
    errors = [r for r in recent if r["lvl"] in ("E", "C")]
    warns = sum(1 for r in recent if r["lvl"] == "W")

    comm = "idle" if not total else "off" if not online else "warn" if online < total else "ok"
    manage = "off" if dead else "warn" if stuck or failing else "ok"
    logs = "warn" if errors else "ok"

    def core(key, state, main, value, of, rows, note=""):
        return {"key": key, "state": state, "version": CORE_VERSION, "main": main, "value": value, "of": of,
                "rows": rows, "note": note}

    return [
        core("comm", comm, "online", online, total,
             [["offline", max(0, total - online)], ["latency", f"{lat_get('click'):.2f}s"],
              ["clicks", PERF["clicks"]], ["clicks_held", PERF["clicks_held"]]]),
        core("manage", manage, "loops", len(_core_loops()) - len(dead), len(_core_loops()),
             [["running", len(running)], ["gardens", len(_G_BUSY)], ["failing", failing],
              ["jailed", len(JAIL)], ["restarts", _CORE_RESTARTS]]),
        core("log", logs, "errors", len(errors), None,
             [["warnings", warns], ["lines", len(recent)]],
             errors[-1]["msg"][:160] if errors else ""),
    ]


async def h_cores(request: web.Request) -> web.Response:
    rows = list(LOGBUF)
    flow = {"cm": PERF["clicks"],                                            # clicks: comm <-> manage
            "cl": max((r["id"] for r in rows if r["uid"]), default=0),       # account events: comm -> log
            "ml": max((r["id"] for r in rows if not r["uid"]), default=0)}   # system events: manage -> log
    return ok(cores=core_snapshot(), flow=flow, uptime=int(time.time() - _CORE_BOOT))
