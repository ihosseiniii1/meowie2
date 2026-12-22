

# ===========================================================================
# JOIN ALL  (one invite link -> every account joins; already-members are skipped)
# ===========================================================================
_INV_HASH = re.compile(r"(?:(?:https?://)?(?:t|telegram)\.me/(?:\+|joinchat/)|tg://join\?invite=)([\w-]{8,})", re.I)
_INV_USER = re.compile(r"^(?:(?:https?://)?(?:t|telegram)\.me/|@)?([A-Za-z]\w{3,31})/?$", re.I)
JOIN_JOBS: Dict[str, "JoinJob"] = {}
JOIN_COOLDOWN = 60       # seconds a freshly joined account stays quiet before it starts meowing
_JOIN_FATAL = ("InviteHashExpiredError", "InviteHashInvalidError", "UsernameNotOccupiedError", "UsernameInvalidError")
_JOIN_ERR = {
    "InviteHashExpiredError": "لینک دعوت منقضی شده است",
    "InviteHashInvalidError": "لینک دعوت نامعتبر است",
    "UsernameNotOccupiedError": "چنین یوزرنیمی وجود ندارد",
    "UsernameInvalidError": "یوزرنیم نامعتبر است",
    "ChannelsTooMuchError": "این اکانت در تعداد زیادی گروه/کانال عضو است (سقف تلگرام)",
    "UserBannedInChannelError": "این اکانت در آن گروه بن شده است",
    "ChannelPrivateError": "گروه خصوصی است و دسترسی ندارد",
}


def parse_invite(raw: str) -> tuple:
    """لینک دعوت / یوزرنیم → ('hash', h) یا ('user', name)."""
    raw = (raw or "").strip()
    m = _INV_HASH.search(raw)
    if m:
        return "hash", m.group(1)
    m = _INV_USER.match(raw.split("?")[0])
    if m and m.group(1).lower() not in ("joinchat", "c", "addlist", "share"):
        return "user", m.group(1)
    raise ValueError("لینک دعوت نامعتبر است (مثل https://t.me/+xxxx یا @username)")


async def join_one(client: TelegramClient, kind: str, val: str) -> tuple:
    """→ (status, entity)   status: joined | already | pending (درخواست عضویت ارسال شد)"""
    if kind == "hash":
        res = await client(CheckChatInviteRequest(val))
        if isinstance(res, ChatInviteAlready):
            return "already", res.chat
        try:
            upd = await client(ImportChatInviteRequest(val))
        except tgerr.UserAlreadyParticipantError:
            return "already", None
        except tgerr.InviteRequestSentError:
            return "pending", None
        chats = getattr(upd, "chats", None) or []
        return "joined", (chats[0] if chats else None)
    ent = await client.get_entity(val)
    if not isinstance(ent, Channel):
        raise ValueError("این آدرس گروه یا کانال نیست")
    try:
        await client(GetParticipantRequest(ent, "me"))
        return "already", ent
    except tgerr.UserNotParticipantError:
        pass
    try:
        await client(JoinChannelRequest(ent))
    except tgerr.UserAlreadyParticipantError:
        return "already", ent
    except tgerr.InviteRequestSentError:
        return "pending", None
    return "joined", ent


async def join_fast(client: TelegramClient, kind: str, val: str) -> tuple:
    """Garden joins: ONE request (no CheckChatInvite first; an already-member answers UserAlreadyParticipant).
    -> (status, entity)  like join_one"""
    if kind != "hash":
        return await join_one(client, kind, val)
    try:
        upd = await client(ImportChatInviteRequest(val))
    except tgerr.UserAlreadyParticipantError:
        return "already", None
    except tgerr.InviteRequestSentError:
        return "pending", None
    chats = getattr(upd, "chats", None) or []
    return "joined", (chats[0] if chats else None)


def join_error(e: Exception) -> str:
    n = type(e).__name__
    if n in _JOIN_ERR:
        return _JOIN_ERR[n]
    if isinstance(e, FloodWaitError):
        return f"تلگرام گفت {getattr(e, 'seconds', '?')} ثانیه صبر کن"
    return import_error(e)


