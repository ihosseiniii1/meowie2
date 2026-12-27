

# ===========================================================================
# TEXT HELPERS  (Persian digits, ZWNJ, RTL marks ...)
# ===========================================================================
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_TRASH = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufe0f`\s]+")
_MARKS = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufe0f`*_]")
# the game bot sometimes «modernises» its texts: Arabic variants, diacritics, unusual ZWNJ ... all
# handled HERE, so the rest of the code never has to think about it (old AND new texts both match).
_UNIFY = {ord("أ"): "ا", ord("إ"): "ا", ord("آ"): "ا", ord("ٱ"): "ا", ord("ة"): "ه",
          ord("ؤ"): "و", ord("ئ"): "ی", ord("٪"): "%", ord("٫"): "."}


def squash(text: str) -> str:
    """Matching form: ASCII digits, Persian letters unified, ALL spaces / ZWNJ / marks removed."""
    t = ((text or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک")).translate(_UNIFY)
    return _TRASH.sub("", t)


def keepsp(text: str) -> str:
    """Like squash, but words and lines stay separated (so the numbers of two lines never glue together)."""
    t = ((text or "").translate(_DIGITS).replace("ي", "ی").replace("ك", "ک")).translate(_UNIFY)
    return re.sub(r"[ \t\r\n]+", " ", _MARKS.sub("", t))


def flat(text: str) -> str:
    """Display form: ASCII digits, single spaces."""
    t = (text or "").translate(_DIGITS)
    t = re.sub(r"[\u200e\u200f\u202a-\u202e\ufe0f]", "", t)
    return re.sub(r"\s+", " ", t).strip()


_TIMER = r"(\d{1,3}):(\d{2})(?::(\d{2}))?"

# squash / keepsp run on EVERY inbox scan for EVERY remembered message (each waiting job re-checks its
# inbox every 0.5s) — the cache turns a repeated re-parse of the same panel into one dict lookup.
squash = functools.lru_cache(maxsize=8192)(squash)
keepsp = functools.lru_cache(maxsize=8192)(keepsp)


def _secs(m: "re.Match") -> int:
    a, b, c = m.group(1), m.group(2), m.group(3)
    if c is not None:                       # HH:MM:SS
        return int(a) * 3600 + int(b) * 60 + int(c)
    return int(a) * 60 + int(b)             # MM:SS


def parse_lock(text: str) -> Tuple[bool, Optional[int]]:
    """'در 6 هنوز قفله  ⏳ 19:14:07 دیگه باز میشه' -> (True, 69247)
    Locked pages are also recognised WITHOUT the word «قفل» (a re-worded text): a countdown together
    with «باز میشه» / a lock emoji still means the same thing."""
    t = squash(text)
    m = re.search(_TIMER, t)
    if "قفل" in t:
        return True, (_secs(m) if m else None)
    if m is not None and ("باز" in t and "میشه" in t or "\U0001F512" in (text or "")):
        return True, _secs(m)          # «… از سطح 6 باز میشه ⏳ 19:14:07» without the word قفل
    return False, None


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
    """'✨ سطحت به `2` ارتقا پیدا کرد 🎉' -> 2  (also 'به سطح 2 رسیدی 🎉' after a text change)"""
    t = squash(text)
    m = re.search(r"سطح\w{0,3}به(\d+)ارتقا", t) or re.search(r"بهسطح(\d+)رسید", t)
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

# --- resilience against OUTDATED texts --------------------------------------
# When the game changes its labels (renames, plurals, emoji, new wording), the bot must STILL work.
# find_button() therefore matches in tiers: exact -> substring -> word-level fuzzy -> whole-label
# fuzzy -> known synonyms. Every tier that a bot text change can break is covered, and nothing
# here needs any panel UI: it happens automatically and is counted/logged.
_FA_SUF = ("ترین", "هایتان", "هایت", "هایشان", "هایمان", "هایتا", "های", "ها", "تری", "تر", "ام", "ات", "تان", "مان", "تان", "ش")
_WORD_SPLIT = re.compile(r"[^\w\u06a9\u06cc\u0627-\u06cc]+", re.UNICODE)

_ALIASES = {                            # only tried when EVERY tier of the primary key failed
    "فروشگاه بذر": ("بذر", "فروشگاه"), "نبرد برفی": ("برف",), "درخت گروه": ("درخت", "آبنبات"),
    "گیفت باکس": ("گیفت", "جعبه"), "خرید قلاب": ("قلاب",), "استفاده از کرم": ("کرم",),
    "پرداخت معمولی": ("معمولی",), "پرداخت جریمه": ("جریمه",), "همه کرت": ("کرت",),
    "برداشت همه": ("برداشت",), "فروش همه": ("فروش",), "همه آبنبات": ("آبنبات",),
    "آبنبات عصایی": ("آبنبات", "عصایی"), "باغچه میویی": ("باغچه",),
}


def _stem(w: str) -> str:
    """Strip the common Persian suffixes, so «گلوله‌ها» / «برداشت‌ها» still equal the code's key."""
    for s in _FA_SUF:
        if w.endswith(s) and len(w) > len(s) + 2:
            return _stem(w[: -len(s)])
    return w


def _sim(a: str, b: str) -> float:
    """0..1 similarity of two squashed strings (cheap short-circuits before the real work)."""
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb or abs(la - lb) > max(la, lb) * 0.6:
        return 0.0
    sm = difflib.SequenceMatcher(None, a, b)
    if sm.real_quick_ratio() < 0.72 or sm.quick_ratio() < 0.72:
        return 0.0
    return sm.ratio()


def _close_word(a: str, b: str) -> bool:
    """A key word matches a button word: equal, same stem, shared stem-prefix, or similar enough."""
    if a == b:
        return True
    if min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)):
        return True
    return _sim(_stem(a), _stem(b)) >= 0.76


