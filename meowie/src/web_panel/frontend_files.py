# Frontend: files are read once at startup (restart the app after editing them).
_ROOT = BASE_DIR / "meowie"
FONT_WOFF2 = (_ROOT / "assets" / "font.woff2").read_bytes()
# lottie-web 5.13.0 light player (MIT License, (c) Airbnb / Hernan Torrisi), gzipped
LOTTIE_JS_GZ = (_ROOT / "assets" / "lottie.js.gz").read_bytes()
def _read(p): return (_ROOT / "web" / p).read_text(encoding="utf-8")
INDEX_HTML = (_read("index.html")
              .replace("/*@@CSS@@*/", _read("style.css"))
              .replace("/*@@JS@@*/", "".join(_read(f"js/{n}.js") for n in (
                  "i18n", "i18n_en", "common", "icon_packs", "account_cards", "menus_and_dialogs", "transfer_and_groups", "settings_and_login", "backup_and_logs", "gifts", "profile", "fish_meow", "admin_server_startup", "cores", "calendar_garden", "ranking", "ui", "snow"))))
