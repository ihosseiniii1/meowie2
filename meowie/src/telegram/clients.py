

# ===========================================================================
# SESSIONS & CLIENTS
# ===========================================================================
def user_session_file(uid: int) -> Path:
    p = USERS_DIR / str(uid)
    p.mkdir(parents=True, exist_ok=True)
    return p / "session.txt"


def save_user_session(uid: int, client: TelegramClient) -> None:
    try:
        p = user_session_file(uid)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(StringSession.save(client.session), encoding="utf-8")
        os.replace(tmp, p)
    except Exception as e:
        log.error(f"save_session({uid}): {e}")


def load_user_session(uid: int) -> str:
    p = user_session_file(uid)
    try:
        return p.read_text(encoding="utf-8").strip() if p.exists() else ""
    except Exception:
        return ""


def drop_user_session(uid: int) -> None:
    try:
        user_session_file(uid).unlink(missing_ok=True)
    except Exception:
        pass


def quarantine_user_session(uid: int) -> None:
    """Telegram rejected it: set it aside instead of deleting the only copy"""
    try:
        p = user_session_file(uid)
        os.replace(p, p.with_name(f"session.dead-{int(time.time())}.txt"))
    except Exception as e:
        log.error(f"quarantine_session({uid}): {e}")


def list_stored_users() -> List[int]:
    return sorted(int(p.name) for p in USERS_DIR.iterdir() if p.is_dir() and p.name.isdigit())


class Runtime:
    def __init__(self):
        self.stop_evt: Optional[asyncio.Event] = None
        self.watchdog: Optional[asyncio.Task] = None
        self.flusher: Optional[asyncio.Task] = None
        self.garden: Optional[asyncio.Task] = None


RT = Runtime()
_GARDEN_EVT: Optional[asyncio.Event] = None   # wakes the global garden coordinator
ACCOUNTS: Dict[int, TelegramClient] = {}     # logged-in user clients
WORKERS: Dict[int, asyncio.Task] = {}        # automation task per account
_CHAT: Dict[int, Any] = {}                   # resolved target group entity per account
_WARNED: Dict[Tuple[int, str], float] = {}
WAIT: Dict[int, List["Waiter"]] = {}         # live waiters per account (fed by the event listener)
INBOX: Dict[int, collections.deque] = {}     # آخرین پیام‌های رسیده‌ی هر اکانت: جوابِ دیرِ بات گم نمی‌شود
WAKE: Dict[int, Dict[str, asyncio.Event]] = {}
PLOCKS: Dict[int, asyncio.Lock] = {}         # one panel flow at a time per account
ULOCKS: Dict[int, asyncio.Lock] = {}         # control-bot actions of one user are serialized
_FAILS: Dict[Tuple[int, str], int] = {}      # consecutive failures per (user, job) -> back-off
_TASKS: set = set()                          # strong refs so background tasks are never garbage-collected


def ulock(uid: int) -> asyncio.Lock:
    lk = ULOCKS.get(uid)
    if lk is None:
        lk = ULOCKS[uid] = asyncio.Lock()
    return lk


def forget_runtime(uid: int) -> None:
    """Drop every per-account runtime object (logout / dead session) so nothing leaks."""
    for d in (WAIT, WAKE, PLOCKS, INBOX):
        d.pop(uid, None)
    for d in (_WARNED, _FAILS):
        for k in [k for k in d if k[0] == uid]:
            d.pop(k, None)


def plock(uid: int) -> asyncio.Lock:
    lk = PLOCKS.get(uid)
    if lk is None:
        lk = PLOCKS[uid] = asyncio.Lock()
    return lk


def _ev(uid: int, name: str) -> asyncio.Event:
    d = WAKE.setdefault(uid, {})
    e = d.get(name)
    if e is None:
        e = d[name] = asyncio.Event()
    return e


def garden_evt() -> asyncio.Event:
    global _GARDEN_EVT
    if _GARDEN_EVT is None:
        _GARDEN_EVT = asyncio.Event()
    return _GARDEN_EVT


