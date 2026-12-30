

# ===========================================================================
# WHERE «کریسمس میویی» IS TYPED
#   · account with its OWN garden group  -> the command goes to that group (all such accounts work at the same time)
#   · account without a garden group     -> the main group, and those accounts go ONE BY ONE (global lane)
# ===========================================================================
XMAS_PARALLEL = max(1, _env_int("XMAS_PARALLEL", 5))
_XMAS_LANE: List[Optional[asyncio.Semaphore]] = [None]


def _xmas_own(uid: int) -> bool:
    return _own_group(uid) and not int(ust(uid).get("g_small") or 0)


async def xmas_chat(uid: int, client: TelegramClient) -> Tuple[Any, bool]:
    """-> (chat, is_own_garden_group)"""
    if _xmas_own(uid):
        try:
            return await garden_chat(uid, client), True
        except (asyncio.CancelledError, *DEAD_ERRORS):
            raise
        except Exception as e:
            evt(uid, "XMAS", f"garden group unusable ({type(e).__name__}: {e}) -> main group", logging.WARNING)
    return await get_chat(uid, client), False


@contextlib.asynccontextmanager
async def xmas_lane(uid: int):
    """Main group: XMAS_PARALLEL accounts at once (each on its own panel). The owner goes straight in."""
    if is_owner(uid):
        yield
        return
    if _XMAS_LANE[0] is None:
        _XMAS_LANE[0] = asyncio.Semaphore(XMAS_PARALLEL)
    async with _XMAS_LANE[0]:
        yield


@contextlib.asynccontextmanager
async def xmas_session(uid: int, client: TelegramClient):
    """Yields the chat to type «کریسمس میویی» in. Main-group accounts wait for the single lane first."""
    chat, own = await xmas_chat(uid, client)
    if own:
        yield chat
        return
    async with xmas_lane(uid):
        yield chat


async def xmas_run(uid: int, client: TelegramClient, fn) -> Any:
    """fn(uid, client, chat) inside the right chat + the account lock.  When the bot says the GARDEN group is too small
    the group is marked small and the very same job is repeated at once in the main group (it is never dropped)."""
    for attempt in (1, 2):
        own = _xmas_own(uid)
        try:
            async with plock(uid):                     # the account first: a busy one must not hold a shared slot
                async with xmas_session(uid, client) as xchat:
                    assert_may_send(uid, xchat)
                    return await fn(uid, client, xchat)
        except GroupTooSmall as e:
            if own and attempt == 1:
                _gg_mark_small(uid, e.need)
                evt(uid, "XMAS", "garden group too small -> same job again in the main group", logging.WARNING)
                continue
            raise


# ===========================================================================
# CALENDAR   (📅 تقویم)
# ===========================================================================
MAX_DAYS_PER_RUN = 40
XMAS_MIN_LEVEL = 6     # «کریسمس میویی» is never typed while the known level is below this
PROBE_EVERY = 40       # safety net only: if a level-up message was missed, re-check the panel after this many meows


def xmas_ok(s: dict) -> bool:
    """May the Christmas panel («کریسمس میویی») be opened at all?  No while it is known to be locked
    (need_level) and no while the last known level is still below XMAS_MIN_LEVEL.  Only an account whose
    level is completely unknown gets the one first probe (the bot's own lock message then fills need_level)."""
    if s.get("need_level"):
        return False
    lvl = int(s.get("level") or 0)
    return not (0 < lvl < XMAS_MIN_LEVEL)


async def calendar_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _calendar_job)            # own garden group, else the main group (one by one)


CAL_TRIES = 3                 # one day is pressed again when the bot does not answer
CAL_MIN_BOXES = 5             # a page with fewer buttons than this is a result page, not the calendar
CAL_RECHECK = 3600            # nothing locked was found -> look again later
CAL_MISSED_RECHECK = 45       # some day got no answer -> come back soon
_CAL_BUSY = ("صبر", "سریع", "اروم")   # «slow down» alerts: the day was NOT handled


