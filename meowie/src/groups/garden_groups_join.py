

def _gg_targets() -> Dict[int, dict]:
    """every BUILT garden group (it exists and has an invite link; the bots are added only AFTER everybody joined):
    gid -> {owner, link, title, creator}"""
    out: Dict[int, dict] = {}
    for u, st in list(_ST.items()):
        gid, link = int(st.get("g_gid") or 0), st.get("g_link") or ""
        if gid and link:
            out[gid] = {"owner": u, "link": link, "title": st.get("g_title") or str(u), "creator": int(st.get("g_creator") or 0)}
    return out


def _gg_have(uid: int, tg: Dict[int, dict]) -> set:
    """target groups this account is a member of (the ones it created and the recorded joins - its OWN group too:
    an account whose group was created by another account really has to join it)"""
    j = set(ust(uid).get("g_joined") or [])
    return {g for g, t in tg.items() if g in j or t["creator"] == uid}


def _gg_pending(uid: int, tg: Dict[int, dict]) -> List[int]:
    have = _gg_have(uid, tg)
    return [g for g in tg if g not in have]


def _gg_mark_joined(uid: int, gid: int) -> None:
    s = ust(uid)
    j = s.get("g_joined")
    if not isinstance(j, list):
        j = s["g_joined"] = []
    if gid and gid not in j:
        j.append(int(gid))
        ust_save(uid)


def _gg_fail(gid: int, t: dict, reason: str, perm: bool) -> dict:
    return {"gid": gid, "title": t.get("title") or str(gid), "reason": reason, "perm": bool(perm)}


async def _gg_join_batch(job: "GGroupJob", a: int, client: TelegramClient, tg: Dict[int, dict], todo: List[int],
                         fails: Dict[int, dict]) -> tuple:
    """One pass: the account joins every group of `todo`.  It joins `gg_join_acc_par` groups at the same moment and a
    group lets `gg_join_group_par` accounts in at the same moment (default 10 / 10, both adjustable, no artificial
    pauses).  A dead (expired / revoked) invite link is replaced by a new one and the join is repeated at once.
    -> (stop, long_flood_seconds, flood_kind)   stop = nothing more can be done for this account now"""
    try:
        acc_par = max(1, min(200, int(CONFIG.get("gg_join_acc_par") or GG_JOIN_PAR)))
    except (TypeError, ValueError):
        acc_par = GG_JOIN_PAR
    sem = asyncio.Semaphore(acc_par)
    fl = {"until": 0.0, "long": 0, "stop": "", "kind": ""}
    it = job.by_uid[a]

    async def one(gid: int) -> None:
        t = tg[gid]
        try:
            kind, val = parse_invite(t["link"])
        except ValueError as e:
            new = await _gg_renew_link(gid, t["link"])          # no / broken link -> make a new one
            try:
                kind, val = parse_invite(new)
                t["link"] = new
            except ValueError:
                fails[gid] = _gg_fail(gid, t, str(e), True)
                return
        renews = 0
        async with sem:
            for _ in range(8):
                if job.cancel or fl["long"] or fl["stop"] == "dead":
                    return
                if fl["stop"]:                                   # e.g. the account reached Telegram's group limit
                    fails[gid] = _gg_fail(gid, t, fl["stop"], True)
                    return
                d = fl["until"] - time.time()
                if d > 0:
                    await asyncio.sleep(d)
                if GG_JOIN_JITTER[1] > 0:
                    await asyncio.sleep(random.uniform(*GG_JOIN_JITTER))
                try:
                    async with _gg_gate(gid):
                        st, _ent = await asyncio.wait_for(join_fast(client, kind, val), 60)
                except asyncio.CancelledError:
                    raise
                except DEAD_ERRORS:
                    fl["stop"] = "dead"
                    it["join_msg"] = "سشن باطل شده"
                    return
                except tgerr.UserAlreadyParticipantError:
                    st = "already"                               # = success
                except FloodWaitError as e:
                    sec = int(getattr(e, "seconds", 5) or 5)
                    if sec <= GG_JOIN_FLOOD_SHORT:
                        fl["until"] = max(fl["until"], time.time() + sec)
                        continue
                    fl["long"] = max(fl["long"], sec)
                    fl["kind"] = _flood_kind(e)
                    return
                except asyncio.TimeoutError:
                    fails[gid] = _gg_fail(gid, t, "timeout", False)
                    return
                except Exception as e:
                    nm = type(e).__name__
                    if nm in ("InviteHashExpiredError", "InviteHashInvalidError") and renews < 2:
                        renews += 1
                        new = await _gg_renew_link(gid, t["link"])   # expired link -> a new one replaces it
                        if new:
                            try:
                                kind, val = parse_invite(new)
                                t["link"] = new
                                continue
                            except ValueError:
                                pass
                    fails[gid] = _gg_fail(gid, t, join_error(e), nm in _GG_JOIN_PERM)
                    if nm == "ChannelsTooMuchError":
                        fl["stop"] = join_error(e)
                    evt(a, "GGJOIN", f"{t['title']}: {nm}", logging.DEBUG)
                    return
                if st in ("joined", "already"):
                    _gg_mark_joined(a, gid)
                    fails.pop(gid, None)
                else:                                            # a join REQUEST was sent: retrying changes nothing
                    fails[gid] = _gg_fail(gid, t, "درخواست عضویت ارسال شد (تأیید نشده)", True)
                return
            fails[gid] = _gg_fail(gid, t, "FloodWait مکرر", False)

    await asyncio.gather(*[one(g) for g in todo])
    return bool(fl["stop"]) or bool(fl["long"]), int(fl["long"]), fl["kind"]