def _word_match(btn_label: str, key: str) -> bool:
    """Every meaningful word of `key` (3+ letters) appears in the button label — allowing
    suffix changes, an added emoji, a re-ordered phrase, one re-worded word."""
    kw = [w for w in (_WORD_SPLIT.split(key)) if len(w) >= 3]
    if not kw:
        return False
    bw = [w for w in (_WORD_SPLIT.split(btn_label)) if len(w) >= 2]
    if not bw:
        return False
    return all(any(_close_word(k, b) for b in bw) for k in kw)


def _is_back(x: str) -> bool:
    return any(w in x for w in ("بازگشت", "برگشت", "بستن", "منو")) or any(e in x for e in ("🔙", "❌", "✖", "◀", "⬅", "↩"))


_FIND_LOG: Dict[str, float] = {}        # key -> last time a fuzzy match for it was logged


def all_buttons(msg) -> List[Tuple[int, int, Any]]:
    out = []
    for i, row in enumerate(getattr(msg, "buttons", None) or []):
        for j, b in enumerate(row):
            out.append((i, j, b))
    return out


def find_button(msg, key: str) -> Optional[Tuple[int, int]]:
    """By the TEXT, never by the position — and RESILIENT when the bot's wording changed:
    1. whole label equals the key (emoji / punctuation ignored)        «سبد» beats «سبد میویی»
    2. the label contains the key                                      «استفاده از کرم BAIT»
    3. every word of the key is in the label (stem / fuzzy / plural)   «فروشگاه بذرها», «پرداختِ جریمه»
    4. whole label is very similar to the key (rename, typo)           «برداشت محصولات» ≈ «برداشت همه»
    5. a known synonym of the key                                      «جعبه هدیه» for «گیفت باکس»
    Back/close buttons are never matched by the FUZZY tiers, so a renamed page can never click «بازگشت».
    """
    k = squash(key)
    btns = [(i, j, squash(getattr(b, "text", ""))) for i, j, b in all_buttons(msg) if not getattr(b, "url", None)]
    bare = re.sub(r"\W", "", k)
    for i, j, x in btns:                                # 1 · whole label == key
        if re.sub(r"\W", "", x) == bare:
            return (i, j)
    for i, j, x in btns:                                # 2 · label contains the key
        if k and k in x:
            return (i, j)
    for tier, _kind in ((3, "word"), (4, "fuzzy")):
        cand = None
        for i, j, x in btns:                            # 3/4 · fuzzy: never on a back/close button
            if not x or x in bare or _is_back(x):
                continue
            if (tier == 3 and _word_match(x, k)) or (tier == 4 and _sim(x, k) >= 0.74):
                cand = (i, j, x)
                break
        if cand is not None:
            i, j, x = cand
            PERF["btn_fuzzy"] += 1
            if time.time() - _FIND_LOG.get(key, 0) > 900:
                _FIND_LOG[key] = time.time()
                evt(0, "PANEL-TEXT", f"دکمه «{key}» با متن جدید «{flat(x)}» پیدا شد (tier {tier})", logging.DEBUG)
            return (i, j)
    for alt in _ALIASES.get(key, ()):                   # 5 · known synonyms of the key
        rc = find_button(msg, alt)
        if rc is not None:
            PERF["btn_alias"] += 1
            return rc
    return None


