

# ===========================================================================
# BACKUP / RESTORE
# ===========================================================================
MAX_UPLOAD = 80 * 1024 * 1024
JOBS: Dict[str, "ImportJob"] = {}

_ERR_FA = {
    "AuthKeyUnregisteredError": "سشن باطل شده (از بخش Devices تلگرام Terminate شده)",
    "SessionRevokedError": "سشن باطل شده (از بخش Devices تلگرام Terminate شده)",
    "SessionExpiredError": "سشن منقضی شده",
    "UserDeactivatedError": "اکانت حذف یا غیرفعال شده",
    "UserDeactivatedBanError": "اکانت توسط تلگرام مسدود شده",
    "PhoneNumberBannedError": "شماره توسط تلگرام مسدود شده",
    "AuthKeyDuplicatedError": "این سشن هم‌زمان از جای دیگری استفاده شد و تلگرام آن را باطل کرد",
    "FloodWaitError": "تلگرام محدودیت موقت داد؛ کمی بعد دوباره امتحان کن",
}


def import_error(e: Exception) -> str:
    n = type(e).__name__
    if n in _ERR_FA:
        return _ERR_FA[n]
    if isinstance(e, (asyncio.TimeoutError, ConnectionError, OSError)):
        return "اتصال به تلگرام برقرار نشد (timeout)"
    if isinstance(e, ValueError):
        return str(e)
    return f"{n}: {e}"


class ImportItem:
    _ids = itertools.count(1)

    def __init__(self, found: "Found"):
        self.id = next(self._ids)
        self.found = found
        self.status = "error" if found.error else "queued"      # queued|checking|ok|dup|error
        self.msg = found.error
        self.uid = 0
        self.name = ""

    def view(self) -> dict:
        f = self.found
        return {"id": self.id, "source": f.source, "fmt": f.fmt or "—", "status": self.status,
                "msg": self.msg, "uid": self.uid, "name": self.name, "state": bool(f.state)}


class ImportJob:
    def __init__(self, items: List[ImportItem], chat: str, autostart: bool):
        self.id = secrets.token_urlsafe(8)
        self.items = items
        self.chat = chat
        self.autostart = autostart
        self.settings_restored = False
        self.done = False
        self.created = time.time()

    def view(self) -> dict:
        c = collections.Counter(i.status for i in self.items)
        return {"id": self.id, "done": self.done, "settings_restored": self.settings_restored,
                "counts": {"total": len(self.items), "ok": c["ok"], "dup": c["dup"], "error": c["error"],
                           "pending": c["queued"] + c["checking"]},
                "items": [i.view() for i in self.items]}


def parts_for(uid: int) -> Optional["Parts"]:
    """سشن اکانت را (ترجیحاً از کلاینت زنده، وگرنه از دیسک) به Parts تبدیل می‌کند."""
    c = ACCOUNTS.get(uid)
    if c is not None:
        p = parts_from_session_obj(getattr(c, "session", None))
        if p:
            return p
    try:
        raw = load_user_session(uid)
    except Exception:
        return None
    p = parts_from_session_obj(raw) if raw is not None and not isinstance(raw, (str, bytes)) else None
    if p:
        return p
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "ignore")
    if isinstance(raw, str) and raw.strip():
        try:
            return parse_string(raw)[0]
        except ValueError:
            return None
    return None


def state_of(uid: int) -> dict:
    s = ust(uid)
    return {k: s.get(k) for k in DEFAULTS}                 # everything the panel remembers about the account


PANEL_FILES = re.compile(r"(heist\.json|ranking\.json|group_logo\.json|transfer_memory\.json|logo_(main|garden)\.jpg|gift_emoji/[\w-]+\.\w+)")


def pack_panel_files(z: "zipfile.ZipFile") -> None:
    for p in DATA_DIR.rglob("*"):
        rel = p.relative_to(DATA_DIR).as_posix()
        if p.is_file() and PANEL_FILES.fullmatch(rel):
            z.write(p, "paneldata/" + rel)


def restore_panel_files(data: bytes) -> bool:
    """Writes the «paneldata/» files of a panel backup back into data/ (only the known names)."""
    n = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                rel = i.filename[len("paneldata/"):]
                if i.filename.startswith("paneldata/") and PANEL_FILES.fullmatch(rel) and i.file_size < 20_000_000:
                    dst = DATA_DIR / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(z.read(i))
                    n += 1
    except (zipfile.BadZipFile, OSError) as e:
        evt(0, "IMPORT", f"panel files: {e}", logging.WARNING)
    if n:
        _RANK[0] = None                       # read ranking.json again
        globals()["_HS"] = None               # and heist.json
    return n > 0


