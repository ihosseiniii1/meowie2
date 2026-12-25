

# ===========================================================================
# TEXT HELPERS  (Persian digits, ZWNJ, RTL marks ...)
# ===========================================================================
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_TRASH = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufe0f`\s]+")


def squash(text: str) -> str:
    """Matching form: ASCII digits, Persian letters unified, ALL spaces / ZWNJ / marks removed."""
    t = (text or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک")
    return _TRASH.sub("", t)


_MARKS = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufe0f`*_]")


def keepsp(text: str) -> str:
    """Like squash, but words and lines stay separated (so the numbers of two lines never glue together)."""
    t = (text or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"[ \t\r\n]+", " ", _MARKS.sub("", t))


def flat(text: str) -> str:
    """Display form: ASCII digits, single spaces."""
    t = (text or "").translate(_DIGITS)
    t = re.sub(r"[\u200e\u200f\u202a-\u202e\ufe0f]", "", t)
    return re.sub(r"\s+", " ", t).strip()


_TIMER = r"(\d{1,3}):(\d{2})(?::(\d{2}))?"


def _secs(m: "re.Match") -> int:
    a, b, c = m.group(1), m.group(2), m.group(3)
    if c is not None:                       # HH:MM:SS
        return int(a) * 3600 + int(b) * 60 + int(c)
    return int(a) * 60 + int(b)             # MM:SS


def parse_lock(text: str) -> Tuple[bool, Optional[int]]:
    """'در 6 هنوز قفله  ⏳ 19:14:07 دیگه باز میشه' -> (True, 69247)"""
    t = squash(text)
    if "قفل" not in t:
        return False, None
    m = re.search(_TIMER, t)
    return True, (_secs(m) if m else None)


def parse_next_ball(text: str) -> Optional[int]:
    """'گلوله بعدی : 41:09' -> 2469"""
    m = re.search(r"گلوله(?:ی)?بعدی\D{0,15}?" + _TIMER, squash(text))
    return _secs(m) if m else None


def parse_mine(text: str) -> Optional[int]:
    """'گلوله های تو : 1' -> 1"""
    m = re.search(r"گلوله(?:ها|های)?تو:?([\d,٬]+)", squash(text))
    if not m:
        return None
    d = re.sub(r"\D", "", m.group(1))
    return int(d) if d else None


def parse_level_lock(text: str) -> Optional[int]:
    """'🔒 کریسمس میویی از سطح `6` باز میشه' -> 6"""
    m = re.search(r"ازسطح(\d+)باز", squash(text))
    return int(m.group(1)) if m else None


def parse_too_small(text: str) -> Optional[int]:
    """'😿 گروهتون خیلی کوچیکه … حداقل `25` عضو …' -> 25 (the member count the bot wants), None = another message"""
    t = squash(text)
    if "گروهتونخیلیکوچیکه" not in t and "گروهخیلیکوچیکه" not in t:
        return None
    m = re.search(r"حداقل(\d+)عضو", t)
    return int(m.group(1)) if m else int(CONFIG.get("gg_min_members") or 25)


def parse_levelup(text: str) -> Optional[int]:
    """'✨ سطحت به `2` ارتقا پیدا کرد 🎉' -> 2"""
    m = re.search(r"سطح\w{0,3}به(\d+)ارتقا", squash(text))
    return int(m.group(1)) if m else None


def fmt_left(ts: float) -> str:
    d = int(ts - time.time())
    if d <= 0:
        return "همین الان"
    h, r = divmod(d, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}"


# ===========================================================================
# PANEL / BUTTON HELPERS
# ===========================================================================
BACK_WORDS = ("بازگشت", "برگشت", "🔙", "◀", "⬅", "↩", "منو", "بستن", "❌", "✖")


def all_buttons(msg) -> List[Tuple[int, int, Any]]:
    out = []
    for i, row in enumerate(getattr(msg, "buttons", None) or []):
        for j, b in enumerate(row):
            out.append((i, j, b))
    return out


def find_button(msg, key: str) -> Optional[Tuple[int, int]]:
    """By the TEXT, never by the position. A button whose whole label is `key` (emoji / punctuation ignored) wins
    over one that only contains it, so «سبد» or «فروشگاه» never hit a longer button that happens to come first."""
    k = squash(key)
    btns = [(i, j, squash(getattr(b, "text", ""))) for i, j, b in all_buttons(msg) if not getattr(b, "url", None)]
    bare = re.sub(r"\W", "", k)
    for i, j, x in btns:
        if re.sub(r"\W", "", x) == bare:
            return (i, j)
    for i, j, x in btns:
        if k in x:
            return (i, j)
    return None