def is_owner(uid: int) -> bool:
    """The owner account (settings «owner_id») never waits in a queue between accounts."""
    return str(uid) == re.sub(r"\D", "", str(CONFIG.get("owner_id") or ""))


def find_button_exact(msg, key: str) -> Optional[Tuple[int, int]]:
    """Like find_button, but «خرید 1» never matches «خرید 10» — the NUMBER part must stay exact,
    the words around it may still be fuzzy (a renamed shop keeps working)."""
    k = squash(key)
    m_num = re.search(r"\d+", k)
    want = re.compile(re.escape(k) + r"(?!\d)")
    for i, j, b in all_buttons(msg):                    # 1 · exact (with the number guard)
        if getattr(b, "url", None):
            continue
        x = squash(getattr(b, "text", ""))
        if want.search(x):
            return (i, j)
    if m_num is None:                                   # no number -> the plain fuzzy tiers are safe
        return find_button(msg, key)
    num = m_num.group()                                 # 2 · same number + word-fuzzy around it
    for i, j, b in all_buttons(msg):
        if getattr(b, "url", None):
            continue
        x = squash(getattr(b, "text", ""))
        if not x or _is_back(x) or not re.search(r"(?<!\d)" + re.escape(num) + r"(?!\d)", x):
            continue
        if _word_match(re.sub(r"\d+", " ", x), re.sub(r"\d+", " ", k)):
            PERF["btn_fuzzy"] += 1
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


CLICK_EVERY = 0.5        # every button is pressed again this often (seconds) until the bot gives a result
CLICK_INFLIGHT = 10      # unanswered clicks kept alive; a new one replaces the oldest, clicking never stops


