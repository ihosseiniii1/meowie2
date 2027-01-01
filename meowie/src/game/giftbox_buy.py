

async def _gb_start(client: TelegramClient, bot) -> None:
    """/start only a bot this account has never talked to."""
    if not await client.get_messages(bot, limit=1):
        await send_fix(0, client, bot, "/start")
        await asyncio.sleep(0.3)


async def _gb_press(uid: int, client: TelegramClient, chat, msg, rc: Tuple[int, int], ready, wait: float = 12.0):
    """Press until the bot moves on, then wait until the panel REALLY shows the next page (`ready`); any other edit is not enough."""
    end = time.time() + wait
    view, alert = msg, ""

    async def same(m) -> bool:
        return getattr(m, "id", None) == msg.id

    w = Waiter(uid, same, _cid(chat))                       # the next page is seen the moment the bot edits it
    try:
        view, alert = await press_hard(uid, client, chat, view, rc, timeout=12.0, interval=1.0, stop_on_alert=True,
                                       until=lambda v, a: _sig(v) != _sig(msg) and ready(v, a))
        first = True
        while not ready(view, alert) and time.time() < end:
            got = None if first else await w.wait(max(0.05, min(0.8, end - time.time())))
            first = False
            w.reset()
            view = (await _full(client, chat, got) if got is not None
                    else await client.get_messages(chat, ids=msg.id)) or view
    finally:
        w.close()
    return view, alert


def _gb_is_box_page(view, alert: str) -> bool:
    t = squash(_gb_text(view))
    return (gb_needs_token(alert) or gb_needs_token(_gb_text(view)) or find_button(view, "خرید 1") is not None
            or "میتونیبخری" in t)


GB_SNOW_RECHECK = 300      # snow seen below the price less than this many seconds ago -> NOTHING is sent for that account
                           # (every panel any job opens refreshes the count, so it is never older than the last job)


def parse_snow(text: str) -> Optional[int]:
    """'❄️ دونه برف هات : 120' / '❄️ دونه برف : 5' -> the snow count shown on the page (None = not on this page)"""
    m = re.search(r"دونه ?برف(?: ?(?:هات|های ?تو|ات|ها))? ?:? ?([\d,٬]+)", keepsp(text))
    return _num(m.group(1)) if m else None


def snow_note(uid: int, text: str) -> Optional[int]:
    """The snow count is saved THE MOMENT a page with it arrives (any panel any job opens). Never raises, stops nothing."""
    bal = parse_snow(text or "")
    if bal is None:
        return None
    s = ust(uid)
    now = time.time()
    if s.get("snow_bal") != bal or now - float(s.get("snow_seen_at") or 0) > 30:
        s["snow_bal"], s["snow_seen_at"] = bal, now
        s["snow_low_at"] = now if bal < int(s.get("gb_price") or 150) else 0.0
        ust_save(uid)
    return bal


GB_CAPPED_MSG = "به سقف خرید کریسمس رسیده؛ دیگر چک نمی‌شود (برای شروع دوباره «پاک کردن سقف» را بزن)"


def _gb_presskip(uid: int, force: bool) -> str:
    """Decided from what is ALREADY saved - before a single message is sent and before the shared lane is entered."""
    s = ust(uid)
    if s.get("gb_pending"):                                   # a bought box is still unopened: look in the chats
        return ""
    if float(s.get("gb_cap_at") or 0) > 0:
        PERF["gb_skip_cap"] += 1
        return GB_CAPPED_MSG
    seen = float(s.get("snow_seen_at") or 0)
    if not force and s.get("snow_low_at") and time.time() - seen < GB_SNOW_RECHECK:
        PERF["gb_skip_snow"] += 1
        return (f"دونه برف کافی نیست ({s.get('snow_bal')} از {s.get('gb_price') or 150}) · "
                f"{int((time.time() - seen) // 60)} دقیقه پیش خوانده شد؛ پیامی نمی‌فرستم")
    return ""