def is_owner(uid: int) -> bool:
    """The owner account (settings «owner_id») never waits in a queue between accounts."""
    return str(uid) == re.sub(r"\D", "", str(CONFIG.get("owner_id") or ""))


def find_button_exact(msg, key: str) -> Optional[Tuple[int, int]]:
    """Like find_button, but «خرید 1» never matches «خرید 10»."""
    want = re.compile(re.escape(squash(key)) + r"(?!\d)")
    for i, j, b in all_buttons(msg):
        if not getattr(b, "url", None) and want.search(squash(getattr(b, "text", ""))):
            return (i, j)
    return None


def day_buttons(msg) -> Dict[int, Tuple[int, int]]:
    """day number -> (row, col).  By the number written on the box. A box without a number (e.g. an opened one that
    turned into an icon) gets its day from its place in the grid, only if the numbered boxes agree on the order."""
    rows: Dict[int, list] = {}
    for i, j, b in all_buttons(msg):
        if getattr(b, "url", None):
            continue
        t = squash(getattr(b, "text", ""))
        if any(w in t for w in BACK_WORDS) and not re.search(r"\d", t):   # «❌ 3» is still a day box
            continue
        m = re.search(r"\d+", t)
        n = int(m.group()) if m and 1 <= int(m.group()) <= 31 else None
        rows.setdefault(i, []).append((i, j, n))
    ltr = [c for i in sorted(rows) for c in rows[i]]
    rtl = [c for i in sorted(rows) for c in reversed(rows[i])]
    by_num = {n: (i, j) for i, j, n in ltr if n is not None}
    if not by_num:
        return {k + 1: (i, j) for k, (i, j, _) in enumerate(ltr)}
    for order in (ltr, rtl):
        offsets = {n - k for k, (_, _, n) in enumerate(order) if n is not None}
        if len(offsets) == 1:
            off = offsets.pop()
            return {k + off: (i, j) for k, (i, j, _) in enumerate(order) if 1 <= k + off <= 31}
    return by_num


def _sig(m) -> tuple:
    return (squash(getattr(m, "text", "") or ""), tuple(squash(getattr(b, "text", "")) for _, _, b in all_buttons(m)))


async def _full(client: TelegramClient, chat, m):
    """Event messages are used as they are; only when their buttons are not bound we fetch the full one."""
    if getattr(m, "buttons", None):
        return m
    try:
        return (await client.get_messages(chat, ids=m.id)) or m
    except DEAD_ERRORS:
        raise
    except Exception:
        return m


async def press(uid: int, client: TelegramClient, chat, msg, rc: Tuple[int, int], wait: float = 5.0,
                interval: float = 1.5, stable: float = 0.0):
    """Click a button again every `interval`s until the bot gives a RESULT (panel edit or a real alert), then stop.
    -> (fresh_message, alert_text)"""
    return await press_hard(uid, client, chat, msg, rc, timeout=max(wait * 3, 12.0), interval=interval,
                            stop_on_alert=True, stable=stable)


PRESS_SILENCE = 25.0     # سکوتِ بات به این طول = جواب نمی‌دهد؛ deadline اصلی هر کلیک (رفتار قبلی)
PRESS_MAX = 90.0         # وقتی بات صفحه را قدم‌به‌قدم ادیت می‌کند، یک کلیک حداکثر این‌قدر صبر می‌کند
STABLE_MAX = 30.0        # بیشترین صبرِ اضافه برای «جایگیری» صفحه‌ای که تکه‌تکه ادیت می‌شود
PRESS_SETTLE = 0.0       # پیش‌فرض: اولین تغییرِ واقعی کافی است (رفتار قبلی)


class _Clicker:
    """Background clicker: every fire() sends ONE click and returns at once (it never waits for the bot's answer),
    so even a slow / ignoring bot gets pressed again every second."""
    def __init__(self, uid: int):
        self.uid = uid
        self.alert = ""
        self.same = 0          # how many times in a row the bot gave the SAME alert text
        self.n = 0             # clicks fired
        self.dead: Optional[BaseException] = None
        self._tasks: set = set()
        self._last = 0.0       # when the last click was fired

    def fire(self, msg, rc: Tuple[int, int]) -> None:
        if len(self._tasks) >= 4:                      # never pile up more than 4 unanswered clicks
            return
        now = time.time()
        if self._tasks and now - self._last < max(0.9, min(8.0, 2.0 * lat_get("click"))):
            PERF["clicks_held"] += 1                   # an earlier click is still in flight and the bot is slow right now
            return
        self._last = now
        PERF["clicks"] += 1
        self.n += 1
        t = asyncio.create_task(self._one(msg, rc))
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def _one(self, msg, rc: Tuple[int, int]) -> None:
        t0 = time.time()
        try:
            ans = await msg.click(rc[0], rc[1])
            lat_note("click", time.time() - t0)
        except asyncio.CancelledError:
            raise
        except FloodWaitError as e:
            await asyncio.sleep(min(int(getattr(e, "seconds", 3) or 3) + 1, 30))
            return
        except DEAD_ERRORS as e:
            self.dead = e
            return
        except Exception as e:
            evt(self.uid, "CLICK", f"{rc}: {type(e).__name__}: {e}", logging.DEBUG)
            return
        a = (getattr(ans, "message", "") or "") if ans else ""
        if a:
            self.same = self.same + 1 if a == self.alert else 1
            self.alert = a

    def check(self) -> None:
        if self.dead is not None:
            raise self.dead

    def close(self) -> None:
        for t in list(self._tasks):
            t.cancel()