async def _gg_join_account(job: "GGroupJob", a: int) -> int:
    """All still-missing groups of ONE account (state `g_joined` decides, so this also continues after a restart).
    Failed joins are remembered and tried again in up to GG_JOIN_ROUNDS passes.  -> long FloodWait seconds (0 = none)"""
    it = job.by_uid.get(a)
    if it is None:
        return 0
    client = ACCOUNTS.get(a)
    if client is None:
        it["join_msg"] = "اکانت آفلاین است"
        return 0
    fails = job.jfail.setdefault(a, {})
    long_flood, fkind = 0, ""
    for rnd in range(1, GG_JOIN_ROUNDS + 1):
        tg = _gg_targets()
        todo = [g for g in _gg_pending(a, tg) if not (g in fails and fails[g]["perm"])]
        random.shuffle(todo)                              # every account starts with another group: the groups' gates fill evenly
        it["pending_joins"] = list(todo)                  # what is still missing (kept in memory for a later retry)
        if not todo or job.cancel:
            break
        it["join_msg"] = f"در حال جوین · دور {rnd}/{GG_JOIN_ROUNDS}" if rnd > 1 else "در حال جوین"
        stop, long_flood, fkind = await _gg_join_batch(job, a, client, tg, todo, fails)
        if stop or job.cancel:
            break
        if rnd < GG_JOIN_ROUNDS and any(g in fails and not fails[g]["perm"] for g in _gg_pending(a, tg)):
            if GG_JOIN_ROUND_PAUSE:
                await asyncio.sleep(GG_JOIN_ROUND_PAUSE * rnd)
    tg = _gg_targets()
    left = [g for g in _gg_pending(a, tg) if not (g in fails and fails[g]["perm"])]
    it["pending_joins"] = left
    if long_flood:
        it["flood_until"] = time.time() + long_flood
        it["join_msg"] = f"FloodWait ({fkind}) · {len(left)} جوین بعد از پایان فلود خودکار ادامه پیدا می‌کند"
        _gg_set_flood(a, long_flood, fkind or "ImportChatInviteRequest")
    else:
        it["flood_until"] = 0
        if float(ust(a).get("g_flood_until") or 0):
            ust(a)["g_flood_until"], ust(a)["g_flood_kind"] = 0.0, ""
            ust_save(a)
        bad = sum(1 for g in _gg_pending(a, tg) if g in fails)
        it["join_msg"] = "" if not _gg_pending(a, tg) else (f"{bad} جوین ناموفق" if bad else "ناقص")
    _gg_refresh(job)
    return long_flood if long_flood else 0


