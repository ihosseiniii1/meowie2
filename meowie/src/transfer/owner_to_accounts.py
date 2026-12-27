

# ===========================================================================
# TRANSFER FROM OWNER   («انتقال میویی 100k <آیدی عددی دریافت‌کننده>» -> دکمه‌ی سبز ✔ -> «با موفقیت انتقال یافت»)
# ===========================================================================
# The OWNER account (must be a logged-in panel account) types the command in ITS group once per receiver account
# (one after another), presses the green button and, if the bot answers «یکم به جیبت استراحت بده.. باید N ثانیه صبر کنی», waits N+1 seconds and asks again.
TRANSFER_JOBS: Dict[str, "TransferJob"] = {}
_AMOUNT_RE = re.compile(r"^\d+(?:\.\d+)?[kKmM]?$")


def parse_cooldown(text: str) -> Optional[int]:
    """'🐱 یکم به جیبت استراحت بده.. ⏳ باید 16 ثانیه صبر کنی' -> 16   (None = not a cooldown message)"""
    t = squash(text)
    if "صبر" not in t and "استراحت" not in t:
        return None
    m = re.search(r"باید(\d+)ثانیه", t)
    if m:
        return int(m.group(1))
    m = re.search(r"باید(\d+)دقیقه(?:و(\d+)ثانیه)?", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2) or 0)
    m = re.search(_TIMER, t)
    return _secs(m) if m else 5


_TR_OK = "باموفقیتانتقالیافت"                      # «... با موفقیت انتقال یافت»
_TR_BUSY = "وسطیهانتقال"                             # «الان وسط یه انتقال میویی هستی..»  (an older confirm panel is still open)
_TR_WORDS = ("مطمین", "انتقال", "استراحت", "صبر", "میوپوینت", "وسطیه", "تراکنش", "موجودی", "کافی")
_NOT_OURS = ("کانال", "عضوشو", "عضوشدن", "اطلاعرسانی")      # other bots in the group (e.g. «عضو شدن در کانال ماینی»)
TR_BOT: Dict[int, int] = {}                           # group id -> sender id of the MEOWIE bot (learned from its first transfer reply)


_ADMIN_CACHE: Dict[Tuple[int, int], Tuple[bool, float]] = {}      # (group id, sender id) -> (is admin, checked at)


async def _is_admin_bot(m, cid: Optional[int], sid: int) -> bool:
    """True only if `sid` is a BOT that is an ADMIN of the group (other bots / fake bots are ignored)."""
    key = (cid or 0, sid)
    rec = _ADMIN_CACHE.get(key)
    if rec and time.time() - rec[1] < (3600 if rec[0] else 60):
        return rec[0]
    ok_ = False
    try:
        client = m.client
        sender = await m.get_sender()
        if sender is not None and getattr(sender, "bot", False):
            try:
                perm = await client.get_permissions(m.chat_id, sender)
                ok_ = bool(getattr(perm, "is_admin", False))
            except DEAD_ERRORS:
                raise
            except Exception:
                from telethon.tl.types import ChannelParticipantsAdmins
                async for a in client.iter_participants(m.chat_id, filter=ChannelParticipantsAdmins()):
                    if a.id == sid:
                        ok_ = True
                        break
    except DEAD_ERRORS:
        raise
    except Exception as e:
        evt(0, "TRANSFER", f"admin check failed: {type(e).__name__}: {e}", logging.WARNING)
    _ADMIN_CACHE[key] = (ok_, time.time())
    return ok_


async def _meowie_msg(m, cid: Optional[int]) -> bool:
    """Is this message from the Meowie bot AND is that bot an admin of the group?
    (Other bots that also react to «انتقال میویی ...», or non-admin look-alike bots, are ignored.)"""
    sid = getattr(m, "sender_id", None)
    if not sid:
        return False
    known = TR_BOT.get(cid) if cid is not None else None
    if known:
        return sid == known
    t = squash(ptxt(m))
    if any(w in t for w in _NOT_OURS) or not any(w in t for w in _TR_WORDS):
        return False
    if not await _is_admin_bot(m, cid, sid):
        return False
    if cid is not None:
        TR_BOT[cid] = sid
    return True


