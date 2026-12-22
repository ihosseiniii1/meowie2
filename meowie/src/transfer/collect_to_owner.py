

# ---------------------------------------------------------------------------
# COLLECT   (every account -> the OWNER; `keep` stays in each account, the rest is sent)
# ---------------------------------------------------------------------------
# Each account types «انتقال میویی <amount> <owner id>» in ITS OWN garden group (main group when it has none), presses
# the green button, waits out cooldowns, and splits big amounts into <= TR_CAP transfers.  Several accounts work at
# the same time (each one has its own cooldown).  A failure is remembered and only what is STILL missing is sent again
# at the end; an «unknown» result (clicked, never confirmed) is never repeated, so nothing is paid twice.
COLLECT_PAR_MAX = 20


def plan_collect(rows: List[Tuple[int, Optional[int], bool, bool]], keep: int) -> Tuple[List[Tuple[int, int, int]], List[Tuple[int, str]]]:
    """rows = [(uid, balance or None, online, has_chat)] -> (plan [(uid, amount_to_send, balance)] richest first,
    skipped [(uid, reason)])"""
    plan: List[Tuple[int, int, int]] = []
    skipped: List[Tuple[int, str]] = []
    for u, b, online, has_chat in rows:
        if not online:
            skipped.append((u, "اکانت آنلاین نیست"))
        elif not has_chat:
            skipped.append((u, "گروهی ندارد (نه گروه باغچه، نه گروه اصلی)"))
        elif b is None:
            skipped.append((u, "موجودی هنوز خوانده نشده (بعد از اولین میو معلوم می‌شود)"))
        elif b <= keep:
            skipped.append((u, f"موجودی {b:,} بیشتر از مقدار ماندنی نیست"))
        else:
            plan.append((u, b - keep, b))
    plan.sort(key=lambda r: (-r[1], r[0]))
    return plan, skipped


class CollectJob(TransferJob):
    """`items` = the SENDERS; `owner` = the account that RECEIVES everything."""
    def __init__(self, owner: str, keep: int, par: int, plan: List[Tuple[int, int, int]], skipped: List[Tuple[int, str]]):
        super().__init__(owner, fmt_amount(keep), 1, [u for u, _, _ in plan] + [u for u, _ in skipped])
        self.mode, self.keep, self.par = "collect", keep, par
        self.own_chat = True                                # _tr_chat: own garden group first
        self.total = sum(a for _, a, _ in plan)
        self.collected = 0
        want = {u: (a, b) for u, a, b in plan}
        why = dict(skipped)
        for it in self.items:
            if it["uid"] in want:
                a, b = want[it["uid"]]
                it["amount"], it["sent"], it["need"] = a, 0, 1
                it["msg"] = f"{fmt_amount(a)} در صف · موجودی فعلی {b:,}"
            else:
                it["status"], it["msg"] = "skipped", why.get(it["uid"], "")

    def memory(self) -> list:
        out = []
        for it in self.items:
            if it["status"] == "error":
                out.append({"uid": it["uid"], "name": it["name"] or str(it["uid"]), "msg": it["msg"],
                            "left": max(0, int(it.get("amount") or 0) - int(it.get("sent") or 0)),
                            "tries": int(it.get("tries") or 0), "safe": bool(it.get("safe", True))})
        return out

    def view(self) -> dict:
        d = super().view()
        d.update(keep=fmt_amount(self.keep), par=self.par, total=fmt_amount(self.total),
                 collected=fmt_amount(self.collected))
        return d


async def _collect_one(job: CollectJob, it: dict) -> None:
    """ONE account -> owner: everything above `keep` that is not confirmed yet (a retry sends only what is still missing)."""
    uid, dest = it["uid"], int(job.owner)
    left = int(it["amount"]) - int(it.get("sent") or 0)
    it["status"], it["safe"] = "running", True
    parts = _chunks(left) if left > 0 else []
    for n, part in enumerate(parts, 1):
        if job.cancel:
            return
        it["msg"] = f"در حال ارسال {fmt_amount(part)} به owner" + (f" · بخش {n} از {len(parts)}" if len(parts) > 1 else "")
        kind, msg = await _tr_send_one(job, uid, dest, part, it)
        if kind == "ok":
            it["sent"] = int(it.get("sent") or 0) + part
            job.collected += part
            continue
        sent = int(it.get("sent") or 0)
        if kind == "nofunds":                               # the real balance is lower than the stored one
            if sent:
                it["status"], it["done"] = "done", 1
                it["msg"] = f"{fmt_amount(sent)} منتقل شد · بقیه موجود نبود"
            else:
                it["status"], it["msg"] = "skipped", "موجودی واقعی کمتر از موجودی ثبت‌شده بود"
            return
        if kind == "cancel":
            return
        pre = f"{fmt_amount(sent)} از {fmt_amount(it['amount'])} منتقل شد · " if sent else ""
        if kind == "dead":
            it["status"], it["msg"], it["dead"] = "error", pre + "سشن یا گروه این اکانت در دسترس نیست", True
        elif kind == "unknown":                             # money MAY have moved -> never repeated
            it["status"], it["msg"], it["safe"] = "error", pre + msg, False
        else:                                               # 'fail': nothing was paid for this part -> may be repeated
            it["status"], it["msg"] = "error", pre + msg
        return
    it["status"], it["done"] = "done", 1
    it["msg"] = f"{fmt_amount(it['sent'])} به owner منتقل شد" if it.get("sent") else "چیزی برای انتقال نمانده بود"


