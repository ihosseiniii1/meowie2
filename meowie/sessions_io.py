"""
sessions_io.py
==============
تشخیص خودکار فرمت سشن تلگرام + تبدیل بین فرمت‌ها (برای Backup / Restore پنل).

فرمت‌هایی که خودکار تشخیص داده می‌شوند (فایل، متن، JSON یا داخل ZIP، حتی تو در تو):
  • Telethon StringSession            (رشته‌ی ۳۵۳/۳۶۹ کاراکتری که با 1 شروع می‌شود)
  • Telethon .session                 (فایل SQLite)
  • Pyrogram / Kurigram / Hydrogram   (string session نسخه‌ی قدیم و جدید)
  • Pyrogram .session                 (فایل SQLite)
  • GramJS StringSession
  • JSON شامل auth_key (hex/base64) + dc_id، یا شامل هر کدام از رشته‌های بالا
  • tdata تلگرام دسکتاپ (داخل ZIP)   ← فقط اگر پکیج opentele نصب باشد
  • فایل بکاپ خود پنل (manifest.json)  ← همراه با تنظیمات هر اکانت

این ماژول فقط «پارس و تبدیل» می‌کند؛ هیچ اتصالی به تلگرام نمی‌سازد.
"""
from __future__ import annotations

import base64
import binascii
import io
import ipaddress
import json
import os
import re
import sqlite3
import struct
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Dict, List, Optional

# آدرس دیتاسنترها (برای تبدیل فرمت‌هایی که IP ذخیره نمی‌کنند؛ تلگرام بعد از اتصال خودش اصلاح می‌کند)
DC_IPV4 = {1: "149.154.175.53", 2: "149.154.167.51", 3: "149.154.175.100",
           4: "149.154.167.91", 5: "91.108.56.130"}

MANIFEST_APP = "meowie-panel"
MAX_ENTRIES = 5000
MAX_FILE = 50 * 1024 * 1024
MAX_TOTAL = 300 * 1024 * 1024
MAX_DEPTH = 3

_TOKEN = re.compile(r"(?<![A-Za-z0-9_\-+/=])[A-Za-z0-9_\-+/=]{300,520}(?![A-Za-z0-9_\-+/=])")
_HEX256 = re.compile(r"^[0-9a-fA-F]{512}$")


# ===========================================================================
# مدل داده
# ===========================================================================
@dataclass
class Parts:
    dc: int
    ip: str
    port: int
    key: bytes
    uid: int = 0              # اگر خود فرمت شناسه‌ی کاربر را داشت (فقط راهنما؛ مرجع نهایی get_me است)

    def ident(self) -> tuple:
        return (self.dc, self.key)


@dataclass
class Found:
    source: str                         # مسیر فایل (و داخل zip)
    fmt: str = ""                       # برچسب فرمت تشخیص‌داده‌شده
    parts: Optional[Parts] = None
    state: Optional[dict] = None        # وضعیت اکانت (فقط از بکاپ خود پنل)
    error: str = ""
    tdata_dir: str = ""                 # مسیر موقت tdata (تبدیل async در پنل انجام می‌شود)
    config: Optional[dict] = None       # تنظیمات سراسری پنل (فقط از بکاپ خود پنل)
    tmp_dirs: List[str] = field(default_factory=list)


# ===========================================================================
# کمکی‌های پایه
# ===========================================================================
def _b64d(s: str) -> bytes:
    s = re.sub(r"\s+", "", s).replace("+", "-").replace("/", "_")
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)


def _check_key(key: bytes) -> bytes:
    if len(key) != 256 or not any(key):
        raise ValueError("auth_key نامعتبر است (سشن لاگین‌نشده یا خراب)")
    return key


def _ip_for(dc: int, ip: Optional[str]) -> str:
    if ip:
        try:
            return ipaddress.ip_address(ip).compressed
        except ValueError:
            pass
    if dc not in DC_IPV4:
        raise ValueError(f"شماره‌ی دیتاسنتر نامعتبر: {dc}")
    return DC_IPV4[dc]


# ===========================================================================
# پارس رشته‌ها
# ===========================================================================
def parse_gramjs(s: str) -> Parts:
    raw = _b64d(s[1:])
    if len(raw) < 264:
        raise ValueError("gramjs")
    dc = raw[0]
    n = int.from_bytes(raw[1:3], "big")
    if len(raw) != 5 + n + 256 or not (7 <= n <= 15):
        raise ValueError("gramjs")
    addr = raw[3:3 + n].decode("ascii")
    ipaddress.ip_address(addr)
    port = int.from_bytes(raw[3 + n:5 + n], "big")
    return Parts(dc, addr, port, _check_key(raw[5 + n:]))


