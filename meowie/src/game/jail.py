

# ===========================================================================
# JAIL   («زندان میویی» -> پرداخت جریمه -> پرداخت معمولی -> دکمه‌ی سبز)
# ===========================================================================
JAIL_CMD = "زندان میویی"
JAIL_TERM = 15 * 60             # length of a sentence when the notice does not say it («مدت حبس : 15:00»)
JAIL_BACKOFF = (3, 10, 30, 60, 120)     # pauses between two payment attempts of the same arrest
JAIL_NO_PANEL = 3               # «زندان میویی» showed no payment panel this many times in a row -> back to work
JAIL_STEP = 15.0                # a payment button is clicked again and again for this long until the page changes
JAIL_LOCK_WAIT = 10.0           # paying never waits longer than this for another job to leave the panel
JAIL_PANEL_REUSE = 45.0         # «حافظه‌ی پنل»: a payment panel this fresh is used again instead of typing the
                               # command again (the panel is short-lived data: points / fine are on it)
JAIL_RECALL_MAX = JAIL_TERM + 300   # a notice that arrived while the program was OFF is resumed at most this long
JAIL: set = set()               # accounts that are in jail right now (all their jobs pause)
_JAIL_NUDGE: Dict[int, asyncio.Event] = {}      # a new notice / a manual payment wakes the waiting release at once
_JAIL_PAID: set = set()                         # the success message was seen (e.g. paid by hand)
_JAIL_SEEN: Dict[int, collections.deque] = {}   # notices that already started / woke a release (edits don't count twice)


_JAIL_TASKS: Dict[int, asyncio.Task] = {}       # uid -> running release (so «stop» can cancel it)


def _jail_done(uid: int, task: "asyncio.Task") -> None:
    if _JAIL_TASKS.get(uid) is task:
        _JAIL_TASKS.pop(uid, None)
        JAIL.discard(uid)


def cancel_jail(uid: int) -> None:
    t = _JAIL_TASKS.get(uid)
    if t is not None and not t.done() and t is not asyncio.current_task():
        t.cancel()


def is_jail_text(text: str) -> bool:
    """An arrest notice, or the payment panel the bot shows for «زندان میویی» typed by hand."""
    t = squash(text)
    return ("توالانزندانیهستی" in t or "تاوقتیتویحبسی" in t
            or ("زندانمیویی" in t and "پیشیبدی" in t)
            or ("زندانمیویی" in t and "جریمهنقدی" in t and "روشپرداخت" in t))


def is_jail_paid_text(text: str) -> bool:
    t = squash(text)
    return "باموفقیتپرداخت" in t or "آزادیکهبری" in t


def jail_term(text: str) -> int:
    """'⏳ مدت حبس : 15:00' -> 900"""
    m = re.search(r"(?:مدتحبس|زمانباقی(?:مانده)?)\D{0,8}?" + _TIMER, squash(text))
    return _secs(m) if m else JAIL_TERM


async def jail_watch(uid: int, client: TelegramClient, m) -> bool:
    """Called for every incoming message. True = it is a jail notice (nothing else should handle it)."""
    text = getattr(m, "raw_text", None) or ""
    paid = uid in JAIL and is_jail_paid_text(text)
    if not paid and not is_jail_text(text):
        return False
    if getattr(m, "out", False) or not getattr(m, "reply_to_msg_id", None):
        return False
    sender = await m.get_sender()
    name = str(getattr(sender, "username", "") or "").lower()
    if not getattr(sender, "bot", False) or (name and not name.startswith("meowie")):
        return False
    mine = await m.get_reply_message()
    if mine is None or not getattr(mine, "out", False):     # somebody else's jail notice
        return False
    if paid:                            # the waiter of our own payment still needs this message -> not consumed
        _JAIL_PAID.add(uid)
        _JAIL_NUDGE.setdefault(uid, asyncio.Event()).set()
        return False
    key = (getattr(m, "chat_id", None), m.id)
    seen = _JAIL_SEEN.setdefault(uid, collections.deque(maxlen=50))
    if uid in JAIL:
        # the release reads its own jail panels: only a notice for something ELSE than its command wakes it
        if key not in seen and squash(getattr(mine, "raw_text", "") or "") != squash(JAIL_CMD):
            seen.append(key)
            _JAIL_NUDGE.setdefault(uid, asyncio.Event()).set()
        return False
    if key in seen:
        return True
    seen.append(key)
    JAIL.add(uid)
    _JAIL_PAID.discard(uid)
    _JAIL_NUDGE[uid] = asyncio.Event()
    note(uid, "در زندان · پرداخت جریمه")
    evt(uid, "JAIL", "jailed -> paying the fine")
    for w in tuple(WAIT.get(uid) or ()):        # whatever job was waiting stops now (no re-typing)
        if not w.fut.done():
            w.fut.set_exception(Jailed("jailed"))
    panel = await _full(client, await m.get_chat(), m)
    chat = await m.get_chat()
    t = _JAIL_TASKS[uid] = spawn(jail_release(uid, client, chat, panel, jail_term(text)), f"jail-{uid}")
    t.add_done_callback(functools.partial(_jail_done, uid))
    return True