async def run_collect(job: CollectJob) -> None:
    owner_uid = int(job.owner)
    sem = asyncio.Semaphore(max(1, int(job.par)))

    async def one(it: dict) -> None:
        async with sem:
            if job.cancel:
                return
            try:
                await _collect_one(job, it)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                it["status"], it["msg"] = "error", f"{type(e).__name__}: {e}"
                evt(it["uid"], "TRANSFER", f"collect crashed: {type(e).__name__}: {e}", logging.ERROR)

    try:
        todo = [it for it in job.items if it["status"] == "queued"]
        evt(owner_uid, "TRANSFER", f"collect: keep {fmt_amount(job.keep)} · {len(todo)} accounts · "
                                   f"total {fmt_amount(job.total)} · {job.par} at a time")
        await asyncio.gather(*[one(it) for it in todo])
        job.retry_rounds = TR_RETRY_ROUNDS                  # the job's MEMORY: failed accounts are tried again
        for rnd in range(1, TR_RETRY_ROUNDS + 1):
            if job.cancel:
                break
            again = [it for it in job.items if it["status"] == "error" and it.get("safe", True) and not it.get("dead")]
            if not again:
                break
            job.retry_round = rnd
            evt(owner_uid, "TRANSFER", f"collect retry round {rnd}/{TR_RETRY_ROUNDS}: {len(again)} remembered account(s)")
            for it in again:
                it["status"], it["msg"] = "waiting", f"در حافظه · تلاش مجدد {rnd}/{TR_RETRY_ROUNDS} بعد از چند ثانیه"
            await _tr_sleep(job, TR_RETRY_PAUSE)
            for it in again:
                it["tries"] = int(it.get("tries") or 0) + 1
            await asyncio.gather(*[one(it) for it in again])
        _tr_finalize(job, False)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(owner_uid, "CRASH", f"collect: {type(e).__name__}: {e}", logging.ERROR)
        _tr_finalize(job, False)
    finally:
        job.done = True
        _tr_mem_save(job)
        try:
            c = collections.Counter(i["status"] for i in job.items)
            bad = job.memory()
            lines = "".join(f"\n❌ {esc(x['name'])} — {esc(x['msg'])[:80]}{'' if x['safe'] else ' (دستی چک کن)'}" for x in bad[:15])
            await notify(owner_uid, f"📥 جمع‌آوری تمام شد: {fmt_amount(job.collected)} به owner رسید · "
                                    f"{c['done']} اکانت موفق · {len(bad)} ناموفق{lines}")
        except Exception:
            pass


