# ===========================================================================
# RANKING   (کریسمس میویی -> 🏆 برترین ها -> دونه برف / آبنبات / گروه ها)   OWNER account only, nothing is spent.
# A change of the owner's snow -> snow tab; of its candy canes (bought / donated) -> candy + groups tabs
# (runs after the tree job in panel_loop, so the groups are read after the last donation). All three every RANK_FULL.
# ===========================================================================
import unicodedata

RANK_FULL = 900          # all three tabs at least this often (also catches changes made by hand)
RANK_MIN_GAP = 60        # never more often than this
RANK_MIN_SPAN = 3600     # no time estimate before this much history
RANK_WINDOW = 6 * 3600   # the speed is measured over at most this much history
RANK_SAMPLE_GAP = 120
RANK_FILE = CONFIG_FILE.with_name("ranking.json")
RANK_TABS = {"snow": "دونه برف", "candy": "آبنبات", "group": "گروه ها"}
_RANK: List[Optional[dict]] = [None]


def rank_db() -> dict:
    if _RANK[0] is None:
        try:
            d = json.loads(RANK_FILE.read_text(encoding="utf-8"))
            _RANK[0] = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            _RANK[0] = {}
        _RANK[0].setdefault("boards", {})
        _RANK[0].setdefault("hist", {})
    return _RANK[0]


def rank_save() -> None:
    try:
        tmp = RANK_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(rank_db(), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, RANK_FILE)
    except OSError as e:
        evt(0, "RANK", f"save: {e}", logging.WARNING)


def _rank_lines(text: str) -> List[List[str]]:
    """Every «a | b | …» line as its segments, the leading medal / «4.» removed."""
    out = []
    for line in (text or "").splitlines():
        t = keepsp(line).strip()
        if "|" not in t:
            continue
        t = re.sub(r"^[\s🥇🥈🥉🎖🏅]*(?:\d{1,2} ?[.)] )?[\s🥇🥈🥉🎖🏅]*", "", t)
        out.append([x.strip() for x in t.split("|")])
    return out


def _only_num(seg: str) -> Optional[int]:
    m = re.fullmatch(r"[^\w]*(\d[\d,٬]*)[^\w]*", seg)
    return _num(m.group(1)) if m else None


def parse_rank_people(text: str) -> List[dict]:
    """'🥇 name | 3,441' / '4. name | 3,341' -> [{"name", "value"}] in board order."""
    rows = []
    for segs in _rank_lines(text):
        nums = [i for i, x in enumerate(segs) if _only_num(x) is not None]
        if nums:
            name = " | ".join(x for i, x in enumerate(segs) if i != nums[-1] and x)
            rows.append({"name": name or "—", "value": _only_num(segs[nums[-1]])})
    return rows[:10]


def parse_rank_groups(text: str) -> List[dict]:
    """'🥇 name | ✨ سطح 10 | 🍭 170,945 | 🐱 198' -> [{"name", "level", "value", "members"}]"""
    rows = []
    for segs in _rank_lines(text):
        at = next((i for i, x in enumerate(segs) if re.search(r"سطح ?:? ?\d", x)), None)
        if at is None:
            continue
        nums = [n for n in map(_only_num, segs[at + 1:]) if n is not None]
        if nums:
            rows.append({"name": " | ".join(x for x in segs[:at] if x) or "—",
                         "level": int(re.search(r"سطح ?:? ?(\d+)", segs[at]).group(1)),
                         "value": nums[0], "members": nums[1] if len(nums) > 1 else None})
    return rows[:10]


def rank_parse(tab: str, text: str) -> Optional[dict]:
    """None = this page is not that tab."""
    flat_ = squash(text)
    if tab == "group":
        rows = parse_rank_groups(text)
    else:
        if ("بیشتریندونهبرف" if tab == "snow" else "بیشترینابنبات") not in flat_:
            return None
        rows = parse_rank_people(text)
    if not rows:
        return None
    m = re.search(r"(?:داده ?شده|جمع ?کرده ?های) ?تو ?:? ?(\d[\d,٬]*)", keepsp(text))
    return {"rows": rows, "me": _num(m.group(1)) if m and tab != "group" else None}


def _rank_title(x: str) -> str:
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", x or "")).lower()


def rank_record(tab: str, board: dict, now: float) -> None:
    db = rank_db()
    board["t"] = now
    db["boards"][tab] = board
    if board.get("me") is None:
        return
    hist = [h for h in db["hist"].get(tab, []) if now - h["t"] <= RANK_WINDOW]
    sample = {"t": now, "me": board["me"], "rows": [[r["name"], r["value"]] for r in board["rows"]]}
    if len(hist) > 1 and now - hist[-2]["t"] < RANK_SAMPLE_GAP:
        hist[-1] = sample
    else:
        hist.append(sample)
    db["hist"][tab] = hist