def _gg_defer(job: "GGroupJob", a: int, delay: float) -> None:
    """Long FloodWait: the account's remaining joins wait (in memory) and are retried when the flood is over."""
    key = (job.id, a)
    t = _GG_RESUME.get(key)
    if t is not None and not t.done():
        return

    async def run() -> None:
        d = delay
        try:
            while d and not job.cancel:
                await asyncio.sleep(d)
                d = await _gg_join_account(job, a)
        finally:
            _GG_RESUME.pop(key, None)
    _GG_RESUME[key] = spawn(run(), f"ggresume-{a}")


def _gg_refresh(job: "GGroupJob") -> None:
    """A group counts as «ready» only when it is built, has its bots AND every online account is a member."""
    if job.phase == "build":
        return
    tg = _gg_targets()
    joiners = [it["uid"] for it in job.items if it["status"] != "skipped"]
    have = {u: _gg_have(u, tg) for u in joiners}
    for it in job.items:
        gid = int(ust(it["uid"]).get("g_gid") or 0)
        if gid in tg and it["status"] in ("done", "partial"):
            miss = sum(1 for u in joiners if gid not in have[u])
            it["join_miss"] = miss
            if miss:
                it["status"], it["msg"] = "partial", f"ساخته شد · {miss} اکانت هنوز جوین نشده‌اند"
            else:
                it["status"], it["msg"] = "done", "آماده · همه‌ی اکانت‌ها عضو هستند"


def _gg_wake_all(job: "GGroupJob") -> None:
    for ev in job.wake.values():
        ev.set()


async def _gg_join_stream(job: "GGroupJob", a: int) -> int:
    """The join worker of ONE account.  It does not wait for the building to finish: it joins every group the moment
    that group exists (so accounts whose own group is not built yet are busy with the built groups meanwhile) and
    sleeps only when there is nothing to join.  -> long FloodWait seconds (0 = none)"""
    ev = job.wake.setdefault(a, asyncio.Event())
    tried: set = set()
    while not job.cancel:
        ev.clear()                                           # clear BEFORE looking: a group built meanwhile re-sets it
        finished = job.build_done
        tg = _gg_targets()
        fails = job.jfail.get(a, {})
        fresh = [g for g in _gg_pending(a, tg) if g not in tried and not (g in fails and fails[g]["perm"])]
        if fresh:
            tried.update(fresh)
            r = await _gg_join_account(job, a)
            if r:
                return r
            continue
        if finished:
            return 0
        await ev.wait()
    return 0


async def _gg_join_phase(job: "GGroupJob", streams: List["asyncio.Task"], joiners: List[int]) -> None:
    """Waits for the join streams (they started together with the building); long floods are resumed later."""
    res = await asyncio.gather(*streams, return_exceptions=True)
    for u, r in zip(joiners, res):
        if isinstance(r, BaseException):
            if isinstance(r, asyncio.CancelledError):
                raise r
            job.by_uid[u]["join_msg"] = f"{type(r).__name__}"
            evt(u, "GGJOIN", f"{type(r).__name__}: {r}", logging.WARNING)
        elif r and not job.cancel:
            _gg_defer(job, u, r)
    _gg_refresh(job)