def wake(uid: int, *names: str) -> None:
    for n in (names or ("meow", "panel", "garden", "fish", "bank")):
        _ev(uid, n).set()
        if n == "garden":
            garden_evt().set()


async def sleep_until(uid: int, name: str, ts: float, cap: float = 30.0) -> None:
    """Sleep until `ts` (max `cap`), but wake up at once if wake() is called."""
    e = _ev(uid, name)
    delay = min(max(0.05, ts - time.time()), cap)
    try:
        await asyncio.wait_for(e.wait(), delay)
    except asyncio.TimeoutError:
        pass
    e.clear()


INBOX_TTL = 120.0            # a remembered message stays useful for this long
INBOX_RESCAN = 0.5           # a waiting waiter re-checks the inbox at most this often (the scan is incremental = cheap)
_INBOX_SEQ = itertools.count(1)


def _mkey(m) -> tuple:
    """Cheap identity of a message CONTENT. An EDIT of the same message id is a NEW message for the waiters,
    so the key is (id, text, button labels) — raw, no squash (the expensive matching is the pred's job)."""
    try:
        txt = getattr(m, "raw_text", None) or getattr(m, "text", None) or ""
        btns = tuple(getattr(b, "text", "") or "" for row in (getattr(m, "buttons", None) or ()) for b in row)
        return (getattr(m, "id", None), txt, btns)
    except Exception:
        return (getattr(m, "id", None),)


def inbox_put(uid: int, m, cid: Optional[int]) -> None:
    """Remember the latest version of EVERY incoming message (an EDIT replaces the old entry).
    An answer that lands while nobody is waiting is kept here, so a waiter that starts later finds it
    at once (PERF inbox_saved) instead of the flow clicking / typing the same thing again."""
    try:
        if getattr(m, "out", False):
            return
        mid = getattr(m, "id", None)
        if mid is None:
            return
        d = INBOX.setdefault(uid, collections.deque(maxlen=30))
        now = time.time()
        for old in list(d):                    # same chat + message id -> only the FRESHEST edit is kept
            if old[1] == cid and old[2] == mid:
                d.remove(old)
        d.append((now, cid, mid, m, next(_INBOX_SEQ)))
        while d and now - d[0][0] > INBOX_TTL:
            d.popleft()
    except Exception:
        pass


async def inbox_scan(uid: int, pred, cid: Optional[int] = None, since: float = 0.0,
                     upto: int = 0, seen: Optional[set] = None):
    """Newest-first through the remembered messages that arrived after `since` (the serial `upto` and the
    already-consumed message ids `seen` are skipped).  -> (message, newest_serial_examined)"""
    d = INBOX.get(uid)
    if not d:
        return None, upto
    top, seen = upto, (seen or set())
    for ts, ecid, mid, m, sn in reversed(d):
        if sn <= top or ts < since or _mkey(m) in seen:
            continue
        top = sn
        if cid is not None and ecid is not None and cid != ecid:
            continue
        try:
            if await pred(m):
                return m, sn
        except Exception as e:
            evt(uid, "INBOX", f"pred {type(e).__name__}: {e}", logging.DEBUG)
    return None, top


def _cid(chat) -> Optional[int]:
    try:
        return utils.get_peer_id(chat)
    except Exception:
        return None


# ===========================================================================
# SEND + AUTO-UNBLOCK   (بلاک هیچ‌وقت جریان کار را نمی‌ stop کند)
# ===========================================================================
_UNBLOCK_AT: Dict[Tuple[int, int], float] = {}       # (uid, peer id) -> epoch of the last auto unblock


