

# ---------------------------------------------------------------------------
# TOP-UP   (accounts BELOW a minimum balance get points from the owner, one after the other)
# ---------------------------------------------------------------------------
def plan_topup(rows: List[Tuple[int, int]], thr: int, budget: int) -> List[Tuple[int, int]]:
    """rows = [(uid, balance)] of accounts BELOW `thr`  ->  [(uid, amount)], the neediest first.
    · no budget (0) or a budget that covers every gap: everybody is filled up to exactly `thr`
    · smaller budget: it is spread among them «water-filling» style – the poorest accounts are raised first, all to
      the same level, so nobody ends above another before the rest got the same (never above `thr`)."""
    rows = sorted(((u, b) for u, b in rows if b < thr), key=lambda r: (r[1], r[0]))
    if not rows:
        return []
    gap = sum(thr - b for _, b in rows)
    if budget <= 0 or budget >= gap:
        return [(u, thr - b) for u, b in rows]
    lo, hi = rows[0][1], thr
    while lo < hi:                                    # highest level that the budget can pay for
        mid = (lo + hi + 1) // 2
        if sum(max(0, mid - b) for _, b in rows) <= budget:
            lo = mid
        else:
            hi = mid - 1
    amt = {u: max(0, lo - b) for u, b in rows}
    left = budget - sum(amt.values())
    for u, b in rows:                                 # the few points that remain: one each, poorest first
        if left <= 0:
            break
        if b + amt[u] <= lo and b + amt[u] < thr:
            amt[u] += 1
            left -= 1
    return [(u, amt[u]) for u, _ in rows if amt[u] > 0]


class TopupJob(TransferJob):
    def __init__(self, owner: str, thr: int, budget: int, plan: List[Tuple[int, int, int]], skipped: List[Tuple[int, str]]):
        super().__init__(owner, fmt_amount(thr), 1, [u for u, _, _ in plan] + [u for u, _ in skipped])
        self.mode, self.thr, self.budget = "topup", thr, budget
        self.total = sum(a for _, a, _ in plan)
        want = {u: (a, b) for u, a, b in plan}
        why = dict(skipped)
        for it in self.items:
            if it["uid"] in want:
                a, b = want[it["uid"]]
                it["amount"], it["need"], it["amount_s"] = a, 1, fmt_amount(a)
                it["msg"] = f"{fmt_amount(a)} در صف · موجودی فعلی {b:,}"
            else:
                it["status"], it["msg"] = "skipped", why.get(it["uid"], "")

    def view(self) -> dict:
        d = super().view()
        d.update(thr=fmt_amount(self.thr), budget=fmt_amount(self.budget) if self.budget else "",
                 total=fmt_amount(self.total))
        return d


async def _serve_topup(job: TopupJob, owner_uid: int, it: dict) -> bool:
    """ONE account of the top-up: the owner sends its amount (split into <=500k transfers).  -> False = owner session dead"""
    uid, amount = it["uid"], int(it["amount"])
    it["status"], it["safe"] = "running", True
    it["msg"] = f"در حال ارسال {fmt_amount(amount)}"
    kind, msg = await _tr_send_amount(job, owner_uid, uid, amount, it)      # same retry rules as every other transfer
    if kind == "ok":
        it["status"], it["done"], it["msg"] = "done", 1, f"{fmt_amount(amount)} دریافت شد"
    elif kind == "dead":
        it["status"], it["msg"] = "error", "سشن owner باطل شده"
        return False
    elif kind == "nofunds":
        it["status"], it["msg"] = "error", "موجودی owner کافی نیست"
        job.fatal = "موجودی owner کافی نیست"
    elif kind in ("unknown", "partial"):               # money may have moved -> never sent twice, check by hand
        it["status"], it["msg"], it["safe"] = "error", msg, False
    elif kind == "cancel":
        it["status"], it["msg"] = "error", "لغو شد"
    else:
        it["status"], it["msg"] = "error", msg
    return True


