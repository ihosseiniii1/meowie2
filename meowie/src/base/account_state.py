

# ===========================================================================
# PER-USER STATE  (data/users/<uid>/state.json)
# ===========================================================================
DEFAULTS: Dict[str, Any] = {
    "name": "",          # first name of the logged-in account
    "phone": "",         # its phone number (digits, from Telegram)
    "chat": "",          # target group (as typed by the owner)
    "running": False,    # automation on/off
    "cal_day": 1,        # next calendar day to press (the one that was locked)
    "cal_at": 0.0,       # epoch: when to visit the calendar again
    "cal_done": False,   # calendar finished (no more day boxes)
    "cal_v": 0,          # calendar logic version the saved position belongs to
    "cal_opened": [],    # MEMORY: calendar days this account already pressed (never pressed again)
    "gb_skip": [],       # "botid:msgid" of private boxes the bot refused (expired / already opened) -> never clicked again
    "snow_bal": None,    # last snow («دونه برف») count seen on ANY page
    "snow_low_at": 0.0,  # epoch: snow was seen below the gift box price (information only)
    "gb_price": 150,     # last seen gift box price in snow
    "gb_cap_at": 0.0,    # epoch: the purchase limit is used up -> this account is NEVER checked again (until «پاک کردن سقف»)
    "gb_pending": False, # a box was bought but not opened yet -> the private chats are searched once more
    "snow_seen_at": 0.0, # epoch: when the snow count was last read (from ANY page the account saw)
    "snow_at": 0.0,      # epoch: when to throw the next snowball
    "meow_at": 0.0,      # epoch: when to send the next «میو»
    "fish_at": 0.0, "fish_n": 0, "fish_on": True, "fish_rev": 0, "fish_msg": "", "fish_nohook": 0, "meow_on": True,
    "meow_n": 0,         # successful meows
    "level": 0,          # last known level (from «سطحت به N ارتقا پیدا کرد»)
    "need_level": 0,     # >0: panel is locked until this level -> only meowing
    "since_probe": 0,    # meows since the last unlock check
    "meow_bal": "",      # last "میو پوینت هات" balance
    "username": "",      # @username of the account (used in its garden group's title)
    "g_gid": 0,          # id of THIS account's own garden group (0 = none yet)
    "g_link": "",        # invite link of that group
    "g_title": "",       # «{username or id} | GARDEN»
    "g_ok": False,       # group fully ready (created + joined + bots added as admins) -> the garden runs inside it
    "g_creator": 0,      # panel account that owns (created) that group
    "g_flood_until": 0.0,  # epoch: the account is in a FloodWait (garden joins / group creation) until then -> resumed automatically afterwards
    "g_flood_kind": "",    # which Telegram request flooded (ImportChatInviteRequest / CreateChannelRequest ...)
    "g_small": 0,        # >0: its garden group has fewer members than the bots need (= member count when it was found) -> bots not added / garden paused
    "g_where": "",       # where THIS account's garden works: "" = follow the global setting · own · main
    "g_joined": [],      # ids of the garden groups this account is a MEMBER of (presence only - it never writes there)
    "bal": None,         # last known point balance as a number (meow / seed shop / our own transfers keep it fresh)
    "throws_ok": 0,
    "throws_fail": 0,
    "throws_since_tree": 0,  # successful snowballs since the last candy donation
    "tree_due": False,       # a donation attempt is waiting (set after every TREE_EVERY-th throw)
    "tree_at": 0.0,          # epoch: earliest retry after an error
    "tree_n": 0,             # candy canes donated to the group tree
    "tree_level": 0,         # last known tree level
    "candy_at": 0.0,         # epoch: next visit to the candy cane shop (the shop's recharge timer + 2s)
    "candy_bought": 0,       # candy canes bought in the shop
    "candy_spent": 0,        # snow spent on them
    "candy_left": None,      # «میتونی بخری» left
    "candy_max": None,
    "bait_at": 0.0,          # epoch: next visit to the bait shop (recharge timer + 2s)
    "bait_bought": 0,        # worms bought in the shop
    "bait_left": None,       # «میتونی بخری» left
    "bait_max": None,
    "bait_msg": "",          # result of the last visit
    "shop_at": 0.0,          # epoch: next visit of the Christmas shop (its «شارژ دوباره» timer)
    "points_now": False,     # «همین الان» was pressed: go straight to the points shop, no bait / candy visit first
    "points_at": 0.0,        # epoch: next visit to the meow point shop (recharge timer + 2s)
    "points_bought": 0,      # meow points bought with snow
    "points_spent": 0,       # snow spent on them
    "points_left": None,
    "points_max": None,
    "points_msg": "",
    "bank_want": False,      # «فعال‌سازی بانک» queued; cleared once the account number is read
    "bank_at": 0.0,          # epoch: earliest next bank attempt (FloodWait / retry)
    "bank_no": "",           # «شماره حساب»
    "bank_msg": "",
    "bank_type": "",         # «نوع حساب» shown on the card
    "bank_op": "",           # queued money job: "dep" (واریز) | "send" (کارت به کارت)
    "bank_op_dest": "",      # destination account of the queued «کارت به کارت»
    "bank_op_at": 0.0,       # epoch: earliest next attempt (card rest / FloodWait / retry)
    "bank_op_msg": "",       # result / reason of waiting
    "bank_op_fail": 0,
    "bank_bal": None,        # bank balance at the last look
    "bank_bal_at": 0.0,
    "bank_new_until": 0.0,   # «حساب تازه است»: card to card is possible after this
    "wd_at": 0.0,            # epoch: next nightly withdraw
    "wd_for": "",            # the clock time wd_at was made for
    "wd_fail": 0,
    "wd_msg": "",
    "hs_level": 0,           # «سطح مهارت» of the heist
    "hs_skills": None,       # [4 skill levels] from «مدیریت مهارت ها»; None = not read yet
    "hs_points": 0,          # unspent «مهارت پوینت»
    "bank_pend": None,       # deposit whose receipt never showed (checked against the balance)
    "rank_at": 0.0,          # epoch: earliest next visit to «برترین ها» (owner only)
    "rank_full_at": 0.0,     # epoch: last time all three boards were read
    "rank_sig": {},          # snow / candy counts at the last read
    "cap_seen_at": 0.0,      # epoch: last time the shop was read to see whether the gift box limit is used up
    "candy_msg": "",         # result of the last visit (shown on the «درخت گروه» page)
    "garden_on": False,  # باغچه میویی for THIS account: OFF by default (switch on the card / «باغچه همه» button)
    "g_premium": False,  # buy ONLY seeds priced above GARDEN_PREMIUM_OVER (profile / «باغچه میویی» page)
    "cal_unlocked": 0,   # highest day the calendar header has shown as released
    "cal_log": {},       # calendar history: day -> {"at": epoch, "text": the bot's reward answer}
    "g_at": 0.0,         # epoch: when to visit the garden again
    "g_sell_day": "",    # day of the last scheduled sale
    "g_sell_block": "",  # day the daily sell limit was reached
    "g_seed_id": {},     # name / icon of the wanted seed, learned from the shop
    "g_bought_at": 0.0,  # a purchase not yet seen on the plant page
    "g_mute": 0,         # unanswered rounds in a row (growing pause)
    "g_cycles": 0,       # planting rounds left from the last seed purchase (0 -> go to the seed shop)
    "g_buys": 0,         # seed purchases
    "g_plants": 0,       # planting rounds
    "g_harvests": 0,     # harvests
    "g_earn": 0,         # total value of harvested crops
    "gb_seen": {},       # bot id -> last private message already read by «چک کردن پیوی»
    "gifts": [],         # opened «گیفت باکس میویی» results (shown on the «کالکشن» page)
    "gb_full": False,    # the bot said «جای گیفتات پره لطفا خالی کن» when buying: red error on the card until it is emptied
    "gb_full_at": 0.0,   # epoch of the last time the bot said so (the next purchase is tried again after GB_FULL_RECHECK)
    "last": "",
}
_ST: Dict[int, dict] = {}
CAL_VERSION = 2