class _Clicker:
    """Background clicker: every fire() sends ONE click and returns at once (it never waits for the bot's answer),
    so even a slow / ignoring bot gets pressed again and again.  Only a Telegram FloodWait pauses it."""
    def __init__(self, uid: int):
        self.uid = uid
        self.alert = ""
        self.same = 0          # how many times in a row the bot gave the SAME alert text
        self.n = 0             # clicks fired
        self.dead: Optional[BaseException] = None
        self._tasks: dict = {}  # insertion ordered: the oldest first
        self._flood = 0.0      # Telegram FloodWait: no clicks before this moment

    def fire(self, msg, rc: Tuple[int, int]) -> None:
        if time.time() < self._flood:
            return
        while len(self._tasks) >= CLICK_INFLIGHT:
            old = next(iter(self._tasks))
            self._tasks.pop(old)
            old.cancel()
        PERF["clicks"] += 1
        self.n += 1
        t = asyncio.create_task(self._one(msg, rc))
        self._tasks[t] = None
        t.add_done_callback(lambda done: self._tasks.pop(done, None))

    async def _one(self, msg, rc: Tuple[int, int]) -> None:
        t0 = time.time()
        try:
            ans = await msg.click(rc[0], rc[1])
            lat_note("click", time.time() - t0)
        except asyncio.CancelledError:
            raise
        except FloodWaitError as e:
            self._flood = time.time() + int(getattr(e, "seconds", 3) or 3) + 1
            evt(self.uid, "CLICK", f"FloodWait {getattr(e, 'seconds', '?')}s", logging.WARNING)
            return
        except DEAD_ERRORS as e:
            self.dead = e
            return
        except Exception as e:
            evt(self.uid, "CLICK", f"{rc}: {type(e).__name__}: {e}", logging.DEBUG)
            return
        a = (getattr(ans, "message", "") or "") if ans else ""
        if a and any(x in squash(a) for x in _CAL_BUSY):      # «slow down» is never counted as a refusal
            self.alert, self.same = a, 0
        elif a:
            self.same = self.same + 1 if a == self.alert else 1
            self.alert = a

    def check(self) -> None:
        if self.dead is not None:
            raise self.dead

    def close(self) -> None:
        for t in list(self._tasks):
            t.cancel()


def _btn_text(msg, rc: Tuple[int, int]) -> Optional[str]:
    return next((squash(getattr(b, "text", "")) for i, j, b in all_buttons(msg) if (i, j) == tuple(rc)), None)


async def press_hard(uid: int, client: TelegramClient, chat, msg, rc: Tuple[int, int], wait: Optional[float] = None,
                     timeout: float = 25.0, interval: float = 1.0, stop_on_alert: bool = False,
                     stable: float = PRESS_SETTLE, until=None):
    """Like press(), but PERSISTENT and PATIENT: the button is clicked again every `interval` second(s) (a click
    never waits for the previous one) until the bot edits the panel = it «continued».  Gives up after `timeout`
    seconds of SILENCE, on a «قفل» alert, or when the bot answers the very same alert 3 times (it is refusing
    on purpose).  Every sign of life (each edit of the panel, even one that changes nothing visible) extends the
    silence deadline — up to PRESS_MAX in total — so a slow bot that keeps building its page is FOLLOWED instead
    of failing the whole flow.  `stable` > 0: after the first real change the following step-edits (a page that
    arrives piece by piece) are absorbed until the message has stayed unchanged for `stable` second(s) — the
    FINAL page is returned, never a half-rendered one.
    `until(message, alert)`: when given, a page change alone is not the end — the button keeps being pressed (as
    long as the same button is still there) until `until` is true.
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
        label = _btn_text(msg, rc)
        while True:
            ck.check()
            now = time.time()
            if until is not None and until(fresh, ck.alert):
                if stable > 0 and fresh is not msg:
                    fresh = await wait_stable(uid, client, chat, fresh, stable)
                break
            if now >= end:
                break
            answered = (stop_on_alert and bool(ck.alert)          # a real answer (not «wait a moment») = result
                        and not any(x in squash(ck.alert) for x in _CAL_BUSY))
            if answered:
                end, next_click = min(end, now + 0.6), now + 60     # no more clicks, a moment for the edit
            elif now >= next_click:
                if until is None or fresh is msg:
                    ck.fire(msg, rc)
                elif _btn_text(fresh, rc) == label:          # edited, but not the result yet and the button is still there
                    ck.fire(fresh, rc)
                next_click = now + min(interval, CLICK_EVERY)
            got = await w.wait(max(0.05, min(next_click, end) - time.time()))
            if got is not None:
                m = await _full(client, chat, got)
                w.reset()
                if until is not None and _sig(m) != before:
                    fresh = m
                    end = min(time.time() + timeout, hard)
                    continue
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
                    if until is not None:
                        continue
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