def snow_gate(uid: int, text: str, price: Optional[int] = None) -> None:
    """Called with the text of EVERY page the gift box flow sees: the snow count is remembered and, when it is lower
    than the price, the flow stops AT ONCE (no more clicks, no purchase) and the account rests for one hour."""
    s = ust(uid)
    if price:
        s["gb_price"] = int(price)
    bal = parse_snow(text)
    if bal is None:
        return
    p = int(s.get("gb_price") or 150)
    s["snow_bal"], s["snow_seen_at"] = bal, time.time()
    if bal < p:
        s["snow_low_at"] = time.time()
        ust_save(uid)
        raise GiftStop(f"دونه برف کافی نیست ({bal} از {p})")
    s["snow_low_at"] = 0.0
    ust_save(uid)


def gb_cap_hit(t: str) -> bool:
    """'⭐️ گیفت باکس کریسمس | ❄️ 150 | توی کل کریسمس : 3 از 0' (squashed text) -> True: a 0 on either side of the
    «از» means the Christmas purchase limit is used up."""
    t = keepsp(t)
    m = (re.search(r"گیفت ?باکس ?کریسمس ?\|\D{0,8}?\d+\D{0,8}?توی? ?کل ?کریسمس ?:? ?(\d+) ?از ?(\d+)", t)
         or re.search(r"توی? ?کل ?کریسمس ?:? ?(\d+) ?از ?(\d+)", t))
    return bool(m) and 0 in (int(m.group(1)), int(m.group(2)))


def gb_check_shop(text: str, uid: Optional[int] = None) -> None:
    """The shop page already says it: limit used up / not enough snow -> stop without opening the gift box."""
    t = squash(text)
    if gb_cap_hit(text):
        raise GiftStop("سقف خرید کریسمس پر شده")
    price = re.search(r"گیفتباکسکریسمس\|\D{0,8}?(\d+)", t)
    if uid is not None:
        snow_gate(uid, text, int(price.group(1)) if price else None)


async def _gb_shop(uid: int, client: TelegramClient, chat, started: Dict[int, Any]):
    """panel -> فروشگاه -> گیفت باکس. Nothing is spent here, so a slow / lost edit is simply retried."""
    err: Optional[Exception] = None
    for attempt in range(1, GB_NAV_TRIES + 1):
        try:
            panel = await open_panel(uid, client, chat)
            snow_gate(uid, _gb_text(panel))             # snow shown on the main panel -> decide right here
            seller = await panel.get_sender()           # the box comes from the bot that sells it
            if seller is not None and getattr(seller, "bot", False) and utils.get_peer_id(seller) not in started:
                await _gb_start(client, seller)
                started[utils.get_peer_id(seller)] = seller
            rc = find_button(panel, "فروشگاه")
            if rc is None:
                raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
            shop, _ = await _gb_press(uid, client, chat, panel, rc,
                                      lambda v, a: find_button(v, "گیفت باکس") is not None)
            gb_check_shop(_gb_text(shop), uid)
            rc = find_button(shop, "گیفت باکس")
            if rc is None:
                raise PanelError("دکمه‌ی گیفت باکس کریسمس پیدا نشد")
            view, alert = await _gb_press(uid, client, chat, shop, rc, _gb_is_box_page)
            if _gb_is_box_page(view, alert):
                return view, alert
            raise PanelError(flat(alert)[:100] or "صفحه‌ی گیفت باکس باز نشد")
        except (LevelLock, GroupTooSmall, ForeignChatError):
            raise
        except PanelError as e:
            err = e
            evt(uid, "GIFT", f"try {attempt}/{GB_NAV_TRIES}: {e}", logging.WARNING)
    raise err


