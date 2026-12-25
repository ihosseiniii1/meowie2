# FISH («ماهی»): bot replies to our message -> next cast; «باید 28:19 صبر کنی» -> «استفاده از کرم BAIT» press and
# the moment the panel changed the next cast goes out at once (no worm / no button -> the old timer).
# A «ماهی» typed BY HAND (fish_tap) gets the exact same handling: worm + buttons + the loop continues.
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


async def fish_bait(uid: int, client: TelegramClient, chat, reply) -> bool:
    """«استفاده از کرم BAIT» on the «ماهی‌ها هنوز خوابن.. باید X صبر کنی» panel: the button is pressed AGAIN and
    AGAIN (every second — nothing extra is consumed by repeated presses) until the bot EDITED the panel
    (= the worm worked); then the next cast goes out at once.
    The whole loop: ماهی -> کرم -> پیام عوض شد -> دوباره ماهی -> دوباره کرم ...
    True = the panel changed (fish_at / fish_msg are already set); False = keep the normal schedule."""
    if not CONFIG.get("fish_bait"):
        return False
    rc = find_button(reply, "استفاده از کرم")          # matches «استفاده از کرم BAIT» too
    if rc is None:
        return False
    s = ust(uid)
    try:
        fresh, alert = await press_hard(uid, client, chat, reply, rc, stop_on_alert=False)
    except DEAD_ERRORS:
        raise
    except Exception as e:
        evt(uid, "FISH", f"bait: {type(e).__name__}: {e}", logging.WARNING)
        return False
    txt = flat(alert)[:120]
    if fresh is reply:                                  # no edit yet: a late edit after an alert is still possible
        await asyncio.sleep(1.2)
        try:
            m2 = await client.get_messages(chat, ids=reply.id)
        except DEAD_ERRORS:
            raise
        except Exception:
            m2 = None
        if m2 is not None and _sig(m2) != _sig(reply):
            fresh = m2
    if fresh is reply:                                  # never changed in 25s (e.g. «کرم نداری») -> normal timer
        s["fish_msg"] = "کرم BAIT: " + (txt or "پیام عوض نشد")
        evt(uid, "FISH", f"bait: no change {txt}", logging.WARNING)
        return False
    k2, _ = fish_parse(getattr(fresh, "raw_text", None) or "")   # the worm can land the catch on the SAME panel
    if k2 == "catch":
        s["fish_n"] += 1
        key = FISH_BUTTONS.get(CONFIG.get("fish_catch"))
        rc2 = find_button(fresh, key) if key else None
        if rc2:
            try:
                await press_hard(uid, client, chat, fresh, rc2, stop_on_alert=True)
            except DEAD_ERRORS:
                raise
            except Exception as e:                      # a failed button never breaks the fishing schedule
                evt(uid, "FISH", f"button: {type(e).__name__}: {e}", logging.WARNING)
    s["fish_msg"] = "کرم BAIT زده شد" + ("، ماهی گرفت" if k2 == "catch" else "")
    s["fish_at"] = time.time() + max(1, int(CONFIG.get("fish_after", 10)))   # the message changed -> «ماهی» again
    ust_save(uid)
    evt(uid, "FISH", f"bait ok{': ' + txt if txt else ''}", logging.DEBUG)
    return True


def _fish_pred(box: list):
    """The bot's answer to OUR «ماهی» (box[0] = the id of our cast, 0 = not sent yet)."""
    async def pred(m) -> bool:
        return bool(box[0]) and m.id != box[0] and await own_reply(m, box[0])
    return pred


def _fish_poll(client: TelegramClient, chat, box: list):
    async def poll():
        if not box[0]:
            return None
        async for m in client.iter_messages(chat, min_id=box[0], limit=20):
            if m.id != box[0] and await own_reply(m, box[0]):
                return m
        return None
    return poll


async def fish_handle(uid: int, client: TelegramClient, chat, reply, retry: int) -> None:
    """The bot's answer to a «ماهی» (the automatic cast or one typed BY HAND) -> next cast + worm / buttons."""
    s = ust(uid)
    kind, secs = fish_parse((getattr(reply, "raw_text", None) or "") if reply else "")
    if reply is None:
        s["fish_msg"] = "بات جواب نداد"
    elif kind == "nohook":
        s["fish_at"] = await fish_buy_hook(uid, client, chat, reply, retry)
    elif kind == "catch":
        s["fish_n"] += 1
        s["fish_at"] = time.time() + max(1, int(CONFIG.get("fish_after", 10)))
        s["fish_msg"] = "ماهی گرفت"
    elif await fish_bait(uid, client, chat, reply):     # «استفاده از کرم BAIT» was pressed and the panel changed
        pass                                            # -> fish_at is already set: «ماهی» goes out again at once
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