async def press_hard(uid: int, client: TelegramClient, chat, msg, rc: Tuple[int, int], wait: Optional[float] = None,
                     timeout: float = 25.0, interval: float = 1.0, stop_on_alert: bool = False,
                     stable: float = PRESS_SETTLE):
    """Like press(), but PERSISTENT and PATIENT: the button is clicked again every `interval` second(s) (a click
    never waits for the previous one) until the bot edits the panel = it «continued».  Gives up after `timeout`
    seconds of SILENCE, on a «قفل» alert, or when the bot answers the very same alert 3 times (it is refusing
    on purpose).  Every sign of life (each edit of the panel, even one that changes nothing visible) extends the
    silence deadline — up to PRESS_MAX in total — so a slow bot that keeps building its page is FOLLOWED instead
    of failing the whole flow.  `stable` > 0: after the first real change the following step-edits (a page that
    arrives piece by piece) are absorbed until the message has stayed unchanged for `stable` second(s) — the
    FINAL page is returned, never a half-rendered one.
    -> (fresh_message, alert_text)   (drop-in replacement of press)"""
    assert_may_send(uid, chat)
    before = _sig(msg)

    async def pred(m) -> bool:
        return getattr(m, "id", None) == msg.id

    ck = _Clicker(uid)
    w = Waiter(uid, pred, _cid(chat))                  # registered BEFORE the first click
    fresh, patience_used = msg, False
    try:
        start = time.time()
        hard = start + (PRESS_MAX if stable > 0 else timeout)     # absolute cap of ONE press_hard call
        end = min(start + timeout, hard)                          # silence deadline (extended on every sign of life)

        async def _settle(cur):
            """absorb the step-edits that follow the first change (the page is built piece by piece)"""
            quiet_end = time.time() + stable
            while True:
                left = min(quiet_end - time.time(), hard - time.time())
                if left <= 0:
                    return cur
                g2 = await w.wait(left)
                if g2 is None:
                    return cur
                m2 = await _full(client, chat, g2)
                w.reset()
                if _sig(m2) != _sig(cur):
                    cur = m2
                    quiet_end = time.time() + stable

        next_click, tick = 0.0, 0
        while True:
            ck.check()
            now = time.time()
            if now >= end:
                break
            answered = (stop_on_alert and bool(ck.alert)          # a real answer (not «wait a moment») = result
                        and not any(x in squash(ck.alert) for x in _CAL_BUSY))
            if answered:
                end, next_click = min(end, now + 0.3), now + 60     # no more clicks, a moment for the edit
            elif now >= next_click:
                ck.fire(msg, rc)
                next_click = now + interval
            got = await w.wait(max(0.05, min(next_click, end) - time.time()))
            if got is not None:
                m = await _full(client, chat, got)
                w.reset()
                if _sig(m) != before:
                    fresh = m
                    patience_used = time.time() - start > timeout   # the answer came only because we kept waiting
                    if stable > 0:
                        fresh = await _settle(fresh)
                    else:
                        got2 = await w.wait(0.15)          # a possible quick 2nd edit
                        if got2 is not None:
                            fresh = await _full(client, chat, got2)
                    break
                end = min(now + timeout, hard)             # the bot IS alive (same-content edit) -> keep following
                continue
            tick += 1
            if tick % 3 == 0:                          # slow safety net in case an edit event was missed
                try:
                    m = await client.get_messages(chat, ids=msg.id)
                except DEAD_ERRORS:
                    raise
                except Exception:
                    m = None
                if m is not None and _sig(m) != before:
                    fresh = m
                    patience_used = time.time() - start > timeout
                    if stable > 0:
                        fresh = await _settle(fresh)
                    break
            if ck.alert and ("قفل" in squash(ck.alert) or ck.same >= 3):
                break
        ck.check()
    finally:
        w.close()
        ck.close()
    if patience_used and fresh is not msg:
        PERF["press_patient"] += 1                     # a late answer was caught only thanks to the extra patience
    return fresh, ck.alert