class GGroupJob:
    def __init__(self, owner: int, uids: List[int], joins_only: bool = False, fix: bool = False):
        self.fix = fix                                # «رفع مشکل گروه‌ها»: links + joins + member count + bots (never builds)
        self.id = secrets.token_urlsafe(8)
        self.owner, self.created, self.finished = owner, time.time(), 0.0
        self.cancel = False
        self.done = False
        self.joins_only = joins_only                  # «تکمیل جوین‌ها»: no building, only the missing joins
        self.phase = "join" if joins_only else "build"
        self.jfail: Dict[int, Dict[int, dict]] = {}   # uid -> gid -> failed join (reason, permanent?)
        self.build_done = joins_only                  # all groups are built (joins stream while groups are still being built)
        self.wake: Dict[int, asyncio.Event] = {}      # uid -> «a new group exists» signal for that account's join stream
        self.channels: Dict[int, tuple] = {}          # uid -> (creator uid, channel): built groups that still wait for their bots
        self.bad: Dict[int, str] = {}            # accounts that could NOT create groups -> reason
        self.tasks: List[asyncio.Task] = []
        self.pending: List[int] = []
        self.items: List[dict] = []
        for u in uids:
            s = ust(u)
            it = {"uid": u, "name": s.get("name") or "", "title": s.get("g_title") or "", "link": s.get("g_link") or "",
                  "status": "queued", "msg": "", "creator": "", "resume": False}
            if ACCOUNTS.get(u) is None:
                it["status"], it["msg"] = "skipped", "آفلاین"
            elif fix and s.get("g_ok") and s.get("g_gid"):
                it["status"], it["msg"] = "queued", "در صف بررسی"            # built already: links / joins / member count only
            elif s.get("g_ok") and s.get("g_gid") and not fix:
                it["status"], it["msg"] = "done", "از قبل آماده"
            elif joins_only:
                it["status"], it["msg"] = "error", "گروه این اکانت هنوز ساخته نشده"
            else:
                cu = int(s.get("g_creator") or 0)
                it["resume"] = bool(s.get("g_gid") and cu and ACCOUNTS.get(cu) is not None)   # half-built group: finish it
                self.pending.append(u)
            self.items.append(it)
        self.by_uid = {it["uid"]: it for it in self.items}

    def take(self, cu: int) -> Optional[int]:
        """next account for creator `cu`: its own half-built groups first, then its own group, then anybody's"""
        for u in self.pending:
            if self.by_uid[u]["resume"] and int(ust(u).get("g_creator") or 0) == cu:
                self.pending.remove(u)
                return u
        if cu in self.pending and not self.by_uid[cu]["resume"]:
            self.pending.remove(cu)
            return cu
        for u in self.pending:
            if not self.by_uid[u]["resume"]:
                self.pending.remove(u)
                return u
        return None

    def view(self) -> dict:
        c = collections.Counter(i["status"] for i in self.items)
        end = self.finished or time.time()
        tg = _gg_targets()
        j_done = j_need = j_inc = j_fail = 0
        for it in self.items:
            u = it["uid"]
            h = len(_gg_have(u, tg))
            it["join_have"], it["join_need"] = h, len(tg)
            it["join_fail"] = list(self.jfail.get(u, {}).values())
            if it["status"] != "skipped":
                j_done += h
                j_need += len(tg)
                j_inc += 1 if h < len(tg) else 0
                j_fail += len(it["join_fail"])
        return {"id": self.id, "done": self.done, "cancelled": self.cancel, "owner": self.owner,
                "elapsed": round(end - self.created, 1), "bots": gg_bots(), "phase": self.phase, "joins_only": self.joins_only,
                "fix": self.fix,
                "counts": {"total": len(self.items), "ok": c["done"], "partial": c["partial"], "error": c["error"], "small": c["small"],
                           "skipped": c["skipped"], "left": c["queued"] + c["running"]},
                "join": {"done": j_done, "total": j_need, "incomplete": j_inc, "failed": j_fail},
                "bad": [{"uid": u, "name": ust(u).get("name") or str(u), "msg": m} for u, m in self.bad.items()],
                "items": self.items}


async def _gg_acting(t: int):
    """(account, channel) that can look at / manage the garden group of account `t`: its creator first (admin), else the owner"""
    s = ust(t)
    for c in dict.fromkeys(x for x in (int(s.get("g_creator") or 0), t) if x):
        cl = ACCOUNTS.get(c)
        if cl is None:
            continue
        try:
            return c, await _gg_entity(cl, int(s["g_gid"]), s.get("g_link") or "")
        except DEAD_ERRORS:
            continue
        except Exception:
            continue
    return None