async def _gb_buy(uid: int, client: TelegramClient, chat, started: Dict[int, Any]):
    """Open the panel, go to the shop and press «خرید 1» until answered. -> "bought" | "token" """
    view, alert = await _gb_shop(uid, client, chat, started)
    if gb_is_full(alert) or gb_is_full(_gb_text(view)):
        raise GiftFull(GB_FULL_MSG)
    if gb_needs_token(alert) or gb_needs_token(_gb_text(view)):
        return "token"
    t = squash(_gb_text(view))
    left = re.search(r"میتونیبخری:?(\d+)از(\d+)", t)
    if left and 0 in (int(left.group(1)), int(left.group(2))):
        raise GiftStop("سقف خرید کریسمس پر شده")
    price = re.search(r"قیمتهرکدوم:?(\d+)", t)
    snow_gate(uid, _gb_text(view), int(price.group(1)) if price else None)
    rc = find_button_exact(view, "خرید 1")
    if rc is None:
        raise GiftStop(flat(alert or _gb_text(view))[:100] or "دکمه‌ی خرید 1 پیدا نشد")
    left0 = int(left.group(1)) if left else None
    snow0 = parse_snow(_gb_text(view))
    cost = int(price.group(1)) if price else int(ust(uid).get("gb_price") or 150)
    before = _sig(view)
    clicked_at = time.time()

    async def new_box(m) -> bool:
        d = getattr(m, "date", None)
        return (getattr(m, "chat_id", None) in started and d is not None
                and d.timestamp() >= clicked_at - 3 and gb_is_box(m))

    pm = Waiter(uid, new_box)                                 # registered BEFORE the click
    try:
        def got_receipt(v, a) -> bool:
            t = squash(a + "\n" + (_gb_text(v) if v is not None else ""))
            return pm.fut.done() or "خریدانجامشد" in t or gb_is_full(t) or gb_needs_token(t)

        after, alert = await press_buy(uid, client, chat, view, rc, got_receipt)
        changed = _sig(after) != before
        page = _gb_text(after) if changed else ""
        both = alert + "\n" + page
        if gb_is_full(alert) or gb_is_full(page):
            raise GiftFull(GB_FULL_MSG)
        if gb_needs_token(alert) or gb_needs_token(page):
            return "token"
        l2 = re.search(r"میتونیبخری:?(\d+)از(\d+)", squash(page))
        snow1 = parse_snow(page)
        ok_ = ("خریدانجامشد" in squash(both) or pm.fut.done()
               or (l2 is not None and left0 is not None and int(l2.group(1)) < left0)
               or (snow0 is not None and snow1 is not None and snow1 <= snow0 - cost))
        refused = any(x in squash(both) for x in ("کافینیست", "کافینداری", "سقف"))
        if not ok_ and not refused:                           # no receipt yet: the box itself may still arrive
            ok_ = await pm.wait(6.0) is not None
    finally:
        pm.close()
    snow_note(uid, page)
    if not ok_:
        why = flat(alert or page)[:100] or "رسید خرید نیامد"
        evt(uid, "GIFT", f"purchase NOT confirmed: {why}", logging.WARNING)
        raise GiftStop(f"خرید تأیید نشد ({why}) · دوباره کلیک نکردم")
    evt(uid, "GIFT", f"bought: {flat(alert or page)[:100]}")
    if (l2 and 0 in (int(l2.group(1)), int(l2.group(2)))) or gb_cap_hit(page):
        ust(uid)["gb_cap_at"] = time.time()                    # this was the last purchase: never checked again
        ust_save(uid)
        evt(uid, "GIFT", "purchase limit reached with this purchase -> this account is not checked again")
    return "bought"


_GB_BOT_CACHE: Dict[Tuple[int, str], Tuple[Any, Any]] = {}     # (uid, bot name) -> (client, resolved + started bot)