_TR_CANCEL = "انتقالمیوییلغوشد"                   # «🐱 انتقال میویی لغو شد ❌»  (the bot gave up waiting for the green button)
_GREEN_MARK = "✔✅☑🟢🟩"
_RED_MARK = "❌✖✘🔴🟥⛔🚫"
_YES_WORDS = ("تایید", "تایید", "بله", "اره", "موافق")
_FAILISH = ("کافینیست", "نمیتونی", "خطا", "پیدانشد", "نامعتبر", "ثبتنام")


def _btn_list(msg) -> List[Tuple[int, int, str]]:
    return [(i, j, squash(getattr(b, "text", "") or "")) for i, j, b in all_buttons(msg) if not getattr(b, "url", None)]


def _is_red(t: str) -> bool:
    core = t.strip("❌✖✘🔴🟥⛔🚫")
    return (any(c in t for c in _RED_MARK) or "لغو" in t or "انصراف" in t or core in ("نه", "خیر"))


def _green(msg) -> Optional[Tuple[int, int]]:
    """The green ✔ confirm button.
    1) a button that is clearly green (✔ ✅ 🟢 … / «تایید»)  2) on a confirm panel the LEFT button (first of the
    first row) – that is where the green one always is.  The old text-only guess missed it too often."""
    cands = _btn_list(msg)
    if not cands:
        return None
    for i, j, t in cands:
        if any(c in t for c in _GREEN_MARK) and not _is_red(t):
            return (i, j)
    for i, j, t in cands:
        if any(w in t for w in _YES_WORDS) and not _is_red(t):
            return (i, j)
    txt = squash(ptxt(msg))
    if "مطمین" in txt or (len(cands) >= 2 and not any(w in txt for w in _FAILISH)):
        pool = [c for c in cands if not _is_red(c[2])] or cands
        i, j, _ = min(pool, key=lambda c: (c[0], c[1]))        # top-left = the green button
        return (i, j)
    return None


def _red(msg) -> Optional[Tuple[int, int]]:
    """The cancel button of a confirm panel."""
    cands = _btn_list(msg)
    for i, j, t in cands:
        if _is_red(t):
            return (i, j)
    return (cands[1][0], cands[1][1]) if len(cands) >= 2 else None


async def _tr_request(uid: int, client: TelegramClient, chat, text: str):
    """Send the transfer command; -> (sent_id, the MEOWIE bot's reply to it or None)."""
    sid = [0]
    cid = _cid(chat)

    async def pred(m) -> bool:
        return bool(sid[0]) and m.id != sid[0] and await own_reply(m, sid[0]) and await _meowie_msg(m, cid)

    async def poll():
        async for m in client.iter_messages(chat, min_id=sid[0], limit=20):
            if await pred(m):
                return m
        return None

    w = Waiter(uid, pred, cid)
    try:
        sent = await send_fix(uid, client, chat, text)
        sid[0] = sent.id
        reply = await w.wait(45, poll, first_poll=True)
    finally:
        w.close()
    return sent.id, (await _full(client, chat, reply) if reply is not None else None)


async def _tr_success_since(client: TelegramClient, chat, min_id: int, link_ids=None) -> Optional[str]:
    """Any bot message after `min_id` that says «با موفقیت انتقال یافت».
    `link_ids` (given while SEVERAL transfers run in the same group): the message must be a reply to one of these
    ids, otherwise another account's success message would be taken for ours."""
    async for m in client.iter_messages(chat, min_id=min_id, limit=40):
        if getattr(m, "out", False) or _TR_OK not in squash(ptxt(m)):
            continue
        if link_ids and getattr(m, "reply_to_msg_id", None) not in link_ids:
            continue
        return flat(ptxt(m))[:90]
    return None