async def _gg_bots_phase(job: GGroupJob) -> None:
    """LAST step: when every account joined every group, the creator of each group adds the bots and makes them admin.
    The bots only work in groups with at least `gg_min_members` (25) members -> a smaller group gets NO bots: it is
    marked «small» (its garden stays paused) and is added later by «رفع مشکل گروه‌ها» once it has enough members.
    A group becomes «ready» (g_ok -> the garden runs in it) only after that."""
    names = gg_bots()
    need = _gg_min()
    todo: List[int] = list(job.channels)
    if job.fix:
        todo += [it["uid"] for it in job.items if it["status"] == "queued" and ust(it["uid"]).get("g_gid") and it["uid"] not in job.channels
                 and it["uid"] not in job.pending]

    async def one(t: int) -> None:
        it, s = job.by_uid[t], ust(t)
        tgt = job.channels.get(t) or await _gg_acting(t)
        if tgt is None:
            it["status"], it["msg"] = "error", "سازنده‌ی گروه آفلاین است"
            return
        cu, channel = tgt
        try:
            cnt = await _gg_member_count(ACCOUNTS[cu], channel)
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            it["status"], it["msg"] = "error", "ربات‌ها: سشن سازنده باطل شده"
            return
        except Exception as e:
            it["status"], it["msg"] = "error", f"شمارش اعضا ناموفق: {type(e).__name__}"
            return
        it["members"] = cnt
        if cnt < need:
            s["g_ok"], s["g_small"] = False, cnt
            _GG_ENT.pop(t, None)
            ust_save(t)
            it["status"], it["msg"] = "small", f"فقط {cnt} عضو دارد · ربات‌ها از {need} عضو به بالا کار می‌کنند، پس هنوز اضافه نشدند"
            evt(t, "GGROUP", f"{it['title'] or s.get('g_title')}: {cnt}/{need} members -> bots NOT added", logging.WARNING)
            return
        s["g_small"] = 0
        problems: List[str] = []
        for attempt in range(1, GG_TRIES + 1):
            cclient = ACCOUNTS.get(cu)
            if job.cancel or cclient is None:
                problems = ["سازنده‌ی گروه آفلاین است" if not job.cancel else "لغو شد"]
                break
            try:
                bad = await _gg_setup_bots(cclient, channel, names)
                problems = ["ربات‌ها: " + "، ".join(bad)] if bad else []
            except asyncio.CancelledError:
                raise
            except DEAD_ERRORS:
                problems = ["ربات‌ها: سشن سازنده باطل شده"]
                break
            except Exception as e:
                problems = [f"ربات‌ها: {type(e).__name__}"]
            if not problems:
                break
            it["msg"] = f"تلاش {attempt}/{GG_TRIES}: " + " | ".join(problems)
        if not problems and int(s.get("g_gid") or 0) not in _gg_have(t, _gg_targets()):
            problems = ["اکانت هنوز عضو گروه خودش نیست"]
        if not problems:
            s["g_ok"] = True
            _GG_ENT.pop(t, None)
            ust_save(t)
            it["status"], it["msg"] = "done", f"آماده · {cnt} عضو · {len(names)} ربات ادمین"
            evt(t, "GGROUP", f"{it['title'] or s.get('g_title')} ready ({it['link'] or s.get('g_link')})")
            wake(t, "garden")
        else:
            it["status"], it["msg"] = "error", " | ".join(problems)

    await asyncio.gather(*[one(t) for t in todo], return_exceptions=True)