def parse_telethon(s: str) -> Parts:
    raw = _b64d(s[1:])
    if len(raw) == 263:
        dc, ip, port, key = struct.unpack(">B4sH256s", raw)
    elif len(raw) == 275:
        dc, ip, port, key = struct.unpack(">B16sH256s", raw)
    else:
        raise ValueError("طول رشته با Telethon نمی‌خواند")
    return Parts(dc, ipaddress.ip_address(ip).compressed, port, _check_key(key))


def parse_pyrogram(s: str) -> Parts:
    raw = _b64d(s)
    uid = 0
    if len(raw) == 271:                                   # Pyrogram 2.x
        dc, _api, test, key, uid, _bot = struct.unpack(">BI?256sQ?", raw)
    elif len(raw) == 263:                                 # Pyrogram 1.x
        dc, test, key, uid, _bot = struct.unpack(">B?256sI?", raw)
    else:
        raise ValueError("طول رشته با Pyrogram نمی‌خواند")
    if test:
        raise ValueError("سشن سرور تست تلگرام است")
    if dc not in DC_IPV4:
        raise ValueError("dc نامعتبر")
    return Parts(dc, DC_IPV4[dc], 443, _check_key(key), uid=int(uid))


def parse_string(s: str) -> tuple[Parts, str]:
    """یک رشته‌ی سشن → (Parts, برچسب فرمت). اگر قابل تشخیص نبود ValueError."""
    s = re.sub(r"\s+", "", s or "")
    if len(s) < 300:
        raise ValueError("خیلی کوتاه")
    errs = []
    if s[0] == "1":
        for fn, label in ((parse_gramjs, "GramJS String"), (parse_telethon, "Telethon String")):
            try:
                return fn(s), label
            except Exception as e:                       # noqa: BLE001
                errs.append(e)
    try:
        return parse_pyrogram(s), "Pyrogram String"
    except Exception as e:                               # noqa: BLE001
        errs.append(e)
    # پیام مفیدتر: خطای آخرین فرمت «محتمل»
    for e in errs:
        if "تست" in str(e) or "auth_key" in str(e):
            raise ValueError(str(e))
    raise ValueError("فرمت رشته ناشناخته است")


# ===========================================================================
# فایل‌های SQLite (.session)
# ===========================================================================
def parse_sqlite(data: bytes) -> tuple[Parts, str]:
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            cols = [r[1] for r in con.execute("PRAGMA table_info(sessions)")]
            if not cols:
                raise ValueError("جدول sessions پیدا نشد؛ این فایل سشن Telethon/Pyrogram نیست")
            if "server_address" in cols:                      # Telethon
                row = con.execute("select dc_id, server_address, port, auth_key from sessions limit 1").fetchone()
                if not row or not row[3]:
                    raise ValueError("این فایل سشن لاگین‌شده نیست (auth_key خالی)")
                return Parts(int(row[0]), _ip_for(int(row[0]), row[1]), int(row[2] or 443),
                             _check_key(bytes(row[3]))), "Telethon .session"
            if "test_mode" in cols and "auth_key" in cols:    # Pyrogram
                sel = "dc_id, test_mode, auth_key" + (", user_id" if "user_id" in cols else ", 0")
                row = con.execute(f"select {sel} from sessions limit 1").fetchone()
                if not row or not row[2]:
                    raise ValueError("این فایل سشن لاگین‌شده نیست (auth_key خالی)")
                if row[1]:
                    raise ValueError("سشن سرور تست تلگرام است")
                dc = int(row[0])
                return Parts(dc, _ip_for(dc, None), 443, _check_key(bytes(row[2])),
                             uid=int(row[3] or 0)), "Pyrogram .session"
            raise ValueError("ساختار جدول sessions ناشناخته است")
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        raise ValueError(f"فایل SQLite خراب است: {e}") from e
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


# ===========================================================================
# JSON
# ===========================================================================
def _from_dict(d: dict) -> Optional[tuple[Parts, str]]:
    lower = {str(k).lower(): v for k, v in d.items()}
    key = lower.get("auth_key") or lower.get("authkey")
    dc = lower.get("dc_id") or lower.get("dcid") or lower.get("dc")
    if not isinstance(key, str) or dc is None:
        return None
    try:
        if _HEX256.match(key):
            raw = bytes.fromhex(key)
        else:
            raw = _b64d(key)
        dc = int(dc)
        ip = lower.get("server_address") or lower.get("ip") or lower.get("ip_address")
        port = int(lower.get("port") or 443)
        uid = int(lower.get("user_id") or lower.get("id") or 0) if str(lower.get("user_id") or lower.get("id") or "0").isdigit() else 0
        return Parts(dc, _ip_for(dc, ip if isinstance(ip, str) else None), port, _check_key(raw), uid=uid), "JSON (auth_key)"
    except (ValueError, binascii.Error, TypeError):
        return None