async def _unblock_peer(uid: int, client: TelegramClient, chat) -> bool:
    """Takes the peer out of the account's Telegram block list (max one attempt / 45s per peer).
    True = unblocked, the same send may be retried at once."""
    try:
        from telethon.tl.functions.contacts import UnblockRequest
    except ImportError:
        return False
    pid = _cid(chat) or 0
    now = time.time()
    if now - _UNBLOCK_AT.get((uid, pid), 0) < 45:
        return False
    _UNBLOCK_AT[(uid, pid)] = now
    try:
        await client(UnblockRequest(chat))
        PERF["unblocked"] += 1
        evt(uid, "UNBLOCK", f"peer {pid} از بلاک خارج شد (خودکار)")
        return True
    except Exception as e:
        evt(uid, "UNBLOCK", f"unblock {pid}: {type(e).__name__}: {e}", logging.DEBUG)
        return False


async def send_fix(uid: int, client: TelegramClient, chat, text: str, **kw):
    """send_message that never stops on a block: Telegram says USER_IS_BLOCKED -> the account takes
    the peer out of its block list automatically (silent, nothing in the panel) and sends the same
    message once more. If the OTHER side blocked this account, Telegram cannot be forced — the
    error is logged clearly and re-raised (the normal job back-off handles it)."""
    try:
        return await client.send_message(chat, text, **kw)
    except asyncio.CancelledError:
        raise
    except tgerr.UserIsBlockedError:
        if await _unblock_peer(uid, client, chat):
            return await client.send_message(chat, text, **kw)
        raise


async def auto_unblock_bots(uid: int, client: TelegramClient) -> None:
    """One quiet pass per boot: if this account has one of the game bots on ITS block list, take it
    off right away (so the game works before any error can happen). No panel UI — fully automatic."""
    try:
        from telethon.tl.functions.contacts import GetBlockedRequest, UnblockRequest
    except ImportError:
        return
    await asyncio.sleep(random.uniform(4.0, 20.0))          # spread over the boot, never a burst
    if ACCOUNTS.get(uid) is not client:
        return
    bots = [b.strip().lstrip("@") for b in str(CONFIG.get("garden_bots") or "").split(",") if b.strip()]
    if not bots:
        return
    try:
        res = await client(GetBlockedRequest(offset=0, limit=100))
        blocked = {utils.get_peer_id(u) for u in (getattr(res, "users", None) or [])}
    except asyncio.CancelledError:
        raise
    except Exception:
        return                                              # no list, no problem: send_fix fixes on demand
    for b in bots:
        if ACCOUNTS.get(uid) is not client:
            return
        try:
            ent = await client.get_entity(b)
        except Exception:
            continue
        if _cid(ent) in blocked:
            try:
                await client(UnblockRequest(ent))
                PERF["unblocked"] += 1
                evt(uid, "UNBLOCK", f"بات {b} از بلاک خارج شد")
            except Exception:
                pass
        await asyncio.sleep(0.4)


