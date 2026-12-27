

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