def _state_file(uid: int) -> Path:
    p = USERS_DIR / str(uid)
    p.mkdir(parents=True, exist_ok=True)
    return p / "state.json"


def ust(uid: int) -> dict:
    s = _ST.get(uid)
    if s is None:
        s = dict(DEFAULTS)
        try:
            f = _state_file(uid)
            if f.exists():
                saved = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    s.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except Exception:
            pass
        if not s["chat"] and CONFIG["target_chat"]:
            s["chat"] = CONFIG["target_chat"]
        gj = s.get("g_joined")
        s["g_joined"] = [int(x) for x in gj if isinstance(x, int)] if isinstance(gj, list) else []   # never share DEFAULTS' list
        s["gb_seen"] = dict(s["gb_seen"]) if isinstance(s.get("gb_seen"), dict) else {}
        gf = s.get("gifts")
        s["gifts"] = [dict(x) for x in gf if isinstance(x, dict)] if isinstance(gf, list) else []
        gs = s.get("gb_skip")
        s["gb_skip"] = [str(x) for x in gs][-600:] if isinstance(gs, list) else []
        co = s.get("cal_opened")
        s["cal_opened"] = sorted({int(x) for x in co if isinstance(x, int) or str(x).isdigit()}) if isinstance(co, list) else []
        if s.get("cal_v") != CAL_VERSION:          # the old logic could run ahead of the real day: start over
            s.update(cal_v=CAL_VERSION, cal_day=1, cal_at=0.0, cal_done=False)
            _DIRTY.add(uid)
        cl = s.get("cal_log")
        s["cal_log"] = dict(cl) if isinstance(cl, dict) else {}
        if s.get("fish_rev") != 1:       # one time: switch fishing ON for existing accounts (can be turned off again)
            s.update(fish_on=True, fish_rev=1, fish_at=0.0)
            _DIRTY.add(uid)
        # first load after a restart / update: look in the «کریسمس میویی» shop right away and buy whatever is still
        # left (bait -> candy canes -> meow points), instead of waiting for the saved timers
        s.update(cap_seen_at=0.0, bait_at=0.0, candy_at=0.0, points_at=0.0)
        _ST[uid] = s
    return s