async def wait_stable(uid: Optional[int], client: TelegramClient, chat, msg, quiet: float = 0.6,
                      cap: float = STABLE_MAX):
    """The bot often builds its page in SEVERAL edits (progressive lists). Keep following every edit of the message
    and return only when it has stayed unchanged for `quiet` second(s) — never longer than `cap` seconds in total.
    The FINAL page comes back, so a parse never reads a half-rendered one."""
    mid = getattr(msg, "id", None)
    if quiet <= 0 or mid is None:
        return msg
    cur, last = msg, _sig(msg)
    hard = time.time() + cap

    async def _same_id(m, _mid=mid) -> bool:
        return getattr(m, "id", None) == _mid

    w = Waiter(uid, _same_id, _cid(chat)) if uid is not None else None
    try:
        while True:
            left = min(quiet, hard - time.time())
            if left <= 0:
                return cur
            got = None
            if w is not None:
                got = await w.wait(left)
            else:
                await asyncio.sleep(left)
                try:
                    got = await client.get_messages(chat, ids=mid)
                except DEAD_ERRORS:
                    raise
                except Exception:
                    got = None
            if got is None:
                return cur
            got = await _full(client, chat, got)
            if _sig(got) != last:
                cur, last = got, _sig(got)
    finally:
        if w is not None:
            w.close()


async def resolve_chat(client: TelegramClient, raw: str):
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("empty")
    m = re.search(r"(?:t|telegram)\.me/(?:\+|joinchat/)([\w-]+)", raw, re.I)
    if m:
        res = await client(CheckChatInviteRequest(m.group(1)))
        if isinstance(res, ChatInviteAlready):
            return res.chat
        raise ValueError("این اکانت عضو آن گروه نیست")
    m = re.search(r"(?:t|telegram)\.me/c/(\d+)", raw, re.I)
    if m:
        raw = "-100" + m.group(1)
    else:
        m = re.search(r"(?:t|telegram)\.me/([A-Za-z]\w{3,})", raw, re.I)
        if m:
            raw = m.group(1)
    if re.fullmatch(r"-?\d+", raw):
        n = int(raw)
        try:
            return await client.get_entity(n)
        except Exception:
            await client.get_dialogs(limit=300)
            return await client.get_entity(n)
    return await client.get_entity(raw)


def is_garden_group(ent) -> bool:
    """True when `ent` is somebody's garden group, so it can never be a main group.  Known ids first; the name catches
    groups that are not recorded (lost data, an older group of the account, a removed account)."""
    if _cid(ent) in _gg_peer_owners():
        return True
    title = str(getattr(ent, "title", "") or "").strip().casefold()
    if not title or title == str(CONFIG.get("main_title") or "").strip().casefold():
        return False
    return title.endswith("| garden") or any(title in gg_title_names(u) for u in list(_ST))


async def get_chat(uid: int, client: TelegramClient):
    """The MAIN group of this account.  A garden group saved as the main group by mistake is replaced by the group
    of the settings («گروه بازی» / TARGET_CHAT); if that does not work either, nothing is sent at all."""
    ent = _CHAT.get(uid)
    raw = str(ust(uid)["chat"] or "").strip()
    if ent is not None and re.fullmatch(r"-\d+", raw) and _cid(ent) != int(raw):
        ent = None                                          # the saved group changed since it was cached
    if ent is not None and _cid(ent) not in _gg_peer_owners():
        return ent
    if not raw:
        raise PanelError("گروه تنظیم نشده")
    ent = await resolve_chat(client, raw)
    if is_garden_group(ent):
        _CHAT.pop(uid, None)
        for other in dict.fromkeys(str(CONFIG.get(k) or "").strip() for k in ("invite_link", "target_chat")):
            if not other or other == raw:
                continue
            try:
                new = await resolve_chat(client, other)
            except asyncio.CancelledError:
                raise
            except Exception:
                continue
            if not is_garden_group(new):
                ust(uid)["chat"] = other
                ust_save(uid)
                _CHAT[uid] = new
                evt(uid, "GGROUP", f"main group was a garden group -> fixed: {getattr(new, 'title', other)}", logging.WARNING)
                return new
        raise PanelError("گروه اصلی این اکانت اشتباهی روی گروه باغچه است؛ از تنظیمات ← گروه بازی درستش کن")
    _CHAT[uid] = ent
    return ent