async def jail_recall(uid: int, client: TelegramClient) -> None:
    """«حافظه‌ی پنل» بعد از ری‌استارت: a jail notice / payment panel that arrived while the program was OFF
    (a restored page in the disk memory) resumes the payment — as long as the sentence cannot be over yet.
    A LIVE notice is handled by jail_watch as before; this only catches the ones that «passed» unseen."""
    if uid in JAIL or uid not in ACCOUNTS:
        return

    def notice_page(m) -> bool:                # sync pred is fine for inbox_find
        return is_jail_text(ptxt(m))

    m, age = await inbox_find(uid, notice_page, max_age=JAIL_RECALL_MAX, client=client)
    if m is None:
        return
    try:
        mine = await m.get_reply_message()
    except Exception:
        return
    if mine is None or not getattr(mine, "out", False):     # not a reply to OUR command -> somebody else's jail
        return
    try:
        sender = await m.get_sender()
    except Exception:
        sender = None
    name = str(getattr(sender, "username", "") or "").lower()
    if sender is None or not getattr(sender, "bot", False) or (name and not name.startswith("meowie")):
        return
    text = ptxt(m)
    term = jail_term(text)
    if age >= term:                            # the sentence is (almost) over -> nothing to pay
        evt(uid, "JAIL", f"restored jail notice expired (age {int(age)}s >= term {term}s) -> ignored", logging.DEBUG)
        return
    s = ust(uid)                               # settled notices never come back:
    nt = time.time() - age
    if float(s.get("jail_paid_at") or 0) > nt:          # the fine was paid AFTER this notice arrived
        evt(uid, "JAIL", "restored jail notice is already settled (paid later) -> ignored", logging.DEBUG)
        return
    if float(s.get("jail_recall_at") or 0) > nt:        # this notice was already recalled once (no repeat)
        evt(uid, "JAIL", "restored jail notice was already recalled -> ignored", logging.DEBUG)
        return
    s["jail_recall_at"] = time.time()
    ust_save(uid)
    try:
        chat = await m.get_chat()
    except Exception:
        return
    seen = _JAIL_SEEN.setdefault(uid, collections.deque(maxlen=50))
    key = (getattr(m, "chat_id", None), m.id)
    if key not in seen:
        seen.append(key)
    JAIL.add(uid)
    _JAIL_PAID.discard(uid)
    _JAIL_NUDGE[uid] = asyncio.Event()
    PERF["jail_recall"] += 1
    note(uid, "در زندان · ادامه‌ی پرداخت بعد از ری‌استارت")
    evt(uid, "JAIL", f"restored jail notice recalled (age {int(age)}s) -> paying the fine")
    panel = await _full(client, chat, m)
    t = _JAIL_TASKS[uid] = spawn(jail_release(uid, client, chat, panel, max(60, term - age + 60)), f"jail-{uid}")
    t.add_done_callback(functools.partial(_jail_done, uid))