async def h_backup(request: web.Request) -> web.Response:
    if request.headers.get("X-Panel") != "1":
        return fail("درخواست نامعتبر", 403)
    fmt = request.query.get("fmt", "full")
    if fmt not in ("full", "telethon", "pyrogram", "sessions"):
        return fail("فرمت نامعتبر")
    try:
        only = int(request.query.get("uid", "0"))
    except ValueError:
        return fail("uid نامعتبر")
    uids = [only] if only else known_uids()
    if only and only not in known_uids():
        return fail("اکانت پیدا نشد", 404)
    rows, skipped = [], []
    for u in uids:
        p = parts_for(u)
        (rows.append((u, p)) if p else skipped.append(u))
    if not rows:
        return fail("هیچ سشن قابل‌دریافتی وجود ندارد")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    api_id = int(CONFIG.get("api_id") or 0)
    zbuf = io.BytesIO()
    if fmt == "telethon":
        data, ctype, fname = "\n".join(to_telethon_string(p) for _, p in rows).encode() + b"\n", "text/plain", f"meowie-telethon-{stamp}.txt"
    elif fmt == "pyrogram":
        data, ctype, fname = "\n".join(to_pyrogram_string(p, api_id, u) for u, p in rows).encode() + b"\n", "text/plain", f"meowie-pyrogram-{stamp}.txt"
    elif fmt == "sessions":
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            for u, p in rows:
                z.writestr(f"{u}.session", to_telethon_sqlite(p))
        data, ctype, fname = zbuf.getvalue(), "application/zip", f"meowie-session-files-{stamp}.zip"
    else:
        manifest = {"app": MANIFEST_APP, "version": 1, "created": time.time(),
                    "config": dict(CONFIG),                              # every panel setting
                    "accounts": [{"uid": u, "name": ust(u).get("name") or "", "file": f"sessions/{u}.txt",
                                  "state": state_of(u)} for u, _ in rows]}
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            pack_panel_files(z)
            z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2, default=str))
            for u, p in rows:
                z.writestr(f"sessions/{u}.txt", to_telethon_string(p))
            z.writestr("README.txt", "MEOWIE panel backup.\nاین فایل دسترسی کامل به اکانت‌ها را می‌دهد؛ جای امن نگه دار و برای کسی نفرست.\n"
                                     "برای بازیابی: پنل › بکاپ و بازیابی › بازیابی.\n")
        data, ctype, fname = zbuf.getvalue(), "application/zip", f"meowie-backup-{stamp}.zip"
    if only:
        fname = f"{only}-{fname}"
    evt(0, "BACKUP", f"{fmt}: {len(rows)} account(s), {len(skipped)} skipped")
    return web.Response(body=data, content_type=ctype, headers={
        "Content-Disposition": f'attachment; filename="{fname}"',
        "X-Backup-Count": str(len(rows)), "X-Backup-Skipped": str(len(skipped))})


async def import_one(job: ImportJob, it: ImportItem, sem: asyncio.Semaphore) -> None:
    async with sem:
        if it.status != "queued":
            return
        it.status = "checking"
        client: Optional[TelegramClient] = None
        adopted = False
        try:
            p = it.found.parts
            session = to_telethon_string(p)
            if cl_key_in_use(session):
                it.status, it.msg = "dup", "این سشن همین حالا در کلاستر (نود) فعال است"
                return
            client = new_client(session)
            await asyncio.wait_for(client.connect(), 40)
            if not await asyncio.wait_for(client.is_user_authorized(), 30):
                raise ValueError("سشن معتبر نیست (لاگین نیست یا باطل شده)")
            me = await asyncio.wait_for(client.get_me(), 30)
            it.uid, it.name = int(me.id), me.first_name or ""
            if it.uid in ACCOUNTS or cl_elsewhere(it.uid):
                it.status, it.msg = "dup", "این اکانت قبلاً در پنل هست"
                return
            adopted = True
            _, _, warn = await adopt_client(client, me, job.chat, job.autostart, it.found.state)
            it.status, it.msg = "ok", warn
        except asyncio.CancelledError:
            raise
        except Exception as e:
            it.status, it.msg = "error", import_error(e)
            evt(it.uid, "IMPORT", f"{it.found.source}: {type(e).__name__}: {e}", logging.WARNING)
        finally:
            if client is not None and not (adopted and it.status == "ok"):
                try:
                    await client.disconnect()
                except Exception:
                    pass


