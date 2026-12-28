

# ===========================================================================
# MEOW BANK   («بانک میویی» -> «باز کردن حساب بانکی» the first time -> «شماره حساب»)
# Queued from the panel (s["bank_want"]); stays queued through FloodWait / jail / stop until the number is read.
# ===========================================================================
BANK_TEXT = "بانک میویی"
BANK_OPEN_LEVEL = 4           # «سطح لازم : 4»
BANK_LEVEL_RETRY = 3600
BANK_FAIL_RETRY = 1800        # the open button did not create an account (coins / level)


class BankLock(GardenLock):
    """«بانک میویی» itself is level locked (must not touch the Christmas panel's need_level)."""


def parse_bank_number(text: str) -> Optional[str]:
    m = re.search(r"شماره ?حساب ?:?\D{0,6}?(\d{8,20})", keepsp(text))
    return m.group(1) if m else None


async def bank_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _bank_job)              # own garden group, else the main group (one by one)


async def _bank_view(uid: int, client: TelegramClient, chat):
    # always TYPE the command: the panel-reuse «back» logic could press a bank button such as «ارتقای حساب»
    _PANELS.pop((uid, _cid(chat), BANK_TEXT), None)
    try:
        return await open_panel(uid, client, chat, BANK_TEXT, BankLock)
    finally:
        _PANELS.pop((uid, _cid(chat), BANK_TEXT), None)


def _bank_wait(uid: int, why: str, secs: float) -> None:
    s = ust(uid)
    s["bank_at"], s["bank_msg"] = time.time() + secs, why
    ust_save(uid)
    note(uid, "bank: " + why)
    evt(uid, "BANK", why)


async def _bank_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    if s.get("bank_no"):                                # already saved: never look again
        s["bank_want"] = False
        ust_save(uid)
        return
    try:
        view = await _bank_view(uid, client, chat)
    except BankLock as e:
        return _bank_wait(uid, f"بانک از سطح {e.level} باز میشه", BANK_LEVEL_RETRY)
    number = parse_bank_number(_gb_text(view))
    if number is None:
        if "حساببانکینداری" not in squash(_gb_text(view)):
            raise PanelError("صفحه‌ی بانک خونده نشد: " + flat(_gb_text(view))[:120])
        level = int(s.get("level") or 0)
        if 0 < level < BANK_OPEN_LEVEL:
            return _bank_wait(uid, f"برای حساب بانکی سطح {BANK_OPEN_LEVEL} لازمه (الان {level})", BANK_LEVEL_RETRY)
        rc = find_button(view, "باز کردن حساب")
        if rc is None:
            raise PanelError("دکمه‌ی «باز کردن حساب بانکی» پیدا نشد")
        after, alert = await press_buy(uid, client, chat, view, rc,
                                       lambda v, a: v is not None and parse_bank_number(_gb_text(v)), timeout=20.0)
        if parse_bank_number(_gb_text(after)) is None:
            why = flat(alert)[:100] or "جواب نیومد"
            return _bank_wait(uid, "حساب باز نشد: " + why, BANK_FAIL_RETRY)
        evt(uid, "BANK", "account opened")
        view = await _bank_view(uid, client, chat)      # «بانک میویی» again -> the account card
        number = parse_bank_number(_gb_text(view)) or parse_bank_number(_gb_text(after))
    s["bank_no"], s["bank_want"], s["bank_at"] = number, False, 0.0
    kind = re.search(r"نوع ?حساب ?: ?([^\s:|]{2,15})", keepsp(_gb_text(view)))
    s["bank_type"] = kind.group(1) if kind else ""
    s["bank_msg"] = "شماره حساب گرفته شد"
    ust_save(uid)
    note(uid, "bank: " + s["bank_msg"])
    evt(uid, "BANK", "account number read")
    await notify(uid, f"🏦 شماره حساب بانکی: `{number}`")


# ---------------------------------------------------------------------------
# MONEY  («واریز» = cash -> own bank account · «کارت به کارت» = bank -> the saved destination number)
# Queued from the panel: s["bank_op"] = "dep" | "send"  (the destination is copied into s["bank_op_dest"]).
# ---------------------------------------------------------------------------
BANK_CASH_KEEP = 500_000      # this much «میو پوینت هات» (cash) always stays on the account
BANK_FEE_PCT = 2              # card-to-card fee ...
BANK_FEE_MAX = 100_000        # ... never more than this
BANK_OP_TRIES = 5             # failed attempts before a queued money job is dropped
BANK_MIN = 5_000_000          # below this nothing is deposited / sent (cash is known from the last «میو» answer)
BANK_PEND_TTL = 3600          # an unclear deposit is checked against the balance for this long
BANK_LOW_MSG = "زیر ۵ میلیون؛ تلاش نشد"


