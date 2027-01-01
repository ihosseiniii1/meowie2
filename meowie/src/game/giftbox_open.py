

# ===========================================================================
# GIFT BOX   (گیفت باکس میویی)
# /start a Meowie bot -> «کریسمس میویی» (own garden group, else main group) -> فروشگاه -> گیفت باکس کریسمس
# -> خرید 1 -> the bot sends the box in PRIVATE -> «بازش کن» -> the gift goes to the collection
# ===========================================================================
GB_PARALLEL = 40           # accounts with their own garden group that work at the same moment
GB_SHARED_PARALLEL = 40    # main-group accounts: only the panel part (lane) is one by one, private boxes run in parallel
GB_CAP_SKIP = 365 * 86400  # limit used up -> never tried again (only «پاک کردن سقف» in the panel starts it over)
GB_NAV_TRIES = 3           # panel -> shop -> gift box is reopened this many times (nothing is bought on the way)
GB_SCAN = 100             # how many messages of each bot's private chat are searched for unopened boxes
GB_CHECK_PARALLEL = 50    # «چک کردن پیوی» only reads, so many more accounts work at the same moment
GB_CHECK_RECENT = 300     # newest messages always read one by one (Telegram's search index can lag behind)
GB_CHECK_SCAN = 5000      # full read, used only when the server-side search gives nothing
GB_FULL_RECHECK = 600       # inventory full: the next purchase is tried again after this many seconds (the red mark stays until one works)
GB_PM_WAIT = 45.0          # how long to wait for the box in private
GB_OPEN_WAIT = 30.0        # how long to wait for the result after «بازش کن»


class GiftStop(PanelError):
    """A normal reason to stop for one account (limit reached, not enough snow ...)."""


class GiftFull(GiftStop):
    """The bot refused the purchase: «جای گیفتات پره لطفا خالی کن» (the gift inventory is full)."""


def _gb_text(m) -> str:
    return getattr(m, "raw_text", None) or getattr(m, "text", "") or ""


def gb_needs_token(text: str) -> bool:
    """'برای خرید گیفت باکس کریسمس اول باید توکن گیفت باکس رو داشته باشی' -> True"""
    t = squash(text)
    return "توکن" in t and "باید" in t


GB_FULL_MSG = "جای گیفتات پره؛ لطفا خالی کن"


def gb_is_full(text: str) -> bool:
    """'جای گیفتات پره لطفا خالی کن' (the bot's alert / answer when the gift inventory is full) -> True"""
    t = squash(text)
    return "جایگیفت" in t and "پر" in t


_GB_UNITS = {"میلیارد": 10 ** 9, "میلیون": 10 ** 6, "هزار": 10 ** 3, "b": 10 ** 9, "m": 10 ** 6, "k": 10 ** 3}
_GB_AMOUNT = re.compile(r"(\d(?:[\d,٬٫.،' ]*\d)?) ?(میلیارد|میلیون|هزار|[bmk](?![a-z]))?", re.I)


def gb_amount(text: str) -> int:
    """'199,345,000' / '199.345.000' / '199 میلیون و 345 هزار' / '199.3M' -> int"""
    parts = _GB_AMOUNT.findall(text or "")
    if not parts:
        return 0
    if not parts[0][1]:
        return int(re.sub(r"\D", "", parts[0][0]) or 0)
    total = 0.0
    for num, unit in parts:
        if not unit:
            break
        num = re.sub(r"[,٬،' ]", "", num).replace("٫", ".")
        try:
            total += float(num) * _GB_UNITS[unit.lower()]
        except ValueError:
            return 0
    return int(round(total))


def parse_gift_result(text: str) -> Optional[dict]:
    """The message of an OPENED gift -> record (None = another message).  It must name the gift AND say that it is
    ours («باز کردی» or «تو N تا از این گیفت»), so shop / price pages are never counted."""
    t = squash(text)
    if "بازکردی" not in t and "تاازاینگیفت" not in t:
        return None
    lines = [flat(re.sub(r"[\u200b\u200c\u200d\u2066-\u2069`*_]", "", x)).replace("ي", "ی").replace("ك", "ک")
             for x in (text or "").splitlines()]

    def get(rx: str) -> str:
        for ln in lines:
            m = re.search(rx, ln)
            if m:
                return m.group(1).strip()
        return ""

    def whole(rx: str) -> int:
        d = re.sub(r"\D", "", get(rx))
        return int(d) if d else 0

    gift = get(r"(?:نام|اسم) ?گیفت\s*[:：؛=»–-]+\s*(.+)$")
    if not gift:
        return None
    return {"box": get(r"گیفت ?باکس\s*[:：؛]+\s*(.+)$"), "gift": gift,
            "gift_id": whole(r"(?:آیدی|شناسه|کد) ?گیفت\D{0,8}?(\d+)"),
            "value": gb_amount(get(r"(?:ارزش|قیمت)(?: ?گیفت)?\D{0,14}?(\d.*)$")),
            "mine": whole(r"تو\s*([\d,٬]+)\s*تا ?از ?این ?گیفت"), "total": whole(r"در ?کل\s*([\d,٬]+)\s*تا")}