async def run_topup(job: TopupJob) -> None:
    owner_uid = int(job.owner)
    owner_dead = False
    try:
        if ACCOUNTS.get(owner_uid) is None:
            for it in job.items:
                if it["status"] == "queued":
                    it["status"], it["msg"] = "error", "اکانت owner آنلاین نیست"
            return
        evt(owner_uid, "TRANSFER", f"topup: min {fmt_amount(job.thr)} · "
                                   f"{sum(1 for i in job.items if i['status'] == 'queued')} accounts · total {fmt_amount(job.total)}")
        for it in job.items:                            # one by one: the next account starts right after the previous
            if it["status"] != "queued":
                continue
            if job.cancel or job.fatal or owner_dead:
                break
            if not await _serve_topup(job, owner_uid, it):
                owner_dead = True
        if not owner_dead:
            async def again(it: dict) -> bool:
                return await _serve_topup(job, owner_uid, it)
            owner_dead = not await _tr_retry_pass(job, owner_uid, again)
        _tr_finalize(job, owner_dead)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(owner_uid, "CRASH", f"topup: {type(e).__name__}: {e}", logging.ERROR)
        _tr_finalize(job, owner_dead)
    finally:
        job.done = True
        _tr_mem_save(job)
        await _tr_report(job, owner_uid, "تکمیل موجودی")


# ---------------------------------------------------------------------------
# SMART DISTRIBUTION   (owner -> a few accounts -> everybody; every account ends with the same amount)
# ---------------------------------------------------------------------------
# The only input is «how much should EACH account end up with» (e.g. 50k).  Total = per × accounts.  The owner
# sends big chunks (max TR_CAP per transfer) and the receivers pass the rest on IN PARALLEL (every account has its
# own cooldown, so many senders at once = much faster than one sender after another).
#   · planner: dynamic programming over «who gets which share first» -> the plan with the shortest estimated
#     finishing time; the time of one transfer is LEARNED from the real transfers (moving average)
#   · executor: a failed receiver is skipped and its group is paid directly by the sender (self-healing);
#     «unknown» results are never re-sent (no double payment); leftovers are reported when something stops
TR_CAP = 500_000                      # the bot lets one transfer carry at most this much
TR_T = {"send": 18.0}                 # learned seconds per transfer (confirm + cooldown); starts with a guess


def parse_amount(s: str) -> int:
    """'50k' -> 50000 · '1.5m' -> 1500000 · '50000' -> 50000   (0 = invalid)"""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([kKmM]?)", (s or "").strip())
    if not m:
        return 0
    mul = {"": 1, "k": 1_000, "m": 1_000_000}[m.group(2).lower()]
    return int(round(float(m.group(1)) * mul))


def fmt_amount(n: int) -> str:
    """The form typed to the bot: 50000 -> '50k' · 1234 -> '1234'"""
    return f"{n // 1000}k" if n >= 1000 and n % 1000 == 0 else str(int(n))


def _chunks(total: int, cap: int = TR_CAP) -> List[int]:
    out = []
    while total > cap:
        out.append(cap)
        total -= cap
    if total > 0:
        out.append(total)
    return out or [0]


class Cascade:
    """The planner.  g[k] = shortest time for ONE holder (who keeps its own share) to hand out k more shares.
    The holder first sends the group of s receivers to ONE child (child keeps its share and passes the other s-1 on
    at the same time as the holder continues with the remaining k-s):  g[k] = min_s  send(s) + max(g[s-1], g[k-s])."""

    def __init__(self, n: int, per: int, t_send: float, cap: int = TR_CAP):
        self.per, self.cap, self.t = per, cap, max(1.0, float(t_send))
        self.g = [0.0] * (n + 1)
        self.best = [0] * (n + 1)
        for k in range(1, n + 1):
            bt, bs = float("inf"), 1
            for s in range(1, k + 1):
                v = self.send_time(s) + max(self.g[s - 1], self.g[k - s])
                if v <= bt + 1e-9:                   # tie -> the bigger share (fewer sends from the same account)
                    bt, bs = v, s
            self.g[k], self.best[k] = bt, bs
        self.eta = self.g[n]

    def send_time(self, s: int) -> float:
        return len(_chunks(s * self.per, self.cap)) * self.t

    def split(self, members: List[int]) -> List[Tuple[int, List[int]]]:
        """members the holder must pay -> [(child, members_the_child_passes_on), ...] in sending order"""
        out, rest = [], list(members)
        while rest:
            s = self.best[len(rest)]
            group, rest = rest[:s], rest[s:]
            out.append((group[0], group[1:]))
        return out

    def preview(self, holder: int, members: List[int], t0: float = 0.0, out: Optional[list] = None) -> list:
        out = [] if out is None else out
        for child, sub in self.split(members):
            t0 += self.send_time(1 + len(sub))
            out.append({"from": holder, "to": child, "amount": (1 + len(sub)) * self.per, "at": int(round(t0))})
            self.preview(child, sub, t0, out)
        return out


