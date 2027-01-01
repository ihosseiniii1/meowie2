# Frontend: files are read once at startup (restart the app after editing them).
# The panel is shipped PRE-COMPRESSED (gzip -9, computed once, never per request) and versioned:
# PANEL_VER = hash of the exact HTML this server build serves. The browser compares it on every
# SSE ping / status refresh and reloads the page BY ITSELF when the server (after a restart with
# new frontend files) serves a different version — so visual updates apply with no manual refresh,
# and the login state survives the restart (auth.py keeps the sessions on disk).
_ROOT = BASE_DIR / "meowie"
FONT_WOFF2 = (_ROOT / "assets" / "font.woff2").read_bytes()
# lottie-web 5.13.0 light player (MIT License, (c) Airbnb / Hernan Torrisi), gzipped
LOTTIE_JS_GZ = (_ROOT / "assets" / "lottie.js.gz").read_bytes()
def _read(p): return (_ROOT / "web" / p).read_text(encoding="utf-8")
INDEX_HTML = (_read("index.html")
              .replace("/*@@CSS@@*/", _read("style.css"))
              .replace("/*@@JS@@*/", "".join(_read(f"js/{n}.js") for n in (
                  "i18n", "i18n_en", "common", "icon_packs", "account_cards", "menus_and_dialogs", "transfer_and_groups", "settings_and_login", "backup_and_logs", "gifts", "profile", "fish_meow", "points_bank", "heist", "admin_server_startup", "cores", "calendar_garden", "ranking", "snow"))))
INDEX_BYTES = INDEX_HTML.encode("utf-8")
_gzbuf = io.BytesIO()
with gzip.GzipFile(mode="wb", compresslevel=9, fileobj=_gzbuf, mtime=0) as _gz:
    _gz.write(INDEX_BYTES)
INDEX_GZ = _gzbuf.getvalue()
ETAG = '"' + hashlib.sha1(INDEX_BYTES).hexdigest()[:16] + '"'      # weak etag -> 304 for free
PANEL_VER = hashlib.sha1(INDEX_BYTES).hexdigest()[:8]
