# ===========================================================================
# BAIT SHOP   (کریسمس میویی -> فروشگاه -> طعمه -> خرید 10)
# The worms for «استفاده از کرم BAIT» in the fish game. Bought again after every «شارژ دوباره» of the shop.
# ===========================================================================
BAIT_NO_SNOW = 600      # not enough snow -> look again this soon (or at the recharge, whichever comes first)


def bait_ok(s: dict) -> bool:
    return (bool(CONFIG.get("bait_buy", True)) and bool(CONFIG.get("fish_bait", True))
            and bool(s.get("fish_on", True)) and xmas_ok(s))


def parse_bait_bought(text: str) -> Optional[Tuple[int, int]]:
    """'✅ خرید انجام شد / 10 طعمه گرفتی / خرج شد : 20 دونه برف' -> (10, 20).  None = not a success page."""
    t = keepsp(text)
    got = re.search(r"([\d,٬]+) ?(?:تا )?طعمه ?گرفتی", t)
    if not got:
        return None
    spent = re.search(r"خرج شد ?:?\D{0,8}?([\d,٬]+)", t)
    return _num(got.group(1)) or 0, (_num(spent.group(1)) or 0) if spent else 0


def bait_plan(snow: int, price: int, left: int) -> List[str]:
    """Normally just «خرید 10». Less stock or snow than that -> 5s and 1s. The page has no «خرید همه»."""
    n = max(0, min(left, snow // max(price, 1)))
    plan: List[str] = []
    for q in (10, 5, 1):
        k, n = divmod(n, q)
        plan += [str(q)] * k
    return plan


async def _bait_open(uid: int, client: TelegramClient, chat):
    """panel -> فروشگاه -> طعمه.  Nothing is spent on the way."""
    panel = await open_panel(uid, client, chat)
    rc = find_button(panel, "فروشگاه")
    if rc is None:
        raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
    shop, _ = await _gb_press(uid, client, chat, panel, rc, lambda v, a: find_button(v, "طعمه") is not None)
    rc = find_button(shop, "طعمه")
    if rc is None:
        raise PanelError("دکمه‌ی طعمه پیدا نشد")
    view, alert = await _gb_press(uid, client, chat, shop, rc, lambda v, a: candy_button(v, "10") is not None)
    if candy_button(view, "10") is None:
        raise PanelError(flat(alert)[:100] or "صفحه‌ی طعمه باز نشد")
    return view


async def bait_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _bait_job)              # own garden group, else the main group (one by one)


async def _bait_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    view = await _bait_open(uid, client, chat)
    info = parse_candy_shop(_gb_text(view))             # same page layout as the candy cane shop
    timer, read_at = info["timer"], time.time()
    price, snow, left = info["price"], info["snow"], info["left"]
    if price is None or snow is None or left is None:
        raise PanelError("صفحه‌ی طعمه خونده نشد: " + flat(_gb_text(view))[:120])
    s["bait_left"], s["bait_max"] = left, info["max"]
    s["snow_bal"], s["snow_seen_at"] = snow, time.time()
    ust_save(uid)
    total = spent = 0
    failed = ""
    for qty in bait_plan(snow, price, left):
        rc = candy_button(view, qty)
        if rc is None:                                  # the result page has no buy buttons -> open it again
            try:
                view = await _bait_open(uid, client, chat)
            except PanelError as e:
                failed = str(e)[:100]
                break
            rc = candy_button(view, qty)
        if rc is None:
            failed = f"دکمه‌ی خرید {qty} پیدا نشد"
            break
        before = _sig(view)
        after, alert = await press_buy(uid, client, chat, view, rc,
                                       lambda v, a: (v is not None and parse_bait_bought(_gb_text(v))) or parse_bait_bought(a))
        ok_ = (parse_bait_bought(_gb_text(after)) if _sig(after) != before else None) or parse_bait_bought(alert)
        if ok_ is None:
            failed = flat(alert or "جواب خرید نیومد")[:100]
            break
        total += ok_[0]
        spent += ok_[1]
        s["bait_bought"] = int(s.get("bait_bought") or 0) + ok_[0]
        s["bait_left"] = max(0, left - total)
        shown = parse_candy_shop(_gb_text(after))
        if shown["snow"] is not None:
            s["snow_bal"], s["snow_seen_at"] = shown["snow"], time.time()
        ust_save(uid)
        view = after
        evt(uid, "BAIT", f"bought {ok_[0]} for {ok_[1]} snow")

    # next visit = the recharge timer read on this page + 2s
    nxt = read_at + timer + CANDY_AFTER if timer is not None else time.time() + CANDY_NO_TIMER
    if failed and not total:
        nxt = time.time() + TREE_RETRY
        msg = "خرید نشد: " + failed
    elif total:
        msg = f"{total} طعمه خریده شد ({spent} برف)" + (f" · بقیه نشد: {failed}" if failed else "")
    elif left <= 0:
        msg = "منتظر شارژ دوباره"
    else:
        nxt = min(nxt, time.time() + BAIT_NO_SNOW)
        msg = f"برف کافی نیست ({snow} · هر کدوم {price})"
    s["bait_at"], s["bait_msg"] = nxt, msg
    ust_save(uid)
    note(uid, "bait: " + msg)
    if total or failed:
        await notify(uid, f"🪱 {msg}\n⏳ خرید بعدی: {fmt_left(nxt)}")