# -- animated gift icon: the premium (custom) emoji the bot puts above «گیفت باکس : ...» ---------------------
EMOJI_DIR = DATA_DIR / "gift_emoji"
_EMOJI_LOCK: List[Optional[asyncio.Lock]] = [None]
_EMOJI_TYPES = {"lottie": ("json", "application/json"), "video": ("webm", "video/webm"), "image": ("webp", "image/webp")}


def gb_emoji_id(m) -> str:
    """The gift's own emoji = the last custom emoji on the lines BEFORE the box line (the lines from the box line on
    carry only the decoration icons of the labels).  Returned as text: the id does not fit a JavaScript number."""
    text = getattr(m, "raw_text", None) or ""
    raw = text.encode("utf-16-le")                  # Telegram counts entity offsets in UTF-16 units
    found = ""
    ents = sorted((e for e in (getattr(m, "entities", None) or []) if getattr(e, "document_id", None)),
                  key=lambda e: e.offset)
    lines = text.split("\n")
    box_line = next((i for i, ln in enumerate(lines)
                     if re.search(r"گیفتباکس[:：؛]", squash(ln)) or re.search(r"(?:نام|اسم)گیفت", squash(ln))), None)
    if box_line is None:
        return ""
    for e in ents:
        if raw[:e.offset * 2].decode("utf-16-le", "ignore").count("\n") < box_line:
            found = str(e.document_id)
    return found


def gb_emoji_file(eid: str):
    """-> (path, meta) of an icon that is already on disk, else None"""
    try:
        meta = json.loads((EMOJI_DIR / f"{eid}.meta").read_text("utf-8"))
        path = EMOJI_DIR / f"{eid}.{_EMOJI_TYPES[meta['kind']][0]}"
        return (path, meta) if path.exists() else None
    except (OSError, ValueError, KeyError):
        return None


async def _gb_emoji_download(uid: int, client: TelegramClient, ids: List[str]) -> None:
    docs = await client(GetCustomEmojiDocumentsRequest(document_id=[int(i) for i in ids]))
    EMOJI_DIR.mkdir(parents=True, exist_ok=True)
    for doc in docs:
        eid = str(doc.id)
        try:
            mime = getattr(doc, "mime_type", "") or ""
            kind = "lottie" if mime == "application/x-tgsticker" else "video" if mime == "video/webm" else "image"
            data = await client.download_media(doc, bytes)
            if not data:
                continue
            if kind == "lottie":                        # .tgs = gzipped Lottie JSON
                data = gzip.decompress(data)
            meta = {"kind": kind, "link": ""}              # no link to the emoji pack
            (EMOJI_DIR / f"{eid}.{_EMOJI_TYPES[kind][0]}").write_bytes(data)
            (EMOJI_DIR / f"{eid}.meta").write_text(json.dumps(meta), "utf-8")
        except (asyncio.CancelledError, FloodWaitError, *DEAD_ERRORS):
            raise
        except Exception as e:
            evt(uid, "GIFT", f"emoji {eid}: {type(e).__name__}: {e}", logging.WARNING)


async def gb_fetch_emojis(uid: int, client: TelegramClient) -> None:
    """Download every missing gift icon of this account (each emoji once for all accounts) and attach it.
    A problem here never fails the gift flow."""
    rows = [r for r in ust(uid)["gifts"] if r.get("emoji_id")]
    if not rows:
        return
    try:
        if _EMOJI_LOCK[0] is None:
            _EMOJI_LOCK[0] = asyncio.Lock()
        async with _EMOJI_LOCK[0]:
            missing = sorted({r["emoji_id"] for r in rows if gb_emoji_file(r["emoji_id"]) is None})
            for i in range(0, len(missing), 100):
                await _gb_emoji_download(uid, client, missing[i:i + 100])
        for r in rows:
            f = gb_emoji_file(r["emoji_id"])
            if f:
                r["emoji_kind"], r["emoji_link"] = f[1]["kind"], f[1].get("link", "")
        ust_save(uid)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(uid, "GIFT", f"emoji download: {type(e).__name__}: {e}", logging.WARNING)