def bank_low_msg(old: str) -> str:
    """A skipped account keeps showing its last successful result."""
    return old if old.endswith(("واریز شد", "کارت به کارت شد")) else BANK_LOW_MSG


def bank_pending(s: dict) -> Optional[dict]:
    """A deposit whose ✔ was pressed but whose receipt never showed -> {amount, before, at}."""
    p = s.get("bank_pend")
    if isinstance(p, dict) and time.time() - float(p.get("at") or 0) < BANK_PEND_TTL:
        return p
    old = str(s.get("bank_op_msg") or "")            # left by the previous version: the amount is in the text
    m = re.search(r"میخوای\D{0,4}?(\d[\d,٬]*)", squash(old)) if old.startswith("واریز تایید نشد") else None
    return {"amount": _num(m.group(1)), "before": 0, "at": time.time()} if m else None


def bank_send_amount(balance: int) -> int:
    """The biggest amount that fits together with its fee: balance >= amount + min(2%, 100k)."""
    return max(0, balance - BANK_FEE_MAX, balance * 100 // (100 + BANK_FEE_PCT))


def parse_bank_dest(raw: str) -> str:
    """12-digit account number (or a 6-digit DIAMOND one); "" = not a valid number."""
    d = re.sub(r"[\s\-]", "", (raw or "").translate(_DIGITS))
    return d if re.fullmatch(r"\d{6}|\d{12}", d) else ""


def _bank_num(pat: str, text: str) -> Optional[int]:
    m = re.search(pat + r"\D{0,10}?(\d[\d,٬]*)", squash(text))
    return _num(m.group(1)) if m else None


def parse_bank_rest(text: str) -> Optional[int]:
    """'یکم به کارتت استراحت بده.. باید 02:05 صبر کنی' -> 125"""
    t = squash(text)
    if "بهکارتتاستراحت" not in t:
        return None
    m = re.search(_TIMER, t)
    return _secs(m) if m else 120


class BankRest(Exception):
    def __init__(self, secs: int):
        super().__init__(f"rest {secs}s")
        self.secs = secs


def _bank_check_rest(view, alert: str = "") -> None:
    secs = parse_bank_rest(_gb_text(view))
    if secs is None:
        secs = parse_bank_rest(alert)
    if secs is not None:
        raise BankRest(secs)


def _bank_confirm_page(view) -> bool:
    return "مطمینی" in squash(_gb_text(view))


async def _bank_click(uid: int, client: TelegramClient, chat, view, label: str, ready):
    rc = find_button(view, label)
    if rc is None:
        raise PanelError(f"دکمه‌ی «{label}» پیدا نشد")
    after, alert = await press_hard(uid, client, chat, view, rc, timeout=20.0,
                                    until=lambda m, a: ready(m) or parse_bank_rest(_gb_text(m)) is not None)
    _bank_check_rest(after, alert)
    if not ready(after):
        raise PanelError(f"«{label}» باز نشد: " + flat(alert or _gb_text(after))[:100])
    return after


async def _bank_reply(uid: int, client: TelegramClient, chat, view, text: str):
    """Sends `text` as a reply to the panel and returns the next page (the panel edited, or a new bot answer)."""
    assert_may_send(uid, chat)
    mid, before, sids = view.id, _sig(view), []

    async def pred(m) -> bool:
        if m.id == mid:
            return _sig(m) != before
        return bool(sids) and await own_reply(m, sids[0])

    async def poll():
        m = await client.get_messages(chat, ids=mid)
        if m is not None and _sig(m) != before:
            return m
        if sids:
            async for x in client.iter_messages(chat, min_id=sids[0], limit=50):
                if await own_reply(x, sids[0]):
                    return x
        return None

    w = Waiter(uid, pred, _cid(chat))
    try:
        sids.append((await send_fix(uid, client, chat, text, reply_to=mid)).id)
        got = await w.wait(30.0, poll, guard=1.5, poll_every=4.0)
    finally:
        w.close()
    if got is None:
        raise PanelError("ربات به مبلغ جواب نداد")
    got = await wait_stable(uid, client, chat, await _full(client, chat, got), 0.6)
    _bank_check_rest(got)
    return got


async def _bank_main(uid: int, client: TelegramClient, chat):
    """A fresh «بانک میویی» card -> (view, bank balance)."""
    view = await _bank_view(uid, client, chat)
    _bank_check_rest(view)
    balance = _bank_num("موجودیحساب", _gb_text(view))
    if balance is None:
        if "حساببانکینداری" in squash(_gb_text(view)):
            raise PanelError("این اکانت حساب بانکی ندارد")
        raise PanelError("موجودی حساب خونده نشد: " + flat(_gb_text(view))[:100])
    number = parse_bank_number(_gb_text(view))
    if number:
        ust(uid)["bank_no"] = number
    ust(uid)["bank_bal"], ust(uid)["bank_bal_at"] = balance, time.time()
    return view, balance


async def _bank_confirm(uid: int, client: TelegramClient, chat, view, rc):
    """✔ again and again (the SAME confirm message = the same transaction) until the page moves on."""
    def done(m, a) -> bool:
        return not _bank_confirm_page(m) or "کافی" in squash(a) or parse_bank_rest(a) is not None

    alert = ""
    for _ in range(3):                                  # the bot may repeat one alert / stay silent for a while
        view, alert = await press_hard(uid, client, chat, view, rc, timeout=30.0, until=done)
        view = await garden_wait(client, chat, view, lambda m: not _bank_confirm_page(m), 8.0, uid=uid)
        if done(view, alert):
            break
    return await wait_stable(uid, client, chat, view, 0.6), alert


async def _bank_close(uid: int, client: TelegramClient, chat, view) -> None:
    rc = _back_button(view)
    if rc is not None:
        await press(uid, client, chat, view, rc, wait=3.0)


async def _bank_deposit(uid: int, client: TelegramClient, chat) -> int:
    """Moves (cash - 500k) into the account. -> the amount deposited (0 = nothing above the reserve)."""
    why = ""
    for _ in range(3):
        view, before = await _bank_main(uid, client, chat)
        page_ = await _bank_click(uid, client, chat, view, "واریز",
                                  lambda m: _bank_num("میوپوینتهات", _gb_text(m)) is not None)
        cash = _bank_num("میوپوینتهات", _gb_text(page_))
        bal_set(uid, cash)
        amount = cash - BANK_CASH_KEEP
        if cash < BANK_MIN:
            await _bank_close(uid, client, chat, page_)
            return 0
        ask_ = await _bank_reply(uid, client, chat, page_, str(amount))
        if "کافی" not in squash(_gb_text(ask_)):
            if not _bank_confirm_page(ask_) or _bank_num("میخوای", _gb_text(ask_)) != amount:
                raise PanelError("صفحه‌ی تایید واریز درست نیست: " + flat(_gb_text(ask_))[:100])
            rc = _green(ask_)
            if rc is None:
                raise PanelError("دکمه‌ی تایید پیدا نشد")

            s = ust(uid)
            s["bank_pend"] = {"amount": amount, "before": before, "at": time.time()}
            ust_save(uid)
            after, alert = await _bank_confirm(uid, client, chat, ask_, rc)
            ok_ = "بهحسابتواریز" in squash(_gb_text(after))
            short = "کافی" in squash(_gb_text(after) + alert)
            if not ok_ and not short:                    # no receipt: the balance tells the truth
                _view, now_ = await _bank_main(uid, client, chat)
                ok_ = now_ >= before + amount
                if not ok_:
                    raise PanelError("واریز هنوز تایید نشده؛ دوباره چک می‌شود")
            s["bank_pend"] = None
            if ok_:
                s["bank_bal"] = before + amount
                bal_set(uid, cash - amount)
                evt(uid, "BANK", f"deposited {amount:,}")
                return amount
            why, ask_ = alert or _gb_text(after), after
        why = _gb_text(ask_)
        await _bank_close(uid, client, chat, ask_)       # «میو پوینت کافی نداری»: close, open again, read the cash again
    raise PanelError("واریز نشد: " + flat(why)[:100])


def _bank_op_end(uid: int, msg: str, level: int = logging.INFO) -> None:
    s = ust(uid)
    s.update(bank_op="", bank_op_at=0.0, bank_op_msg=msg, bank_op_fail=0)
    ust_save(uid)
    note(uid, "bank: " + msg)
    evt(uid, "BANK", msg, level)


async def _bank_money(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    op, dest = s.get("bank_op"), str(s.get("bank_op_dest") or "")
    if op not in ("dep", "send", "bal"):
        return
    if op == "send" and (not parse_bank_dest(dest) or dest == s.get("bank_no")):
        return _bank_op_end(uid, "مقصد خالی است یا شماره‌ی خود همین اکانت است", logging.WARNING)
    try:
        if op == "bal":                                  # only look: the number on the back of the card
            await _bank_main(uid, client, chat)
            return _bank_op_end(uid, str(s.get("bank_op_msg") or "") or "موجودی خوانده شد")
        moved, pend = 0, bank_pending(s)
        if pend:                                         # did the last ✔ go through after all?
            _view, now_ = await _bank_main(uid, client, chat)
            s["bank_pend"] = None
            if now_ >= pend["before"] + pend["amount"]:
                moved = pend["amount"]
                bal_set(uid, BANK_CASH_KEEP)
        cash = bal_of(uid)                               # from the last «میو» answer (None = never read: look)
        if not moved and (cash is None or cash >= BANK_MIN):
            moved = await _bank_deposit(uid, client, chat)   # «send» too: the cash goes to the account first
        if op == "dep":
            return _bank_op_end(uid, f"{moved:,} واریز شد" if moved else bank_low_msg(str(s.get("bank_op_msg") or "")))
        view, balance = await _bank_main(uid, client, chat)
        if dest == s.get("bank_no"):
            return _bank_op_end(uid, "مقصد شماره‌ی خود همین اکانت است", logging.WARNING)
        amount = bank_send_amount(balance)
        if balance < BANK_MIN:
            return _bank_op_end(uid, BANK_LOW_MSG)
        form = await _bank_click(uid, client, chat, view, "کارت به کارت",
                                 lambda m: "شمارهحسابمقصدرو" in squash(_gb_text(m)))
        ask_ = await _bank_reply(uid, client, chat, form, f"{amount} {dest}")
        # nothing is confirmed unless the bot shows exactly OUR number and OUR amount
        shown = re.search(r"شمارهحسابمقصد:?\D{0,10}?(\d+)", squash(_gb_text(ask_)))
        if (not _bank_confirm_page(ask_) or not shown or shown.group(1) != dest
                or _bank_num("مبلغکارتبهکارت", _gb_text(ask_)) != amount):
            raise PanelError("صفحه‌ی تایید کارت به کارت درست نیست: " + flat(_gb_text(ask_))[:100])
        rc = _green(ask_)
        if rc is None:
            raise PanelError("دکمه‌ی تایید پیدا نشد")
    except BankRest as e:
        s["bank_op_at"] = time.time() + e.secs + 2
        s["bank_op_msg"] = "کارت در حال استراحت است"
        ust_save(uid)
        evt(uid, "BANK", f"card rest {e.secs}s")
        return
    except BankLock as e:
        s.update(bank_op_at=time.time() + BANK_LEVEL_RETRY, bank_op_msg=f"بانک از سطح {e.level} باز میشه")
        ust_save(uid)
        return
    except PanelError as e:
        s["bank_op_fail"] = int(s.get("bank_op_fail") or 0) + 1
        s["bank_op_msg"] = str(e)[:150]
        if s["bank_op_fail"] >= BANK_OP_TRIES:
            return _bank_op_end(uid, "انجام نشد: " + str(e)[:120], logging.WARNING)
        raise

    # from here on the job is NEVER repeated by itself: an unclear result must not send money twice
    _bank_op_end(uid, f"در حال تایید کارت به کارت {amount:,}")

    after, alert = await _bank_confirm(uid, client, chat, ask_, rc)
    rest = parse_bank_rest(_gb_text(after))
    rest = parse_bank_rest(alert) if rest is None else rest
    ok_ = "تراکنشموفقیت" in squash(_gb_text(after))
    if not ok_ and rest is None:                         # no receipt: did the money leave the account?
        try:
            _view, now_ = await _bank_main(uid, client, chat)
            ok_ = now_ <= balance - amount
        except (PanelError, BankRest):
            pass
    if ok_:
        s["bank_bal"] = max(0, balance - amount - min(BANK_FEE_MAX, -(-amount * BANK_FEE_PCT // 100)))
        _bank_op_end(uid, f"{amount:,} کارت به کارت شد")
        await notify(uid, f"💳 کارت به کارت انجام شد: `{amount:,}` ← `{dest}`")
    elif rest is not None:                               # the bot refused: nothing was sent, try after the rest
        s.update(bank_op="send", bank_op_at=time.time() + rest + 2, bank_op_msg="کارت در حال استراحت است")
        ust_save(uid)
    else:
        _bank_op_end(uid, "نتیجه‌ی کارت به کارت نامعلوم است؛ تراکنش‌ها را چک کن", logging.WARNING)
        await notify(uid, f"⚠️ نتیجه‌ی کارت به کارت `{amount:,}` معلوم نشد. «تراکنش ها» را چک کن.")


async def bank_money_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _bank_money)
