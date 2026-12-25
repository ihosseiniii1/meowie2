

# --- «every account is a member of every garden group, but writes ONLY in its own» ---------------------------------
_GG_PEERS_LOADED = [False]


def _gg_peer(gid) -> Optional[int]:
    try:
        return utils.get_peer_id(PeerChannel(int(gid))) if gid else None
    except Exception:
        return None


def _gg_peer_owners() -> Dict[int, int]:
    """peer id of every known garden group -> uid of the account that owns it"""
    if not _GG_PEERS_LOADED[0]:
        _GG_PEERS_LOADED[0] = True
        try:
            for u in known_uids():
                ust(u)
        except Exception:
            pass
    out: Dict[int, int] = {}
    for u, st in list(_ST.items()):
        p = _gg_peer(st.get("g_gid"))
        if p is not None:
            out[p] = u
    return out


_GAME_ENT: Dict[int, Any] = {}   # uid -> resolved entity of the shared game group


def game_cid() -> Optional[int]:
    """Peer id of the group chosen with .activeALL (None = not set)."""
    raw = str(CONFIG.get("game_chat") or "")
    return int(raw) if re.fullmatch(r"-?\d+", raw) else None


async def game_ent(uid: int, client: TelegramClient):
    ent = _GAME_ENT.get(uid)
    if ent is None or _cid(ent) != game_cid():
        ent = _GAME_ENT[uid] = await resolve_chat(client, str(game_cid()))
    return ent


def _foreign_garden(uid: int, cid: int) -> bool:
    """True when `cid` is the garden group of ANOTHER account"""
    if cid == game_cid():
        return False
    o = _gg_peer_owners().get(cid)
    return o is not None and o != uid


def _main_cid(uid: int) -> Optional[int]:
    ent = _CHAT.get(uid)
    if ent is not None:
        c = _cid(ent)
        if c is not None:
            return c
    raw = str(ust(uid).get("chat") or "").strip()
    return int(raw) if re.fullmatch(r"-?\d+", raw) else None


def assert_may_send(uid: int, chat, scope: str = "any") -> None:
    """Hard guard in front of every send / click.  scope: «garden» = only the account's OWN garden group ·
    «main» = only the main group of the settings (never a garden group) · «any» = own garden group or main group.
    Anything else is refused (ForeignChatError) and logged."""
    cid = _cid(chat)
    if cid is None:
        return
    owners = _gg_peer_owners()
    own = _gg_peer(ust(uid).get("g_gid"))
    main = _main_cid(uid)
    is_garden = cid in owners
    if scope == "garden":
        ok_ = cid == own
    elif scope == "main":
        ok_ = (not is_garden) and (main is None or cid == main)
    else:
        ok_ = cid == own or ((not is_garden) and (main is None or cid == main))
    if scope == "game":
        ok_ = cid == game_cid()
    elif scope == "any" and cid == game_cid():
        ok_ = True
    if not ok_:
        evt(uid, "BLOCK", f"send to {cid} refused (scope={scope}, own={own}, main={main})", logging.WARNING)
        raise ForeignChatError(f"ارسال به چت {cid} مجاز نیست")


async def own_reply(m, sent_id: int) -> bool:
    """True only for the BOT's answer to OUR message `sent_id` (never somebody else's panel,
    never our own message, never a human who replied to us)."""
    if getattr(m, "out", False) or getattr(m, "reply_to_msg_id", None) != sent_id:
        return False
    sender = getattr(m, "sender", None)
    if sender is None:
        try:
            sender = await m.get_sender()
        except Exception:
            sender = None
    return True if sender is None else bool(getattr(sender, "bot", False))


PANEL_WAIT = 5.0                       # no answer / no edit for this long -> act again
PANEL_SENDS = (5.0, 10.0, 30.0)        # waits after the 1st, 2nd, 3rd typing of a command
_PANELS: Dict[tuple, int] = {}         # (uid, chat id, command) -> last panel message id


async def press_once(uid: int, client: TelegramClient, chat, msg, rc: Tuple[int, int], timeout: float = 10.0):
    """For purchases: EXACTLY one click, and return the moment the receipt is there (page edit or alert).
    -> (fresh_message, alert_text)"""
    assert_may_send(uid, chat)
    before = _sig(msg)

    async def same(m) -> bool:
        return getattr(m, "id", None) == msg.id

    w = Waiter(uid, same, _cid(chat))                  # registered BEFORE the click
    fresh, alert, answered_at = msg, "", 0.0
    click = asyncio.create_task(msg.click(rc[0], rc[1]))
    try:
        end = time.time() + timeout
        next_read = time.time() + 1.0
        while time.time() < end:
            got = await w.wait(0.1)
            m = None
            if got is not None:
                m = await _full(client, chat, got)
                w.reset()
            elif time.time() >= next_read:             # safety net for a missed edit event
                next_read = time.time() + 1.0
                m = await client.get_messages(chat, ids=msg.id)
            if m is not None and _sig(m) != before:
                fresh = m
                break
            if click.done() and not answered_at:
                err = click.exception()
                if isinstance(err, (FloodWaitError, *DEAD_ERRORS)):
                    raise err
                alert = (getattr(click.result(), "message", "") or "") if not err and click.result() else ""
                if alert:
                    answered_at = time.time()
            if answered_at and time.time() - answered_at >= 0.6:     # a moment for the edit that follows the alert
                break
        if click.done() and not click.exception() and click.result():
            alert = getattr(click.result(), "message", "") or alert
    finally:
        w.close()
        click.cancel()
    return fresh, alert