_FISH_MINE: Dict[int, Dict[int, float]] = {}   # uid -> «ماهی» casts the SCRIPT sent itself (msg id -> epoch)


def _fish_cids(uid: int) -> set:
    """Peer ids of the chats where a HAND-typed «ماهی» is taken seriously (this account's game chats)."""
    out = set()
    if game_cid() is not None:
        out.add(game_cid())
    c = _cid(_CHAT.get(uid))
    if c is not None:
        out.add(c)
    raw = str(ust(uid).get("chat") or "").strip()
    if re.fullmatch(r"-?\d+", raw):
        out.add(int(raw))
    p = _gg_peer(ust(uid).get("g_gid"))
    if p is not None:
        out.add(p)
    return out


def fish_tap(uid: int, m) -> None:
    """Hook on EVERY outgoing message: a «ماهی» typed BY HAND (even from another Telegram session of the same
    account, e.g. the phone) joins the automatic flow — the bot's answer is wormed and the loop continues."""
    try:
        if not CONFIG.get("fish_bait") or uid not in ACCOUNTS or m is None or not getattr(m, "out", False):
            return
        if squash(getattr(m, "raw_text", None) or "") != squash(CONFIG.get("fish_text") or "ماهی"):
            return
        mine = _FISH_MINE.get(uid)
        if mine and mine.pop(m.id, None) is not None:    # our own automatic cast -> fish_job is already on it
            return
        cid = getattr(m, "chat_id", None)
        if cid is not None and cid not in _fish_cids(uid):   # typed where the game of THIS account does not run
            return
        evt(uid, "FISH", "ماهی دستی: مثل کست خودکار بررسی می‌شود", logging.DEBUG)
        spawn(fish_manual(uid, m), "fish-manual")
    except Exception as e:
        try:
            evt(uid, "FISH", f"tap: {type(e).__name__}: {e}", logging.DEBUG)
        except Exception:
            pass


async def fish_manual(uid: int, mine) -> None:
    """A hand-typed «ماهی»: wait for the game bot's answer and treat it EXACTLY like the automatic one
    (worm + catch buttons), so the automated worm loop takes over from there."""
    client = ACCOUNTS.get(uid)
    if client is None:
        return
    try:
        chat = await mine.get_chat()
    except asyncio.CancelledError:
        raise
    except DEAD_ERRORS:
        raise
    except Exception:
        return
    box = [getattr(mine, "id", 0)]
    w = Waiter(uid, _fish_pred(box), _cid(chat))
    try:
        reply = await w.wait(30, _fish_poll(client, chat, box), guard=1.2, poll_every=4.0)
    finally:
        w.close()
    try:
        await fish_handle(uid, client, chat, reply, max(10, int(CONFIG.get("fish_retry") or 60)))
    except asyncio.CancelledError:
        raise
    except DEAD_ERRORS:
        raise
    except Exception as e:
        evt(uid, "FISH", f"manual: {type(e).__name__}: {e}", logging.WARNING)


async def fish_job(uid: int, client: TelegramClient) -> None:
    s = ust(uid)
    chat, scope = await fish_chat(uid, client)
    assert_may_send(uid, chat, scope)
    box = [0]
    retry = max(10, int(CONFIG.get("fish_retry") or 60))
    s["fish_at"] = time.time() + retry          # safety: never a tight loop, survives a restart
    w = Waiter(uid, _fish_pred(box), _cid(chat))
    try:
        sent = await send_fix(uid, client, chat, CONFIG.get("fish_text") or "ماهی")
        box[0] = sent.id
        mine = _FISH_MINE.setdefault(uid, {})   # the tap must never treat OUR OWN cast as a hand-typed one
        mine[sent.id] = time.time()
        if len(mine) > 40:
            _FISH_MINE[uid] = {k: v for k, v in sorted(mine.items(), key=lambda kv: kv[1])[-10:]}
        reply = await w.wait(30, _fish_poll(client, chat, box), guard=1.2, poll_every=4.0)
    finally:
        w.close()
    await fish_handle(uid, client, chat, reply, retry)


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