class Waiter:
    """Registered BEFORE the action (send / click) and resolved by the account's event listener the
    moment a matching message arrives -> zero idle time. `poll` is only a slow safety net.
    On top of the live events every waiter also checks the account's INBOX: an answer that arrived LATE
    (while nobody was waiting, or in the gap between two wait() calls) resolves the waiter AT ONCE, so a
    slow / confused bot never makes the flow click or type the same thing a second time."""
    __slots__ = ("uid", "pred", "cid", "fut", "born", "_upto", "_seen")

    def __init__(self, uid: int, pred, cid: Optional[int] = None):
        self.uid, self.pred, self.cid = uid, pred, cid
        self.fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self.born = time.time()               # only messages that arrive AFTER this moment count
        self._upto = 0                        # newest inbox serial already examined
        self._seen: set = set()               # message ids this waiter has already consumed
        WAIT.setdefault(uid, []).append(self)

    def reset(self) -> None:
        self.fut = asyncio.get_running_loop().create_future()

    def close(self) -> None:
        try:
            WAIT.get(self.uid, []).remove(self)
        except ValueError:
            pass

    async def _from_inbox(self):
        """The newest remembered message that arrived after this waiter was born and `pred` accepts."""
        m, sn = await inbox_scan(self.uid, self.pred, self.cid, self.born, self._upto, self._seen)
        if m is not None:
            self._upto = sn
            self._seen.add(_mkey(m))
            PERF["inbox_saved"] += 1
        return m

    async def _poll(self, poll):
        try:
            return await poll()
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            raise
        except Exception as e:                       # a failing safety-net must never break the job
            evt(self.uid, "POLL", f"{type(e).__name__}: {e}", logging.DEBUG)
            return None

    async def wait(self, timeout: float, poll=None, first_poll: bool = False, poll_every: float = 2.0,
                   guard: float = 0.0):
        """guard: instead of polling at once, wait `guard` s for the EVENT first and poll only if it did not come
        (a request right after every send was pure waste: the event answers in nearly every case)."""
        end = time.time() + timeout
        if poll is not None and first_poll:
            r = await self._poll(poll)
            if r is not None:
                return r
        first = True
        while True:
            left = end - time.time()
            if left <= 0:
                if poll is not None:                 # one LAST look before the caller types / clicks again
                    r = await self._poll(poll)
                    if r is not None:
                        PERF["cmd_late_saved"] += 1
                        return r
                return None
            r = await self._from_inbox()             # a late answer that landed in a gap resolves at once
            if r is not None:
                return r
            step = guard if (first and guard) else poll_every
            first = False
            try:
                got = await asyncio.wait_for(asyncio.shield(self.fut), min(step, left, INBOX_RESCAN))
                self._seen.add(_mkey(got))
                return got
            except asyncio.TimeoutError:
                if poll is not None:
                    r = await self._poll(poll)
                    if r is not None:
                        return r


_GAME_LAST = [0.0]             # when .activeALL / .stopALL was last handled
ACTIVATION_SECONDS = 10        # the activation message is deleted after this
_SP = "\u2800"                  # blank that Telegram does not trim
ACTIVATION_TEXT = "\n".join([
    "✨ **MEOWIE ACTIVATED** ✨",
    "",
    _SP * 4 + "🌟",
    _SP * 3 + "🎄🔴",
    _SP * 2 + "🎄🎁🎄",
    _SP * 1 + "🔵🎄🎄🟡",
    "🎄🎄🔔🎄🎄",
    _SP * 4 + "🪵",
    "",
    "🐟 ماهی  •  🐾 میو  •  🌱 باغچه میویی",
    "✅ همه‌ی اکانت‌ها در این گروه فعال شدند",
    "🍭 آبنبات‌ها به درخت گروه اصلی می‌رسند",
    "",
    "❄️ کریسمس مبارک ❄️",
    "",
    "-HobitSelf",
])


async def _activation_banner(client: TelegramClient, chat_id: int) -> None:
    try:
        sent = await send_fix(0, client, chat_id, ACTIVATION_TEXT)
        await asyncio.sleep(ACTIVATION_SECONDS)
        await sent.delete()
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(0, "ACTIVE", f"activation message: {type(e).__name__}: {e}", logging.WARNING)