async def tr_clear_pending(uid: int, client: TelegramClient, chat) -> int:
    """The bot says «الان وسط یه انتقال میویی هستی»: an earlier confirm panel is still open.
    Find it (a Meowie confirm panel that answers one of OUR commands) and press cancel. -> how many were closed."""
    cid, n = _cid(chat), 0
    async for m in client.iter_messages(chat, limit=40):
        if getattr(m, "out", False) or not all_buttons(m) or "مطمین" not in squash(ptxt(m)):
            continue
        if not await _meowie_msg(m, cid):
            continue
        rid = getattr(m, "reply_to_msg_id", None)
        if rid:
            try:
                src = await client.get_messages(chat, ids=rid)
            except DEAD_ERRORS:
                raise
            except Exception:
                src = None
            if src is not None and not getattr(src, "out", False):
                continue                                   # somebody else's confirm panel
        rc = _red(m)
        if rc is None:
            continue
        await press(uid, client, chat, m, rc, wait=4.0)
        n += 1
        evt(uid, "TRANSFER", "یک انتقال نیمه‌کاره‌ی قبلی لغو شد", logging.INFO)
        if n >= 3:
            break
    return n


TR_CONFIRM_SEC = 90.0        # keep pressing the green button at most this long (the bot cancels by itself after a while)
TR_CLICK_EVERY = CLICK_EVERY  # ... as often as every other button
_TR_INFLIGHT = [0]           # transfers running right now (several accounts may transfer in the same group)


def _cd_strict(text: str) -> Optional[int]:
    """Cooldown ONLY when a number is given ('باید 16 ثانیه صبر کنی') – used for alerts, where a bare «صبر کن» can
    simply mean «processing»."""
    t = squash(text)
    m = re.search(r"باید(\d+)ثانیه", t)
    if m:
        return int(m.group(1))
    m = re.search(r"باید(\d+)دقیقه(?:و(\d+)ثانیه)?", t)
    return int(m.group(1)) * 60 + int(m.group(2) or 0) if m else None


