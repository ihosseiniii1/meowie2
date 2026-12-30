

# ===========================================================================
# MEOW GATE   (at most MEOW_BATCH meows at once; a finished one frees its place for the next account immediately)
# ===========================================================================
MEOW_BATCH = max(1, _env_int("MEOW_BATCH", 10))
MEOW_GATHER = 0.1                       # a short moment so accounts that are due together share one wave
_MG_WAIT: "dict[int, asyncio.Future]" = {}      # uid -> future, in arrival order
_MG_ACTIVE: set = set()                         # accounts of the running wave
_MG_PUMP: list = [None]


def _mg_kick() -> None:
    if len(_MG_ACTIVE) >= MEOW_BATCH or not _MG_WAIT:
        return
    if _MG_PUMP[0] is None or _MG_PUMP[0].done():
        _MG_PUMP[0] = spawn(_mg_release(), "meow-gate")


async def _mg_release() -> None:
    await asyncio.sleep(MEOW_GATHER)
    for uid in list(_MG_WAIT)[:max(0, MEOW_BATCH - len(_MG_ACTIVE))]:
        fut = _MG_WAIT.pop(uid)
        if not fut.done():
            _MG_ACTIVE.add(uid)
            fut.set_result(None)


@contextlib.asynccontextmanager
async def meow_turn(uid: int):
    """Waits for this account's wave. Leaving (answer, error or cancel) frees the place. The owner never waits."""
    if is_owner(uid):
        yield
        return
    fut = _MG_WAIT[uid] = asyncio.get_running_loop().create_future()
    _mg_kick()
    try:
        await fut
        yield
    finally:
        if _MG_WAIT.get(uid) is fut:
            _MG_WAIT.pop(uid, None)
        _MG_ACTIVE.discard(uid)
        _mg_kick()
