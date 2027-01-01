# ===========================================================================
# HEIST   («سرقت میویی»)
# Teams of 4 accounts, fixed roles (join order = «NAME | 1..4»):
#   1 قفل باز کن (شاه کلید) · 2 دزد وسایل (قدرت پنگول) · 3 جا به جایی (سرعت فرار) · 4 راننده (رانندگی)
# One member's garden group becomes the team's «… | THEFT» group and the whole heist is played on the ONE panel
# that member 1 opened there.  A heist has priority over everything: the members' other jobs are stopped while it runs.
# Every stage is state driven: read the page -> ONE click -> wait for the page to change -> read again.
# ===========================================================================
HEIST_CMD = "سرقت میویی"
HEIST_FILE = DATA_DIR / "heist.json"
# key, text on the location button, rest after a successful heist, skill level every member needs  (order = priority)
HEIST_LOCS = (("super", "سوپرمارکت", 2 * 3600, 0), ("bank", "بانک", 5 * 3600, 3), ("jewel", "جواهر", 8 * 3600, 5))
HEIST_SKILLS = ("شاهکلید", "قدرتپنگول", "سرعتفرار", "رانندگی")          # squashed, in role order
HEIST_SKILL_NAMES = ("شاه کلید", "قدرت پنگول", "سرعت فرار", "رانندگی")
HEIST_ROLE_NAMES = ("قفل باز کن", "دزد وسایل", "جابه‌جایی", "راننده")
HEIST_ROLES = ("قفلبازکن", "دزدوسایل", "جابهجاییوسایل", "راننده")        # squashed, as the lobby writes them
HEIST_NAMES = ("ALEX", "MAX", "LEO", "NOVA", "ZED", "ACE", "REX", "FOX", "SKY", "NEO", "AXEL", "BLAZE", "ECHO", "FINN",
               "JADE", "KAI", "LUNA", "MILO", "NICO", "ONYX", "PIKE", "RAVEN", "SAGE", "TANK", "VOLT", "WOLF", "YUKI",
               "ZARA", "ATLAS", "BOLT", "CLEO", "DUKE", "ENZO", "FLINT", "GHOST", "HAWK", "IVY", "JINX", "KODA", "LYNX",
               "MARS", "NYX", "ORION", "PHOENIX", "QUINN", "RYDER", "STORM", "TITAN", "VIPER", "ZEUS")
HEIST_STAGE_LIMIT = 420          # one heist never takes longer than this
HEIST_CLICK_WAIT = 1.0           # a click the bot did not react to is repeated after this
HEIST_CAREFUL_WAIT = 2.0         # the same for safe digits and moving (a double press there costs something)
HEIST_GUARD_STUCK = 30.0         # the guard never leaves -> keep what was already moved
HEIST_BUSY: set = set()          # accounts whose other jobs are stopped for a heist
HEIST_RUN_TTL = 600              # a saved / found heist panel older than this is dead
HEIST_BUSY_WAIT = 300            # «already in a heist» but no panel found: do not type again for this long
_HS_CHECKED: set = set()         # teams whose group was searched for a running heist since the start
_HS_DEAD: set = set()            # (group id, message id) of cancelled lobbies
HEIST_SKILLS_VER = 4             # teams saved by an older version check their skill and points once again
_HS_SCAN: Dict[int, asyncio.Task] = {}
_HS_SCAN_HOLD: Dict[int, float] = {}
_HS: Optional[dict] = None
_HS_TASKS: Dict[str, asyncio.Task] = {}
_HS_ENT: Dict[Tuple[int, int], Any] = {}
_HS_FAIL_WORDS = ("شکست", "دستگیر", "ناموفق", "گیرافتاد", "پلیسرسید", "پلیسارسیدن", "لورفت", "باختی")


class HeistLock(GardenLock):
    """«سرقت میویی» itself is level locked."""


class HeistAbort(PanelError):
    pass


# ---------- teams on disk ----------
def hs_data() -> dict:
    global _HS
    if _HS is None:
        _HS = {"teams": []}
        try:
            d = json.loads(HEIST_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("teams"), list):
                _HS = d
        except (OSError, ValueError):
            pass
    return _HS


def hs_save() -> None:
    try:
        tmp = HEIST_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(hs_data(), ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, HEIST_FILE)
    except OSError as e:
        log.error(f"save heist: {e}")
    bus_bump()


def hs_log(team: dict, text: str) -> None:
    """«رویدادهای اخیر» of the heist page (newest first, 40 kept)"""
    ev = hs_data().setdefault("events", [])
    ev.insert(0, {"t": time.time(), "team": team.get("name", ""), "id": team.get("id", ""), "text": str(text)[:160]})
    del ev[120:]


# ---------- live progress (memory only; the team page of the panel reads it) ----------
_HS_LIVE: Dict[str, dict] = {}


def hs_live_start(team: dict, kind: str, loc: str = "") -> None:
    _HS_LIVE[team["id"]] = {"kind": kind, "loc": loc, "step": "lobby" if kind == "heist" else kind, "actor": 0,
                            "started": time.time(), "ended": 0.0, "result": "", "info": {}, "feed": []}


def hs_live(team: Optional[dict], text: str = "", step: str = "", actor: int = 0, info: Optional[dict] = None) -> None:
    """add what is happening right now; a line equal to the newest one is not repeated"""
    live = _HS_LIVE.get(team["id"]) if team else None
    if live is None:
        return
    if step and step != live["step"]:
        live["step"], live["info"] = step, {}
    if actor:
        live["actor"] = actor
    if info is not None:
        live["info"] = info
    if text and (not live["feed"] or (live["feed"][0]["text"], live["feed"][0]["uid"]) != (text, actor)):
        live["feed"].insert(0, {"t": time.time(), "uid": actor, "text": str(text)[:160]})
        del live["feed"][60:]


def hs_live_end(team: dict, result: str, text: str = "") -> None:
    live = _HS_LIVE.get(team["id"])
    if live is None or live["ended"]:
        return
    live["result"], live["ended"] = result, time.time()
    hs_live(team, text)


def hs_live_info(msg, stage: str) -> dict:
    """numbers of the current game page, only read (never changes what is clicked)"""
    t = squash(ptxt(msg))
    info: dict = {}
    left = re.search(r"تارسیدنپلیسها:?(\d+):(\d+)", t)
    if left:
        info["police"] = int(left[1]) * 60 + int(left[2])
    if stage == "safe":
        info["typed"], info["answer"] = hs_filled(ptxt(msg)), hs_answer(ptxt(msg))
    elif stage == "boxes":
        info["done"], info["total"] = _hs_pair(t, "دزدیدهشده")
    elif stage == "move":
        info["done"], info["total"] = _hs_pair(t, "منتقلشده[^\\d]*?")
        info["safe"] = "مسیرامنه" in t
    elif stage == "drive":
        info["lane"] = hs_lane(ptxt(msg))
    return info


def hs_team_of(uid: int) -> Optional[dict]:
    for t in hs_data()["teams"]:
        if uid in t["members"]:
            return t
    return None


def heist_cid(uid: int) -> Optional[int]:
    """Peer id of the THEFT group of this account's team (it may read and write there)."""
    t = hs_team_of(uid)
    return _gg_peer(t["gid"]) if t else None