async def _tr_confirm(uid: int, client: TelegramClient, chat, reply, rc: Tuple[int, int], sent_id: int):
    """Press the green (left) button EVERY SECOND – a click never waits for the bot – until the bot confirms
    («با موفقیت انتقال یافت»).  Ends early on «انتقال میویی لغو شد ❌» (-> 'cancelled': nothing was sent, ask again)
    or on a cooldown message.  -> (result, wait_seconds, message)"""
    cid = _cid(chat)
    before = _sig(reply)
    ck = _Clicker(uid)
    cur = reply
    next_click, last_poll, settle_end = 0.0, 0.0, None
    t_end = time.time() + TR_CONFIRM_SEC

    def link():
        return (sent_id, reply.id) if _TR_INFLIGHT[0] > 1 else None

    async def pred(m) -> bool:
        if getattr(m, "out", False):
            return False
        if m.id == reply.id:
            return True
        if m.id > sent_id:
            sq = squash(ptxt(m))
            if _TR_OK in sq or _TR_CANCEL in sq:
                lk = link()
                if lk and getattr(m, "reply_to_msg_id", None) not in lk:
                    return False
                return await _meowie_msg(m, cid)
        return False

    w = Waiter(uid, pred, cid)
    try:
        while True:
            ck.check()
            now = time.time()
            txt = ptxt(cur)
            if _TR_OK in squash(txt + " " + ck.alert):
                return "ok", 0, (flat(txt) or flat(ck.alert))[:90]
            if _TR_CANCEL in squash(txt):
                return "cancelled", 0, flat(txt)[:90]
            if _sig(cur) != before:
                cd = parse_cooldown(txt)
                if cd is not None:
                    return "cooldown", cd, flat(txt)[:90]
            cd = _cd_strict(ck.alert)
            if cd is not None:
                return "cooldown", cd, flat(ck.alert)[:90]

            still_open = bool(all_buttons(cur))
            rc_now = _green(cur) if still_open else None
            if rc_now is not None and now >= next_click:
                ck.fire(cur, rc_now)                          # <- the 1-second press
                next_click = now + TR_CLICK_EVERY
            if still_open:
                settle_end = None
            else:                                             # buttons gone but no verdict yet: the bot may still be editing
                settle_end = settle_end or now + 10.0
                if now >= settle_end:
                    break
            if now >= t_end:
                break
            if now - last_poll >= 3.0:                        # slow safety net (missed edit events / separate message)
                last_poll = now
                found = await _tr_success_since(client, chat, sent_id, link())
                if found:
                    return "ok", 0, found
                try:
                    m = await client.get_messages(chat, ids=reply.id)
                    if m is not None:
                        cur = m
                except DEAD_ERRORS:
                    raise
                except Exception:
                    pass
                continue
            wait_for = (min(next_click, t_end) - time.time()) if still_open else 1.0
            got = await w.wait(max(0.05, min(wait_for, 1.0)))
            if got is not None:
                w.reset()
                if got.id == reply.id:
                    cur = await _full(client, chat, got)
                else:
                    sq2 = squash(ptxt(got))
                    if _TR_OK in sq2:
                        return "ok", 0, flat(ptxt(got))[:90]
                    if _TR_CANCEL in sq2:
                        return "cancelled", 0, flat(ptxt(got))[:90]
    finally:
        w.close()
        ck.close()
    found = await _tr_success_since(client, chat, sent_id, link())
    if found:
        return "ok", 0, found
    left = flat(ptxt(cur))[:90]
    if all_buttons(cur) or not left:
        return "unknown", 0, "تأیید انتقال از بات دریافت نشد - دستی چک کن"
    return "fail", 0, left


async def transfer_once(uid: int, client: TelegramClient, chat, cmd: str) -> Tuple[str, int, str]:
    """-> (result, wait_seconds, message)
    result: 'ok' (CONFIRMED by the bot) | 'cooldown' | 'busy' (older panel still open)
            | 'cancelled' (the bot said «انتقال میویی لغو شد» -> nothing was sent, safe to ask again)
            | 'fail' (safe to retry)
            | 'unknown' (clicked but the bot never confirmed - NOT retried, so nothing is sent twice)"""
    _TR_INFLIGHT[0] += 1
    try:
        return await _transfer_once(uid, client, chat, cmd)
    finally:
        _TR_INFLIGHT[0] -= 1


async def _transfer_once(uid: int, client: TelegramClient, chat, cmd: str) -> Tuple[str, int, str]:
    sent_id, reply = await _tr_request(uid, client, chat, cmd)
    if reply is None:
        return "fail", 0, "بات جواب نداد"
    txt = ptxt(reply)
    sq = squash(txt)
    if not all_buttons(reply) and _TR_BUSY not in sq and _TR_CANCEL not in sq and parse_cooldown(txt) is None:
        # the bot often adds the buttons a moment later by EDITING the message
        reply = await wait_buttons(uid, client, chat, reply, timeout=15.0 if "مطمین" in sq else 6.0)
        txt = ptxt(reply)
        sq = squash(txt)
    if _TR_OK in sq:
        return "ok", 0, flat(txt)[:90]
    if _TR_CANCEL in sq:
        return "cancelled", 0, flat(txt)[:90]
    if _TR_BUSY in sq:
        return "busy", 0, flat(txt)[:90]
    cd = parse_cooldown(txt)
    if cd is not None:
        return "cooldown", cd, flat(txt)[:90]
    rc = _green(reply) if all_buttons(reply) else None
    if rc is None:
        return "fail", 0, flat(txt)[:90]
    return await _tr_confirm(uid, client, chat, reply, rc, sent_id)