def rank_stats(tab: str) -> Optional[dict]:
    """Target = the row right above the owner (below 10th: the 10th, then 9th … 1st).  Time = gap / the speed at
    which the gap closes (owner's speed minus the target's), only after RANK_MIN_SPAN of history."""
    db = rank_db()
    b = db["boards"].get(tab)
    if not b:
        return None
    rows, me = b["rows"], b.get("me")
    out = {"me": me, "pos": None, "target": None, "gap": None, "lead": None, "eta": None, "why": "", "wait": 0,
           "rival": None, "daily": None}
    if me is None:
        out["why"] = "unknown"
        return out
    above = [(i, r) for i, r in enumerate(rows) if r["value"] > me]
    own = next((i for i, r in enumerate(rows) if r["value"] == me), None)
    if own is not None:
        out["pos"] = own + 1
    elif len(above) < len(rows):
        out["pos"] = len(above) + 1
    if not above:
        rest = [r for i, r in enumerate(rows) if i != own]
        out["pos"], out["lead"] = 1, me - rest[0]["value"] if rest else None
        return out
    i, r = above[-1]
    out["target"], out["gap"] = {"pos": i + 1, "name": r["name"], "value": r["value"]}, r["value"] - me
    hist = db["hist"].get(tab, [])
    span = hist[-1]["t"] - hist[0]["t"] if hist else 0
    old = [v for n, v in hist[0]["rows"] if n == r["name"] and v <= r["value"]] if hist else []
    # per day: the gap (+1 to pass) spread over 1 / 3 / 7 days, plus the target's daily growth once it is known
    if span >= RANK_MIN_SPAN and old:
        out["rival"] = round((r["value"] - max(old)) / span * 86400)
    out["daily"] = [{"days": d, "n": -(-(out["gap"] + 1) // d) + (out["rival"] or 0)} for d in (1, 3, 7)]
    if span < RANK_MIN_SPAN:
        out["why"], out["wait"] = "early", int(RANK_MIN_SPAN - span)
        return out
    mine = (me - hist[0]["me"]) / span
    theirs = (r["value"] - max(old)) / span if old else 0.0      # new on the board: its speed is unknown
    if mine - theirs <= 0:
        out["why"] = "never"
        return out
    out["eta"] = int(out["gap"] / (mine - theirs))
    return out


def rank_want(s: dict, now: float) -> List[str]:
    if now - float(s.get("rank_full_at") or 0) >= RANK_FULL:
        return list(RANK_TABS)
    sig = s.get("rank_sig") or {}
    want = ["snow"] if sig.get("snow") != s.get("snow_bal") else []
    if sig.get("candy") != [s.get("candy_bought"), s.get("tree_n")]:
        want += ["candy", "group"]
    return want


def rank_next(s: dict) -> float:
    now = time.time()
    return max(float(s.get("rank_at") or 0), now + 5 if rank_want(s, now) else now + 60)


async def rank_job(uid: int, client: TelegramClient, chat=None) -> None:
    await xmas_run(uid, client, _rank_job)


async def _rank_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    want = rank_want(s, time.time())
    s["rank_at"] = time.time() + RANK_MIN_GAP
    panel = await open_panel(uid, client, chat)
    sig = {"snow": s.get("snow_bal"), "candy": [s.get("candy_bought"), s.get("tree_n")]}
    rc = find_button(panel, "برترین ها")
    if rc is None:
        raise PanelError("دکمه‌ی برترین ها پیدا نشد")
    view, _ = await _gb_press(uid, client, chat, panel, rc, lambda v, a: find_button(v, "گروه ها") is not None)
    failed = []
    for tab in want:
        board = rank_parse(tab, _gb_text(view))
        if board is None:                               # already on it -> no click (the bot would not edit)
            rc = find_button(view, RANK_TABS[tab])
            if rc is not None:
                view, _ = await _gb_press(uid, client, chat, view, rc,
                                          lambda v, a, t=tab: rank_parse(t, _gb_text(v)) is not None)
                board = rank_parse(tab, _gb_text(view))
        if board is None:
            failed.append(tab)
            evt(uid, "RANK", f"{tab} not read: {flat(_gb_text(view))[:160]}", logging.WARNING)
            continue
        if tab == "group":                              # «me» = the MAIN group, where the candy canes go
            title = _rank_title(getattr(await get_chat(uid, client), "title", ""))
            board["me"] = next((r["value"] for r in board["rows"] if title and _rank_title(r["name"]) == title), None)
        rank_record(tab, board, time.time())
    rank_save()
    if not failed:
        s["rank_sig"] = sig
        if len(want) == len(RANK_TABS):
            s["rank_full_at"] = time.time()
    ust_save(uid)
    bus_bump()
    if failed:
        raise PanelError("صفحه‌ی برترین ها خونده نشد: " + "، ".join(RANK_TABS[t] for t in failed))


def _rank_owner() -> Optional[int]:
    return next((u for u in known_uids() if is_owner(u)), None)


async def h_ranking(request: web.Request) -> web.Response:
    uid = _rank_owner()
    db = rank_db()
    return okz(owner=None if uid is None else {"uid": uid, "name": ust(uid).get("name") or "",
                                               "running": bool(ust(uid).get("running")) and uid in ACCOUNTS},
               boards={t: dict(db["boards"][t], stats=rank_stats(t)) for t in RANK_TABS if t in db["boards"]})


async def h_ranking_now(request: web.Request) -> web.Response:
    uid = _rank_owner()
    if uid is None:
        return fail("اکانت Owner تنظیم نشده")
    s = ust(uid)
    if not (s["running"] and uid in ACCOUNTS and xmas_ok(s)):
        return fail("اکانت Owner باید شروع‌شده و سطحش به کریسمس رسیده باشد")
    s["rank_at"] = s["rank_full_at"] = 0.0
    _FAILS.pop((uid, "rank_at"), None)
    ust_save(uid)
    wake(uid, "panel")
    return ok()