def heist_host_title(uid: int) -> str:
    t = hs_team_of(uid)
    return str(ust(uid).get("g_title") or "") if t and t.get("ready") and t["host"] == uid else ""


def _theft_title(title: str) -> str:
    new, n = re.subn(r"(?i)GARDEN\s*$", "THEFT", title or "")
    if n or re.search(r"(?i)THEFT\s*$", title or ""):
        return new
    return f"{title} | THEFT"


# ---------- stopping / restarting the other jobs ----------
async def heist_pause(uids: List[int]) -> None:
    tasks = []
    for u in uids:
        HEIST_BUSY.add(u)
        t = WORKERS.pop(u, None)
        if t is not None and not t.done():
            t.cancel()
            tasks.append(t)
        g = _G_TASKS.get(u)
        if g is not None and not g.done():
            g.cancel()
            tasks.append(g)
    if tasks:
        await asyncio.wait(tasks, timeout=10)


def heist_resume(uids: List[int]) -> None:
    for u in uids:
        if u not in HEIST_BUSY:
            continue
        HEIST_BUSY.discard(u)
        if u in ACCOUNTS and ust(u)["running"]:
            start_worker(u)
            wake(u)
    garden_evt().set()


# ---------- reading pages ----------
def _hs_labels(msg) -> list:
    return [squash(getattr(b, "text", "")) for _, _, b in all_buttons(msg)]


def _hb(msg, key: str) -> Optional[Tuple[int, int]]:
    for i, j, b in all_buttons(msg):
        if key in squash(getattr(b, "text", "")):
            return (i, j)
    return None


def hs_stage(msg) -> str:
    t, labels = squash(ptxt(msg)), _hs_labels(msg)
    if "باموفقیتتموم" in t:
        return "win"
    if any("پیوستن" in x or "شروعسرقتمیویی" in x for x in labels):
        return "lobby"
    if "معما" in t:
        return "safe"
    if "دزدیدهشده" in t:
        return "boxes"
    if "دوربین" in t or "منتقلشده" in t:
        return "move"
    if "رانندگیوفرار" in t and any(x == "وسط" or "وسط" in x for x in labels):
        return "drive"
    if any(w in t for w in _HS_FAIL_WORDS):
        return "fail"
    return "?"


def _hs_pair(text: str, key: str) -> Tuple[int, int]:
    """(done, total) of «… : 1 / 4» — whichever way round the two numbers are written."""
    m = re.search(key + r"\D{0,8}?(\d+)/(\d+)", text)
    if not m:
        return 0, 0
    a, b = int(m.group(1)), int(m.group(2))
    return min(a, b), max(a, b)


