# FISH («ماهی»): bot replies to our message -> next cast; «باید 28:19 صبر کنی» -> timer + extra.
FISH_BUTTONS = {"sell": "فروشماهی", "feed": "پیشیبخوره", "fridge": "یخچال"}


def fish_parse(text: str) -> Tuple[str, int]:
    """-> ("catch", 0) | ("wait", seconds) | ("nohook", 0) | ("unknown", 0)"""
    t = squash(text)
    if "قلاب" in t and "نداری" in t:
        return "nohook", 0
    if "گرفتی" in t:
        return "catch", 0
    if "صبرکن" in t or "خواب" in t:
        m = re.search(_TIMER, t)
        if m:
            return "wait", _secs(m)
        m = re.search(r"(\d+)ثانیه", t)
        if m:
            return "wait", int(m.group(1))
    return "unknown", 0


async def fish_chat(uid: int, client: TelegramClient):
    if game_cid() is not None:
        return await game_ent(uid, client), "game"
    where = CONFIG.get("fish_where")
    if where == "own" or (where != "main" and _own_group(uid)):
        return await garden_chat(uid, client), "garden"
    ent = await get_chat(uid, client)
    return ent, "main"


async def fish_buy_hook(uid: int, client: TelegramClient, chat, reply, retry: int) -> float:
    """«هنوز قلاب ماهیگیری نداری» -> one click on «خرید قلاب ماهیگیری».  -> time of the next cast"""
    s = ust(uid)
    s["fish_nohook"] += 1
    # still no hook after a purchase click (e.g. not enough points) -> slow down
    delay = retry if s["fish_nohook"] > 1 else max(1, int(CONFIG.get("fish_after", 10)))
    reply = await _full(client, chat, reply)
    rc = find_button(reply, "خرید قلاب")
    if not rc:
        s["fish_msg"] = "قلاب نداری، دکمه‌ی خرید پیدا نشد"
        return time.time() + retry
    try:
        _, alert = await press_once(uid, client, chat, reply, rc)
        s["fish_msg"] = "خرید قلاب زده شد"
        evt(uid, "FISH", f"buy hook: {flat(alert)[:120] or 'clicked'}")
    except DEAD_ERRORS:
        raise
    except Exception as e:
        s["fish_msg"] = "خرید قلاب ناموفق بود"
        evt(uid, "FISH", f"buy hook: {type(e).__name__}: {e}", logging.WARNING)
        return time.time() + retry
    return time.time() + delay


async def fish_job(uid: int, client: TelegramClient) -> None:
    s = ust(uid)
    chat, scope = await fish_chat(uid, client)
    assert_may_send(uid, chat, scope)
    sid = [0]

    async def pred(m) -> bool:
        return bool(sid[0]) and m.id != sid[0] and await own_reply(m, sid[0])

    async def poll():
        async for m in client.iter_messages(chat, min_id=sid[0], limit=20):
            if await pred(m):
                return m
        return None

    retry = max(10, int(CONFIG.get("fish_retry") or 60))
    s["fish_at"] = time.time() + retry          # safety: never a tight loop, survives a restart
    w = Waiter(uid, pred, _cid(chat))
    try:
        sent = await client.send_message(chat, CONFIG.get("fish_text") or "ماهی")
        sid[0] = sent.id
        reply = await w.wait(30, poll, guard=1.2, poll_every=4.0)
    finally:
        w.close()
    kind, secs = fish_parse((getattr(reply, "raw_text", None) or "") if reply else "")
    if reply is None:
        s["fish_msg"] = "بات جواب نداد"
    elif kind == "nohook":
        s["fish_at"] = await fish_buy_hook(uid, client, chat, reply, retry)
    elif kind == "catch":
        s["fish_n"] += 1
        s["fish_at"] = time.time() + max(1, int(CONFIG.get("fish_after", 10)))
        s["fish_msg"] = "ماهی گرفت"
    elif kind == "wait":
        s["fish_at"] = time.time() + secs + max(0, int(CONFIG.get("fish_extra", 2)))
        s["fish_msg"] = "ماهی‌ها خوابن"
    else:
        s["fish_msg"] = "جواب ناشناخته"
        evt(uid, "FISH", f"unknown reply: {flat(reply.raw_text or '')[:120]}", logging.WARNING)
    if reply is not None and kind != "nohook":
        s["fish_nohook"] = 0
    ust_save(uid)
    key = FISH_BUTTONS.get(CONFIG.get("fish_catch"))
    if kind == "catch" and key:
        rc = find_button(reply, key)
        if rc:
            try:
                await press_hard(uid, client, chat, reply, rc, stop_on_alert=True)
            except DEAD_ERRORS:
                raise
            except Exception as e:              # a failed button never breaks the fishing schedule
                evt(uid, "FISH", f"button: {type(e).__name__}: {e}", logging.WARNING)


async def fish_loop(uid: int) -> None:
    s = ust(uid)
    while s["running"] and uid in ACCOUNTS:
        if not (CONFIG.get("fish_enabled") and s["fish_on"]):
            await sleep_until(uid, "fish", time.time() + 30)
            continue
        if time.time() >= s["fish_at"]:
            client = ACCOUNTS.get(uid)
            try:
                await _safe(uid, "fish_at", "ماهی", fish_job, client)
            except DEAD_ERRORS:
                await handle_dead(uid)
                return
            if s["fish_at"] <= time.time():
                s["fish_at"] = time.time() + 20
        await sleep_until(uid, "fish", s["fish_at"])
