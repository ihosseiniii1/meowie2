

# ===========================================================================
# JAIL   («زندان میویی» -> پرداخت جریمه -> پرداخت معمولی -> دکمه‌ی سبز)
# ===========================================================================
JAIL_CMD = "زندان میویی"
JAIL_RETRY = 60                 # payment failed -> the account stays paused this long, then works / tries again
JAIL: set = set()               # accounts that are in jail right now (all their jobs pause)


def is_jail_text(text: str) -> bool:
    t = squash(text)
    return ("توالانزندانیهستی" in t or "تاوقتیتویحبسی" in t
            or ("زندانمیویی" in t and "پیشیبدی" in t))


async def jail_watch(uid: int, client: TelegramClient, m) -> bool:
    """Called for every incoming message. True = it is a jail notice (nothing else should handle it)."""
    if not is_jail_text(getattr(m, "raw_text", None) or ""):
        return False
    if uid in JAIL:                     # the release itself is reading jail panels right now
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
    if uid in JAIL:
        return True
    JAIL.add(uid)
    note(uid, "در زندان · پرداخت جریمه")
    evt(uid, "JAIL", "jailed -> paying the fine")
    for w in tuple(WAIT.get(uid) or ()):        # whatever job was waiting stops now (no re-typing)
        if not w.fut.done():
            w.fut.set_exception(Jailed("jailed"))
    spawn(jail_release(uid, client, await m.get_chat()), f"jail-{uid}")
    return True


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


async def jail_pay(uid: int, client: TelegramClient, chat) -> bool:
    assert_may_send(uid, chat)
    async with plock(uid):
        msg = await _jail_open(uid, client, chat)
        if msg is None:
            return False
        for label in ("پرداخت جریمه", "پرداخت معمولی"):
            rc = find_button(msg, label)
            if rc is None:
                return False
            msg, _ = await press_once(uid, client, chat, msg, rc, timeout=15)
        rc = _green(msg)                        # ✔ (left button of the confirm panel)
        if rc is None or "مطمئن" not in squash(ptxt(msg)):
            return False
        msg, _ = await press_once(uid, client, chat, msg, rc, timeout=15)
        t = squash(ptxt(msg))
        return "باموفقیتپرداخت" in t or "آزادیکهبری" in t


async def jail_release(uid: int, client: TelegramClient, chat) -> None:
    paid = False
    try:
        await asyncio.sleep(1)                  # let the stopped job let go of its panel lock
        paid = await jail_pay(uid, client, chat)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(uid, "JAIL", f"{type(e).__name__}: {e}", logging.WARNING)
    try:
        if paid:
            evt(uid, "JAIL", "fine paid -> free")
            note(uid, "آزاد شد · جریمه پرداخت شد")
        else:
            evt(uid, "JAIL", f"fine NOT paid, next try after {JAIL_RETRY}s", logging.WARNING)
            await notify(uid, "⚠️ پرداخت جریمه‌ی زندان انجام نشد (موجودی را بررسی کن)؛ بعداً دوباره تلاش می‌کنم.")
            await asyncio.sleep(JAIL_RETRY)
    finally:
        JAIL.discard(uid)                       # if still jailed, the next command says so and we pay again
        s = ust(uid)
        now = time.time()
        for k in ("meow_at", "g_at", "fish_at"):
            s[k] = min(float(s.get(k) or 0), now + 3)
        ust_save(uid)
        wake(uid)
