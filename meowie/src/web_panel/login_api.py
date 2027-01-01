

# ===========================================================================
# LOGIN FLOWS  (phone / code / 2FA / QR)
# ===========================================================================
class Login:
    def __init__(self, client: TelegramClient, chat: str, autostart: bool):
        self.id = secrets.token_urlsafe(10)
        self.client = client
        self.stage = "init"            # phone-> code -> 2fa -> done | qr -> 2fa -> done | error
        self.phone = ""
        self.hash = ""
        self.qr = None
        self.qr_url = ""
        self.qr_img = ""
        self.error = ""
        self.warn = ""
        self.uid = 0
        self.name = ""
        self.chat = chat
        self.autostart = autostart
        self.task: Optional[asyncio.Task] = None
        self.created = time.time()
        self.finished = 0.0

    def view(self) -> dict:
        return {"id": self.id, "stage": self.stage, "phone": self.phone, "cc": phone_country(self.phone), "qr_img": self.qr_img,
                "qr_url": self.qr_url, "error": self.error, "warn": self.warn,
                "uid": self.uid, "name": self.name}


LOGINS: Dict[str, Login] = {}


def new_client(session: str = "") -> TelegramClient:
    api_id, api_hash = _api_creds()
    return TelegramClient(StringSession(session or None), api_id, api_hash, proxy=_proxy_tuple(),
                          device_model="Pixel 7 Pro", system_version="14", app_version="10.2.0",
                          lang_code="en", system_lang_code="en-US", **_CONN_KW)


async def _discard(lg: Login) -> None:
    if lg.task and not lg.task.done() and lg.task is not asyncio.current_task():
        lg.task.cancel()
    if lg.uid and ACCOUNTS.get(lg.uid) is lg.client:
        return                                       # اکانت فعال شده؛ کلاینت را نبند
    try:
        await lg.client.disconnect()
    except Exception:
        pass


async def reap_logins() -> None:
    while True:
        await asyncio.sleep(30)
        now = time.time()
        for k, lg in list(LOGINS.items()):
            if now - lg.created > LOGIN_TTL or (lg.finished and now - lg.finished > 120):
                LOGINS.pop(k, None)
                await _discard(lg)
        for k, j in list(JOBS.items()):
            if j.done and now - j.created > 3600:
                JOBS.pop(k, None)
        for k, j in list(JOIN_JOBS.items()):
            if j.done and now - j.created > 3600:
                JOIN_JOBS.pop(k, None)


def tg_error(e: Exception) -> str:
    if isinstance(e, PhoneNumberInvalidError):
        return "شماره تلفن نامعتبر است"
    if isinstance(e, FloodWaitError):
        return f"تلگرام گفت {getattr(e, 'seconds', '?')} ثانیه صبر کن"
    if "RECAPTCHA" in str(e).upper():
        return ("تلگرام برای ارسال کد «کپچا» خواست (RECAPTCHA) و این کلاینت نمی‌تواند حلش کند. "
                "راه‌حل‌ها: ۱) API_ID و API_HASH شخصی از my.telegram.org بگذار  ۲) ورود با تب QR  "
                "۳) سشن/tdata از اکانتی که قبلاً وارد شده  ۴) شماره‌ای که در تلگرام ثبت‌شده باشد. "
                "چند بار پشت هم تلاش نکن.")
    return f"{type(e).__name__}: {e}"


async def adopt_client(client: TelegramClient, me, chat: str = "", autostart: bool = False,
                       state: Optional[dict] = None) -> tuple:
    """کلاینت لاگین‌شده را به پنل اضافه می‌کند (+ بازگردانی وضعیت، گروه و شروع). → (uid, name, warn)"""
    uid = int(me.id)
    await _finish_login(uid, client)
    warn = ""
    chat = chat or str((state or {}).get("chat") or "")
    try:
        async with ulock(uid):
            if state:
                s = ust(uid)
                for k in DEFAULTS:
                    if k in state and k not in ("running", "chat", "name", "phone"):
                        s[k] = state[k]
                s.update(cap_seen_at=0.0, bait_at=0.0, candy_at=0.0, points_at=0.0,
                         bank_op="", bank_op_at=0.0, wd_at=0.0, wd_fail=0)        # a money job is never re-queued by a restore
                ust_save(uid)
            if chat:
                await set_chat(uid, chat)
            if autostart:
                if ust(uid)["chat"]:
                    do_start(uid)
                else:
                    warn = "اکانت اضافه شد؛ برای شروع اول گروه را تنظیم کن."
    except Exception as e:
        warn = f"اکانت اضافه شد ولی گروه تنظیم نشد: {e}" if chat else f"اکانت اضافه شد ولی: {e}"
    return uid, me.first_name or "", warn


async def complete(lg: Login) -> None:
    """سشن آماده است؛ اکانت را به ربات اضافه می‌کند و (اختیاری) گروه و شروع را اعمال می‌کند."""
    me = await lg.client.get_me()
    uid = int(me.id)
    if uid in ACCOUNTS or cl_elsewhere(uid):
        lg.stage, lg.error, lg.finished = "error", "این اکانت قبلاً اضافه شده است", time.time()
        try:
            await lg.client.disconnect()
        except Exception:
            pass
        return
    lg.uid, lg.name, lg.warn = await adopt_client(lg.client, me, lg.chat, lg.autostart)
    lg.stage, lg.finished = "done", time.time()