def _can_send(uid: int) -> bool:
    return ACCOUNTS.get(uid) is not None and bool(ust(uid).get("chat"))


class CascadeJob(TransferJob):
    def __init__(self, owner: str, per: int, uids: List[int]):
        super().__init__(owner, fmt_amount(per), 1, uids)
        self.mode, self.per = "smart", per
        self.total = per * len(uids)
        self.planner = Cascade(len(uids), per, TR_T["send"])
        self.members = list(uids)
        self.leftover: Dict[int, int] = {}
        self.plan = self.planner.preview(int(owner), self.members)
        self.eta = int(self.planner.eta)
        self.by_uid = {it["uid"]: it for it in self.items}

    def view(self) -> dict:
        d = super().view()
        nm = lambda u: ust(u).get("name") or ("owner" if str(u) == self.owner else str(u))
        d.update(per=self.per, total=self.total, eta=self.eta,
                 plan=[{"from": nm(p["from"]), "to": nm(p["to"]), "amount": fmt_amount(p["amount"]), "at": p["at"]}
                       for p in self.plan],
                 leftover=[{"name": nm(u), "uid": u, "amount": fmt_amount(a)} for u, a in self.leftover.items() if a > 0])
        return d


async def _tr_chat(job, sender: int, client: TelegramClient):
    """The chat a transfer is typed in.  smart / each / topup: the sender's main group (as always).
    collect: the sender's OWN garden group; an account without a ready garden group uses the main group."""
    if getattr(job, "own_chat", False) and _own_group(sender):
        try:
            return await garden_chat(sender, client)
        except DEAD_ERRORS:
            raise
        except Exception as e:
            evt(sender, "TRANSFER", f"garden group unusable ({type(e).__name__}) -> main group", logging.WARNING)
    return await get_chat(sender, client)


async def _tr_send_one(job: CascadeJob, sender: int, to_uid: int, amount: int, it: dict) -> Tuple[str, str]:
    """ONE transfer of `amount` (<= TR_CAP) from `sender` to `to_uid` with the same retry rules as the normal mode.
    -> ('ok'|'fail'|'nofunds'|'unknown'|'dead'|'cancel', message)"""
    client = ACCOUNTS.get(sender)
    if client is None:
        return "dead", "اکانت فرستنده آنلاین نیست"
    try:
        chat = await _tr_chat(job, sender, client)
    except Exception as e:
        return "dead", f"گروه فرستنده پیدا نشد: {type(e).__name__}"
    cmd = f"{CONFIG['transfer_text']} {fmt_amount(amount)} {to_uid}"
    fails = colds = busy = canc = 0
    t0 = time.time()
    while not job.cancel:
        try:
            async with plock(sender):
                res, wait, msg = await transfer_once(sender, client, chat, cmd)
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            return "dead", "سشن فرستنده باطل شده"
        except FloodWaitError as e:
            res, wait, msg = "cooldown", int(getattr(e, "seconds", 30) or 30), "FloodWait تلگرام"
        except Exception as e:
            res, wait, msg = "fail", 0, f"{type(e).__name__}: {e}"
        if res == "ok":
            if getattr(job, "mode", "") != "collect":      # (collect runs many senders at once: its timings say nothing)
                TR_T["send"] = min(90.0, max(5.0, 0.7 * TR_T["send"] + 0.3 * (time.time() - t0)))   # the planner learns
            bal_add(sender, -amount)
            bal_add(to_uid, amount)
            evt(sender, "TRANSFER", f"{fmt_amount(amount)} -> {to_uid}")
            await _tr_sleep(job, 1.0)
            return "ok", msg
        if res == "cancelled":
            canc += 1
            it["msg"] = f"بات انتقال را لغو کرد؛ دوباره می‌فرستم ({canc}/8)"
            if canc > 8:
                return "fail", "بات مدام «انتقال لغو شد» می‌دهد"
            await _tr_sleep(job, 1.0)
        elif res == "busy":
            busy += 1
            it["msg"] = "انتقال قبلی هنوز باز است؛ در حال بستن…"
            if busy > 8:
                return "fail", "بات می‌گوید انتقال قبلی باز است و بسته نشد"
            try:
                async with plock(sender):
                    closed = await tr_clear_pending(sender, client, chat)
            except DEAD_ERRORS:
                return "dead", "سشن فرستنده باطل شده"
            except Exception as e:
                evt(sender, "TRANSFER", f"clear pending: {type(e).__name__}: {e}", logging.WARNING)
                closed = 0
            await _tr_sleep(job, 2 if closed else 6)
        elif res == "unknown":
            evt(sender, "TRANSFER", f"unconfirmed -> {to_uid}: {msg}", logging.WARNING)
            return "unknown", msg
        elif res == "cooldown":
            colds += 1
            if colds > 300:
                return "fail", "تایمر استراحت تمام نمی‌شود"
            it["status"], it["until"] = "waiting", time.time() + wait + 1
            it["msg"] = f"صبر {wait + 1} ثانیه (استراحت فرستنده)"
            await _tr_sleep(job, wait + 1)
            it["status"] = "running"
        else:
            q = squash(msg)
            if "موجودی" in q and "کافی" in q:
                return "nofunds", msg
            fails += 1
            it["msg"] = msg
            if fails >= 3:
                return "fail", msg
            await _tr_sleep(job, 3)
    return "cancel", "لغو شد"