class JoinJob:
    def __init__(self, link: str, kind: str, val: str, set_chat_after: bool, autostart: bool, uids: List[int]):
        self.id = secrets.token_urlsafe(8)
        self.link = link
        self.kind, self.val = kind, val
        self.norm = f"https://t.me/+{val}" if kind == "hash" else f"@{val}"
        self.set_chat = set_chat_after
        self.autostart = autostart
        self.fatal = ""
        self.done = False
        self.created = time.time()
        self.items = [{"uid": u, "name": ust(u).get("name") or "", "status": "queued", "msg": ""} for u in uids]

    def view(self) -> dict:
        c = collections.Counter(i["status"] for i in self.items)
        return {"id": self.id, "done": self.done, "link": self.link,
                "counts": {"total": len(self.items), "joined": c["joined"], "already": c["already"],
                           "pending": c["pending"], "error": c["error"], "left": c["queued"] + c["checking"]},
                "items": self.items}


async def run_join(job: JoinJob) -> None:
    sem = asyncio.Semaphore(2)               # آرام جوین می‌شوند تا FloodWait نخورند

    async def one(it: dict) -> None:
        async with sem:
            uid = it["uid"]
            if job.fatal:
                it["status"], it["msg"] = "error", job.fatal
                return
            it["status"] = "checking"
            client = ACCOUNTS.get(uid)
            if client is None:
                it["status"], it["msg"] = "error", "این اکانت آنلاین نیست"
                return
            try:
                for attempt in (0, 1):
                    try:
                        st, ent = await asyncio.wait_for(join_one(client, job.kind, job.val), 60)
                        break
                    except FloodWaitError as e:
                        sec = int(getattr(e, "seconds", 30) or 30)
                        if attempt == 0 and sec <= 90:
                            it["msg"] = f"FloodWait {sec}s — صبر می‌کنم…"
                            await asyncio.sleep(sec + 1)
                            continue
                        raise
                it["status"], it["msg"] = st, ""
                if st == "pending":
                    it["msg"] = "درخواست عضویت ارسال شد؛ باید ادمین تأیید کند"
                if st == "joined":
                    evt(uid, "JOIN", job.norm)
                    t0 = time.time() + JOIN_COOLDOWN          # تازه جوین شده: ۱ دقیقه صبر، بعد میو / تقویم / نبرد برفی
                    js = ust(uid)
                    js["meow_at"] = js["cal_at"] = js["snow_at"] = t0
                    ust_save(uid)
                    evt(uid, "JOIN", f"waiting {JOIN_COOLDOWN}s before the first meow")
                if st in ("joined", "already") and job.set_chat:
                    try:
                        async with ulock(uid):
                            await set_chat(uid, job.norm)
                            if job.autostart:
                                do_start(uid)
                    except Exception as e:
                        it["msg"] = f"عضو است ولی تنظیم گروه نشد: {join_error(e)}"
                if st == "joined":
                    await asyncio.sleep(random.uniform(2.0, 4.0))
            except asyncio.CancelledError:
                raise
            except Exception as e:
                it["status"], it["msg"] = "error", join_error(e)
                if type(e).__name__ in _JOIN_FATAL:
                    job.fatal = it["msg"]
                evt(uid, "JOIN", f"{type(e).__name__}: {e}", logging.WARNING)

    try:
        await asyncio.gather(*[one(i) for i in job.items], return_exceptions=True)
    finally:
        job.done = True
        c = collections.Counter(i["status"] for i in job.items)
        evt(0, "JOIN", f"done: {c['joined']} joined, {c['already']} already, {c['pending']} pending, {c['error']} failed")


async def h_join(request: web.Request) -> web.Response:
    d = await body(request)
    link = str(d.get("link") or CONFIG.get("invite_link") or "").strip()
    if not link:
        return fail("لینک دعوت را وارد کن")
    try:
        kind, val = parse_invite(link)
    except ValueError as e:
        return fail(str(e))
    if any(not j.done for j in JOIN_JOBS.values()):
        return fail("یک جوین دیگر در حال انجام است؛ کمی صبر کن.")
    targets = [u for u in known_uids() if u in ACCOUNTS]
    if not targets:
        return fail("هیچ اکانت آنلاینی وجود ندارد")
    CONFIG["invite_link"] = link
    save_config()
    job = JoinJob(link, kind, val, bool(d.get("set_chat")), bool(d.get("start")), targets)
    JOIN_JOBS[job.id] = job
    spawn(run_join(job), f"join-{job.id}")
    return ok(**job.view())


async def h_join_get(request: web.Request) -> web.Response:
    job = JOIN_JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این جوین پیدا نشد (منقضی شده)", 404)
    return ok(**job.view())