async def qr_task(lg: Login) -> None:
    deadline = time.time() + 300
    try:
        while True:
            left = deadline - time.time()
            if left <= 0:
                raise asyncio.TimeoutError
            try:
                await lg.qr.wait(timeout=min(25.0, left))
                break
            except asyncio.TimeoutError:
                if time.time() >= deadline:
                    raise
                await lg.qr.recreate()
                lg.qr_url = lg.qr.url
                lg.qr_img = qr_data_url(lg.qr.url)
    except SessionPasswordNeededError:
        lg.stage = "2fa"
        return
    except asyncio.TimeoutError:
        lg.stage, lg.error, lg.finished = "error", "QR منقضی شد. دوباره بساز.", time.time()
        return
    except asyncio.CancelledError:
        raise
    except Exception as e:
        lg.stage, lg.error, lg.finished = "error", tg_error(e), time.time()
        return
    try:
        await complete(lg)
    except Exception as e:
        lg.stage, lg.error, lg.finished = "error", tg_error(e), time.time()


def qr_data_url(url: str) -> str:
    import base64
    png = _render_qr_png(url)
    return ("data:image/png;base64," + base64.b64encode(png).decode()) if png else ""


def normalize_phone(raw: str) -> str:
    phone = re.sub(r"[^\d+]", "", raw or "")
    if not phone.startswith("+"):
        phone = ("+98" + phone[1:]) if phone.startswith("0") else ("+" + phone)
    return phone


async def h_phone_country(request: web.Request) -> web.Response:
    raw = str(request.query.get("n") or "")[:24]
    return ok(cc=phone_country(normalize_phone(raw)) if raw.strip() else None)


async def h_login_start(request: web.Request) -> web.Response:
    d = await body(request)
    mode = str(d.get("mode") or "phone")
    chat = str(d.get("chat") or "").strip()
    autostart = bool(d.get("autostart"))
    if len(LOGINS) >= 20:
        return fail("تعداد لاگین‌های در حال انجام زیاد است؛ چند دقیقه صبر کن.")
    try:
        lg = Login(new_client(), chat, autostart)
    except ValueError as e:
        return fail(str(e))
    try:
        await lg.client.connect()
        if mode == "qr":
            if not HAS_QRCODE:
                raise ValueError("برای QR باید qrcode و pillow نصب باشد")
            lg.qr = await lg.client.qr_login()
            lg.qr_url = lg.qr.url
            lg.qr_img = qr_data_url(lg.qr.url)
            lg.stage = "qr"
            lg.task = spawn(qr_task(lg), f"web-qr-{lg.id}")
        else:
            lg.phone = normalize_phone(str(d.get("phone") or ""))
            if len(re.sub(r"\D", "", lg.phone)) < 8:
                raise ValueError("شماره تلفن نامعتبر است")
            sent = await lg.client.send_code_request(lg.phone)
            lg.hash = sent.phone_code_hash
            lg.stage = "code"
    except Exception as e:
        await _discard(lg)
        return fail(str(e) if isinstance(e, ValueError) else tg_error(e))
    LOGINS[lg.id] = lg
    return ok(**lg.view())


def _get_login(request: web.Request) -> Login:
    lg = LOGINS.get(request.match_info["lid"])
    if lg is None:
        raise ValueError("این لاگین منقضی شده؛ از اول شروع کن")
    return lg


async def h_login_get(request: web.Request) -> web.Response:
    try:
        return ok(**_get_login(request).view())
    except ValueError as e:
        return fail(str(e), 404)


async def h_login_cancel(request: web.Request) -> web.Response:
    lg = LOGINS.pop(request.match_info["lid"], None)
    if lg:
        await _discard(lg)
    return ok()


async def h_login_code(request: web.Request) -> web.Response:
    try:
        lg = _get_login(request)
    except ValueError as e:
        return fail(str(e), 404)
    if lg.stage != "code":
        return fail("مرحله‌ی لاگین درست نیست")
    digits = re.sub(r"\D", "", str((await body(request)).get("code") or ""))[:8]
    if len(digits) < 4:
        return fail("کد کامل را وارد کن")
    try:
        await lg.client.sign_in(phone=lg.phone, code=digits, phone_code_hash=lg.hash)
    except SessionPasswordNeededError:
        lg.stage = "2fa"
        return ok(**lg.view())
    except PhoneCodeInvalidError:
        return fail("کد اشتباه است")
    except PhoneCodeExpiredError:
        LOGINS.pop(lg.id, None)
        await _discard(lg)
        return fail("کد منقضی شد؛ از اول شروع کن")
    except Exception as e:
        return fail(tg_error(e))
    try:
        await complete(lg)
    except Exception as e:
        lg.stage, lg.error, lg.finished = "error", tg_error(e), time.time()
    return ok(**lg.view())


async def h_login_2fa(request: web.Request) -> web.Response:
    try:
        lg = _get_login(request)
    except ValueError as e:
        return fail(str(e), 404)
    if lg.stage != "2fa":
        return fail("مرحله‌ی لاگین درست نیست")
    pw = str((await body(request)).get("password") or "")
    if not pw:
        return fail("پسورد را وارد کن")
    try:
        await lg.client.sign_in(password=pw)
    except PasswordHashInvalidError:
        return fail("پسورد دومرحله‌ای اشتباه است")
    except Exception as e:
        return fail(tg_error(e))
    try:
        await complete(lg)
    except Exception as e:
        lg.stage, lg.error, lg.finished = "error", tg_error(e), time.time()
    return ok(**lg.view())