async def _gg_make(job: GGroupJob, cu: int, client: TelegramClient, t: int) -> bool:
    """Creates (or resumes) the group of account `t` with creator `cu`.  -> False = this creator cannot create groups."""
    it, s = job.by_uid[t], ust(t)
    it["status"], it["creator"] = "running", ust(cu).get("name") or str(cu)
    if it["resume"]:
        try:
            channel = await _gg_entity(client, int(s["g_gid"]), s.get("g_link") or "")
        except DEAD_ERRORS:
            raise
        except (ValueError, tgerr.ChannelPrivateError, tgerr.ChannelInvalidError):
            it["resume"] = False                              # the old group is gone -> a fresh one below
            s["g_gid"], s["g_ok"] = 0, False
        except Exception as e:                                # network / flood: the group may well exist -> keep it
            it["status"], it["msg"] = "error", f"گروه فعلاً بررسی نشد ({type(e).__name__})؛ دوباره تلاش کن"
            return True
    if not it["resume"]:
        tclient = ACCOUNTS.get(t)
        if tclient is None:
            it["status"], it["msg"] = "error", "اکانت آفلاین است"
            return True
        title = gg_title(t, await _gg_label(t, tclient))
        if s.get("g_gid") and int(s.get("g_creator") or 0) == cu:          # an unusable old one of this creator
            try:
                old = await _gg_entity(client, int(s["g_gid"]), s.get("g_link") or "")
                await _gg_call(client, DeleteChannelRequest(old))
            except Exception:
                pass
        try:
            res = await _gg_call(client, CreateChannelRequest(title=title, about="", megagroup=True), tries=1)   # any error (flood too) = this account cannot create now -> others take over, no waiting
            channel = res.chats[0]
        except asyncio.CancelledError:
            raise
        except Exception as e:                                # this account cannot create groups right now
            if isinstance(e, FloodWaitError):
                _gg_set_flood(cu, int(getattr(e, "seconds", 60) or 60), _flood_kind(e))
            job.bad[cu] = f"{type(e).__name__}"
            it["status"], it["msg"] = "queued", f"سازنده {it['creator']} نتوانست بسازد ({type(e).__name__}) · به اکانت دیگر داده شد"
            job.pending.append(t)
            evt(cu, "GGROUP", f"cannot create groups: {type(e).__name__}: {e}", logging.WARNING)
            return False
        s["g_gid"], s["g_creator"], s["g_title"], s["g_link"], s["g_ok"] = channel.id, cu, title, "", False
        it["title"] = title
        ust_save(t)
    try:
        exp = await _gg_call(client, ExportChatInviteRequest(channel))
        link = exp.link
    except DEAD_ERRORS:
        raise
    except Exception as e:
        it["status"], it["msg"] = "error", f"لینک ساخته نشد: {type(e).__name__}"
        return True
    s["g_link"], it["link"] = link, link
    _gg_mark_joined(cu, int(s.get("g_gid") or 0))              # the creator is a member of the group it made
    ust_save(t)
    job.channels[t] = (cu, channel)                            # bots are added later, after EVERY account joined
    _gg_wake_all(job)                                          # every account may join this group right now
    it["msg"] = "ساخته شد · منتظر جوین همه‌ی اکانت‌ها"
    return True


async def _gg_worker(job: GGroupJob, cu: int) -> None:
    client = ACCOUNTS.get(cu)
    while client is not None and not job.cancel and cu not in job.bad:
        t = job.take(cu)
        if t is None:
            return
        try:
            await _gg_make(job, cu, client, t)
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            job.bad[cu] = "سشن باطل شده"
            job.by_uid[t]["status"] = "queued"
            job.pending.append(t)
            return
        except Exception as e:
            job.by_uid[t]["status"], job.by_uid[t]["msg"] = "error", f"{type(e).__name__}: {e}"