async def _jail_open(uid: int, client: TelegramClient, chat):
    """Types «زندان میویی» and returns the bot's panel that has «پرداخت جریمه» (None = no such panel)."""
    sid = [0]

    async def pred(m) -> bool:
        return (bool(sid[0]) and m.id != sid[0] and await own_reply(m, sid[0])
                and bool(getattr(m, "reply_markup", None) or getattr(m, "buttons", None)))

    async def poll():
        async for m in client.iter_messages(chat, min_id=sid[0], limit=20):
            if await pred(m):
                return m
        return None

    w = Waiter(uid, pred, _cid(chat))
    try:
        sid[0] = (await client.send_message(chat, JAIL_CMD)).id
        m = await w.wait(20, poll, guard=1.2, poll_every=4.0)
    finally:
        w.close()
    return None if m is None else await _full(client, chat, m)


def _jail_has_pay(msg) -> bool:
    return msg is not None and (find_button(msg, "پرداخت معمولی") or find_button(msg, "پرداخت جریمه")) is not None


async def _jail_steps(uid: int, client: TelegramClient, chat, msg) -> str:
    """One payment attempt on the panel `msg`. -> «paid» · «poor» (not enough points) · «nopanel» · «stuck»"""
    if not _jail_has_pay(msg):
        # «حافظه‌ی پنل»: the payment panel of the last attempt may still be live in the memory (the release
        # retries every few seconds) -> use it instead of typing «زندان میویی» again. It is re-fetched LIVE
        # and re-checked (points / fine are read from it), so a stale page is never acted on.
        msg = (await inbox_find(uid, _jail_has_pay, cid=_cid(chat), max_age=JAIL_PANEL_REUSE,
                                client=client, chat=chat))[0]
        if msg is not None:
            evt(uid, "JAIL", "payment panel reused from the panel memory (no re-type)", logging.DEBUG)
    if not _jail_has_pay(msg):
        msg = await _jail_open(uid, client, chat)
    if not _jail_has_pay(msg):
        return "nopanel"

    def stuck(step: str, alert: str) -> str:
        evt(uid, "JAIL", f"stuck at {step}: alert={alert!r} buttons={[b.text for _, _, b in all_buttons(msg)]} "
                         f"page={flat(ptxt(msg))[:200]}", logging.WARNING)
        return "stuck"

    async def click(rc):                                # the bot often ignores a click -> click until it answers
        return await press_hard(uid, client, chat, msg, rc, timeout=JAIL_STEP, interval=1.5)

    alert = ""
    rc = find_button(msg, "پرداخت جریمه")               # sometimes an extra first step; often the methods show at once
    if rc is not None and find_button(msg, "پرداخت معمولی") is None:
        msg, alert = await click(rc)
        msg = await garden_wait(client, chat, msg, lambda m: find_button(m, "پرداخت معمولی") is not None, 6.0, uid=uid)
    rc = find_button(msg, "پرداخت معمولی")              # pays with meow points (never the bank card)
    if rc is None:
        return stuck("method page", alert)
    t = squash(ptxt(msg))                               # the balance that counts is «میو پوینت هات», not «موجودی حساب»
    points = re.search(r"میوپوینتهات\D{0,6}?([\d,٬]+)", t)
    fine = re.search(r"جریمهنقدی\D{0,6}?([\d,٬]+)", t)
    if points:
        bal_set(uid, _num(points.group(1)))
        if fine and _num(points.group(1)) < _num(fine.group(1)):
            return "poor"

    def confirm_page(m) -> bool:                        # the buttons may arrive after the text
        return "مطمئن" in squash(ptxt(m)) and _green(m) is not None

    msg, alert = await click(rc)
    msg = await garden_wait(client, chat, msg, confirm_page, 6.0, uid=uid)
    if not confirm_page(msg):
        return stuck("«پرداخت معمولی»", alert)
    msg, alert = await click(_green(msg))               # ✔ (left button of the confirm panel)
    msg = await garden_wait(client, chat, msg, lambda m: is_jail_paid_text(ptxt(m)), 6.0, uid=uid)
    if is_jail_paid_text(ptxt(msg)) or is_jail_paid_text(alert):
        return "paid"
    return stuck("confirm", alert)