async def _tr_send_amount(job: CascadeJob, sender: int, to_uid: int, amount: int, it: dict) -> Tuple[str, str]:
    parts = _chunks(amount)
    for n, part in enumerate(parts, 1):
        if len(parts) > 1:
            it["msg"] = f"بخش {n} از {len(parts)} ({fmt_amount(part)})"
        kind, msg = await _tr_send_one(job, sender, to_uid, part, it)
        if kind != "ok":
            if n > 1 and kind in ("fail", "nofunds"):
                return "partial", f"فقط {n - 1} بخش از {len(parts)} منتقل شد؛ دستی چک کن"
            return kind, msg
    return "ok", ""


async def _tr_distribute(job: CascadeJob, sender: int, sends: List[Tuple[int, List[int]]], tasks: List[asyncio.Task]) -> None:
    """`sender` holds the money of all `sends`.  Pays the children one after another; every child that got its money
    starts passing on ITS group at once (own task) -> everybody works in parallel."""
    per, items = job.per, job.by_uid
    nm = lambda u: ust(u).get("name") or str(u)
    queue = list(sends)

    def fail_group(child: int, sub: List[int], msg: str, safe: bool = True) -> None:
        for u in [child] + sub:                        # remembered: `src` still holds their money, `safe` = may be repeated
            items[u]["status"], items[u]["msg"] = "error", msg
            items[u]["safe"], items[u]["src"] = safe, sender

    while queue and not job.cancel:
        child, sub = queue.pop(0)
        if sub and not _can_send(child):               # a child that cannot pass money on is paid only its own share
            queue = job.planner.split(sub) + queue
            sub = []
        it = items[child]
        amount = (1 + len(sub)) * per
        it["status"], it["from"] = "running", sender
        it["msg"] = f"در حال دریافت {fmt_amount(amount)} از {nm(sender)}"
        kind, msg = await _tr_send_amount(job, sender, child, amount, it)
        if kind == "ok":
            it["status"], it["done"], it["msg"] = "done", 1, f"{fmt_amount(per)} دریافت شد · از {nm(sender)}"
            if sub:
                tasks.append(asyncio.create_task(_tr_distribute(job, child, job.planner.split(sub), tasks)))
        elif kind in ("unknown", "partial"):           # money may have moved -> never pay it twice
            fail_group(child, sub, msg, safe=False)
        elif kind == "dead":                           # the sender itself is gone: its money stays in it
            queue.insert(0, (child, sub))
            break
        elif kind == "nofunds":
            fail_group(child, sub, "موجودی فرستنده کافی نیست")
        elif kind == "cancel":
            queue.insert(0, (child, sub))
            break
        else:                                          # this child failed for sure -> the sender pays its group itself
            it["status"], it["msg"] = "error", msg
            it["safe"], it["src"] = True, sender
            job.leftover[sender] = job.leftover.get(sender, 0) + per       # the child's own share stays with the sender
            if sub:
                queue = job.planner.split(sub) + queue
    if queue:                                          # stopped early: say where the undistributed money stays
        owed = sum((1 + len(sub)) * per for _, sub in queue)
        job.leftover[sender] = job.leftover.get(sender, 0) + owed
        for child, sub in queue:
            fail_group(child, sub, "لغو شد" if job.cancel else f"ارسال نشد · پول در {nm(sender)} مانده")
        evt(sender, "TRANSFER", f"undistributed {fmt_amount(owed)} stays here", logging.WARNING)