def parse_calendar(text: str) -> dict:
    """Calendar header -> {opened, total, ready, next (secs until «در بعدی»)}.  '… 1 از 15 … 4 تا آماده‌ی باز شدن' -> opened 1, total 15, ready 4.
    A value the text does not show stays None."""
    t = keepsp(text)
    out: Dict[str, Optional[int]] = {"opened": None, "total": None, "ready": None, "next": None}
    m = re.search(r"(\d+) ?از ?(\d+)", t)
    if m:
        x, y = sorted((int(m.group(1)), int(m.group(2))))
        if 1 <= y <= 40:
            out["opened"], out["total"] = x, y
    m = re.search(r"(\d+) ?(?:تا)? ?ی? ?اماده", t) or re.search(r"اماده ?ی? ?(?:باز ?شدن|باز)? ?:? ?(\d+)", t)
    if m:
        out["ready"] = int(m.group(1))
    m = re.search(r"دربعدی:?" + _TIMER, squash(text))
    if m:
        out["next"] = _secs(m)
    return out


async def _calendar_job(uid: int, client: TelegramClient, chat) -> None:
    """Uses the MEMORY of already pressed days (s["cal_opened"]):
    · the header says how many days are ready («4 تا آماده») -> press the days that are NOT in memory one by one
      (1, 2, 3 ...) until the ready count is 0;
    · nothing in memory -> start from day 1;  a day counts as pressed only when the bot really answered the click."""
    s = ust(uid)
    opened = {int(x) for x in (s.get("cal_opened") or [])}

    async def enter_calendar():
        for attempt in range(3):                        # the panel is reopened and the button pressed again (fast)
            panel = await open_panel(uid, client, chat)
            rc = find_button(panel, "تقویم")
            if rc is None:
                raise PanelError("دکمه‌ی تقویم پیدا نشد")
            view = panel
            for _ in range(3):
                before = _sig(view)
                view, alert = await press(uid, client, chat, view, rc, wait=4.0)
                if _sig(view) != before or alert:
                    break
            labels = [getattr(b, "text", "") for _, _, b in all_buttons(view)]
            evt(uid, "CAL", "buttons: " + " | ".join(flat(x) for x in labels), logging.DEBUG)
            if not (find_button(view, "تقویم") is not None and find_button(view, "فروشگاه") is not None):
                return view
            evt(uid, "CAL", f"calendar did not open (try {attempt + 1}/3)", logging.WARNING)
        raise PanelError("تقویم باز نشد")               # still the main panel: never treat its buttons as days

    def remember(day: int) -> None:
        opened.add(day)
        s["cal_opened"] = sorted(opened)
        s["cal_day"] = next((d for d in range(1, MAX_DAYS_PER_RUN + 2) if d not in opened), 1)
        ust_save(uid)

    view = await enter_calendar()
    if not day_buttons(view):
        raise PanelError("دکمه‌های روز در تقویم پیدا نشد (لیبل‌ها در لاگ هست)")
    evt(uid, "CAL", f"header {flat(view.text or '')[:140]!r} -> {parse_calendar(view.text or '')} · memory {sorted(opened)}")
    answered: List[int] = []
    missed: List[int] = []
    tried: set = set()
    locked_secs: Optional[int] = None
    locked = False
    healed = False
    info: dict = {"opened": None, "total": None, "ready": None, "next": None}
    for _ in range(MAX_DAYS_PER_RUN + 5):
        btns = day_buttons(view)
        if len(btns) < CAL_MIN_BOXES or (find_button(view, "تقویم") is not None and find_button(view, "فروشگاه") is not None):
            view = await enter_calendar()               # the last click left the calendar page -> open it again
            btns = day_buttons(view)
        info = parse_calendar(view.text or "")
        if info["opened"] is not None and info["ready"] is not None:
            s["cal_unlocked"] = max(int(s.get("cal_unlocked") or 0), info["opened"] + info["ready"])
        if info["ready"] == 0:
            break                                       # nothing is ready any more
        todo = [d for d in sorted(btns) if d not in opened and d not in tried and d < MAX_DAYS_PER_RUN]
        if not todo:
            if info["ready"] and not healed and opened:  # the bot says days are ready but memory says all done -> memory is stale
                evt(uid, "CAL", f"{info['ready']} ready but memory {sorted(opened)} is complete -> memory cleared", logging.WARNING)
                opened.clear()
                s["cal_opened"] = []
                healed = True
                continue
            break
        day = todo[0]
        state = ""                                      # "" no answer · "ok" · "locked"
        for attempt in range(CAL_TRIES):
            btns = day_buttons(view)
            if day not in btns:                         # view changed after the last click -> reopen
                view = await enter_calendar()
                btns = day_buttons(view)
            if day not in btns:
                break
            before, before_text = _sig(view), view.text or ""
            view2, alert = await press(uid, client, chat, view, btns[day], wait=4.0)
            changed = _sig(view2) != before
            new_text = changed and "قفل" not in squash(view.text or "")
            lk, secs = parse_lock(alert + " " + ((view2.text or "") if new_text else ""))
            evt(uid, "CAL", f"day {day} try {attempt + 1}: locked={lk} changed={changed} alert={flat(alert)[:60]!r}",
                logging.DEBUG)
            view = view2
            if lk:
                state, locked_secs = "locked", secs
            elif changed or (alert and not any(w in squash(alert) for w in _CAL_BUSY)):
                state = "ok"
            if state == "ok":
                cal_record(uid, day, cal_reward_text(alert, before_text, (view2.text or "") if changed else ""))
            if state:
                break
            await asyncio.sleep(0.2)
            view = await enter_calendar()
        if state == "locked":
            if parse_calendar(view.text or "")["ready"] and not healed and opened:
                evt(uid, "CAL", f"ready days left but day {day} is locked -> memory {sorted(opened)} cleared", logging.WARNING)
                opened.clear()
                s["cal_opened"] = []
                healed = True
                tried.add(day)
                continue
            locked = True
            break
        tried.add(day)
        if state == "ok":
            remember(day)
            answered.append(day)
        else:
            missed.append(day)
    s["cal_done"] = False
    s["cal_day"] = next((d for d in range(1, MAX_DAYS_PER_RUN + 2) if d not in opened), 1)
    if info["ready"] == 0 and info["next"]:             # all open: stay away until the «در بعدی» timer ends
        s["cal_at"] = time.time() + info["next"] + 1
        missed = []
    elif locked:
        s["cal_at"] = time.time() + (CAL_MISSED_RECHECK if missed else (locked_secs if locked_secs else 3600) + 1)
    elif missed:
        s["cal_at"] = time.time() + CAL_MISSED_RECHECK
    else:
        s["cal_at"] = time.time() + CAL_RECHECK
    ust_save(uid)
    if missed:
        evt(uid, "CAL", f"no answer for day(s) {missed} -> retry in {CAL_MISSED_RECHECK}s", logging.WARNING)
    msg = (f"calendar: pressed {answered or '-'} · remembered {len(opened)} day(s) · next {fmt_left(s['cal_at'])}"
           + (f", missed {missed}" if missed else ""))
    note(uid, msg)
    evt(uid, "CAL", msg)
    if answered:
        tree_soon(uid)