TR_MEM_FILE = DATA_DIR / "transfer_memory.json"      # the last job's failed accounts (so they are never forgotten)
TR_RETRY_ROUNDS = 3          # at the END of a job every remembered failure is tried again, this many rounds
TR_RETRY_PAUSE = 20          # seconds before each retry round (cooldowns / bot hiccups pass meanwhile)


class TransferJob:
    """owner (a panel account) -> every other account.  `items` = the RECEIVERS.
    Every item that ends in «error» is REMEMBERED (status + reason + how much is still missing) and, when it is safe
    to repeat (nothing may have been paid), tried again at the end of the job."""
    def __init__(self, owner: str, amount: str, times: int, uids: List[int]):
        self.id = secrets.token_urlsafe(8)
        self.owner, self.amount, self.times = owner, amount, times
        self.mode = "each"
        self.cancel = False
        self.done = False
        self.fatal = ""                 # e.g. the owner ran out of points -> nothing more can be sent
        self.retry_round = 0
        self.retry_rounds = 0
        self.created = time.time()
        self.items = [{"uid": u, "name": ust(u).get("name") or "", "status": "queued", "done": 0, "msg": "", "until": 0.0,
                       "safe": True, "tries": 0}
                      for u in uids]

    def memory(self) -> list:
        """the remembered failures: accounts that did not get everything (safe = may be repeated without double paying)"""
        out = []
        for it in self.items:
            if it["status"] == "error":
                out.append({"uid": it["uid"], "name": it["name"] or str(it["uid"]), "msg": it["msg"],
                            "left": max(0, int(it.get("need") or self.times) - int(it["done"])),
                            "tries": int(it.get("tries") or 0), "safe": bool(it.get("safe", True))})
        return out

    def view(self) -> dict:
        c = collections.Counter(i["status"] for i in self.items)
        return {"mode": self.mode, "id": self.id, "done": self.done, "cancelled": self.cancel, "owner": self.owner,
                "amount": self.amount, "times": self.times, "fatal": self.fatal,
                "retry": {"round": self.retry_round, "rounds": self.retry_rounds},
                "memory": self.memory(),
                "counts": {"total": len(self.items), "ok": c["done"], "error": c["error"], "skipped": c["skipped"],
                           "left": c["queued"] + c["running"] + c["waiting"]},
                "items": self.items}


def _tr_mem_save(job: "TransferJob") -> None:
    """Writes the failed accounts of the finished job to disk (data/transfer_memory.json)."""
    try:
        data = {"job": job.id, "mode": job.mode, "owner": job.owner, "at": int(time.time()), "fatal": job.fatal,
                "failed": job.memory()}
        tmp = TR_MEM_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, TR_MEM_FILE)
    except Exception as e:
        evt(0, "TRANSFER", f"memory save failed: {type(e).__name__}: {e}", logging.WARNING)


async def _tr_report(job: "TransferJob", owner_uid: int, title: str) -> None:
    try:
        c = collections.Counter(i["status"] for i in job.items)
        bad = job.memory()
        lines = "".join(f"\n❌ {esc(x['name'])} — {esc(x['msg'])[:80]}{'' if x['safe'] else ' (دستی چک کن)'}" for x in bad[:15])
        extra = f"\n⛔ {esc(job.fatal)}" if job.fatal else ""
        await notify(owner_uid, f"💸 {title} تمام شد: {c['done']} موفق · {len(bad)} ناموفق{extra}{lines}")
    except Exception:
        pass


async def _tr_sleep(job: TransferJob, secs: float) -> None:
    end = time.time() + secs
    while not job.cancel and time.time() < end:
        await asyncio.sleep(min(1.0, max(0.05, end - time.time())))