async def jail_pay(uid: int, client: TelegramClient, chat, panel=None) -> str:
    assert_may_send(uid, chat)
    lock, locked = plock(uid), False
    try:
        await asyncio.wait_for(lock.acquire(), JAIL_LOCK_WAIT)
        locked = True
    except asyncio.TimeoutError:                        # every other job is useless while jailed: pay anyway
        evt(uid, "JAIL", "panel busy -> paying without waiting", logging.WARNING)
    try:
        return await _jail_steps(uid, client, chat, panel)
    finally:
        if locked:
            lock.release()


async def _jail_chat(uid: int, client: TelegramClient, chat):
    """Where the fine is paid: the chat of the notice if this account may write there, else (the jail came from a
    manual command in some other chat) the main group, else the account's own garden group."""
    cid, own = _cid(chat), _gg_peer(ust(uid).get("g_gid"))
    main = _main_cid(uid)
    if cid is None or cid == own or (cid not in _gg_peer_owners() and (main is None or cid == main)):
        return chat
    if ust(uid).get("chat"):
        return await get_chat(uid, client)
    return await _gg_entity(client, int(ust(uid)["g_gid"]), ust(uid).get("g_link") or "") if own else chat


async def jail_release(uid: int, client: TelegramClient, chat, panel=None, term: int = JAIL_TERM) -> None:
    """Keeps paying until the account is free: paid, or the sentence is over."""
    end = time.time() + term + 5
    nudge = _JAIL_NUDGE.setdefault(uid, asyncio.Event())
    tries = nopanel = 0
    paid = told = False
    try:
        target = None
        while uid in ACCOUNTS and time.time() < end:
            nudge.clear()
            result = "stuck"
            try:
                if target is None:
                    target = await _jail_chat(uid, client, chat)
                    if _cid(target) != _cid(chat):
                        panel = None                    # never click in a chat this account must stay silent in
                result = await jail_pay(uid, client, target, panel)
            except asyncio.CancelledError:
                raise
            except FloodWaitError as e:
                wait = int(getattr(e, "seconds", 60) or 60) + 1
                evt(uid, "JAIL", f"FloodWait {wait}s", logging.WARNING)
                await asyncio.sleep(min(wait, max(0.0, end - time.time())))
            except Exception as e:
                evt(uid, "JAIL", f"{type(e).__name__}: {e}", logging.WARNING)
            panel = None                                # the next attempt types the command again
            if result == "paid" or uid in _JAIL_PAID:
                paid = True
                break
            nopanel = nopanel + 1 if result == "nopanel" else 0
            if nopanel >= JAIL_NO_PANEL:
                evt(uid, "JAIL", "no payment panel -> back to work (a new notice starts paying again)", logging.WARNING)
                break
            tries += 1
            pause = end - time.time() if result == "poor" else JAIL_BACKOFF[min(tries, len(JAIL_BACKOFF)) - 1]
            pause = max(0.0, min(pause, end - time.time()))
            evt(uid, "JAIL", f"fine NOT paid ({result}), next try in {int(pause)}s", logging.WARNING)
            note(uid, "در زندان · تلاش دوباره برای پرداخت")
            if not told and (result == "poor" or tries >= 3):
                told = True
                why = "میو پوینت کافی نیست" if result == "poor" else "دکمه‌ها جواب نمی‌دهند"
                await notify(uid, f"⚠️ جریمه‌ی زندان هنوز پرداخت نشده ({why}). تا آزادی دوباره تلاش می‌کنم.")
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(nudge.wait(), pause)
            if uid in _JAIL_PAID:
                paid = True
                break
        if paid:
            evt(uid, "JAIL", "fine paid -> free")
            note(uid, "آزاد شد · جریمه پرداخت شد")
            ust(uid)["jail_paid_at"] = time.time()      # the notice is settled (also survives a restart)
            ust_save(uid)
        elif time.time() >= end:
            evt(uid, "JAIL", "sentence is over -> free")
            note(uid, "آزاد شد · مدت حبس تمام شد")
    finally:
        JAIL.discard(uid)                       # if still jailed, the next command says so and we pay again
        _JAIL_PAID.discard(uid)
        s = ust(uid)
        now = time.time()
        for k in ("meow_at", "g_at", "fish_at"):
            s[k] = min(float(s.get(k) or 0), now + 3)
        ust_save(uid)
        wake(uid)