async def gb_start_all(uid: int, client: TelegramClient) -> Dict[int, Any]:
    """Resolve and /start EVERY Meowie bot at once -> {peer_id: bot}."""
    names = gg_bots()
    if not names:
        raise PanelError("هیچ ربات میویی در تنظیمات نیست")

    async def one(n: str):
        hit = _GB_BOT_CACHE.get((uid, n))
        if hit and hit[0] is client:
            return hit[1]
        for attempt in (1, 2, 3):
            try:
                bot = await client.get_entity(n)
                await _gb_start(client, bot)
                _GB_BOT_CACHE[(uid, n)] = (client, bot)
                return bot
            except DEAD_ERRORS:
                raise
            except FloodWaitError as e:
                await asyncio.sleep(min(int(getattr(e, "seconds", 3) or 3) + 1, 20))
            except Exception as e:
                evt(uid, "GIFT", f"{n}: {type(e).__name__}: {e} (try {attempt}/3)", logging.DEBUG)
                await asyncio.sleep(0.5 * attempt)
        return None

    bots = [b for b in await asyncio.gather(*[one(n) for n in names]) if b is not None]
    if not bots:
        raise PanelError("هیچ‌کدام از ربات‌های میویی پیدا نشد")
    return {utils.get_peer_id(b): b for b in bots}


async def gb_sweep(uid: int, client: TelegramClient, bots: Dict[int, Any], limit: int = GB_SCAN) -> List[dict]:
    """Open every waiting box in the private chat of EVERY Meowie bot (the bots in parallel, boxes one by one)."""
    res = await asyncio.gather(*[_gb_open_boxes(uid, client, b, limit) for b in bots.values()], return_exceptions=True)
    out: List[dict] = []
    for r in res:
        if isinstance(r, BaseException):
            if isinstance(r, (asyncio.CancelledError,) + tuple(DEAD_ERRORS)):
                raise r
            evt(uid, "GIFT", f"sweep: {type(r).__name__}: {r}", logging.WARNING)
        else:
            out += r
    if out:
        spawn(gb_fetch_emojis(uid, client), f"gift-emoji-{uid}")     # in the background
    return out