def hs_answer(text: str) -> str:
    """'معما : 41024 + 27635' -> '68659'"""
    m = re.search(r"معما:?(\d+)([+\-−×*x÷/])(\d+)", squash(text))
    if not m:
        return ""
    a, op, b = int(m.group(1)), m.group(2), int(m.group(3))
    if op in "+":
        return str(a + b)
    if op in "-−":
        return str(abs(a - b))
    if op in "×*x":
        return str(a * b)
    return str(a // b) if b else ""


def hs_filled(text: str) -> str:
    """digits already typed: 'ورودی : [6][8][_]' -> '68'"""
    t = squash(text)
    if "ورودی" not in t:
        return ""
    return "".join(re.findall(r"\d", t.split("ورودی", 1)[1].split("تارسیدن")[0]))


def hs_lane(text: str) -> str:
    """the lane the warning does NOT mention"""
    lines = (text or "").split("\n")
    warn = next((x for x in lines if "⚠" in x), "") or next((x for x in lines if re.search("بسته|میخ|پلیسه|خراب", x)), "")
    w = squash(warn)
    return next((x for x in ("وسط", "راست", "چپ") if x not in w), "وسط")


def hs_duration(text: str) -> Optional[int]:
    t = squash(text)
    m = re.search(_TIMER, t)
    if m:
        return _secs(m)
    total = 0
    for word, k in (("ساعت", 3600), ("دقیقه", 60), ("ثانیه", 1)):
        x = re.search(r"(\d+)" + word, t)
        total += int(x.group(1)) * k if x else 0
    return total or None


def hs_page_wait(text: str) -> Optional[int]:
    """a REMAINING time written on a page (never the fixed «زمان استراحت : 2:00:00»)"""
    for line in (text or "").split("\n"):
        t = squash(line)
        if "استراحت:" in t or "پلیس" in t:
            continue
        if any(w in t for w in ("باقی", "مونده", "مانده", "دیگه", "بعداز", "صبرکن")):
            d = hs_duration(line)
            if d:
                return d
    return None


# ---------- clicking ----------
async def _hs_view(uid: int, client: TelegramClient, chat, mid: int):
    m = await client.get_messages(chat, ids=mid)
    if m is None:
        raise HeistAbort("پنل سرقت پیدا نشد")
    return m


async def _hs_click(uid: int, client: TelegramClient, chat, msg, rc, key=_sig, wait: float = HEIST_CLICK_WAIT):
    """ONE click (rc None = only watch), then follow the edits until `key` changes or `wait` is over.
    -> (newest page, alert)"""
    before, last = key(msg), msg

    async def pred(m) -> bool:
        return getattr(m, "id", None) == msg.id

    w = Waiter(uid, pred, _cid(chat))
    ck = _Clicker(uid)
    try:
        if rc is not None:
            ck.fire(msg, rc)
        end = time.time() + wait
        while time.time() < end:
            ck.check()
            got = await w.wait(max(0.05, min(0.7, end - time.time())))
            if got is None:
                if ck.alert and not any(x in squash(ck.alert) for x in _CAL_BUSY):
                    end = min(end, time.time() + 0.5)
                continue
            last = await _full(client, chat, got)
            w.reset()
            if key(last) != before:
                return last, ck.alert
        return await _hs_view(uid, client, chat, msg.id), ck.alert
    finally:
        w.close()
        ck.close()


async def _hs_until(uid: int, client: TelegramClient, chat, msg, button: str, done, tries: int = 8):
    """Press the button with `button` in its label again and again until done(page).  -> (page, last alert)"""
    alert = ""
    for _ in range(tries):
        if done(msg):
            break
        rc = _hb(msg, button)
        msg, a = await _hs_click(uid, client, chat, msg, rc)
        alert = a or alert
        if alert and hs_duration(alert) and not done(msg):
            break
    return msg, alert


async def _hs_chat(uid: int, team: dict):
    key = (uid, team["gid"])
    ent = _HS_ENT.get(key)
    if ent is None:
        ent = _HS_ENT[key] = await _gg_entity(ACCOUNTS[uid], int(team["gid"]), ust(team["host"]).get("g_link") or "")
    return ent


async def _hs_open(uid: int, client: TelegramClient, chat, quiet: float = 0.4):
    """types «سرقت میویی» and reads level / skill points from the answer"""
    _PANELS.pop((uid, _cid(chat), HEIST_CMD), None)
    try:
        msg = await open_panel(uid, client, chat, HEIST_CMD, HeistLock)
    finally:
        _PANELS.pop((uid, _cid(chat), HEIST_CMD), None)
    msg = await wait_stable(uid, client, chat, msg, quiet, 6.0)   # quiet 0 = go on at once
    hs_read_home(uid, ptxt(msg))
    return msg


def hs_read_home(uid: int, text: str) -> None:
    t = squash(text)
    s = ust(uid)
    m = re.search(r"سطحمهارت:?(\d+)", t)
    if m:
        s["hs_level"] = int(m.group(1))
    if "مهارتها" in t:
        p = re.search(r"مهارتپوینتها:?(\d+)", t)
        s["hs_points"] = int(p.group(1)) if p else 0
    ust_save(uid)


# ---------- skills ----------
def hs_plus(msg, skill: str) -> Optional[Tuple[int, int]]:
    """the «+» next to `skill`; None = that skill is full.  The «−» is never returned."""
    for i, row in enumerate(getattr(msg, "buttons", None) or []):
        labels = [squash(getattr(b, "text", "")) for b in row]
        at = next((j for j, x in enumerate(labels) if skill in x), None)
        if at is None:
            continue
        for j, x in enumerate(labels):
            if j != at and ("+" in x or "➕" in x):
                return (i, j)
        if at + 1 < len(row) and not any(c in labels[at + 1] for c in ("-", "−", "–", "➖")):
            return (i, at + 1)
        return None
    return None


def hs_skill_levels(text: str) -> Optional[List[int]]:
    """levels of the four skills, from the bars of the «مدیریت مهارت ها» page (▱ = empty)"""
    levels: List[Optional[int]] = [None] * 4
    at = None
    for line in (text or "").split("\n"):
        t = squash(line)
        at = next((i for i, k in enumerate(HEIST_SKILLS) if k in t), at)
        bars = re.findall("[▪▫▰▱■□●○]", line)
        if at is not None and "سطح" in t and len(bars) >= 3:
            levels[at] = sum(1 for c in bars if c not in "▱▫□○")
    return None if None in levels else levels


async def _hs_skill_page(uid: int, client: TelegramClient, chat, msg):
    """home page -> «مدیریت مهارت ها»; stores the points and the four levels"""
    def opened(m) -> bool:
        return _hb(m, HEIST_SKILLS[1]) is not None

    msg, alert = await _hs_until(uid, client, chat, msg, "مدیریتمهارت", opened)
    if not opened(msg):
        raise HeistAbort("صفحه‌ی مدیریت مهارت‌ها باز نشد" + (": " + flat(alert)[:80] if alert else ""))
    msg = await wait_stable(uid, client, chat, msg, 0.4, 6.0)
    hs_read_home(uid, ptxt(msg))
    levels = hs_skill_levels(ptxt(msg))
    if levels:
        ust(uid)["hs_skills"] = levels
        ust_save(uid)
    else:
        evt(uid, "HEIST", f"skill levels not readable: {flat(ptxt(msg))[:250]}", logging.WARNING)
    return msg


async def hs_scan(uid: int) -> None:
    """first start: read which skill this account has (decides its place in a team)"""
    try:
        client = ACCOUNTS[uid]
        async with plock(uid):
            chat = await garden_chat(uid, client)
            await _hs_skill_page(uid, client, chat, await _hs_open(uid, client, chat))
        if ust(uid).get("hs_skills") is None:
            _HS_SCAN_HOLD[uid] = time.time() + 60
    except asyncio.CancelledError:
        raise
    except FloodWaitError as e:
        _HS_SCAN_HOLD[uid] = time.time() + int(getattr(e, "seconds", 60) or 60) + 2
    except Exception as e:
        _HS_SCAN_HOLD[uid] = time.time() + 60
        evt(uid, "HEIST", f"skill check: {type(e).__name__}: {e}", logging.WARNING)


def hs_unchosen(msg, role: int) -> bool:
    """the skill page of an account without a skill: four name buttons and no «+» / «−» beside them"""
    signs = any(c in x for x in _hs_labels(msg) for c in ("+", "➕", "➖", "−"))
    levels = hs_skill_levels(ptxt(msg))
    return not signs and _hb(msg, HEIST_SKILLS[role]) is not None and (levels is None or levels[role] <= 1)


def _hs_confirm(msg) -> Optional[Tuple[int, int]]:
    """the «yes» button of a confirm page after picking a skill; never on the four-skill list itself"""
    if all(_hb(msg, k) is not None for k in HEIST_SKILLS):
        return None
    for i, j, b in all_buttons(msg):
        x = squash(getattr(b, "text", ""))
        if any(no in x for no in ("لغو", "خیر", "انصراف", "بازگشت", "برگشت")):
            continue
        if any(k in x for k in ("تایید", "انتخاب", "مطمین", "✅")) or re.sub(r"\W", "", x) in ("بله", "اره"):
            return (i, j)
    return None


async def _hs_choose(uid: int, client: TelegramClient, chat, msg, role: int, tries: int = 3):
    """press the skill of the role (confirm if the bot asks), then open the skill page again and check that it
    really changed; repeated `tries` times.  -> fresh skill page"""
    for n in range(1, tries + 1):
        hs_live(hs_team_of(uid), f"انتخاب مهارت «{HEIST_SKILL_NAMES[role]}» (تلاش {n})", actor=uid)
        msg, alert = await _hs_click(uid, client, chat, msg, _hb(msg, HEIST_SKILLS[role]), wait=2.0)
        msg = await wait_stable(uid, client, chat, msg, 0.4, 6.0)
        for _step in range(2):
            ok = _hs_confirm(msg)
            if ok is None:
                break
            msg, a = await _hs_click(uid, client, chat, msg, ok, wait=2.0)
            alert = a or alert
        evt(uid, "HEIST", f"skill choice try {n}: {HEIST_SKILLS[role]} | {flat(alert or '')[:80]} | "
                          f"{flat(ptxt(msg))[:200]} | {_hs_labels(msg)}")
        msg = await _hs_skill_page(uid, client, chat, await _hs_open(uid, client, chat))
        if not hs_unchosen(msg, role):
            return msg
    raise HeistAbort("مهارت انتخاب نشد؛ لاگ HEIST را ببین")


async def hs_upgrade(uid: int, role: int) -> None:
    """In the account's OWN garden group: open the skill page and spend every point on the skill of its role."""
    client = ACCOUNTS.get(uid)
    if client is None:
        return
    async with plock(uid):
        hs_live(hs_team_of(uid), "باز کردن صفحه‌ی مهارت‌ها", actor=uid)
        chat = await garden_chat(uid, client)
        # the points are written on the skill page only: always go in and look
        msg = await _hs_skill_page(uid, client, chat, await _hs_open(uid, client, chat))
        s = ust(uid)
        if hs_unchosen(msg, role):
            msg = await _hs_choose(uid, client, chat, msg, role)
        spent = 0
        for _n in range(40):
            rc = hs_plus(msg, HEIST_SKILLS[role])
            if rc is None or not s.get("hs_points"):
                break
            before = s["hs_points"]
            msg, alert = await _hs_click(uid, client, chat, msg, rc)
            hs_read_home(uid, ptxt(msg))
            spent += max(0, before - s["hs_points"])
            if s["hs_points"] >= before and alert and not any(x in squash(alert) for x in _CAL_BUSY):
                evt(uid, "HEIST", f"skill upgrade refused: {alert}")
                break
        if spent:
            hs_live(hs_team_of(uid), f"{spent} امتیاز مهارت خرج شد", actor=uid)
            s["hs_skills"] = hs_skill_levels(ptxt(msg)) or s.get("hs_skills")
            evt(uid, "HEIST", f"{spent} skill point(s) spent, {s.get('hs_points')} left")
            await _hs_open(uid, client, chat)               # the new «سطح مهارت» (unlocks bank / jewelry)


async def hs_upgrade_team(team: dict) -> None:
    res = await asyncio.gather(*[hs_upgrade(u, i) for i, u in enumerate(team["members"])], return_exceptions=True)
    failed = False
    for u, r in zip(team["members"], res):
        if isinstance(r, Exception):
            failed = True
            evt(u, "HEIST", f"upgrade: {type(r).__name__}: {r}", logging.WARNING)
            hs_live(team, f"خطا در مهارت: {r}", actor=u)
    # a failed check is repeated (3 times), but it never blocks the heists for good
    team["upgrade_tries"] = team.get("upgrade_tries", 0) + 1 if failed else 0
    team["upgrade"] = 0 < team["upgrade_tries"] < 3
    if team["upgrade"]:
        team["hold"] = time.time() + 3
    else:
        team["upgrade_tries"] = 0
    team["skills_v"] = HEIST_SKILLS_VER
    hs_save()


# ---------- teams ----------
def _hs_free() -> List[int]:
    taken = {u for t in hs_data()["teams"] for u in t["members"]}
    return [u for u in list(ACCOUNTS) if u not in taken and ust(u)["running"] and _own_group(u)]


def hs_pick(levels: Dict[int, List[int]]) -> Optional[List[int]]:
    """4 members in role order. For every role: an account that has this skill, else one with no skill,
    else one whose skill is not needed (better than never having a team)."""
    pool = list(levels)
    random.shuffle(pool)
    if len(pool) < 4:
        return None
    members: List[Optional[int]] = [None] * 4
    # one ▪ is where everybody starts: only a higher bar shows which skill an account already has
    main = {u: (levels[u].index(max(levels[u])) if max(levels[u]) > 1 else None) for u in pool}
    for role in range(4):
        best = [u for u in pool if main[u] == role]
        if best:
            members[role] = max(best, key=lambda u: levels[u][role])
            pool.remove(members[role])
    for role in range(4):
        if members[role] is None:
            u = next((x for x in pool if main[x] is None), pool[0])
            members[role] = u
            pool.remove(u)
    return members


def hs_form() -> None:
    """Every 4 free accounts become a permanent team; the skill of an account decides its place."""
    now = time.time()
    free = _hs_free()
    if len(free) < 4:
        return
    unknown = [u for u in free if ust(u).get("hs_skills") is None]
    for u in unknown:
        task = _HS_SCAN.get(u)
        if (task is None or task.done()) and now >= _HS_SCAN_HOLD.get(u, 0):
            _HS_SCAN[u] = spawn(hs_scan(u), f"heist-scan-{u}")
    if any(not _HS_SCAN[u].done() for u in unknown if u in _HS_SCAN):
        return                                              # wait for the first check of everybody
    levels = {u: ust(u)["hs_skills"] for u in free if u not in unknown}
    teams = hs_data()["teams"]
    used = {t["name"] for t in teams}
    made = False
    while True:
        members = hs_pick(levels)
        if members is None:
            break
        for u in members:
            levels.pop(u)
        host = random.choice(members)
        name = random.choice([n for n in HEIST_NAMES if n not in used] or [f"TEAM{len(teams) + 1}"])
        used.add(name)
        teams.append({"id": secrets.token_hex(4), "name": name, "members": members, "host": host,
                      "gid": int(ust(host)["g_gid"]), "ready": False, "upgrade": True, "renamed": [], "orig": {},
                      "next": {k: 0.0 for k, *_ in HEIST_LOCS}, "hold": 0.0, "msg": "", "wins": 0, "fails": 0,
                      "earned": 0, "skills_v": HEIST_SKILLS_VER})
        evt(host, "HEIST", f"new team {name}: {members}")
        hs_log(teams[-1], "تیم ساخته شد")
        made = True
    if made:
        hs_save()


def _hs_link_ok(link: str) -> bool:
    try:
        parse_invite(link)
        return True
    except ValueError:
        return False


async def _hs_group(team: dict) -> int:
    """Picks the member whose garden group becomes the team's group: it needs a working invite link, and
    preferably somebody who may rename it. A broken link is made again. -> uid of the host"""
    spare = None
    order = [team["host"]] + [u for u in team["members"] if u != team["host"]]
    for host in order:
        if not _own_group(host):
            continue
        s = ust(host)
        gid, link = int(s["g_gid"]), s.get("g_link") or ""
        actors = [u for u in dict.fromkeys((s.get("g_creator"), host)) if u in ACCOUNTS]
        if not _hs_link_ok(link):
            for a in actors:
                try:
                    ent = await _gg_entity(ACCOUNTS[a], gid, "")
                    link = (await ACCOUNTS[a](ExportChatInviteRequest(ent))).link
                    s["g_link"] = link
                    ust_save(host)
                    break
                except FloodWaitError:
                    raise
                except Exception as e:
                    evt(a, "HEIST", f"no invite link: {type(e).__name__}", logging.WARNING)
        joined = all(u == host or gid in (ust(u).get("g_joined") or []) for u in team["members"])
        if not joined and not _hs_link_ok(link):
            continue
        spare = spare or host
        title = _theft_title(s.get("g_title") or team["name"])
        if title == s.get("g_title"):
            return host
        for a in actors:
            try:
                await _title_set(ACCOUNTS[a], await _gg_entity(ACCOUNTS[a], gid, link), title)
            except tgerr.ChatNotModifiedError:
                pass
            except FloodWaitError:
                raise
            except Exception as e:
                evt(a, "HEIST", f"group not renamed: {type(e).__name__}", logging.WARNING)
                continue
            s["g_title"] = title
            ust_save(host)
            return host
    if spare is None:
        raise HeistAbort("هیچ گروه باغچه‌ای لینک دعوت سالم ندارد")
    return spare                                            # the title is cosmetic: play without it


async def hs_setup(team: dict) -> None:
    """profile names, the THEFT group, everybody inside it"""
    from telethon.tl.functions.account import UpdateProfileRequest
    name, host = team["name"], team["host"]
    for i, u in enumerate(team["members"], 1):
        if not CONFIG.get("heist_rename", True) or u in team["renamed"]:
            continue
        client = ACCOUNTS[u]
        me = await client.get_me()
        team["orig"].setdefault(str(u), [me.first_name or "", me.last_name or ""])
        hs_live(team, f"تغییر اسم به «{name} | {i}»", actor=u)
        await client(UpdateProfileRequest(first_name=f"{name} | {i}", last_name=""))
        ust(u)["name"] = f"{name} | {i}"
        ust_save(u)
        team["renamed"].append(u)
        hs_save()
    hs_live(team, "انتخاب گروه تیم")
    host = await _hs_group(team)
    s = ust(host)
    team["host"], team["gid"] = host, int(s["g_gid"])
    gid, link = team["gid"], s.get("g_link") or ""
    title = s.get("g_title") or name
    hs_save()
    for u in team["members"]:
        if u != host and gid not in (ust(u).get("g_joined") or []):
            hs_live(team, "پیوستن به گروه تیم", actor=u)
            status, _ = await join_fast(ACCOUNTS[u], *parse_invite(link))
            if status == "pending":
                raise HeistAbort("درخواست عضویت در گروه THEFT تأیید نشده")
            _gg_mark_joined(u, gid)
        await _hs_chat(u, team)
    team["ready"], team["msg"] = True, ""
    hs_save()
    evt(host, "HEIST", f"team {name} is ready ({title})")
    hs_log(team, "تیم آماده شد")
    hs_live_end(team, "ok", "تیم آماده شد")


async def hs_disband(team: dict) -> None:
    """give the old profile names and the GARDEN title back and remove the team"""
    from telethon.tl.functions.account import UpdateProfileRequest
    task = _HS_TASKS.pop(team["id"], None)
    if task is not None and not task.done():
        task.cancel()
        await asyncio.wait([task], timeout=10)
    if team in hs_data()["teams"]:
        hs_data()["teams"].remove(team)
    _HS_CHECKED.discard(team["id"])
    heist_resume(team["members"])
    for u in team["members"]:
        ust(u)["hs_skills"] = None
        ust_save(u)
        _HS_SCAN.pop(u, None)
        _HS_SCAN_HOLD.pop(u, None)
    _HS_LIVE.pop(team["id"], None)
    hs_save()
    for u in team["members"]:
        client, old = ACCOUNTS.get(u), team["orig"].get(str(u))
        if client is None or not old or u not in team["renamed"]:
            continue
        try:
            await client(UpdateProfileRequest(first_name=old[0], last_name=old[1]))
            ust(u)["name"] = old[0]
            ust_save(u)
        except Exception as e:
            evt(u, "HEIST", f"old name not restored: {type(e).__name__}", logging.WARNING)
    host = team["host"]
    s = ust(host)
    title = re.sub(r"(?i)THEFT\s*$", "GARDEN", s.get("g_title") or "")
    actor = s.get("g_creator") if s.get("g_creator") in ACCOUNTS else host
    client = ACCOUNTS.get(actor)
    if client is not None and title and title != s.get("g_title"):
        try:
            await _title_set(client, await _gg_entity(client, int(team["gid"]), s.get("g_link") or ""), title)
            s["g_title"] = title
            ust_save(host)
        except Exception as e:
            evt(host, "HEIST", f"group title not restored: {type(e).__name__}", logging.WARNING)


def hs_unready(team: dict) -> str:
    for u in team["members"]:
        who = ust(u).get("name") or u
        c = ACCOUNTS.get(u)
        if c is None:
            return f"منتظر «{who}»: هنوز بارگذاری نشده"
        if not c.is_connected():
            return f"منتظر «{who}»: در حال اتصال دوباره"
        if not ust(u)["running"]:
            return f"منتظر «{who}»: اتوماسیونش خاموش است"
        if u in JAIL:
            return f"منتظر «{who}»: در زندان است"
    return ""


def hs_level(team: dict) -> int:
    return min((int(ust(u).get("hs_level") or 0) for u in team["members"]), default=0)


def hs_due(team: dict) -> Optional[tuple]:
    """the most important location that can be robbed now: super market, then bank, then jewelry"""
    now, level = time.time(), hs_level(team)
    for loc in HEIST_LOCS:
        if level >= loc[3] and float(team["next"].get(loc[0]) or 0) <= now:
            return loc
    return None


# ---------- finding a heist that is already running (restart / error) ----------
def hs_is_live(msg) -> bool:
    """a heist page that can still be played"""
    if msg is None or not getattr(msg, "buttons", None):
        return False
    stage, labels = hs_stage(msg), _hs_labels(msg)

    def has(key: str) -> bool:
        return any(key in x for x in labels)

    if stage == "lobby":
        return True
    if stage == "safe":
        return "0" in labels
    if stage == "boxes":
        return has("صندوق") or has("کافیه")
    if stage == "move":
        return has("جابه") or has("کافیه")
    return stage == "drive"


def _hs_age(msg) -> float:
    d = getattr(msg, "edit_date", None) or getattr(msg, "date", None)
    return time.time() - d.timestamp() if d else 0.0


async def hs_find_panel(team: dict, client: TelegramClient, chat):
    """The panel of the running heist: first the saved message, then the history of the team group.
    A saved message that already shows the result is returned too, so the result is counted. None = nothing."""
    mid = int((team.get("run") or {}).get("mid") or 0)
    if mid:
        msg = await client.get_messages(chat, ids=mid)
        if msg is not None and (hs_is_live(msg) or hs_stage(msg) in ("win", "fail")):
            return msg
    async for msg in client.iter_messages(chat, limit=200):       # newest first
        if getattr(msg, "out", False) or (team["gid"], msg.id) in _HS_DEAD or _hs_age(msg) > HEIST_RUN_TTL:
            continue
        msg = await _full(client, chat, msg)
        if hs_is_live(msg):
            return msg
    return None


def hs_boot() -> None:
    """Called before the accounts start: members of a saved heist never begin their other jobs."""
    if not CONFIG.get("heist_on"):
        return
    for team in hs_data()["teams"]:
        run = team.get("run")
        if run and run.get("mid") and time.time() - run["at"] < HEIST_RUN_TTL:
            HEIST_BUSY.update(team["members"])
        team["hold"] = 0.0


# ---------- one heist ----------
def _hs_slots(msg) -> list:
    """the location buttons in page order, whatever they say now: a name, «🔜 50:15» or a level lock"""
    out = []
    for i, j, b in all_buttons(msg):
        raw = getattr(b, "text", "")
        x = squash(raw)
        if re.search(_TIMER, x) or "🔒" in raw or "سطحمهارت" in x or any(loc[1] in x for loc in HEIST_LOCS):
            out.append((i, j, raw))
    return out


def hs_read_timers(team: dict, msg) -> dict:
    """The bot's own countdowns, from the buttons of the location page (order: super, bank, jewelry).
    Stores them in team["next"].  -> {key: (button position, seconds left | 0 = open | None = locked)}"""
    slots, found = _hs_slots(msg), {}
    for n, (key, label, _rest, _need) in enumerate(HEIST_LOCS):
        if len(slots) == len(HEIST_LOCS):
            slot = slots[n]
        else:                                               # unexpected layout: trust only a written name
            slot = next((x for x in slots if label in squash(x[2])), None)
        if slot is None:
            continue
        i, j, raw = slot
        x = squash(raw)
        timer = re.search(_TIMER, x)
        if timer:
            left = _secs(timer)
            team["next"][key] = time.time() + left + 1
        elif "🔒" in raw or "سطحمهارت" in x:
            left = None
        else:
            left = 0
            team["next"][key] = 0.0
        found[key] = ((i, j), left)
    return found


async def _hs_places(lead: int, client: TelegramClient, chat, msg):
    """home page -> the location page.  -> (page, alert)"""
    return await _hs_until(lead, client, chat, msg, "شروعسرقت",
                           lambda m: "جایسرقت" in squash(ptxt(m)) or len(_hs_slots(m)) >= 2)


async def hs_sync_timers(team: dict, lead: int, client: TelegramClient, chat) -> None:
    """only looks: opens the location page and takes the real countdowns (no lobby is started)"""
    try:
        msg, _ = await _hs_places(lead, client, chat, await _hs_open(lead, client, chat, quiet=0))
        if hs_read_timers(team, msg):
            hs_save()
    except (asyncio.CancelledError, FloodWaitError):
        raise
    except Exception as e:
        evt(lead, "HEIST", f"timers not read: {type(e).__name__}: {e}", logging.WARNING)


async def _hs_lobby(team: dict, loc: tuple, lead: int, client: TelegramClient, chat):
    """member 1 opens the panel and picks the location. -> the lobby page, or None (resting / locked)"""
    key, label = loc[0], loc[1]
    msg = await _hs_open(lead, client, chat, quiet=0)
    if hs_stage(msg) == "lobby":
        return msg
    msg, alert = await _hs_places(lead, client, chat, msg)
    rc, left = hs_read_timers(team, msg).get(key, (None, None))
    if left:                                                # resting: the button itself shows how long
        team["msg"] = ""
        evt(lead, "HEIST", f"{key}: the bot's timer says {left}s")
        return None
    if rc is not None and left == 0:
        msg, a = await _hs_until(lead, client, chat, msg, label, lambda m: hs_stage(m) == "lobby", tries=5)
        if hs_stage(msg) == "lobby":
            return msg
        alert = a or alert
        hs_read_timers(team, msg)
        if float(team["next"].get(key) or 0) > time.time():
            team["msg"] = ""
            return None
    wait = (hs_duration(alert) if alert else None) or hs_page_wait(ptxt(msg))
    team["next"][key] = time.time() + (wait + 1 if wait else 60)       # 60s only when the bot shows no time at all
    team["msg"] = flat(alert)[:120] if alert else ("" if wait else f"صفحه‌ی {label} باز نشد")
    evt(lead, "HEIST", f"{key}: not available ({'wait ' + str(wait) + 's' if wait else flat(alert or ptxt(msg))[:160]})")
    return None


async def _hs_cancel(lead: int, client: TelegramClient, chat, mid: int) -> None:
    with contextlib.suppress(Exception):
        msg = await _hs_view(lead, client, chat, mid)
        rc = _hb(msg, "انصراف")
        if rc is not None:
            await _hs_click(lead, client, chat, msg, rc)


async def _hs_join(team: dict, mid: int) -> None:
    """members 2, 3, 4 join one after the other: the join order decides the role"""
    for role, u in enumerate(team["members"][1:], 1):
        client = ACCOUNTS[u]
        hs_live(team, f"در حال پیوستن به عنوان «{HEIST_ROLE_NAMES[role]}»", step="join", actor=u)
        chat = await _hs_chat(u, team)
        msg = await _hs_view(u, client, chat, mid)
        msg, alert = await _hs_until(u, client, chat, msg, "پیوستن",
                                     lambda m, r=role: HEIST_ROLES[r] in squash(ptxt(m)), tries=6)
        if HEIST_ROLES[role] not in squash(ptxt(msg)):
            raise HeistAbort(f"«{ust(u).get('name')}» نتوانست بپیوندد{': ' + flat(alert)[:80] if alert else ''}")
        hs_live(team, f"پیوست: {HEIST_ROLE_NAMES[role]}", actor=u)


async def _hs_play(team: dict, mid: int, msg):
    """msg = member 1's view of the lobby, after everybody joined.  -> ("win" | "fail", last page text)"""
    actor = team["members"][0]
    client, chat = ACCOUNTS[actor], await _hs_chat(actor, team)
    msg, alert = await _hs_until(actor, client, chat, await _hs_view(actor, client, chat, mid), "شروعسرقتمیویی",
                                 lambda m: hs_stage(m) != "lobby", tries=8)
    if hs_stage(msg) == "lobby":
        raise HeistAbort("سرقت شروع نشد" + (": " + flat(alert)[:80] if alert else ""))
    want_boxes = max(1, min(9, int(CONFIG.get("heist_boxes") or 3)))
    if not CONFIG.get("heist_boxes_on", True):
        want_boxes = 99                                     # no limit: only «all taken / nothing closed» stops
    end = time.time() + HEIST_STAGE_LIMIT
    tried: dict = {}                                        # opened safe -> its label while it was closed
    extra, unknown, guard, taken = 0, 0, 0.0, 0
    while time.time() < end:
        stage = hs_stage(msg)
        if stage in ("win", "fail"):
            return stage, ptxt(msg)
        role = {"safe": 0, "boxes": 1, "move": 2, "drive": 3}.get(stage)
        if role is None:                                    # a page in between two stages: watch it
            unknown += 1
            if unknown > 8:                                 # not a result: look for the panel again
                evt(actor, "HEIST", f"unknown page: {flat(ptxt(msg))[:300]} | {_hs_labels(msg)}", logging.WARNING)
                raise HeistAbort("صفحه‌ی ناشناخته وسط سرقت")
            msg, _ = await _hs_click(actor, client, chat, msg, None, wait=3.0)
            continue
        unknown = 0
        hs_live(team, step=stage, actor=team["members"][role], info=hs_live_info(msg, stage))
        if team["members"][role] != actor:
            actor = team["members"][role]
            client, chat = ACCOUNTS[actor], await _hs_chat(actor, team)
            msg = await _hs_view(actor, client, chat, mid)
            continue

        if stage == "safe":
            answer, have = hs_answer(ptxt(msg)), hs_filled(ptxt(msg))
            zero = next(((i, j) for i, j, b in all_buttons(msg) if squash(b.text) == "0"), None)
            if not answer or zero is None:
                evt(actor, "HEIST", f"safe not readable: {flat(ptxt(msg))[:200]}", logging.WARNING)
                msg, _ = await _hs_click(actor, client, chat, msg, None, wait=HEIST_CAREFUL_WAIT)
                continue
            hs_live(team, f"گاوصندوق: ورودی {have or '—'} از {answer}", actor=actor)
            if have == answer:
                rc = (zero[0], zero[1] + 1)                                  # ✔ is right of 0
            elif answer.startswith(have):
                rc = next(((i, j) for i, j, b in all_buttons(msg) if squash(b.text) == answer[len(have)]), None)
            else:
                rc = (zero[0], zero[1] - 1)                                  # trash is left of 0
            msg, _ = await _hs_click(actor, client, chat, msg, rc,
                                     key=lambda m: (hs_stage(m), hs_filled(ptxt(m))), wait=HEIST_CAREFUL_WAIT)

        elif stage == "boxes":
            found = sum(1 for x in _hs_labels(msg) if "الماس" in x or "طلا" in x)
            t = squash(ptxt(msg))
            done, total = _hs_pair(t, "دزدیدهشده")
            # the alarm drops everything and closes the safes again: forget what was opened and start over
            shut = [r for r, label in tried.items() if _btn_text(msg, r) == label]
            if shut or done < taken:
                evt(actor, "HEIST", f"alarm: safes start over ({taken} -> {done} items)")
                tried.clear()
                extra = 0
                hs_log(team, "آژیر زده شد؛ صندوق‌ها از اول")
                hs_live(team, "🚨 آژیر زده شد؛ صندوق‌ها از اول", actor=actor)
            taken = done
            if done:
                hs_live(team, f"وسایل دزدیده‌شده: {done} از {total}", actor=actor)
            closed = [(i, j) for i, j, b in all_buttons(msg) if "صندوق" in squash(b.text) and (i, j) not in tried]
            stop = _hb(msg, "کافیه")
            left = re.search(r"تارسیدنپلیسها:?(\d+):(\d+)", t)
            hurry = bool(done and left and int(left[1]) * 60 + int(left[2]) <= 12)
            if stop is not None and (hurry or found >= want_boxes + extra or not closed or (total and done >= total)):
                msg, alert = await _hs_click(actor, client, chat, msg, stop, key=hs_stage)
                if hs_stage(msg) == "boxes" and alert and not any(x in squash(alert) for x in _CAL_BUSY):
                    extra += 1                                               # the bot wants more items
            elif closed:
                rc = random.choice(closed)
                before = _btn_text(msg, rc)
                hs_live(team, f"باز کردن صندوق ردیف {rc[0] + 1}، ستون {rc[1] + 1}", actor=actor)
                msg, _ = await _hs_click(actor, client, chat, msg, rc,
                                         key=lambda m, r=rc: (hs_stage(m), _btn_text(m, r), _hs_labels(m)))
                if _btn_text(msg, rc) != before or hs_stage(msg) != "boxes":
                    tried[rc] = before
            else:
                tried.clear()                                    # nothing left to press: look at all of them again
                msg, _ = await _hs_click(actor, client, chat, msg, None, wait=HEIST_CAREFUL_WAIT)

        elif stage == "move":
            t = squash(ptxt(msg))
            done, total = _hs_pair(t, "منتقلشده[^\\d]*?")
            safe = "مسیرامنه" in t
            left = re.search(r"تارسیدنپلیسها:?(\d+):(\d+)", t)
            stop, move = _hb(msg, "کافیه"), _hb(msg, "جابه")
            guard = 0.0 if safe else (guard or time.time())
            give_up = done and ((guard and time.time() - guard > HEIST_GUARD_STUCK)
                                or (not safe and left and int(left[1]) * 60 + int(left[2]) <= 12))
            key = lambda m: (hs_stage(m), _hs_pair(squash(ptxt(m)), "منتقلشده[^\\d]*?"), "مسیرامنه" in squash(ptxt(m)))
            hs_live(team, f"منتقل شد: {done} از {total}" if safe else "نگهبان در مسیر است؛ صبر", actor=actor)
            if stop is not None and ((total and done >= total) or give_up):
                msg, _ = await _hs_click(actor, client, chat, msg, stop, key=hs_stage)
            elif safe and move is not None:
                msg, _ = await _hs_click(actor, client, chat, msg, move, key=key, wait=HEIST_CAREFUL_WAIT)
            else:                                                            # the guard is there: never press
                msg, _ = await _hs_click(actor, client, chat, msg, None, key=key, wait=HEIST_CAREFUL_WAIT)

        else:                                                                # drive
            lane = hs_lane(ptxt(msg))
            hs_live(team, f"رانندگی: مسیر {lane}", actor=actor)
            rc = next(((i, j) for i, j, b in all_buttons(msg) if lane in squash(b.text)), None)
            msg, _ = await _hs_click(actor, client, chat, msg, rc)
    return "fail", "زمان تمام شد"


async def hs_run(team: dict, loc: Optional[tuple]) -> None:
    """Plays the running heist if there is one, otherwise (loc) opens a new one.  «سرقت میویی» is typed only
    when no running panel exists.  While team["run"] is saved the members stay stopped, also after an error."""
    members = team["members"]
    lead = members[0]
    try:
        await heist_pause(members)                          # the heist comes first
        client, chat = ACCOUNTS[lead], await _hs_chat(lead, team)
        run = team.get("run") or {}
        msg = await hs_find_panel(team, client, chat)
        _HS_CHECKED.add(team["id"])
        previous = _HS_LIVE.get(team["id"])
        if msg is None:
            if run.get("wait"):                             # the bot says a heist is on: only search
                team["hold"], team["msg"] = time.time() + 5, "دنبال پنل سرقت در جریان"
                return
            team.pop("run", None)
            if loc is None or team.get("upgrade"):
                return
            hs_live_start(team, "heist", loc[0])
            hs_live(team, f"باز کردن لابی سرقت {loc[1]}", actor=lead)
            try:
                msg = await _hs_lobby(team, loc, lead, client, chat)
            except HeistBusyReply:
                team["run"] = {"loc": loc[0], "mid": 0, "at": time.time(), "wait": True}
                team["hold"], team["msg"] = time.time() + 2, "دنبال پنل سرقت در جریان"
                return
            if msg is None:                                 # resting: keep showing the last real run
                if previous:
                    _HS_LIVE[team["id"]] = previous
                else:
                    _HS_LIVE.pop(team["id"], None)
                return
        text = squash(ptxt(msg))
        saved = run.get("loc") or (loc[0] if loc else "")
        loc = (next((x for x in HEIST_LOCS if x[1] in text), None)
               or next((x for x in HEIST_LOCS if x[0] == saved), HEIST_LOCS[0]))
        key, label = loc[0], loc[1]
        mid = msg.id
        resumed = run.get("mid") == mid
        team["run"] = {"loc": key, "mid": mid, "at": run["at"] if resumed else time.time()}
        team["msg"] = f"در حال سرقت {label}"
        hs_save()                                           # saved BEFORE anything is pressed
        if not (previous and resumed and not previous["ended"]):
            hs_live_start(team, "heist", key)
        hs_log(team, f"ادامه‌ی سرقت {label}" if resumed else f"سرقت {label} آغاز شد")
        try:
            if hs_stage(msg) == "lobby":
                await _hs_join(team, mid)                   # whoever already joined is skipped
            result, page = await _hs_play(team, mid, msg)
        except HeistAbort:
            with contextlib.suppress(Exception):
                if hs_stage(await _hs_view(lead, client, chat, mid)) == "lobby":
                    await _hs_cancel(lead, client, chat, mid)
                    _HS_DEAD.add((team["gid"], mid))
                    team.pop("run", None)
            raise
        team.pop("run", None)
        if result == "win":
            m = re.search(r"دستمزدهرپیشی:?([\d,٬]+)", squash(page))
            share = _num(m.group(1)) if m else 0
            team["wins"] += 1
            team["earned"] += (share or 0) * 4
            team["next"][key] = time.time() + 30            # replaced by the real timer below
            team["msg"] = f"✅ {label}: دستمزد هر پیشی {share:,}" if share else f"✅ {label} موفق"
        else:
            team["fails"] += 1
            team["next"][key] = time.time() + 30
            team["msg"] = f"❌ {label}: " + flat(page)[-160:]
        hs_log(team, team["msg"])
        hs_live_end(team, result, team["msg"])
        evt(lead, "HEIST", f"team {team['name']} · {key}: {team['msg']}",
            logging.INFO if result == "win" else logging.WARNING)
        hs_save()
        await hs_sync_timers(team, lead, client, chat)
        await hs_upgrade_team(team)
    finally:
        if not (team.get("run") or {}).get("mid"):          # unfinished heist: nobody goes back to other jobs
            heist_resume(members)
        hs_save()


async def _hs_team_task(team: dict) -> None:
    try:
        if not team.get("ready"):
            hs_live_start(team, "setup")
            await hs_setup(team)
            return
        running = bool(team.get("run")) or team["id"] not in _HS_CHECKED     # first of all: a running heist
        if team.get("upgrade") and not running:
            hs_live_start(team, "upgrade")
            await hs_upgrade_team(team)
            hs_live_end(team, "fail" if team.get("upgrade") else "ok", "بررسی مهارت‌ها تمام شد")
            return
        loc = hs_due(team)
        if loc or running:
            await hs_run(team, loc)
    except asyncio.CancelledError:
        raise
    except FloodWaitError as e:
        sec = int(getattr(e, "seconds", 60) or 60) + 2
        team["hold"], team["msg"] = time.time() + sec, f"تلگرام گفت {sec} ثانیه صبر کن"
    except HeistLock as e:
        team["hold"], team["msg"] = time.time() + 3600, f"سرقت از سطح {e.level} باز میشه"
    except Exception as e:
        team["hold"] = time.time() + (1 if team.get("run") else 10)
        team["msg"] = str(e)[:160] if isinstance(e, PanelError) else f"{type(e).__name__}: {e}"[:160]
        evt(team["members"][0], "HEIST", f"team {team['name']}: {team['msg']}", logging.WARNING)
        hs_log(team, team["msg"])
    finally:
        live = _HS_LIVE.get(team["id"])
        if live is not None and not live["ended"]:          # stopped in the middle (error, flood, disband)
            hs_live_end(team, "fail", team.get("msg") or "متوقف شد")
        hs_save()


async def heist_coordinator() -> None:
    while True:
        try:
            await asyncio.sleep(0.3)
            if not CONFIG.get("heist_on"):
                for team in hs_data()["teams"]:             # switched off: release whoever was being held
                    task = _HS_TASKS.get(team["id"])
                    if task is None or task.done():
                        team.pop("run", None)
                        heist_resume(team["members"])
                _HS_CHECKED.clear()
                continue
            hs_form()
            known = set(known_uids())
            for team in list(hs_data()["teams"]):
                task = _HS_TASKS.get(team["id"])
                if task is not None and not task.done():
                    continue
                if any(u not in known for u in team["members"]):      # an account was removed: build again
                    await hs_disband(team)
                    continue
                if team.get("ready") and team.get("skills_v") != HEIST_SKILLS_VER:
                    team["upgrade"], team["skills_v"] = True, HEIST_SKILLS_VER
                    hs_save()
                if team.get("timers_v") != 1:                          # drop the times older versions made up
                    team["next"], team["timers_v"] = {k: 0.0 for k, *_ in HEIST_LOCS}, 1
                    hs_save()
                run = team.get("run")
                if run and time.time() - run["at"] > (HEIST_BUSY_WAIT if run.get("wait") else HEIST_RUN_TTL):
                    team.pop("run")
                    run = None
                    heist_resume(team["members"])
                    hs_save()
                if time.time() < float(team.get("hold") or 0):
                    continue
                if run:                                               # jail / timers do not matter any more
                    if not all(u in ACCOUNTS and ACCOUNTS[u].is_connected() and ust(u)["running"]
                               for u in team["members"]):
                        continue
                else:
                    unchecked = team.get("ready") and team["id"] not in _HS_CHECKED
                    if team.get("ready") and not unchecked and not team.get("upgrade") and not hs_due(team):
                        continue
                    if hs_unready(team):                              # shown live by heist_view, never stored
                        continue
                _HS_TASKS[team["id"]] = spawn(_hs_team_task(team), f"heist-{team['id']}")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"heist coordinator: {type(e).__name__}: {e}", logging.ERROR)