# -- automatic icons: gifts already in the list get theirs without pressing any button ------------------------
_ICON_TRIED: set = set()                     # accounts handled since the program started
_ICON_JOB: List[bool] = [False]
_ICON_NOTE: Dict[int, str] = {}              # uid -> why some icon is still missing (shown on the page)


def _icon_missing(uid: int) -> list:
    return [r for r in ust(uid)["gifts"] if not (r.get("emoji_id") and gb_emoji_file(r["emoji_id"]))]


async def _gb_icons_of(uid: int, client: TelegramClient) -> None:
    """Read this account's private gift messages again (nothing is pressed or bought) and take each gift's emoji."""
    bots = await gb_check_bots(uid, client)
    plain = ""
    for bot in bots.values():
        bot_id = utils.get_peer_id(bot)
        if not any(r.get("bot") == bot_id for r in _icon_missing(uid)):
            continue
        for m in await _gb_history(uid, client, bot):
            if getattr(m, "out", False) or getattr(m, "fwd_from", None):
                continue
            r = parse_gift_result(_gb_text(m))
            if not r:
                continue
            eid = gb_emoji_id(m)
            if not eid:
                if not plain:                # keep one sample in the log: it shows what the bot really sent
                    plain = "پیام گیفت ایموجی اختصاصی نداشت"
                    kinds = ", ".join(type(e).__name__ for e in (getattr(m, "entities", None) or [])) or "-"
                    evt(uid, "GIFT", f"no custom emoji in {m.id} [{kinds}]: {flat(_gb_text(m))[:300]}", logging.WARNING)
                continue
            date = getattr(m, "date", None)
            r.update(at=date.timestamp() if date else time.time(), bot=bot_id, box_msg=m.id, res_msg=m.id, emoji_id=eid)
            gb_record(uid, bot_id, r)
    ust_save(uid)
    await gb_fetch_emojis(uid, client)
    left = len(_icon_missing(uid))
    if left:
        _ICON_NOTE[uid] = f"{left} گیفت بدون آیکون: {plain or 'پیامش پیدا نشد یا دانلود نشد (لاگ زنده را ببین)'}"
    else:
        _ICON_NOTE.pop(uid, None)


async def gb_icons_backfill(uids: List[int]) -> None:
    sem = asyncio.Semaphore(8)

    async def one(uid: int) -> None:
        async with (_NoLock() if is_owner(uid) else sem):
            client = ACCOUNTS.get(uid)
            if client is None:
                _ICON_TRIED.discard(uid)
                return
            try:
                await _gb_icons_of(uid, client)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                _ICON_NOTE[uid] = f"آیکون‌ها گرفته نشد: {type(e).__name__}: {e}"[:160]
                evt(uid, "GIFT", f"icons: {type(e).__name__}: {e}", logging.WARNING)

    try:
        await asyncio.gather(*[one(u) for u in uids])
    finally:
        _ICON_JOB[0] = False


def gb_icons_kick() -> str:
    """Called when the collection page is read: starts the background fetch once per account.  -> status line"""
    busy_gifts = GIFT_JOB[0] is not None and not GIFT_JOB[0].done
    if not _ICON_JOB[0] and not busy_gifts:
        uids = [u for u in known_uids() if u in ACCOUNTS and u not in _ICON_TRIED and _icon_missing(u)]
        if uids:
            _ICON_TRIED.update(uids)
            _ICON_JOB[0] = True
            spawn(gb_icons_backfill(uids), "gift-icons")
    if _ICON_JOB[0]:
        return "⏳ در حال گرفتن آیکون گیفت‌ها از تلگرام…"
    return " · ".join(f"{ust(u).get('name') or u}: {t}" for u, t in list(_ICON_NOTE.items())[:3])


async def h_emoji(request: web.Request) -> web.Response:
    eid = request.match_info.get("eid", "")
    f = gb_emoji_file(eid) if eid.isdigit() else None
    if f is None:
        return fail("not found", 404)
    return web.Response(body=f[0].read_bytes(), content_type=_EMOJI_TYPES[f[1]["kind"]][1])


