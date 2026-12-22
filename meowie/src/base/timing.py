# Live state of every timed job, so the panel never has to guess from a bare timestamp.
JOB_STATE: Dict[Tuple[int, str], str] = {}          # (uid, "meow_at") -> "run" | "retry"


def job_mark(uid: int, key: str, state: str = "") -> None:
    if state:
        JOB_STATE[(uid, key)] = state
    else:
        JOB_STATE.pop((uid, key), None)
    bus_bump()                                      # push the change to the open panel at once


def job_states(uid: int) -> dict:
    return {k: v for (u, k), v in list(JOB_STATE.items()) if u == uid}