# ---------- web panel ----------
def heist_view() -> dict:
    teams = []
    for t in hs_data()["teams"]:
        task = _HS_TASKS.get(t["id"])
        level = hs_level(t)
        busy = bool(task and not task.done())
        msg = t.get("msg", "")
        if msg.startswith("منتظر «"):                         # a stale line saved by an older version
            msg = ""
        pending = not t.get("ready") or t.get("upgrade") or hs_due(t)
        wait = hs_unready(t) if pending and not busy else ""  # the state NOW, gone as soon as it is over
        teams.append({
            "live": _HS_LIVE.get(t["id"]),
            "id": t["id"], "name": t["name"], "ready": t.get("ready", False), "msg": wait or msg,
            "busy": busy, "wins": t.get("wins", 0), "fails": t.get("fails", 0),
            "earned": t.get("earned", 0), "level": level, "group": str(ust(t["host"]).get("g_title") or ""),
            "locs": [{"key": k, "need": need, "open": level >= need, "next": float(t["next"].get(k) or 0)}
                     for k, _label, _rest, need in HEIST_LOCS],
            "members": [{"uid": u, "name": ust(u).get("name") or str(u), "role": i + 1, "host": u == t["host"],
                         "level": int(ust(u).get("hs_level") or 0),
                         "skill": int((ust(u).get("hs_skills") or [0, 0, 0, 0])[i])} for i, u in enumerate(t["members"])]})
    taken = {u for t in hs_data()["teams"] for u in t["members"]}
    free = [u for u in list(ACCOUNTS) if u not in taken]
    return {"on": bool(CONFIG.get("heist_on")), "boxes": int(CONFIG.get("heist_boxes") or 3),
            "boxes_on": bool(CONFIG.get("heist_boxes_on", True)),
            "rename": bool(CONFIG.get("heist_rename", True)), "teams": teams, "events": hs_data().get("events", []), "free": len(free),
            "eligible": sum(1 for u in free if ust(u)["running"] and _own_group(u))}


