

# ===========================================================================
# MEOW   (میو -> "بعد از 3:30 میتونی دوباره میو میو کنی")
# ===========================================================================
def parse_meow_wait(text: str) -> Optional[int]:
    t = squash(text)
    m = re.search(r"بعداز\D{0,6}?" + _TIMER, t) or re.search(_TIMER, t)
    return _secs(m) if m else None


def parse_meow_points(text: str) -> Tuple[Optional[str], Optional[str]]:
    t = squash(text)
    g = re.search(r"([\d,٬]+)میوپوینتگرفتی", t)
    b = re.search(r"میوپوینتهات:?([\d,٬]+)", t)
    return (g.group(1) if g else None, b.group(1) if b else None)


async def probe_unlock(uid: int, client: TelegramClient, chat) -> None:
    """Is the Christmas panel open now? (types the command again)"""
    s = ust(uid)
    s["since_probe"] = 0
    try:
        async def _probe(u, c, ch):
            await open_panel(u, c, ch)
        await xmas_run(uid, client, _probe)
    except LevelLock as e:
        s["need_level"] = e.level
        ust_save(uid)
        return
    except PanelError:
        return
    except DEAD_ERRORS:
        return
    s["need_level"], s["cal_at"], s["snow_at"] = 0, 0.0, 0.0
    ust_save(uid)
    note(uid, "panel unlocked")
    wake(uid, "panel")
    evt(uid, "UNLOCK", "panel unlocked")
    await notify(uid, "🔓 پنل کریسمس میویی باز شد! تقویم و نبرد برفی شروع میشه.")


async def meow_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    scope = "main"                                      # «میو»: main group of the settings ...
    if game_cid() is not None:                          # ... unless .activeALL chose another group
        chat, scope = await game_ent(uid, client), "game"
    assert_may_send(uid, chat, scope)
    sid = [0]

    async def pred(m) -> bool:
        return bool(sid[0]) and m.id != sid[0] and await own_reply(m, sid[0])

    async def poll():
        async for m in client.iter_messages(chat, min_id=sid[0], limit=20):
            if await pred(m):
                return m
        return None

    w = Waiter(uid, pred, _cid(chat))
    try:
        sent = await send_fix(uid, client, chat, CONFIG["meow_text"])
        sid[0] = sent.id
        reply = await w.wait(30, poll, guard=1.2, poll_every=4.0)
    finally:
        w.close()
    if reply is None:
        raise PanelError("بات به «میو» جواب نداد")
    text = getattr(reply, "raw_text", None) or reply.text or ""
    wait = parse_meow_wait(text)
    got, bal = parse_meow_points(text)
    if got:
        s["meow_n"] += 1
    if bal:
        s["meow_bal"] = bal
        if _num(bal) is not None:
            s["bal"] = _num(bal)
    if wait is None:
        wait = 210                                  # 3:30 default if the timer is missing
        await warn_once(uid, "meowfmt", f"⚠️ تایمر میو خونده نشد، هر {wait} ثانیه تکرار می‌کنم:\n`{esc(flat(text))[:150]}`")
    s["meow_at"] = time.time() + wait + 1           # timer + 1 second
    note(uid, f"meow {'+' + got if got else '(cooldown)'} · next {wait + 1}s")
    evt(uid, "MEOW", f"+{got} bal {bal} next in {wait + 1}s", logging.DEBUG)
    up = parse_levelup(text)
    if up:
        s["level"] = up
        evt(uid, "LEVEL", f"level {up}")
        await notify(uid, f"✨ سطحت به **{up}** ارتقا پیدا کرد 🎉")
    if s["need_level"]:
        # Locked: we do NOT type «کریسمس میویی» to check. The level comes from the bot's own
        # «سطحت به N ارتقا پیدا کرد» message. The panel is only probed ONCE, right when a
        # level-up message reaches the level it is waiting for (or very rarely as a safety net).
        s["since_probe"] += 1
        reached = bool(up) and up >= s["need_level"]
        known_below = 0 < int(s.get("level") or 0) < int(s["need_level"])
        missed = s["since_probe"] >= PROBE_EVERY and not known_below      # never probe while we KNOW we are below
        ust_save(uid)
        if reached or missed:
            s["since_probe"] = 0
            ust_save(uid)
            spawn(probe_unlock(uid, client, chat), f"probe-{uid}")   # never blocks the next meow
    elif up:
        ust_save(uid)
    if up and up >= XMAS_MIN_LEVEL:
        wake(uid, "panel")                          # level 6 reached -> Christmas jobs may start
