# ===========================================================================
# CALENDAR HISTORY  (the «تقویم» page: which of days 1..15 were claimed / are ready / still locked and what the bot answered)
# Sources: state cal_log (written at each click) + cal_opened (memory) + the CAL lines of data/logs/app.log*
# ===========================================================================
CAL_SHOW_DAYS = 15
_CAL_HEAD = re.compile(r"'opened': (\d+|None), 'total': (?:\d+|None), 'ready': (\d+)")
_CAL_LINE = re.compile(r"^(\d\d-\d\d \d\d:\d\d):\d\d \w u(\d+) CAL (.*)$")
_CAL_CACHE: Dict[str, tuple] = {}          # log file -> ((mtime, size), ({uid: {day: {"at", "text"}}}, unlocked))


def cal_reward_text(alert: str, before: str, after: str) -> str:
    """The bot's answer to a day button: the popup alert, else the lines that are new on the page."""
    if squash(alert):
        return flat(alert)[:200]
    old = {squash(x) for x in (before or "").splitlines()}
    new = [flat(x) for x in (after or "").splitlines()
           if squash(x) and squash(x) not in old and not re.search(r"\d+ ?از ?\d+|آماده|در ?بعدی", keepsp(x))]
    return " · ".join(new)[:200]


def cal_record(uid: int, day: int, text: str) -> None:
    s = ust(uid)
    rec = dict(s.get("cal_log") or {})
    old = rec.get(str(day)) or {}
    if old.get("text") and (not text or "قبلا" in squash(text)):    # «already opened» never replaces the reward
        return
    rec[str(day)] = {"at": old.get("at") or time.time(), "text": text}
    s["cal_log"] = rec
    ust_save(uid)
    if text:
        evt(uid, "CAL", f"day {day} reward: {text}")


def _cal_parse_file(path: Path) -> tuple:
    st = path.stat()
    sig = (st.st_mtime, st.st_size)
    hit = _CAL_CACHE.get(str(path))
    if hit and hit[0] == sig:
        return hit[1]
    out: Dict[int, Dict[int, dict]] = {}
    unlocked = 0                                   # highest day the calendar has released (same for everyone)
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _CAL_LINE.match(line.rstrip("\n"))
            if not m:
                continue
            at, uid, msg = m.group(1), int(m.group(2)), m.group(3)
            hd = _CAL_HEAD.search(msg) if msg.startswith("header ") else None
            if hd and hd.group(1) != "None":
                unlocked = max(unlocked, int(hd.group(1)) + int(hd.group(2)))
            p = re.match(r"calendar: pressed \[([\d, ]+)\]", msg)
            r = re.match(r"day (\d+) reward: (.*)", msg)
            days = [int(x) for x in p.group(1).split(",")] if p else [int(r.group(1))] if r else []
            for d in days:
                e = out.setdefault(uid, {}).setdefault(d, {"at": at, "text": ""})
                if r:
                    e["text"] = r.group(2)
    _CAL_CACHE[str(path)] = (sig, (out, unlocked))
    return out, unlocked


def cal_from_logs() -> tuple:
    unlocked = 0
    out: Dict[int, Dict[int, dict]] = {}
    for path in sorted(LOGS_DIR.glob("app.log*"), key=lambda p: p.name, reverse=True):   # oldest first
        try:
            parsed, top = _cal_parse_file(path)
            unlocked = max(unlocked, top)
            for uid, days in parsed.items():
                for d, e in days.items():
                    cur = out.setdefault(uid, {}).setdefault(d, dict(e))
                    cur["text"] = e["text"] or cur["text"]
        except OSError:
            continue
    return out, unlocked


def cal_unlocked(logs: dict, unlocked: int, uids: list) -> int:
    """Highest released day: from the calendar headers («x از 15» + ready) and from every claimed day."""
    for u in uids:
        s = ust(u)
        seen = [int(d) for d in (s.get("cal_log") or {})] + [int(d) for d in (s.get("cal_opened") or [])]
        unlocked = max([unlocked, int(s.get("cal_unlocked") or 0), *seen, *(logs.get(u) or {})])
    return min(unlocked, CAL_SHOW_DAYS)


def cal_view(uid: int, logs: dict, unlocked: int) -> dict:
    s = ust(uid)
    opened = {int(x) for x in (s.get("cal_opened") or [])}
    days = []
    for d in range(1, CAL_SHOW_DAYS + 1):
        st = (s.get("cal_log") or {}).get(str(d)) or {}
        lg = (logs.get(uid) or {}).get(d) or {}
        at = time.strftime("%m-%d %H:%M", time.localtime(st["at"])) if st.get("at") else lg.get("at", "")
        claimed = bool(st or lg or d in opened)
        days.append({"day": d, "claimed": claimed, "locked": not claimed and d > unlocked,
                     "at": at, "text": st.get("text") or lg.get("text") or ""})
    return {"uid": uid, "name": s.get("name") or "", "running": bool(s.get("running")),
            "online": bool(ACCOUNTS.get(uid) and ACCOUNTS[uid].is_connected()),
            "need_level": int(s.get("need_level") or 0), "days": days}


async def h_calendar(request: web.Request) -> web.Response:
    logs, top = cal_from_logs()
    uids = known_uids()
    top = cal_unlocked(logs, top, uids)
    return okz(days=CAL_SHOW_DAYS, accounts=[cal_view(u, logs, top) for u in uids])