async def h_heist_get(request: web.Request) -> web.Response:
    return okz(**heist_view())


async def h_heist_set(request: web.Request) -> web.Response:
    d = await body(request)
    if "boxes" in d:
        try:
            n = int(d["boxes"])
        except (TypeError, ValueError):
            return fail("عدد نامعتبر است")
        if not 1 <= n <= 9:
            return fail("تعداد صندوق باید بین ۱ تا ۹ باشد")
        CONFIG["heist_boxes"] = n
    for k, name in (("on", "heist_on"), ("rename", "heist_rename"), ("boxes_on", "heist_boxes_on")):
        if k in d:
            CONFIG[name] = bool(d[k])
    if any(k in d for k in ("on", "rename", "boxes", "boxes_on")):
        save_config()
    if d.get("action"):
        team = next((t for t in hs_data()["teams"] if t["id"] == d.get("team")), None)
        if team is None:
            return fail("تیم پیدا نشد", 404)
        if d["action"] == "now":
            team["hold"] = 0.0
            team["next"] = {k: 0.0 for k, *_ in HEIST_LOCS}
            team["msg"] = ""
            hs_save()
        elif d["action"] == "disband":
            await hs_disband(team)
        else:
            return fail("درخواست نامعتبر")
    bus_bump()
    return okz(**heist_view())