async def _serve_each(job: TransferJob, owner_uid: int, client: TelegramClient, chat, it: dict) -> bool:
    """Everything one account still needs in the «each» / «topup» modes (also used by the end-of-job retry; a retry
    only sends what is STILL missing).  -> False when the OWNER's session is dead (stop everything)."""
    uid = it["uid"]
    need = int(it.get("need") or job.times)
    amount = str(it.get("amount_s") or job.amount)
    cmd = f"{CONFIG['transfer_text']} {amount} {uid}"
    it["status"], it["safe"] = "running", True
    fails = colds = busy = canc = 0
    while it["done"] < need and not job.cancel and not job.fatal and it["status"] in ("running", "waiting"):
        try:
            async with plock(owner_uid):                # the lock is held only for the request itself
                it["status"] = "running"
                res, wait, msg = await transfer_once(owner_uid, client, chat, cmd)
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            it["status"], it["msg"] = "error", "سشن owner باطل شده"
            return False
        except FloodWaitError as e:
            res, wait, msg = "cooldown", int(getattr(e, "seconds", 30) or 30), "FloodWait تلگرام"
        except Exception as e:
            res, wait, msg = "fail", 0, f"{type(e).__name__}: {e}"
        if res == "ok":
            it["done"] += 1
            it["msg"] = f"{it['done']}/{need} منتقل شد (تأیید بات)"
            fails = colds = busy = 0
            amt = parse_amount(amount)
            if amt:
                bal_add(owner_uid, -amt)
                bal_add(uid, amt)
            evt(owner_uid, "TRANSFER", f"{amount} -> {uid} ({it['done']}/{need})")
            await _tr_sleep(job, 1.0)                  # let the bot close the transaction, then straight to the next
        elif res == "busy":
            busy += 1
            it["status"], it["msg"] = "waiting", "انتقال قبلی هنوز باز است؛ در حال بستن…"
            if busy > 8:
                it["status"], it["msg"] = "error", "بات می‌گوید انتقال قبلی باز است و بسته نشد"
                break
            try:
                async with plock(owner_uid):
                    closed = await tr_clear_pending(owner_uid, client, chat)
            except DEAD_ERRORS:
                it["status"], it["msg"] = "error", "سشن owner باطل شده"
                return False
            except Exception as e:
                evt(owner_uid, "TRANSFER", f"clear pending: {type(e).__name__}: {e}", logging.WARNING)
                closed = 0
            await _tr_sleep(job, 2 if closed else 6)   # nothing to close -> the old panel expires by itself
        elif res == "cancelled":                       # «انتقال میویی لغو شد ❌»: nothing was sent -> ask again
            canc += 1
            it["status"], it["msg"] = "waiting", f"بات انتقال را لغو کرد؛ دوباره می‌فرستم ({canc}/8)"
            if canc > 8:
                it["status"], it["msg"] = "error", "بات مدام «انتقال لغو شد» می‌دهد"
                break
            await _tr_sleep(job, 1.0)
        elif res == "unknown":                         # clicked but never confirmed: money MAY have moved -> never repeated
            it["status"], it["msg"], it["safe"] = "error", msg, False
            evt(owner_uid, "TRANSFER", f"unconfirmed -> {uid}: {msg}", logging.WARNING)
            await _tr_sleep(job, 3)
            break
        elif res == "cooldown":
            colds += 1
            if colds > 300:
                it["status"], it["msg"] = "error", "تایمر استراحت تمام نمی‌شود"
                break
            it["status"], it["until"] = "waiting", time.time() + wait + 1
            it["msg"] = f"صبر {wait + 1} ثانیه (استراحت owner)"
            await _tr_sleep(job, wait + 1)             # timer + 1 second, then ask again
        else:
            q = squash(msg)
            if "موجودی" in q and "کافی" in q:          # the owner is out of points: nothing else can be sent
                it["status"], it["msg"] = "error", "موجودی owner کافی نیست"
                job.fatal = "موجودی owner کافی نیست"
                break
            fails += 1
            it["msg"] = msg
            if fails >= 3:
                it["status"] = "error"
                evt(owner_uid, "TRANSFER", f"failed -> {uid}: {msg}", logging.WARNING)
                break
            await _tr_sleep(job, 3)
    if it["status"] in ("running", "waiting"):
        it["status"] = "done" if it["done"] >= need else "queued"
        if it["status"] == "done":
            it["msg"] = f"{it['done']}/{need} منتقل شد"
    return True