async def giftbox_one(uid: int, client: TelegramClient, step=lambda text: None, force: bool = False) -> Tuple[str, str]:
    """The whole flow of ONE account -> (status, message).
    Private boxes are ALWAYS collected - before the shop, after it, and even when the panel / calendar failed -
    so no delivered gift box is ever left unopened."""
    s = ust(uid)
    t0 = time.time()
    skip = _gb_presskip(uid, force)
    if skip:
        return "skip", skip
    step("اتصال به ربات‌ها")
    bots = await gb_start_all(uid, client)
    # boxes already waiting are collected AT THE SAME TIME as the shop steps
    waiting = asyncio.create_task(gb_sweep(uid, client, bots))
    got: List[dict] = []
    err = ""
    bought = False
    low_ago = time.time() - float(s.get("snow_low_at") or 0)
    if time.time() - float(s.get("gb_cap_at") or 0) < GB_CAP_SKIP:
        err = "سقف خرید کریسمس پر شده؛ دوباره تلاش نمی‌کنم"
    elif s.get("gb_full") and time.time() - float(s.get("gb_full_at") or 0) < GB_FULL_RECHECK:
        err = GB_FULL_MSG + " (بعد از چند دقیقه دوباره امتحان می‌کنم)"
    elif not force and low_ago < GB_SNOW_RECHECK:
        err = (f"دونه برف کافی نیست ({s.get('snow_bal')} از {s.get('gb_price') or 150}) · {int(low_ago // 60)} دقیقه پیش دیده شد؛ "
               f"دوباره امتحان می‌کنم")
    else:
        try:
            step("در نوبت گروه" if not _xmas_own(uid) else "خرید از فروشگاه")

            async def _flow(u, c, chat):                          # own garden group, else the main group (one by one)
                step("خرید از فروشگاه")
                return await asyncio.wait_for(_gb_shop_flow(u, c, chat, bots), 600)
            bought = await xmas_run(uid, client, _flow)
        except GiftFull as e:                                     # inventory full: red mark on the card until it is emptied
            err = str(e)
            s["gb_full"], s["gb_full_at"] = True, time.time()
            ust_save(uid)
            evt(uid, "GIFT", "inventory full: " + GB_FULL_MSG, logging.WARNING)
            await warn_once(uid, "gb_full", "🎁 " + GB_FULL_MSG, ttl=3600.0)
        except GiftStop as e:
            err = str(e)
            if "سقف" in err:
                s["gb_cap_at"] = time.time()                      # limit used up: remembered, no more attempts
                ust_save(uid)
        except (asyncio.CancelledError,) + tuple(DEAD_ERRORS):
            waiting.cancel()
            raise
        except LevelLock:
            await asyncio.gather(waiting, return_exceptions=True)
            raise
        except Exception as e:                                    # panel / calendar failed: the boxes are still collected below
            err = f"{type(e).__name__}: {e}"[:160]
            evt(uid, "GIFT", f"shop flow failed ({err}) -> searching the bots' chats anyway", logging.WARNING)

    if bought and s.get("gb_full"):                               # a purchase worked again -> it was emptied
        s["gb_full"], s["gb_full_at"] = False, 0.0
        ust_save(uid)
    step("باز کردن باکس‌ها")
    got += await waiting                                          # finished BEFORE we look for the new box
    if bought:                                                    # wait for the new box in private, then open it
        def match(m) -> bool:
            return getattr(m, "chat_id", None) in bots and gb_is_box(m)

        async def poll():
            for b in list(bots.values()):
                for m in await client.get_messages(b, limit=5):
                    if match(m) and f"{utils.get_peer_id(b)}:{m.id}" not in (s.get("gb_skip") or []):
                        return m
            return None

        await _gb_wait(uid, None, _Find(match, poll), GB_PM_WAIT)
    evt(uid, "GIFT", f"flow took {time.time() - t0:.1f}s", logging.DEBUG)
    if bought or (err and "دونه برف" not in err and "سقف" not in err):
        got += await gb_sweep(uid, client, bots, 30)              # second look: boxes may have arrived meanwhile
    if bought and not got:
        s["gb_pending"] = True                                    # bought, nothing opened: search the chats next time too
        ust_save(uid)
    elif s.get("gb_pending"):
        s["gb_pending"] = False
        ust_save(uid)
    if got:
        txt = "، ".join(f"{r['box']} → {r['gift']}" for r in got)
        return "done", txt + (f" ({err})" if err else "")
    if bought:
        return "error", "خرید زده شد ولی گیفت باز شده‌ای نرسید؛ پیوی همه‌ی ربات‌ها گشته شد"
    if s.get("gb_full"):
        return "error", err or GB_FULL_MSG
    if err and ("سقف" in err or "دونه برف" in err or "توکن" in err):
        return "skip", err
    return ("error" if err else "skip"), err or "گیفتی برای باز کردن نبود"


async def _gb_shop_flow(uid: int, client: TelegramClient, chat, bots: Dict[int, Any]) -> bool:
    """panel -> shop -> gift box -> «خرید 1» (claims the calendar days first when the token is missing).  -> True = bought"""
    res = await _gb_buy(uid, client, chat, bots)
    if res == "token":
        evt(uid, "GIFT", "no gift box token -> claiming the open calendar days")
        try:
            await _calendar_job(uid, client, chat)
        except (asyncio.CancelledError,) + tuple(DEAD_ERRORS):
            raise
        except PanelError as e:                                    # a calendar problem must not stop the gift box
            evt(uid, "GIFT", f"calendar: {e}", logging.WARNING)
        res = await _gb_buy(uid, client, chat, bots)
        if res == "token":
            raise GiftStop("توکن گیفت باکس نداری (درهای بازشده‌ی تقویم گرفته شد)")
    return res == "bought"