# ===========================================================================
# SNOW BATTLE   (❄️ نبرد برفی -> پرتاب گلوله برفی)
# ===========================================================================
async def snow_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _snow_job)            # own garden group, else the main group (one by one)


async def _snow_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    panel = await open_panel(uid, client, chat)
    rc = find_button(panel, "نبرد برفی")
    if rc is None:
        raise PanelError("دکمه‌ی نبرد برفی پیدا نشد")
    view, _ = await garden_step(uid, client, chat, panel, rc, "پرتاب")     # navigation only, safe to repeat
    rc2 = find_button(view, "پرتاب")
    if rc2 is None:
        raise PanelError("دکمه‌ی پرتاب گلوله برفی پیدا نشد")
    mine0, t0 = parse_mine(view.text or ""), parse_next_ball(view.text or "")
    if mine0 == 0:                                      # no snowball to throw: just wait for the next one
        wait = min(max(int(t0 if t0 is not None else CONFIG["snow_fallback"]), 1), 4 * 3600) + 1
        s["snow_at"] = time.time() + wait
        note(uid, f"snow: no ball · next {fmt_left(s['snow_at'])}")
        ust_save(uid)
        return
    after, alert = await press(uid, client, chat, view, rc2, wait=5.0, interval=3.0)  # repeated until answered
    txt = after.text or ""
    mine1, t1 = parse_mine(txt), parse_next_ball(txt)
    wait = t1 if t1 is not None else t0
    if wait is None:
        wait = int(CONFIG["snow_fallback"])
    wait = min(max(int(wait), 1), 4 * 3600) + 1
    thrown = mine0 is not None and mine1 is not None and mine1 < mine0
    if thrown and mine1 > 0:
        wait = 2                                        # more balls in hand: throw the next one right away
    s["snow_at"] = time.time() + wait
    if thrown:
        s["throws_ok"] += 1
        s["throws_since_tree"] = int(s.get("throws_since_tree") or 0) + 1
        tree_soon(uid)                                # tree job runs right after this snowball job
        msg = f"❄️ گلوله پرتاب شد ✅ (گلوله‌های تو: {mine0} → {mine1})"
    else:
        s["throws_fail"] += 1
        why = flat(alert) or (flat(txt)[:90] if squash(txt) != squash(view.text or "") else "")
        msg = "❄️ پرتاب موفق نبود" + (f": {why}" if why else "")
    note(uid, msg.replace("*", ""))
    evt(uid, "SNOW", f"{msg} | next in {wait}s", logging.DEBUG)
    await notify(uid, f"{msg}\n⏳ دوباره بعد از {fmt_left(s['snow_at'])} امتحان می‌کنم.")