async def run_ggroups(job: GGroupJob) -> None:
    streams: List[asyncio.Task] = []
    try:
        for u in known_uids():
            ust(u)                                             # load every state (the join targets come from them)
        job.phase = "scan"
        await gg_recover(force=True)                           # existing groups are found first: never built twice
        for u in list(job.pending):
            it, s = job.by_uid[u], ust(u)
            if s.get("g_ok") and s.get("g_gid"):
                job.pending.remove(u)
                it.update(status="done", msg="گروه قبلی پیدا شد", title=s.get("g_title") or "", link=s.get("g_link") or "")
            elif u in _GG_REC["unscanned"] and not s.get("g_gid"):
                job.pending.remove(u)
                it.update(status="error", msg="بررسی چت‌ها ناموفق بود؛ برای جلوگیری از گروه تکراری ساخته نشد")
            elif int(s.get("g_gid") or 0) in _GG_REC["seen"]:
                cu = int(s.get("g_creator") or 0)
                if cu and ACCOUNTS.get(cu) is not None:
                    it["resume"] = True                        # found but incomplete: finish it
                else:                                          # exists but its creator is unknown: keep it
                    job.pending.remove(u)
                    it.update(status="error", msg="گروه پیدا شد ولی سازنده‌اش در پنل نیست؛ ربات‌ها را دستی اضافه کن")
        job.phase = "join" if job.joins_only else "build"
        joiners = [it["uid"] for it in job.items if it["status"] != "skipped" and ACCOUNTS.get(it["uid"]) is not None]
        if job.fix:                                            # dead invite links are replaced BEFORE anybody tries to join
            job.phase = "links"
            await asyncio.gather(*[_gg_check_link(g) for g in list(_gg_targets())], return_exceptions=True)
            job.phase = "join"
        # joins start AT ONCE and run next to the building: an account whose own group does not exist yet is busy
        # with the groups that are already built, instead of waiting
        streams = [asyncio.create_task(_gg_join_stream(job, u)) for u in joiners]
        if not job.joins_only:
            online = [u for u in ACCOUNTS if ust(u)]
            creators = ([job.owner] if job.owner in ACCOUNTS else []) + [u for u in online if u != job.owner]
            now_ = time.time()
            for c in list(creators):                           # an account in a creation FloodWait is not asked now; the resumer brings it back
                if float(ust(c).get("g_flood_until") or 0) > now_ and "Create" in str(ust(c).get("g_flood_kind") or ""):
                    creators.remove(c)
                    job.bad[c] = f"FloodWait ({ust(c).get('g_flood_kind')})"
            try:
                par = max(1, min(20, int(CONFIG.get("gg_create_par") or 3)))
            except (TypeError, ValueError):
                par = 3
            evt(0, "GGROUP", f"{len(job.pending)} groups to build · {len(creators)} possible creators x {par} at once · bots {gg_bots()}")
            await asyncio.gather(*[_gg_worker(job, c) for c in creators for _ in range(par)], return_exceptions=True)
            why = ", ".join(sorted(set(job.bad.values()))) or "هیچ اکانتی در دسترس نیست"
            for u in list(job.pending):
                it = job.by_uid[u]
                it["status"], it["msg"] = "error", f"ساخته نشد · هیچ اکانتی نتوانست گروه بسازد ({why})"
        job.build_done = True
        job.phase = "join"
        _gg_wake_all(job)
        await _gg_join_phase(job, streams, joiners)            # 1) every account has joined every built group
        if (job.channels or job.fix) and not job.cancel:
            job.phase = "bots"
            await _gg_bots_phase(job)                          # 2) only now the bots are added + made admin
        _gg_refresh(job)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(0, "CRASH", f"ggroups: {type(e).__name__}: {e}", logging.ERROR)
    finally:
        job.build_done = True
        _gg_wake_all(job)
        for t in streams:
            if not t.done():
                t.cancel()
        for it in job.items:
            if it["status"] in ("queued", "running"):
                it["status"], it["msg"] = "error", "لغو شد" if job.cancel else (it["msg"] or "انجام نشد")
        job.phase = "done"
        job.done, job.finished = True, time.time()
        c = collections.Counter(i["status"] for i in job.items)
        jv = job.view()["join"]
        evt(0, "GGROUP", f"finished in {job.finished - job.created:.1f}s: {c['done']} ready · {c['small']} too small · {c['partial']} partial · {c['error']} failed · joins {jv['done']}/{jv['total']}")
        try:
            await notify(job.owner, f"🌿 گروه‌های باغچه: {c['done']} آماده · {c['small']} زیر {_gg_min()} عضو (بدون ربات) · {c['partial']} با جوین ناقص · {c['error']} ناموفق · "
                                    f"جوین {jv['done']} از {jv['total']} · {job.finished - job.created:.0f} ثانیه")
        except Exception:
            pass


async def h_ggroups(request: web.Request) -> web.Response:
    if any(not j.done for j in GG_JOBS.values()):
        return fail("ساخت گروه‌ها در حال انجام است")
    if not gg_bots():
        return fail("لیست ربات‌ها خالی است (GARDEN_BOTS)")
    online = [u for u in known_uids() if u in ACCOUNTS]
    if not online:
        return fail("هیچ اکانت آنلاینی نیست")
    try:
        owner = int(re.sub(r"\D", "", str(CONFIG.get("owner_id") or "")) or 0)
    except ValueError:
        owner = 0
    if owner not in ACCOUNTS:
        owner = online[0]
    job = GGroupJob(owner, known_uids())
    if not job.pending and all(i["status"] != "queued" for i in job.items) and not _gg_joins_left(job):
        return ok(**job.view())                           # everything is ready and joined already (or offline)
    GG_JOBS[job.id] = job
    for k in [k for k, j in GG_JOBS.items() if j.done and k != job.id][:-3]:
        GG_JOBS.pop(k, None)
    spawn(run_ggroups(job), f"ggroups-{job.id}")
    return ok(**job.view())