async def giftbox_check(uid: int, client: TelegramClient, full: bool = False) -> Tuple[str, str]:
    """Button «چک کردن پیوی میویی»: /start every Meowie bot and read each private chat. Boxes that still have the
    open button are opened; received gifts missing from the collection are added.  Nothing is bought."""
    bots = await gb_check_bots(uid, client)
    res = await asyncio.gather(*[_gb_check_bot(uid, client, b, full) for b in bots.values()], return_exceptions=True)
    opened: List[dict] = []
    added: List[dict] = []
    closed = failed = unknown = 0
    for r in res:
        if isinstance(r, BaseException):
            if isinstance(r, (asyncio.CancelledError,) + tuple(DEAD_ERRORS)):
                raise r
            failed += 1
            evt(uid, "GIFT", f"check: {type(r).__name__}: {r}", logging.WARNING)
        else:
            opened += r[0]
            added += r[1]
            closed += r[2]
            unknown += r[3]
    spawn(gb_fetch_emojis(uid, client), f"gift-emoji-{uid}")     # icons in the background

    def names(rows: List[dict]) -> str:
        txt = "، ".join(f"{r['box']} → {r['gift']}" for r in rows[:5])
        return txt + (f" و {len(rows) - 5} تای دیگر" if len(rows) > 5 else "")

    parts = []
    if opened:
        parts.append(f"{len(opened)} گیفت دریافت شد: {names(opened)}")
    if added:
        parts.append(f"{len(added)} گیفت جاافتاده به لیست اضافه شد: {names(added)}")
    if closed:
        parts.append(f"{closed} باکس دکمه‌دار باز نشد (دلیلش در لاگ)")
    if failed:
        parts.append(f"پیوی {failed} ربات خوانده نشد؛ دوباره چک کن")
    if unknown:
        parts.append(f"{unknown} پیام گیفت‌دار خوانده نشد (متنش در لاگ زنده است)")
    msg = " · ".join(parts)
    if closed or failed:
        return "error", msg
    if opened or added:
        return "done", msg
    if unknown:
        return "error", msg
    return "skip", f"چیز جدیدی در پیوی {len(bots)} ربات نبود؛ همه‌ی گیفت‌ها در لیست ثبت‌اند"


class GiftJob:
    def __init__(self, uids: List[int], mode: str = "buy", force: bool = False, full: bool = False):
        self.mode = mode
        self.force = force                  # ignore the remembered «not enough snow» and read the snow count again
        self.items = [{"uid": u, "name": ust(u).get("name") or str(u), "status": "queued", "msg": ""} for u in uids]
        self.done = False
        self.cancel = False
        self.full = full                    # check mode: read the whole history again

    def view(self) -> dict:
        return {"done": self.done, "items": self.items}


GIFT_JOB: List[Optional[GiftJob]] = [None]


async def run_giftbox(job: GiftJob) -> None:
    own_sem, shared = asyncio.Semaphore(GB_CHECK_PARALLEL if job.mode == "check" else GB_PARALLEL), asyncio.Semaphore(GB_SHARED_PARALLEL)

    async def one(it: dict) -> None:
        uid = it["uid"]
        async with (_NoLock() if is_owner(uid) else own_sem if (_own_group(uid) or job.mode == "check") else shared), \
                (_NoLock() if is_owner(uid) else MEM_GATE):    # main group: a few at a time · RAM decides the rest
            if job.cancel:
                it["status"], it["msg"] = "skip", "لغو شد"
                return
            client = ACCOUNTS.get(uid)
            if client is None:
                it["status"], it["msg"] = "error", "آفلاین"
                return
            it["status"] = "run"
            try:
                it["status"], it["msg"] = await (giftbox_check(uid, client, job.full) if job.mode == "check" else giftbox_one(uid, client, lambda text: it.__setitem__("msg", text), job.force))
            except asyncio.CancelledError:
                raise
            except DEAD_ERRORS:
                await handle_dead(uid)
                it["status"], it["msg"] = "error", "سشن باطل شده"
            except LevelLock as e:
                ust(uid)["need_level"] = e.level
                ust_save(uid)
                it["status"], it["msg"] = "skip", f"کریسمس میویی از سطح {e.level} باز میشه"
            except asyncio.TimeoutError:
                it["status"], it["msg"] = "error", "زمان تمام شد"
            except Exception as e:
                it["status"], it["msg"] = "error", f"{type(e).__name__}: {e}"[:200]
            note(uid, f"gift box{' check' if job.mode == 'check' else ''}: {it['msg']}")
            evt(uid, "GIFT", f"{it['status']}: {it['msg']}")

    try:
        await asyncio.gather(*[one(it) for it in sorted(job.items, key=lambda it: not is_owner(it["uid"]))])
    finally:
        job.done = True