async def h_lottie(request: web.Request) -> web.Response:
    return web.Response(body=LOTTIE_JS_GZ, content_type="application/javascript", headers={"Content-Encoding": "gzip"})


async def _gb_wait(uid: int, bot_id: Optional[int], find, timeout: float):
    """Returns the INSTANT a private message of a bot satisfies `find` (event-driven, 1s poll as a safety net)."""
    async def pred(m) -> bool:
        return find.match(m)

    w = Waiter(uid, pred, bot_id)
    try:
        return await w.wait(timeout, find.poll, first_poll=True, poll_every=1.0)   # events answer first; fewer requests = no flood sleeps
    finally:
        w.close()


class _Find:
    def __init__(self, match, poll):
        self.match, self.poll = match, poll


_GB_OPEN_KEYS = ("بازش کن", "باز کن", "بازکن", "باز کردن")         # label variants of the «open» button
_GB_GONE = ("منقضی", "قبلا", "بازشده", "بازکردی", "مالتونیست", "وجودنداره")
_GB_TITLE_KEYS = ("گیفتباکس", "گیفتهایمیویی", "گیفتمیویی")          # «گیفت باکس …» / «گیفت های میویی …»


def gb_open_rc(m) -> Optional[Tuple[int, int]]:
    for k in _GB_OPEN_KEYS:
        rc = find_button(m, k)
        if rc is not None:
            return rc
    return None


def gb_is_box(m) -> bool:
    """An incoming bot message that holds an unopened gift box (any wording of the title / the button)."""
    if getattr(m, "out", False) or gb_open_rc(m) is None or parse_gift_result(_gb_text(m)):
        return False                       # a result may carry its own «باز کردن کالکشن» button: it is NOT a box
    t = squash(_gb_text(m))
    return "گیفت" in t


def _gb_plain(t: str) -> str:
    """Letters and digits only: decorations around a box name never make two names differ."""
    return re.sub(r"[\W_]+", "", squash(t or ""))


def _gb_title(text: str) -> str:
    m = re.search(r"گیفت باکس\s*:\s*([^\n]+)", text or "")
    return squash(m.group(1)) if m else ""


async def _gb_open_one(uid: int, client: TelegramClient, bot, box) -> Optional[dict]:
    """Press «بازش کن» repeatedly and return the result."""
    bot_id = utils.get_peer_id(bot)
    title = _gb_title(_gb_text(box))
    last = await client.get_messages(bot, limit=1)
    newest = last[0].id if last else box.id          # read ONCE: a late result of an earlier press still counts
    for attempt in range(1, 9):
        rc = gb_open_rc(box)
        if rc is None:
            break

        def match(m) -> bool:
            if m.out or getattr(m, "chat_id", bot_id) != bot_id or not (m.id > newest or m.id == box.id):
                return False
            r = parse_gift_result(_gb_text(m))
            got = _gb_plain(r["box"]) if r else ""
            return bool(r) and (not title or not got or got in _gb_plain(title) or _gb_plain(title) in got)   # THIS box only

        async def poll():
            for m in await client.get_messages(bot, limit=8):
                if match(m):
                    return m
            return None

        ck = _Clicker(uid)                               # pressed again and again until the result arrives
        waiting = asyncio.create_task(_gb_wait(uid, bot_id, _Find(match, poll), 6.0))
        try:
            while not waiting.done():
                ck.check()
                if not ck.alert:
                    ck.fire(box, rc)
                await asyncio.wait({waiting}, timeout=CLICK_EVERY)
            msg = waiting.result()
        finally:
            waiting.cancel()
            ck.close()
        alert = ck.alert
        if msg is not None:
            return dict(parse_gift_result(_gb_text(msg)), res_msg=msg.id, emoji_id=gb_emoji_id(msg))
        if alert and gb_is_full(alert):                  # inventory full: keep the box, open it after emptying
            s = ust(uid)
            s["gb_full"], s["gb_full_at"] = True, time.time()
            ust_save(uid)
            evt(uid, "GIFT", f"box {box.id} not opened: {GB_FULL_MSG}", logging.WARNING)
            return None
        if alert and any(x in squash(alert) for x in _GB_GONE):          # expired / already opened: never again
            evt(uid, "GIFT", f"box {box.id}: {flat(alert)[:80]}", logging.WARNING)
            sk = ust(uid)["gb_skip"]
            sk.append(f"{bot_id}:{box.id}")
            del sk[:-600]
            ust_save(uid)
            return None
        box = await client.get_messages(bot, ids=box.id)
        if box is None:
            return None
    evt(uid, "GIFT", f"box {box.id} not opened: no recognised answer · text={flat(_gb_text(box))[:160]!r}", logging.WARNING)
    return None