async def _cascade_retry(job: CascadeJob, owner_uid: int) -> None:
    """End of a smart distribution: every account that did not get its share (and is safe to repeat) is paid again,
    first by the account that still holds its money, then by the owner."""
    job.retry_rounds = TR_RETRY_ROUNDS
    nm = lambda u: ust(u).get("name") or str(u)
    for rnd in range(1, TR_RETRY_ROUNDS + 1):
        if job.cancel:
            return
        todo = [it for it in job.items if it["status"] == "error" and it.get("safe") and it["uid"] != owner_uid]
        if not todo:
            return
        job.retry_round = rnd
        evt(owner_uid, "TRANSFER", f"smart retry round {rnd}/{TR_RETRY_ROUNDS}: {len(todo)} remembered account(s)")
        for it in todo:
            it["status"], it["msg"] = "waiting", f"در حافظه · تلاش مجدد {rnd}/{TR_RETRY_ROUNDS} بعد از چند ثانیه"
        await _tr_sleep(job, TR_RETRY_PAUSE)
        for it in todo:
            if job.cancel:
                return
            uid = it["uid"]
            it["tries"] = int(it.get("tries") or 0) + 1
            for src in dict.fromkeys([it.get("src"), owner_uid]):
                if not src or src == uid or ACCOUNTS.get(src) is None:
                    continue
                it["status"], it["msg"] = "running", f"تلاش مجدد از {nm(src)}"
                kind, msg = await _tr_send_amount(job, src, uid, job.per, it)
                if kind == "ok":
                    it["status"], it["done"], it["msg"] = "done", 1, f"{fmt_amount(job.per)} دریافت شد · تلاش مجدد از {nm(src)}"
                    if job.leftover.get(src, 0) >= job.per:
                        job.leftover[src] -= job.per
                    break
                if kind in ("unknown", "partial"):     # may have been paid -> never again
                    it["status"], it["msg"], it["safe"] = "error", msg, False
                    break
                it["status"], it["msg"] = "error", msg
                if kind == "cancel":
                    return


async def run_cascade(job: CascadeJob) -> None:
    owner_uid = int(job.owner)
    tasks: List[asyncio.Task] = []
    try:
        if ACCOUNTS.get(owner_uid) is None:
            for it in job.items:
                it["status"], it["msg"] = "error", "اکانت owner آنلاین نیست"
            return
        evt(owner_uid, "TRANSFER", f"smart: {fmt_amount(job.per)} × {len(job.items)} = {fmt_amount(job.total)} · "
                                   f"{len(job.plan)} transfers · eta ~{job.eta}s")
        await _tr_distribute(job, owner_uid, job.planner.split(job.members), tasks)
        while True:                                    # the children's tasks (they may spawn more)
            pending = [t for t in tasks if not t.done()]
            if not pending:
                break
            await asyncio.gather(*pending, return_exceptions=True)
        if not job.cancel:
            await _cascade_retry(job, owner_uid)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(owner_uid, "CRASH", f"cascade: {type(e).__name__}: {e}", logging.ERROR)
    finally:
        for t in tasks:
            if not t.done():
                t.cancel()
        for it in job.items:
            if it["status"] in ("queued", "running", "waiting"):
                it["status"], it["msg"] = "error", "لغو شد" if job.cancel else "ارسال نشد"
        job.done = True
        _tr_mem_save(job)
        c = collections.Counter(i["status"] for i in job.items)
        try:
            lo = "".join(f"\n⚠️ {fmt_amount(a)} هنوز در {ust(u).get('name') or u} مانده" for u, a in job.leftover.items() if a > 0)
            await notify(owner_uid, f"💸 توزیع هوشمند تمام شد: {c['done']} از {len(job.items)} اکانت {fmt_amount(job.per)} گرفتند"
                                    f"{' · ' + str(c['error']) + ' خطا' if c['error'] else ''}{lo}")
        except Exception:
            pass