_DIRTY: set = set()


# ---- live bus: every state change / event wakes the panel's SSE streams at once (no 2s polling delay) ----
_BUS_VER = [0]
_BUS_SUBS: "set[asyncio.Event]" = set()


def bus_bump() -> None:
    _BUS_VER[0] += 1
    for ev in tuple(_BUS_SUBS):
        ev.set()


# ---- perf: how fast the bot answers (EWMA) + how many sends / clicks were made, retried or saved ----
_LAT: Dict[str, float] = {}
PERF = {"cmd_sent": 0, "cmd_retyped": 0, "cmd_late_saved": 0, "clicks": 0, "clicks_held": 0,
        "gb_skip_snow": 0, "gb_skip_cap": 0, "inbox_saved": 0, "press_patient": 0, "late_reply_saved": 0,
        "btn_fuzzy": 0, "btn_alias": 0, "unblocked": 0}


def lat_note(kind: str, secs: float) -> None:
    secs = max(0.0, min(float(secs), 60.0))
    old = _LAT.get(kind)
    _LAT[kind] = secs if old is None else old * 0.8 + secs * 0.2


def lat_get(kind: str) -> float:
    return _LAT.get(kind, 0.0)


def perf_view() -> dict:
    return {"panel_lat": round(lat_get("panel"), 2), "click_lat": round(lat_get("click"), 2), **PERF}


def ust_save(uid: int) -> None:
    """Marks the state dirty; the flusher writes it (at most once per 2s per user) -> no disk storm."""
    _DIRTY.add(uid)
    bus_bump()


def _write_state(uid: int) -> None:
    try:
        p = _state_file(uid)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(ust(uid), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, p)
    except Exception as e:
        log.error(f"save_state({uid}): {e}")


def flush_states() -> None:
    for u in list(_DIRTY):
        _DIRTY.discard(u)
        _write_state(u)


async def _flusher() -> None:
    while True:
        await asyncio.sleep(2.0)
        if _DIRTY:
            flush_states()
        try:
            sessions_flush()                        # panel sessions survive a restart (auth.py; throttled inside)
        except NameError:
            pass


def note(uid: int, text: str) -> None:
    ust(uid)["last"] = text[:120]
    ust_save(uid)