# ===========================================================================
# GROUP TREE   (🎄 درخت گروه -> 🍭 همه آبنبات ها)
# ===========================================================================
TREE_EVERY = 2         # kept for the status payload of the web panel
TREE_CHECK = 900       # look for candy in the main group at least this often
TREE_RETRY = 60        # unclear result -> try again soon


def tree_soon(uid: int) -> None:
    """Candy may have just arrived (throw / calendar): check the main group right away."""
    if (uid, "tree_at") not in _FAILS:            # do not cut an error back-off short
        ust(uid)["tree_at"] = 0.0


def _num(x: str) -> Optional[int]:
    d = re.sub(r"\D", "", x or "")
    return int(d) if d else None


def bal_of(uid: int) -> Optional[int]:
    """Last known point balance of an account (None = never read yet)."""
    s = ust(uid)
    v = s.get("bal")
    if v is not None:
        try:
            return int(v)
        except (TypeError, ValueError):
            pass
    return _num(str(s.get("meow_bal") or ""))


def bal_set(uid: int, v: Optional[int]) -> None:
    if v is None:
        return
    s = ust(uid)
    s["bal"] = int(v)
    s["meow_bal"] = f"{int(v):,}"
    ust_save(uid)


def bal_add(uid: int, d: int) -> None:
    """Keeps the stored balance right after a CONFIRMED transfer (the next meow reply corrects it anyway)."""
    cur = bal_of(uid)
    if cur is not None:
        bal_set(uid, max(0, cur + int(d)))