async def _tr_retry_pass(job: TransferJob, owner_uid: int, serve) -> bool:
    """The job's MEMORY: every account that failed (and is safe to repeat) is tried again at the very end – up to
    TR_RETRY_ROUNDS rounds, one account after the other.  -> False when the owner's session died."""
    job.retry_rounds = TR_RETRY_ROUNDS
    for rnd in range(1, TR_RETRY_ROUNDS + 1):
        if job.cancel or job.fatal:
            return True
        todo = [it for it in job.items if it["status"] == "error" and it.get("safe", True) and it["uid"] != owner_uid]
        if not todo:
            return True
        job.retry_round = rnd
        evt(owner_uid, "TRANSFER", f"retry round {rnd}/{TR_RETRY_ROUNDS}: {len(todo)} remembered account(s)")
        for it in todo:
            it["status"], it["msg"] = "waiting", f"در حافظه · تلاش مجدد {rnd}/{TR_RETRY_ROUNDS} بعد از چند ثانیه"
        await _tr_sleep(job, TR_RETRY_PAUSE)
        for it in todo:
            if job.cancel or job.fatal:
                break
            it["tries"] = int(it.get("tries") or 0) + 1
            if not await serve(it):
                return False
    return True


def _tr_finalize(job: TransferJob, owner_dead: bool) -> None:
    for it in job.items:
        if it["status"] in ("queued", "running", "waiting"):
            if job.cancel:
                it["status"], it["msg"] = "error", "لغو شد"
            elif owner_dead:
                it["status"], it["msg"] = "error", "سشن owner باطل شد"
            elif job.fatal:
                it["status"], it["msg"] = "error", job.fatal
            else:
                it["status"], it["msg"] = "error", it["msg"] or "انجام نشد"


async def run_transfer(job: TransferJob) -> None:
    """The OWNER account types «انتقال میویی <amount> <receiver id>» in ITS group for every other account – strictly ONE
    account after the other (the next starts the moment the previous is confirmed) – presses the green button, and
    on a cooldown waits N+1 seconds and asks again.  Failures are remembered and retried at the end."""
    owner_uid = int(job.owner)
    owner_dead = False
    try:
        client = ACCOUNTS.get(owner_uid)
        if client is None:
            for it in job.items:
                it["status"], it["msg"] = "error", "اکانت owner آنلاین نیست"
            return
        try:
            chat = await get_chat(owner_uid, client)
        except Exception as e:
            for it in job.items:
                it["status"], it["msg"] = "error", f"گروه owner پیدا نشد: {type(e).__name__}"
            return
        for it in job.items:
            if job.cancel or owner_dead or job.fatal:
                break
            if it["uid"] == owner_uid:
                it["status"], it["msg"] = "skipped", "خود owner است"
                continue
            if not await _serve_each(job, owner_uid, client, chat, it):
                owner_dead = True
        if not owner_dead:
            async def again(it: dict) -> bool:
                return await _serve_each(job, owner_uid, client, chat, it)
            owner_dead = not await _tr_retry_pass(job, owner_uid, again)
        _tr_finalize(job, owner_dead)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(owner_uid, "CRASH", f"transfer: {type(e).__name__}: {e}", logging.ERROR)
        _tr_finalize(job, owner_dead)
    finally:
        job.done = True
        _tr_mem_save(job)
        await _tr_report(job, owner_uid, "انتقال")