def _gg_joins_left(job: "GGroupJob") -> int:
    tg = _gg_targets()
    return sum(len(_gg_pending(it["uid"], tg)) for it in job.items if it["status"] != "skipped")


async def h_ggroups_joins(request: web.Request) -> web.Response:
    """«تکمیل جوین‌ها»: only the joins that are still missing (read from each account's g_joined)."""
    if any(not j.done for j in GG_JOBS.values()):
        return fail("ساخت گروه‌ها در حال انجام است")
    online = [u for u in known_uids() if u in ACCOUNTS]
    if not online:
        return fail("هیچ اکانت آنلاینی نیست")
    for u in known_uids():
        ust(u)
    try:
        owner = int(re.sub(r"\D", "", str(CONFIG.get("owner_id") or "")) or 0)
    except ValueError:
        owner = 0
    if owner not in ACCOUNTS:
        owner = online[0]
    job = GGroupJob(owner, known_uids(), joins_only=True)
    if not _gg_targets():
        return fail("هنوز هیچ گروه آماده‌ای نیست؛ اول «ساخت گروه‌ها» را بزن")
    if not _gg_joins_left(job):
        return ok(**{**job.view(), "done": True})         # nothing is missing
    GG_JOBS[job.id] = job
    for k in [k for k, j in GG_JOBS.items() if j.done and k != job.id][:-3]:
        GG_JOBS.pop(k, None)
    spawn(run_ggroups(job), f"ggjoins-{job.id}")
    return ok(**job.view())


async def h_ggroups_fix(request: web.Request) -> web.Response:
    """«رفع مشکل گروه‌ها»: dead invite links are replaced, missing joins are done at full speed, the members are counted and
    the bots are added to every group that has at least 25 members (groups that are still too small get no bots)."""
    if any(not j.done for j in GG_JOBS.values()):
        return fail("یک کار گروه‌ها در حال انجام است")
    online = [u for u in known_uids() if u in ACCOUNTS]
    if not online:
        return fail("هیچ اکانت آنلاینی نیست")
    for u in known_uids():
        ust(u)
    job = GGroupJob(_gg_pick_owner(online), known_uids(), fix=True)
    _GG_FIX["last"] = time.time()
    GG_JOBS[job.id] = job
    for k in [k for k, j in GG_JOBS.items() if j.done and k != job.id][:-3]:
        GG_JOBS.pop(k, None)
    spawn(run_ggroups(job), f"ggfix-{job.id}")
    return ok(**job.view())


async def h_ggroups_config(request: web.Request) -> web.Response:
    """join speed + the member minimum of the garden groups"""
    d = await body(request)
    spec = (("gg_join_group_par", 1, 500, "هم‌زمانی هر گروه"), ("gg_join_acc_par", 1, 200, "هم‌زمانی هر اکانت"),
            ("gg_min_members", 1, 200, "حداقل اعضا"), ("gg_create_par", 1, 20, "ساخت هم‌زمان هر سازنده"))
    new: Dict[str, int] = {}
    for k, lo, hi, label in spec:
        if k not in d:
            continue
        try:
            v = int(d[k])
        except (TypeError, ValueError):
            return fail(f"«{label}» باید عدد باشد")
        if not lo <= v <= hi:
            return fail(f"«{label}» باید بین {lo} و {hi} باشد")
        new[k] = v
    CONFIG.update(new)
    save_config()
    return ok(**{k: int(CONFIG.get(k) or 0) for k, *_ in spec})


async def h_ggroups_get(request: web.Request) -> web.Response:
    job = GG_JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این کار پیدا نشد", 404)
    return ok(**job.view())


async def h_ggroups_cancel(request: web.Request) -> web.Response:
    job = GG_JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این کار پیدا نشد", 404)
    job.cancel = True
    return ok(**job.view())