def _gb_key(r: dict) -> tuple:
    return (squash(str(r.get("box") or "")), squash(str(r.get("gift") or "")),
            r.get("gift_id") or 0, r.get("mine") or 0, r.get("total") or 0)


def gb_record(uid: int, bot_id: int, rec: dict) -> bool:
    """Add one received gift to the collection unless it is already listed.  -> True = it was added"""
    rec["box"] = rec.get("box") or "میویی"
    gifts = ust(uid)["gifts"]
    mine = [r for r in gifts if r.get("bot") in (bot_id, None)]
    res, key = rec.get("res_msg"), _gb_key(rec)
    old = next((r for r in mine if res in (r.get("res_msg"), r.get("box_msg"))), None)
    if old is None:
        # «تو N تا» + «در کل N تا» are different for every opening, so equal values mean the same gift.
        # Without those counters an old record can stand for only ONE message.
        unique = bool(rec.get("mine") and rec.get("total"))
        old = next((r for r in mine if _gb_key(r) == key and (unique or not r.get("res_msg"))), None)
    if old is not None:
        old.setdefault("res_msg", res)
        if rec.get("emoji_id"):                                        # gifts listed earlier get their icon too
            old["emoji_id"] = rec["emoji_id"]
        if (rec.get("value") or 0) > (old.get("value") or 0):          # an older reader cut the number short
            old["value"] = rec["value"]
        return False
    gifts.append(rec)
    return True


async def _gb_history(uid: int, client: TelegramClient, bot, since: int = 0) -> list:
    """Every gift message of one private chat, newest first: Telegram searches the WHOLE history for «گیفت»
    (a few requests instead of thousands of messages) while the newest ones are read directly, both at once."""
    found: Dict[int, Any] = {}
    newest: Any = None

    async def read(**kw) -> int:
        nonlocal newest
        n = 0
        async for m in client.iter_messages(bot, **kw):
            if newest is None or m.id > newest.id:
                newest = m                      # the caller remembers how far it has read
            if not getattr(m, "out", False) and ("گیفت" in squash(_gb_text(m)) or gb_is_box(m)
                                                 or parse_gift_result(_gb_text(m))):
                found[m.id] = m                 # everything else is dropped at once (RAM)
            n += 1
        return n

    async def search() -> None:
        try:
            if await read(search="گیفت", limit=None):
                return
        except (FloodWaitError, *DEAD_ERRORS):
            raise
        except Exception as e:
            evt(uid, "GIFT", f"search: {type(e).__name__}: {e} -> reading the whole chat", logging.WARNING)
        await read(limit=GB_CHECK_SCAN)

    if since:                                   # checked before: only what arrived after that
        await read(min_id=since, limit=None)
    else:
        await asyncio.gather(search(), read(limit=GB_CHECK_RECENT))
    if newest is not None:
        found.setdefault(newest.id, newest)
    return [found[i] for i in sorted(found, reverse=True)]