def _walk_json(o: Any, out: List[tuple[Parts, str]], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(o, dict):
        r = _from_dict(o)
        if r:
            out.append(r)
        for v in o.values():
            _walk_json(v, out, depth + 1)
    elif isinstance(o, list):
        for v in o:
            _walk_json(v, out, depth + 1)


def _decode_text(data: bytes) -> Optional[str]:
    if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return None
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeError:
            continue
    return None


def scan_text(name: str, data: bytes) -> List[Found]:
    text = _decode_text(data)
    if text is None:
        return []
    res: List[Found] = []
    seen: set = set()

    def add(p: Parts, fmt: str) -> None:
        if p.ident() not in seen:
            seen.add(p.ident())
            res.append(Found(source=name, fmt=fmt, parts=p))

    st = text.lstrip()
    if st[:1] in "{[":
        try:
            found: List[tuple[Parts, str]] = []
            _walk_json(json.loads(st), found)
            for p, fmt in found:
                add(p, fmt)
        except ValueError:
            pass
    bad = None
    for tok in _TOKEN.findall(text):
        try:
            p, fmt = parse_string(tok)
            add(p, fmt)
        except ValueError as e:
            bad = bad or str(e)
    if not res and bad and ("تست" in bad or "auth_key" in bad):
        res.append(Found(source=name, error=bad))
    return res


# ===========================================================================
# اسکن کلی (فایل / zip / sqlite / متن)
# ===========================================================================
def _skip(name: str) -> bool:
    p = PurePosixPath(name.replace("\\", "/"))
    return ("__MACOSX" in p.parts or p.name == ".DS_Store" or p.name.startswith("._")
            or p.name.endswith((".session-journal", ".session-wal", ".session-shm")))


def scan(name: str, data: bytes, depth: int = 0, _budget: Optional[list] = None) -> List[Found]:
    """هر بایتی را بگیر و همه‌ی سشن‌های داخلش را (با فرمت تشخیص‌داده‌شده) برگردان."""
    budget = _budget if _budget is not None else [0]
    if _skip(name):
        return []
    if len(data) > MAX_FILE:
        return [Found(source=name, error="فایل خیلی بزرگ است")]
    # --- ZIP
    if data[:4] == b"PK\x03\x04" and depth < MAX_DEPTH:
        return _scan_zip(name, data, depth, budget)
    # --- SQLite
    if data[:16] == b"SQLite format 3\x00":
        try:
            p, fmt = parse_sqlite(data)
            return [Found(source=name, fmt=fmt, parts=p)]
        except ValueError as e:
            return [Found(source=name, error=str(e))]
    # --- متن / JSON
    found = scan_text(name, data)
    if found:
        return found
    ext = PurePosixPath(name).suffix.lower()
    if depth == 0 or ext in (".session", ".sqlite", ".db"):
        return [Found(source=name, error="فرمت ناشناخته یا سشنی داخل فایل پیدا نشد")]
    return []


def _scan_zip(name: str, data: bytes, depth: int, budget: list) -> List[Found]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return [Found(source=name, error="فایل ZIP خراب است")]
    infos = [i for i in zf.infolist() if not i.is_dir() and not _skip(i.filename) and not i.filename.startswith("paneldata/")]
    if len(infos) > MAX_ENTRIES:
        return [Found(source=name, error="تعداد فایل‌های داخل ZIP بیش از حد است")]
    out: List[Found] = []

    # --- manifest بکاپ خود پنل
    states: Dict[str, dict] = {}
    for i in infos:
        if PurePosixPath(i.filename).name == "manifest.json" and i.file_size < 50_000_000:
            try:
                m = json.loads(zf.read(i).decode("utf-8"))
                if m.get("app") == MANIFEST_APP:
                    if isinstance(m.get("config"), dict):
                        out.append(Found(source=f"{name}/{i.filename}", fmt="MEOWIE Backup · config", config=m["config"]))
                    for a in m.get("accounts", []):
                        if a.get("file"):
                            states[PurePosixPath(a["file"]).as_posix()] = a.get("state") or {}
            except (ValueError, KeyError):
                pass

    # --- tdata
    tdata_roots = sorted({str(PurePosixPath(i.filename).parent) for i in infos
                          if PurePosixPath(i.filename).name == "key_datas"})
    tdata_members: set = set()
    for root in tdata_roots:
        prefix = "" if root == "." else root + "/"
        members = [i for i in infos if i.filename.startswith(prefix)]
        tdata_members.update(i.filename for i in members)
        tmp = tempfile.mkdtemp(prefix="tdata_")
        try:
            for i in members:
                rel = PurePosixPath(i.filename[len(prefix):])
                if rel.is_absolute() or ".." in rel.parts or i.file_size > 20_000_000:
                    continue
                dst = os.path.join(tmp, *rel.parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(zf.read(i))
            out.append(Found(source=f"{name}:{root}", fmt="tdata (Telegram Desktop)", tdata_dir=tmp, tmp_dirs=[tmp]))
        except Exception as e:                           # noqa: BLE001
            out.append(Found(source=f"{name}:{root}", error=f"tdata خوانده نشد: {e}"))

    # --- بقیه‌ی فایل‌ها
    for i in infos:
        if i.filename in tdata_members:
            continue
        if PurePosixPath(i.filename).name == "manifest.json" and states:
            continue
        budget[0] += i.file_size
        if i.file_size > MAX_FILE or budget[0] > MAX_TOTAL:
            out.append(Found(source=f"{name}/{i.filename}", error="حجم فایل‌ها بیش از حد مجاز است"))
            continue
        try:
            sub = scan(f"{name}/{i.filename}", zf.read(i), depth + 1, budget)
        except Exception as e:                           # noqa: BLE001
            sub = [Found(source=f"{name}/{i.filename}", error=f"خطا در خواندن: {e}")]
        key = PurePosixPath(i.filename).as_posix()
        if key in states:
            for f in sub:
                if f.parts:
                    f.state = states[key]
                    f.fmt = "MEOWIE Backup · " + f.fmt
        out += sub
    return out


# ===========================================================================
# خروجی گرفتن (تبدیل Parts به فرمت‌های مختلف)
# ===========================================================================
def to_telethon_string(p: Parts) -> str:
    ip = ipaddress.ip_address(p.ip).packed
    raw = struct.pack(f">B{len(ip)}sH256s", p.dc, ip, p.port, p.key)
    return "1" + base64.urlsafe_b64encode(raw).decode("ascii")


def to_pyrogram_string(p: Parts, api_id: int, user_id: int) -> str:
    raw = struct.pack(">BI?256sQ?", p.dc, int(api_id), False, p.key, int(user_id), False)
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def to_telethon_sqlite(p: Parts) -> bytes:
    """فایل .session استاندارد Telethon (بدون نیاز به اتصال)."""
    from telethon.crypto import AuthKey
    from telethon.sessions import SQLiteSession
    d = tempfile.mkdtemp(prefix="sess_")
    path = os.path.join(d, "x.session")
    try:
        s = SQLiteSession(path)
        s.set_dc(p.dc, p.ip, p.port)
        s.auth_key = AuthKey(data=p.key)
        s.save()
        s.close()
        with open(path, "rb") as f:
            return f.read()
    finally:
        for fn in os.listdir(d):
            try:
                os.unlink(os.path.join(d, fn))
            except OSError:
                pass
        try:
            os.rmdir(d)
        except OSError:
            pass


def parts_from_session_obj(sess: Any) -> Optional[Parts]:
    """از آبجکت session یک کلاینت Telethon (آنلاین)، Parts بساز."""
    try:
        ak = getattr(sess, "auth_key", None)
        if ak is None or not getattr(sess, "server_address", None):
            return None
        return Parts(int(sess.dc_id), str(sess.server_address), int(sess.port), _check_key(bytes(ak.key)))
    except Exception:                                    # noqa: BLE001
        return None


# ===========================================================================
# tdata (اختیاری؛ نیازمند opentele)
# ===========================================================================
async def tdata_to_parts(path: str) -> List[Parts]:
    try:
        from opentele.api import UseCurrentSession          # type: ignore
        from opentele.td import TDesktop                    # type: ignore
        from telethon.sessions import StringSession
    except ImportError as e:
        raise ValueError("برای tdata باید پکیج opentele نصب باشد:  pip install opentele") from e
    td = TDesktop(path)
    if not td.isLoaded():
        raise ValueError("tdata خوانده نشد (رمز محلی دارد یا ناقص است)")
    out: List[Parts] = []
    for acc in (getattr(td, "accounts", None) or [td]):
        sess = StringSession()
        client = await acc.ToTelethon(session=sess, flag=UseCurrentSession)
        p = parts_from_session_obj(client.session)
        if p:
            out.append(p)
    if not out:
        raise ValueError("اکانتی داخل tdata پیدا نشد")
    return out