async def h_transfer(request: web.Request) -> web.Response:
    d = await body(request)
    m_ = str(d.get("mode") or "").lower()
    mode = m_ if m_ in ("smart", "topup", "collect") else "each"
    owner = re.sub(r"\D", "", str(d.get("owner_id") or ""))
    amount = str(d.get("amount") or "").strip().replace(",", "").replace(" ", "")
    try:
        times = int(d.get("times") or 1)
    except (TypeError, ValueError):
        return fail("تعداد نامعتبر")
    if not re.fullmatch(r"\d{5,15}", owner):
        return fail("آیدی عددی owner نامعتبر است")
    if not _AMOUNT_RE.match(amount):
        return fail("مبلغ نامعتبر (مثل 100k یا 1m یا 50000)")
    if mode == "each" and not 1 <= times <= 50:
        return fail("تعداد انتقال برای هر اکانت باید بین 1 تا 50 باشد")
    if any(not j.done for j in TRANSFER_JOBS.values()):
        return fail("یک انتقال دیگر در حال انجام است")
    if mode == "collect":                                 # the owner only RECEIVES here: it must be a panel account, online or not
        if int(owner) not in known_uids():
            return fail("owner (گیرنده) باید یکی از اکانت‌های پنل باشد")
    elif int(owner) not in ACCOUNTS:
        return fail("اکانت owner باید داخل پنل اضافه شده و آنلاین باشد (انتقال از طرف خود owner انجام می‌شود)")
    targets = [u for u in known_uids() if u != int(owner)]
    if not targets:
        return fail("هیچ اکانت دیگری برای دریافت وجود ندارد")
    if mode == "collect":
        keep = parse_amount(amount)                        # 0 is allowed: send everything
        try:
            par = int(d.get("par") or CONFIG.get("collect_par") or 5)
        except (TypeError, ValueError):
            return fail("تعداد همزمانی نامعتبر است")
        par = max(1, min(par, COLLECT_PAR_MAX))
        rows = [(u, bal_of(u), ACCOUNTS.get(u) is not None, _own_group(u) or bool(ust(u).get("chat"))) for u in targets]
        plan3, skipped = plan_collect(rows, keep)
        if not plan3:
            unk = sum(1 for _, m in skipped if "خوانده نشده" in m)
            return fail("هیچ اکانتی بیشتر از مقدار ماندنی ندارد" + (f" ({unk} اکانت موجودی نامشخص دارند)" if unk else ""))
        CONFIG["owner_id"], CONFIG["collect_keep"], CONFIG["collect_par"], CONFIG["owner_mode"] = owner, amount.lower(), par, "collect"
        save_config()
        job: TransferJob = CollectJob(owner, keep, par, plan3, skipped)
        runner = run_collect(job)
    elif mode == "topup":
        thr = parse_amount(amount)
        if thr < 1:
            return fail("حداقل موجودی نامعتبر است (مثل 50k)")
        bs = str(d.get("budget") or "").strip().replace(",", "").replace(" ", "")
        budget = 0
        if bs:
            if not _AMOUNT_RE.match(bs) or parse_amount(bs) < 1:
                return fail("کل مبلغ قابل پخش نامعتبر است (مثل 500k) - یا خالی بگذار")
            budget = parse_amount(bs)
        rows: List[Tuple[int, int]] = []
        skipped: List[Tuple[int, str]] = []
        for u in targets:
            b = bal_of(u)
            if b is None:
                skipped.append((u, "موجودی هنوز خوانده نشده (بعد از اولین میو معلوم می‌شود)"))
            elif b >= thr:
                skipped.append((u, f"موجودی {b:,} کافی است"))
            else:
                rows.append((u, b))
        plan2 = plan_topup(rows, thr, budget)
        if not plan2:
            unk = sum(1 for _, m in skipped if "خوانده نشده" in m)
            return fail("هیچ اکانتی زیر این حداقل نیست" + (f" ({unk} اکانت موجودی نامشخص دارند)" if unk else ""))
        bmap = dict(rows)
        CONFIG["owner_id"], CONFIG["owner_min"], CONFIG["owner_budget"], CONFIG["owner_mode"] = owner, amount.lower(), bs.lower(), "topup"
        save_config()
        job = TopupJob(owner, thr, budget, [(u, a, bmap[u]) for u, a in plan2], skipped)
        runner = run_topup(job)
    elif mode == "smart":
        per = parse_amount(amount)
        if per < 1:
            return fail("مبلغ نهایی هر اکانت نامعتبر است (مثل 50k)")
        targets.sort(key=lambda u: 0 if _can_send(u) else 1)         # accounts that can pass money on come first
        CONFIG["owner_id"], CONFIG["owner_per"], CONFIG["owner_mode"] = owner, amount.lower(), "smart"
        save_config()
        job = CascadeJob(owner, per, targets)
        runner = run_cascade(job)
    else:
        CONFIG["owner_id"], CONFIG["owner_amount"], CONFIG["owner_times"], CONFIG["owner_mode"] = owner, amount.lower(), times, "each"
        save_config()
        job = TransferJob(owner, amount.lower(), times, targets)
        runner = run_transfer(job)
    TRANSFER_JOBS[job.id] = job
    for k in [k for k, j in TRANSFER_JOBS.items() if j.done and k != job.id][:-3]:
        TRANSFER_JOBS.pop(k, None)
    spawn(runner, f"transfer-{job.id}")
    return ok(**job.view())


async def h_transfer_get(request: web.Request) -> web.Response:
    job = TRANSFER_JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این انتقال پیدا نشد", 404)
    return ok(**job.view())


async def h_transfer_cancel(request: web.Request) -> web.Response:
    job = TRANSFER_JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این انتقال پیدا نشد", 404)
    job.cancel = True
    return ok(**job.view())