async def _gb_check_bot(uid: int, client: TelegramClient, bot, full: bool = False) -> Tuple[List[dict], List[dict], int, int]:
    """Read the private chat of one bot: a box WITH the open button is not received yet -> open it; a received gift
    that is missing from the list -> add it.  -> (opened, added, still closed, unrecognised)"""
    bot_id = utils.get_peer_id(bot)
    boxes, received, unknown = [], [], 0
    s = ust(uid)
    since = 0 if full or not s["gifts"] else int(s["gb_seen"].get(str(bot_id)) or 0)
    top, hold = since, []                    # hold: messages that must be read again next time
    for m in await _gb_history(uid, client, bot, since):
        top = max(top, m.id)
        if getattr(m, "out", False) or getattr(m, "fwd_from", None):      # a forwarded result is someone else's gift
            continue
        r = parse_gift_result(_gb_text(m))
        if r:
            date = getattr(m, "date", None)
            r.update(at=date.timestamp() if date else time.time(), bot=bot_id, box_msg=m.id, res_msg=m.id, emoji_id=gb_emoji_id(m))
            received.append(r)
        elif gb_is_box(m):
            boxes.append(m)                  # the button decides: listed / refused before does not matter
        else:
            t = squash(_gb_text(m))
            if "گیفت" in t and "ارزش" in t:          # looks like a gift but not readable: keep the text for the log
                unknown += 1
                hold.append(m.id)
                if unknown <= 3:
                    evt(uid, "GIFT", f"unrecognised gift message {m.id}: {flat(_gb_text(m))[:500]}", logging.WARNING)
    added = [r for r in reversed(received) if gb_record(uid, bot_id, r)]
    ust_save(uid)
    opened: List[dict] = []
    closed = 0
    for box in reversed(boxes):
        rec = await _gb_open_one(uid, client, bot, box)
        if rec is None:
            closed += 1
            if f"{bot_id}:{box.id}" not in s["gb_skip"]:        # expired / already opened are done for good
                hold.append(box.id)
            continue
        rec.update(at=time.time(), bot=bot_id, box_msg=box.id)
        if gb_record(uid, bot_id, rec):
            opened.append(rec)
            ust_save(uid)
    s["gb_seen"][str(bot_id)] = max(0, min(hold) - 1) if hold else top
    ust_save(uid)
    for r in opened + added:
        evt(uid, "GIFT", f"{r['box']} -> {r['gift']} (#{r['gift_id']}, {r['value']:,})")
    return opened, added, closed, unknown


_GB_DIALOG_BOTS: Dict[int, Tuple[Any, float, dict]] = {}     # uid -> (client, time, Meowie bots found in its chat list)
GB_DIALOG_TTL = 3600


async def gb_check_bots(uid: int, client: TelegramClient) -> Dict[int, Any]:
    """The listed bots PLUS every other Meowie bot this account has a chat with (also retired ones like
    @MeowieQXBot: a gift received there is still ours). The extra ones are only read, never /start-ed.
    All lookups run at the same time; the chat list is read at most once an hour."""
    async def retired(name: str) -> dict:
        try:
            bot = await client.get_entity(name)
            if await client.get_messages(bot, limit=1):
                return {utils.get_peer_id(bot): bot}
        except DEAD_ERRORS:
            raise
        except Exception as e:
            evt(uid, "GIFT", f"{name}: {type(e).__name__}: {e}", logging.DEBUG)
        return {}

    async def dialogs() -> dict:
        hit = _GB_DIALOG_BOTS.get(uid)
        if hit and hit[0] is client and time.time() - hit[1] < GB_DIALOG_TTL:
            return hit[2]
        found: dict = {}
        try:
            async for d in client.iter_dialogs(limit=500):
                e = d.entity
                if getattr(e, "bot", False) and re.fullmatch(r"meowie+q\w*bot", str(getattr(e, "username", "") or ""), re.I):
                    found[utils.get_peer_id(e)] = e
            _GB_DIALOG_BOTS[uid] = (client, time.time(), found)
        except DEAD_ERRORS:
            raise
        except Exception as e:
            evt(uid, "GIFT", f"dialogs: {type(e).__name__}: {e}", logging.WARNING)
        return found

    bots, *extra = await asyncio.gather(gb_start_all(uid, client), dialogs(), *[retired(n) for n in GG_REMOVED_BOTS])
    for found in extra:
        for k, b in found.items():
            bots.setdefault(k, b)
    return bots


async def _gb_open_boxes(uid: int, client: TelegramClient, bot, limit: int = GB_SCAN) -> List[dict]:
    """Open every unopened box waiting in the private chat of `bot`."""
    s = ust(uid)
    done = {(r.get("bot"), r.get("box_msg")) for r in s["gifts"]}
    refused = set(s.get("gb_skip") or [])
    bot_id = utils.get_peer_id(bot)
    waiting = []
    async for m in client.iter_messages(bot, limit=limit):        # the whole private chat: a box may have arrived unseen
        if gb_is_box(m) \
                and (bot_id, m.id) not in done and f"{bot_id}:{m.id}" not in refused:
            waiting.append(m)
    got: List[dict] = []
    for box in waiting:                              # one at a time, so results can't be mixed up
        rec = await _gb_open_one(uid, client, bot, box)
        if rec is None:
            continue
        rec.update(at=time.time(), bot=bot_id, box_msg=box.id)
        if not gb_record(uid, bot_id, rec):
            continue
        ust_save(uid)
        evt(uid, "GIFT", f"{rec['box']} -> {rec['gift']} (#{rec['gift_id']}, {rec['value']:,})")
        got.append(rec)
    return got