async def run_import(job: ImportJob) -> None:
    try:
        # tdata ها (در صورت نصب بودن opentele) به چند اکانت باز می‌شوند
        for it in [i for i in job.items if i.found.tdata_dir and i.status == "queued"]:
            it.status = "checking"
            try:
                parts = await tdata_to_parts(it.found.tdata_dir)
                it.status, it.msg = "ok", f"{len(parts)} اکانت از tdata خوانده شد"
                it.found.parts = None
                for k, p in enumerate(parts):
                    job.items.append(ImportItem(Found(source=f"{it.found.source}#{k + 1}", fmt=it.found.fmt, parts=p)))
            except Exception as e:
                it.status, it.msg = "error", import_error(e)
        sem = asyncio.Semaphore(4)
        await asyncio.gather(*[import_one(job, i, sem) for i in list(job.items) if i.status == "queued" and i.found.parts],
                             return_exceptions=True)
    finally:
        for it in job.items:
            for d in it.found.tmp_dirs:
                shutil.rmtree(d, ignore_errors=True)
        job.done = True
        c = collections.Counter(i.status for i in job.items)
        evt(0, "IMPORT", f"done: {c['ok']} ok, {c['dup']} dup, {c['error']} failed")


def bundle_tdata_folders(files: List[tuple]) -> List[tuple]:
    """اگر پوشه‌ی tdata به‌صورت فایل‌های جدا آپلود شده بود، هر پوشه را به یک ZIP تبدیل می‌کند."""
    roots = {str(PurePosixPath(n).parent) for n, _ in files if PurePosixPath(n).name == "key_datas"}
    if not roots:
        return files
    out, rest = [], list(files)
    for root in sorted(roots):
        pre = "" if root == "." else root + "/"
        mine = [(n, d) for n, d in rest if n.startswith(pre) and n != pre]
        rest = [(n, d) for n, d in rest if not (n.startswith(pre) and n != pre)]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for n, d in mine:
                z.writestr(n[len(pre):] if pre else n, d)
        out.append((f"{root if root != '.' else 'tdata'}.zip", buf.getvalue()))
    return rest + out


async def h_import(request: web.Request) -> web.Response:
    if not request.content_type.startswith("multipart/"):
        return fail("درخواست نامعتبر")
    if sum(1 for j in JOBS.values() if not j.done) >= 2:
        return fail("یک بازیابی دیگر در حال انجام است؛ کمی صبر کن.")
    opts: Dict[str, str] = {}
    files: List[tuple] = []
    total = 0
    reader = await request.multipart()
    async for part in reader:
        if part.filename:
            buf = bytearray()
            while True:
                chunk = await part.read_chunk(1 << 16)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD:
                    return fail(f"حجم کل فایل‌ها بیشتر از {MAX_UPLOAD // 1048576}MB است")
                buf += chunk
            files.append((unquote(part.filename), bytes(buf)))
        elif part.name:
            opts[part.name] = (await part.text())[:300]
    if not files:
        return fail("فایلی انتخاب نشده")
    files = bundle_tdata_folders(files)
    loop = asyncio.get_running_loop()
    found: List[Found] = []
    for name, data in files:
        found += await loop.run_in_executor(None, scan, name, data)

    # تنظیمات سراسری داخل بکاپ
    restored = False
    cfgs = [f for f in found if f.config]
    found = [f for f in found if not f.config]
    if cfgs and opts.get("restore_settings", "1") == "1":
        c = cfgs[0].config
        for k, v in c.items():
            old = CONFIG.get(k)
            number = isinstance(old, (int, float)) and isinstance(v, (int, float))
            if k in CONFIG and (isinstance(v, type(old)) or number):
                CONFIG[k] = v
        save_config()
        restored = True
    if opts.get("restore_settings", "1") == "1":
        for _, data in files:
            restored = restore_panel_files(data) or restored

    items, seen = [], set()
    for f in found:
        it = ImportItem(f)
        if f.parts:
            if f.parts.ident() in seen:
                it.status, it.msg = "dup", "تکراری (همین سشن قبلاً در همین آپلود بود)"
            seen.add(f.parts.ident())
        items.append(it)
    if not items:
        return fail("هیچ سشنی داخل فایل‌ها پیدا نشد")
    job = ImportJob(items, opts.get("chat", "").strip(), opts.get("autostart", "1") == "1")
    job.settings_restored = restored
    JOBS[job.id] = job
    spawn(run_import(job), f"import-{job.id}")
    return ok(**job.view())


async def h_import_get(request: web.Request) -> web.Response:
    job = JOBS.get(request.match_info["jid"])
    if job is None:
        return fail("این بازیابی پیدا نشد (منقضی شده)", 404)
    return ok(**job.view())