def _etagged(request: web.Request, resp: web.Response) -> web.Response:
    tag = f'"{zlib.crc32(resp.body):08x}-{len(resp.body)}"'
    if request.headers.get("If-None-Match") == tag:
        return web.Response(status=304, headers={"ETag": tag})
    resp.headers["ETag"] = tag
    return resp


async def h_collection(request: web.Request) -> web.Response:
    rows = []
    for u in known_uids():
        s = ust(u)
        rows += [dict(r, uid=u, name=s.get("name") or str(u)) for r in s["gifts"]]
    rows.sort(key=lambda r: r.get("at") or 0, reverse=True)
    if role_of(request) != "owner":
        gb_icons_kick()
        ids: Dict[Any, int] = {}                    # the viewer never gets real Telegram ids, only opaque numbers
        keep = ("gift", "gift_id", "value", "box", "mine", "total", "emoji_id", "emoji_kind", "at", "name")
        rows = [dict({k: r.get(k) for k in keep}, uid=ids.setdefault(r.get("uid"), len(ids) + 1)) for r in rows]
        return _etagged(request, okz(gifts=rows, job=None, icons=""))
    job = GIFT_JOB[0]
    return _etagged(request, okz(gifts=rows, job=job.view() if job else None, icons=gb_icons_kick(),
                                 capped=sum(1 for u in known_uids() if float(ust(u).get("gb_cap_at") or 0) > 0)))


async def h_giftbox(request: web.Request) -> web.Response:
    d = await body(request)
    if GIFT_JOB[0] is not None and not GIFT_JOB[0].done:
        return fail("گرفتن گیفت باکس در حال اجراست")
    try:
        only = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("uid نامعتبر")
    uids = [u for u in known_uids() if u in ACCOUNTS and (not only or u == only)]
    if not uids:
        return fail("هیچ اکانت آنلاینی پیدا نشد")
    job = GIFT_JOB[0] = GiftJob(uids, "check" if str(d.get("mode") or "") == "check" else "buy", bool(d.get("force")),
                                  bool(d.get("full")))
    spawn(run_giftbox(job), "giftbox")
    return ok(total=len(uids))


async def h_giftbox_reset_cap(request: web.Request) -> web.Response:
    """Starts accounts that reached the purchase limit over (e.g. a new event) - one account or all."""
    d = await body(request)
    try:
        only = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("uid نامعتبر")
    n = 0
    for u in known_uids():
        st = ust(u)
        if (not only or u == only) and (float(st.get("gb_cap_at") or 0) > 0 or st.get("gb_pending")):
            st["gb_cap_at"], st["gb_pending"], st["cap_seen_at"] = 0.0, False, 0.0
            ust_save(u)
            wake(u, "panel")
            n += 1
    evt(0, "GIFT", f"علامت سقف خرید پاک شد ({n} اکانت)")
    return ok(reset=n)


async def h_giftbox_cancel(request: web.Request) -> web.Response:
    if GIFT_JOB[0] is not None:
        GIFT_JOB[0].cancel = True               # accounts already working finish their round
    return ok()