def attach_account(uid: int, client: TelegramClient) -> None:
    """Hooks on the user's own account: (1) feeds the waiters, (2) '.active' / '.stop' in a group."""
    if getattr(client, "_mh_attached", False):
        return
    client._mh_attached = True

    async def _dispatch(event):
        try:
            if await jail_watch(uid, client, event.message):
                return
        except Exception as e:
            evt(uid, "JAIL", f"{type(e).__name__}: {e}", logging.WARNING)
        m = event.message
        cid = getattr(event, "chat_id", None)
        if cid is not None and _foreign_garden(uid, cid):   # member only: other accounts' garden groups never wake a waiter
            return
        inbox_put(uid, m, cid)                        # the answer is remembered even when nobody is waiting YET
        lst = WAIT.get(uid)
        if not lst:                                   # nobody is waiting -> nothing else to feed
            return
        for w in tuple(lst):
            if w.fut.done() or (w.cid is not None and cid is not None and w.cid != cid):
                continue
            try:
                if await w.pred(m) and not w.fut.done():
                    w.fut.set_result(m)
            except Exception as e:
                evt(uid, "WAIT", f"pred {type(e).__name__}: {e}", logging.DEBUG)

    async def _ctrl(event):
        if not event.is_group:
            return
        cmd = event.pattern_match.group(1).lower()
        if cmd == "active" and event.chat_id in _gg_peer_owners():   # a garden group can never become the main group
            evt(uid, "GGROUP", f".active ignored in garden group {event.chat_id}", logging.WARNING)
            return
        ent = None
        if cmd == "active":
            try:
                ent = await event.get_chat()
            except Exception:
                pass
            if ent is not None and is_garden_group(ent):     # not recorded yet, but the name says so
                evt(uid, "GGROUP", f".active ignored in garden group {event.chat_id}", logging.WARNING)
                return
        try:
            await event.delete()
        except Exception:
            pass
        s = ust(uid)
        if cmd == "stop":
            stop_worker(uid)
            evt(uid, "STOP", ".stop in group")
            await notify(uid, "⏹ اتوماسیون با `.stop` متوقف شد.")
            return
        new_chat = str(event.chat_id)
        switched = bool(s["chat"]) and s["chat"] != new_chat and bool(s["running"])
        s["chat"] = new_chat
        if ent is not None:
            _CHAT[uid] = ent
        else:
            _CHAT.pop(uid, None)
        s["running"] = True
        reset_backoff(uid)
        start_worker(uid)
        wake(uid)
        title = esc(getattr(ent, "title", "") or new_chat)
        evt(uid, "ACTIVE", f"group {new_chat}")
        await notify(uid, ("🔁 گروه عوض شد.\n" if switched else "🟢 با `.active` فعال شد.\n") + f"🎯 گروه: **{title}**")

    async def _game_ctrl(event):
        if not event.is_group:
            return
        sender = uid if event.out else event.sender_id
        if str(sender) != str(CONFIG.get("panel_owner_id") or ""):
            return
        cmd = event.pattern_match.group(1).lower()
        if event.out:
            try:
                await event.delete()
            except Exception:
                pass
        new = str(event.chat_id) if cmd == "activeall" else ""
        if str(CONFIG.get("game_chat") or "") == new and time.time() - _GAME_LAST[0] < 15:   # seen by another account
            return
        _GAME_LAST[0] = time.time()
        CONFIG["game_chat"] = new
        save_config()
        _GAME_ENT.clear()
        for u in list(ACCOUNTS):
            s = ust(u)
            s["meow_at"] = s["fish_at"] = s["g_at"] = 0.0
            wake(u)
        garden_evt().set()
        if new:
            spawn(_activation_banner(ACCOUNTS.get(int(CONFIG["panel_owner_id"])) or client, event.chat_id), "activation-banner")
        evt(uid, "ACTIVE", f"game group (all accounts) = {new or 'off'}")
        await notify(uid, "🎯 ماهی، میو و باغچه‌ی همه‌ی اکانت‌ها به این گروه رفت.\n🍭 آبنبات‌ها همچنان به گروه اصلی اهدا می‌شوند."
                     if new else "↩️ ماهی، میو و باغچه به تنظیمات قبلی برگشتند.")

    client.add_event_handler(_game_ctrl, events.NewMessage(pattern=r"(?i)^\s*\.(activeall|stopall)\s*$"))
    client.add_event_handler(_dispatch, events.NewMessage(incoming=True))
    client.add_event_handler(_dispatch, events.MessageEdited())
    client.add_event_handler(_ctrl, events.NewMessage(outgoing=True, pattern=r"(?i)^\s*\.(active|stop)\s*$"))

    async def _out_tap(event):
        fish_tap(uid, event.message)               # «ماهی» typed BY HAND -> the same worm handling as the automatic cast

    client.add_event_handler(_out_tap, events.NewMessage(outgoing=True))