def _is_main_view(msg, cmd: str) -> bool:
    keys = ("کاشتن", "فروشگاه بذر") if cmd == CONFIG["garden_text"] else ("تقویم", "فروشگاه")
    return all(find_button(msg, k) is not None for k in keys)


def _back_button(msg) -> Optional[Tuple[int, int]]:
    btns = [(i, j, squash(getattr(b, "text", ""))) for i, j, b in all_buttons(msg) if not getattr(b, "url", None)]
    for i, j, x in reversed(btns):
        if any(w in x for w in ("بازگشت", "برگشت", "🔙", "↩", "⬅")):
            return (i, j)
    if btns:                                           # the bot's back button is the last one
        i, j, x = btns[-1]
        if not re.search(r"\d", x) and not any(w in x for w in ("خرید", "همه", "پرتاب", "بستن", "❌", "✖")):
            return (i, j)
    return None


async def _reuse_panel(uid: int, client: TelegramClient, chat, key: tuple, cmd: str):
    """The old panel, brought back to a FRESH main page by clicks only. None = it is unusable -> type the command."""
    mid = _PANELS.get(key)
    if not mid:
        return None
    try:
        msg = await client.get_messages(chat, ids=mid)
        if msg is None or not getattr(msg, "buttons", None):
            return None

        async def click(m, rc):
            nxt, _ = await press_hard(uid, client, chat, m, rc, timeout=PANEL_WAIT, interval=2.5)
            return nxt if _sig(nxt) != _sig(m) else None

        if _is_main_view(msg, cmd):                    # main page is stale: step into a page and come back
            rc = find_button(msg, "فروشگاه بذر" if cmd == CONFIG["garden_text"] else "نبرد برفی")
            msg = await click(msg, rc) if rc else None
        for _ in range(3):
            if msg is None:
                return None
            if _is_main_view(msg, cmd):
                return msg
            rc = _back_button(msg)
            msg = await click(msg, rc) if rc else None
        return msg if msg is not None and _is_main_view(msg, cmd) else None
    except (asyncio.CancelledError, FloodWaitError, ForeignChatError, *DEAD_ERRORS):
        raise
    except Exception as e:
        evt(uid, "PANEL", f"reuse failed: {type(e).__name__}: {e}", logging.DEBUG)
        return None


async def open_panel(uid: int, client: TelegramClient, chat, cmd: Optional[str] = None, lock_exc=None):
    """Reuses the last panel of this account (clicks only); types the command only when there is none or it
    stayed unchanged for PANEL_WAIT seconds."""
    cmd = cmd or CONFIG["cmd_text"]
    lock_exc = lock_exc or LevelLock
    assert_may_send(uid, chat)
    key = (uid, _cid(chat), cmd)
    old = await _reuse_panel(uid, client, chat, key, cmd)
    if old is not None:
        snow_note(uid, _gb_text(old))
        return old
    _PANELS.pop(key, None)
    sids: List[int] = []

    async def pred(m) -> bool:
        sid = getattr(m, "reply_to_msg_id", None)
        if sid not in sids or m.id == sid or not await own_reply(m, sid):   # only the BOT's reply to OUR message
            return False
        if getattr(m, "reply_markup", None) or getattr(m, "buttons", None):
            return True
        txt0 = getattr(m, "raw_text", None) or m.text or ""
        return bool(parse_level_lock(txt0)) or parse_too_small(txt0) is not None

    async def poll():
        if not sids:
            return None
        async for m in client.iter_messages(chat, min_id=sids[0], limit=100):
            if await pred(m):
                return m
        return None

    w = Waiter(uid, pred, _cid(chat))
    m = None
    sent_at: Dict[int, float] = {}
    scale = min(4.0, max(1.0, 3.0 * lat_get("panel") / PANEL_WAIT))    # slow bot -> wait longer, do not re-type
    try:
        for n, wait in enumerate(PANEL_SENDS):
            sid = (await send_fix(uid, client, chat, cmd)).id
            sids.append(sid)
            sent_at[sid] = time.time()
            PERF["cmd_sent"] += 1
            if n:
                PERF["cmd_retyped"] += 1
            m = await w.wait(min(wait * scale, 60.0), poll, guard=1.2, poll_every=4.0)
            if m is not None:
                break
    finally:
        w.close()
    if m is None:
        raise PanelError(f"پنل «{cmd}» جواب نداد")
    t0 = sent_at.get(getattr(m, "reply_to_msg_id", None))
    if t0:
        lat_note("panel", time.time() - t0)
    if getattr(m, "buttons", None) or getattr(m, "reply_markup", None):
        _PANELS[key] = m.id
    m = await _full(client, chat, m)
    if getattr(m, "buttons", None):
        snow_note(uid, _gb_text(m))
        return m
    txt0 = getattr(m, "raw_text", None) or m.text or ""
    lvl = parse_level_lock(txt0)
    if lvl:
        raise lock_exc(lvl, cmd)
    small = parse_too_small(txt0)
    if small is not None:
        raise GroupTooSmall(small, cmd)
    raise PanelError(f"پنل «{cmd}» جواب نداد")