def parse_candy_main(text: str) -> Optional[int]:
    """main panel: '🍭 آبنبات عصایی : 0' -> 0"""
    m = re.search(r"ابنباتعصایی:?([\d,٬]+)", squash(text))
    return _num(m.group(1)) if m else None


def parse_candy_mine(text: str) -> Optional[int]:
    """tree panel: '🍭 آبنبات های تو : 0' -> 0"""
    m = re.search(r"ابنبات(?:ها|های)?تو:?([\d,٬]+)", squash(text))
    return _num(m.group(1)) if m else None


def parse_tree_level(text: str) -> Optional[int]:
    """tree panel: '✨ سطح : 0 از 10' -> 0"""
    m = re.search(r"سطح:?(\d+)از\d+", squash(text))
    return int(m.group(1)) if m else None


async def tree_job(uid: int, client: TelegramClient, chat=None) -> None:
    """Candy canes are ALWAYS donated to the tree of the MAIN group, never to the account's own garden group."""
    main = await get_chat(uid, client)
    async with plock(uid):
        async with xmas_lane(uid):                    # main group: a few accounts at once (owner: at once)
            assert_may_send(uid, main)
            await _tree_job(uid, client, main)


async def _tree_none(uid: int, why: str) -> None:
    s = ust(uid)
    s["tree_at"] = time.time() + TREE_CHECK
    note(uid, why)
    evt(uid, "TREE", f"{why} (main group) · next check {fmt_left(s['tree_at'])}")


async def _tree_job(uid: int, client: TelegramClient, chat, just_bought: bool = False) -> None:
    s = ust(uid)
    panel = await open_panel(uid, client, chat)
    if not just_bought and parse_candy_main(panel.text or "") == 0:   # the main panel already shows the candy count
        await _tree_none(uid, "آبنبات عصایی نداری")
        return
    rc = find_button(panel, "درخت گروه")
    if rc is None:
        raise PanelError("دکمه‌ی درخت گروه پیدا نشد")
    view, _ = await garden_step(uid, client, chat, panel, rc, "همه آبنبات")
    vtxt = view.text or ""
    mine0, lv0 = parse_candy_mine(vtxt), parse_tree_level(vtxt)
    if mine0 == 0:
        await _tree_none(uid, "آبنبات عصایی نداری")
        return
    rc2 = find_button(view, "همه آبنبات")
    if rc2 is None:
        raise PanelError("دکمه‌ی «همه آبنبات ها» پیدا نشد")
    after, alert = await press(uid, client, chat, view, rc2, wait=5.0)
    atxt = after.text or ""
    if "ابنباتعصایینداری" in squash(alert + " " + atxt):      # the "no candy" error (alert or edited panel)
        await _tree_none(uid, "آبنبات عصایی نداری")
        return
    mine1, lv1 = parse_candy_mine(atxt), parse_tree_level(atxt)
    given = None
    if mine0 is not None and mine1 is not None and mine1 < mine0:
        given = mine0 - mine1
    elif mine0 and mine1 is None and squash(atxt) != squash(vtxt):
        given = mine0
    if given is None:
        s["tree_at"] = time.time() + TREE_RETRY
        note(uid, "tree: result unclear")
        evt(uid, "TREE", f"unclear alert={flat(alert)[:60]!r} text={flat(atxt)[:80]!r}", logging.WARNING)
        return
    s["tree_n"] = int(s.get("tree_n") or 0) + given
    s["throws_since_tree"], s["tree_due"] = 0, False
    s["tree_at"] = time.time() + TREE_CHECK
    if lv1 is not None:
        s["tree_level"] = lv1
    lv = f" (سطح درخت: {lv0} → {lv1})" if lv0 is not None and lv1 is not None else ""
    note(uid, f"tree +{given} candy")
    evt(uid, "TREE", f"donated {given}{lv}")
    await notify(uid, f"🎄 **{given}** آبنبات به درخت گروه دادی ✅{lv}")
