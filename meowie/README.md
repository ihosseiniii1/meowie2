# MEOWIE Web Panel — راهنمای پروژه

## ⚠️ درخواست از هر هوش مصنوعی (و هر کسی) که پروژه را ادیت می‌کند
بعد از هر تغییر، **همین فایل را در همان پاسخ به‌روز کن**: فایل یا تابع جدید، حذف‌شده، جابه‌جاشده یا تغییرنام‌داده‌شده، و هر تغییری که توضیح‌ها را نادرست کند. کار بدون به‌روزرسانی این فایل تمام‌شده حساب نمی‌شود.

**AI assistants: after ANY change to this project, update this README.md in the same reply. The task is not done until it is updated.**

## اجرا
```
pip install -r requirements.txt
ADMIN_PASSWORD="یک-پسورد-قوی" python app.py
```

## قوانین مهم
- فقط فایل‌های لازم را باز کن. برای پیدا کردن یک تابع: `grep -rn "name" meowie --include=*.py --include=*.js`
- `app.py` فایل‌های `src/` را به ترتیبِ فهرست خودش در **یک فضای مشترک** اجرا می‌کند؛ بین آن‌ها import لازم نیست.
- کدی که بیرون از تابع اجرا می‌شود فقط به نام‌های فایل‌های قبلی دسترسی دارد.
- فایل جدید `src/` را به فهرست `app.py` و فایل جدید JS را به فهرست `src/web_panel/frontend_files.py` اضافه کن.
- بعد از تغییر ظاهر پنل، برنامه را ری‌استارت کن.
- `data/` و `.env` اطلاعات محرمانه‌اند؛ برای کسی نفرست.

## ساختار
در ریشه `app.py`، `requirements.txt`، `.env` و پوشه‌ی `data/` (داده‌ی اکانت‌ها؛ خودکار ساخته می‌شود) هستند. **همه‌ی مسیرهای پایین (به‌جز این‌ها) نسبت به پوشه‌ی `meowie/` هستند.** اگر `meowie/data/` قدیمی وجود داشته باشد و `data/` در ریشه نباشد، در شروع برنامه یک بار به ریشه منتقل می‌شود.

| مسیر | توضیح |
|---|---|
| `app.py` | اجراکننده |
| `sessions_io.py` | تشخیص و تبدیل فرمت سشن |
| `requirements.txt` | پکیج‌ها |
| `web/index.html` ، `web/style.css` | ساختار و ظاهر پنل (چیدمان دو باکس و رنگ‌ها: انتهای `style.css`؛ آیکون‌های منو: `i-nav-*` در `index.html`؛ سایدبار بخش‌بندی‌شده با سرگروه‌های `.navl` (مدیریت / اتوماسیون / گیفت‌ها / ابزارها / سیستم)؛ متن‌های ترجمه‌شدنی با `data-i*`؛ اندازه‌ی منوی دسکتاپ: قانون‌های `.nav` در بلوک `min-width:861px`؛ همه‌ی چک‌باکس‌ها (سوییچ) و رادیوها استایل سفارشی دارند: `input[type=checkbox]` / `input[type=radio]` در `style.css`؛ در دسکتاپ اسکرول داخل `.mainwrap` است) |
| `web/js/` | کد مرورگر (پایین) |
| `web/js/common.js` → `setH` | به‌روزرسانی درجای لیست‌ها (فقط بخش تغییرکرده عوض می‌شود)؛ برای هر لیست زنده از این استفاده کن، نه `innerHTML`؛ کلید سطرها: `data-key` |
| آدرس صفحه‌ها | `/accounts`، `/gift`، `/collection` و …؛ صفحه‌ی جدید را به `OWNER_PAGES` در `common.js` و فهرست مسیرها در `startup.py` اضافه کن (لینک‌های قدیمی `#/…` هم کار می‌کنند) |
| صفحه‌ی «گیفت» / «کالکشن» | «گیفت»: ابزار گرفتن و چک کردن؛ «کالکشن»: فقط نمایش گیفت‌ها. چک پیوی فقط پیام‌های جدید را می‌خواند (`gb_seen`) مگر «اسکن کامل»؛ `/api/collection` با `ETag` پاسخ ۳۰۴ می‌دهد |
| لیست اکانت‌ها | فقط نام و وضعیت (`cardSkel` / `patchCard` در `web/js/account_cards.js`) |
| پروفایل اکانت (`/accounts/<uid>`) | همه‌ی اطلاعات و دکمه‌های هر اکانت: `web/js/profile.js` (`renderProfile`, `profileAct`) |
| گوشی | قانون‌ها در آخر `style.css`؛ منوی پایین: لینک‌های کلاس `tab` + دکمه‌ی «بیشتر» (`#sheet`) |
| `src/game/meow_gate.py` | میو در موج‌های ۵ تایی (`MEOW_BATCH`، تابع `meow_turn`)؛ موج بعد بعد از نتیجه‌ی همه‌ی موج قبل |
| `src/game/jail.py` | تشخیص و خروج خودکار از «زندان میویی» (`is_jail_text`, `jail_term`, `jail_watch`, `jail_pay`, `jail_release`, `jail_recall`)؛ پنل پرداختِ دستورِ دستی هم تشخیص داده می‌شود؛ هر دکمه تا عوض شدن صفحه دوباره زده می‌شود؛ تا پرداخت یا تمام شدن «مدت حبس» با فاصله‌های `JAIL_BACKOFF` دوباره تلاش می‌کند؛ جریمه با «پرداخت معمولی» از «میو پوینت هات» داده می‌شود (نه موجودی حساب)؛ کارهای اکانت تا آزادی متوقف می‌مانند (`Jailed`)؛ چه دستور از کد باشد چه دستی، و اگر زندان در چتی خارج از گروه اصلی و باغچه‌ی خود اکانت اعلام شود، جریمه در گروه اصلی (وگرنه باغچه) پرداخت می‌شود (`_jail_chat`)؛ پنل پرداختِ تازه (تا `JAIL_PANEL_REUSE` ثانیه) از حافظه‌ی پنل استفاده می‌شود و دوباره تایپ نمی‌شود؛ بعد از ری‌استارت، اعلامِ زندانی که موقع خاموشی رسیده (`jail_recall`، اگر حکم تمام نشده باشد) ادامه‌ی پرداخت را خودکار راه می‌اندازد |
| `src/groups/group_logo.py` | عکس و اسم همه‌ی گروه‌ها (کارت «ظاهر گروه‌ها» در تنظیمات، `/api/look`): گروه اصلی `assets/main_logo.jpg`، بقیه `assets/group_logo.jpg` (عکس آپلودی در `data/logo_*.jpg` اولویت دارد)؛ حذف عکس همه، اسم گروه اصلی و الگوی اسم گروه‌های باغچه (`{user}`/`{id}`/`{name}`، کلیدهای `gg_title_tpl`, `gg_title_old`, `main_title`, `photo_off_*`)؛ `gg_title`, `gg_is_garden_title` برای ساخت و بازیابی؛ وضعیت در `data/group_logo.json` |
| `src/groups/garden_groups_recover.py` | پیدا کردن دوباره‌ی گروه باغچه‌ی هر اکانت (`gg_recover`، ۲۰ تا همزمان): در شروع برنامه، قبل از هر ساخت گروه، و هر ۱۰ دقیقه برای اکانت‌های بدون گروه |
| `src/game/fish.py` | ماهیگیری خودکار (`fish_parse`, `fish_buy_hook`, `fish_bait`, `fish_handle`, `fish_job`, `fish_loop`)؛ پیش‌فرض محل: گروه اصلی؛ اگر قلاب نداشت، دکمه‌ی خرید قلاب را می‌زند؛ وقتی ماهی‌ها خوابن دکمه‌ی «استفاده از کرم BAIT» را مکرر می‌زند تا پیام عوض شود و بعد دوباره ماهی می‌فرستد (`fish_bait`)؛ «ماهی» که خود اکانت دستی بنویسد هم همین رفتار را دارد (`fish_tap` → `fish_manual`) |
| `src/web_panel/auto_api.py` | API صفحه‌های «ماهی» و «میو» (`/api/auto`) |
| `web/js/fish_meow.js` | صفحه‌های «ماهی» و «میو» |
| `src/base/timing.py` | وضعیت زنده‌ی کارهای زمان‌دار (`job_mark`)؛ نمایش تایمرها: `setTimer` در `web/js/account_cards.js` |
| `assets/` | فونت، lottie، عکس گروه‌ها (`main_logo.jpg`, `group_logo.jpg`)، لوگو (`logo.svg` فعلاً استفاده نشده) |

## فایل‌های JS (به ترتیب بارگذاری)
| فایل | توضیح |
|---|---|
| `i18n.js` | موتور دوزبانه: دیکشنری فارسی + `t(key)` / `tf(key,{x})` + `applyLang`؛ ترجمه‌ی گره‌های استاتیک با `data-i` (متن)، `data-ih` (HTML)، `data-ip` (placeholder)، `data-ia` (aria-label)، `data-it` (title)؛ زبان در localStorage «meowie_lang» و `<html lang/dir>` (rtl/ltr) |
| `i18n_en.js` | دیکشنری انگلیسی (با `Object.assign` به `I18N` اضافه می‌شود)؛ دکمه‌ی تغییر زبان (آیکون `i-lang`): کلاس `js-lang` در سایدبار، نوار بالای گوشی و کارت ورود |
| `common.js` | تم، پیام‌های شیشه‌ای تودرتو، API (با timeout و یک تلاش دوباره‌ی خودکار)، مسیریابی، ورود (نمایش/پنهان کردن پسورد + لرزش روی خطا)، پنجره‌ی جستجوی سریع `Ctrl+K` (`#pal`) |
| `account_cards.js` | وضعیت و کارت اکانت‌ها؛ مرتب‌سازی لیست (پیش‌فرض / نام / وضعیت؛ `#accSort`، در localStorage) |
| `menus_and_dialogs.js` | به‌روزرسانی زنده، منوها، عملیات گروهی، پنجره‌ها |
| `transfer_and_groups.js` | صفحه‌ی انتقال و گروه‌های باغچه |
| `settings_and_login.js` | تنظیمات، پروکسی، افزودن اکانت |
| `backup_and_logs.js` | بکاپ و لاگ‌ها |
| `gifts.js` | آیکون‌ها و کالکشن گیفت |
| `profile.js` | صفحه‌ی هر اکانت و منوی «بیشتر» گوشی |
| `admin_server_startup.js` | درخت گروه، ادمین، محل باغچه، منابع سرور (مقدارهای دوجهته با `bdi`، روند ۵ دقیقه، خط سقف روی اسپارک‌لاین، خط وضعیت کلی)، شروع برنامه |
| `cores.js` | صفحه‌ی COREs (وضعیت سه هسته و مسیر داده‌ها؛ هر ۲ ثانیه) |
| `calendar_garden.js` | صفحه‌های «تقویم» (`/calendar`، روز ۱ تا ۱۵؛ روزهای باز نشده قفل‌اند) و «باغچه میویی» (`/garden`) |

## فایل‌های پایتون و توابع هر کدام

### `src/base/imports.py`
توضیح کلی، متغیرهای محیطی و importها

`LevelLock, GardenLock, GroupTooSmall, Jailed, PanelError, ForeignChatError`

### `src/base/config_and_logs.py`
تنظیمات، مسیرها و لاگ

`_env_str, _env_int, _env_bool, save_config, evt, _push, RingHandler, esc, notify`

### `src/base/account_state.py`
وضعیت ذخیره‌شده‌ی هر اکانت

`_state_file, ust, bus_bump, lat_note, lat_get, perf_view, ust_save, _write_state, flush_states, _flusher, note`

### `src/telegram/clients.py`
سشن‌ها، کلاینت‌ها و انتظار برای جواب ربات

`user_session_file, save_user_session, load_user_session, drop_user_session, list_stored_users, Runtime, ulock, forget_runtime, plock, _ev, garden_evt, wake, sleep_until, INBOX (حافظه‌ی پنل: TTL دو لایه + سقف ۲۵۰), _panelish, _StubBtn, _StubMsg, inbox_put, _inbox_entity, inbox_find (بازاستفاده‌ی هوشمند + خودترمیمی), _inbox_save_data, inbox_flush, inbox_restore, inbox_scan, _mkey, Waiter (صندوق‌آگاه: born/_upto/_seen/_from_inbox), _cid, attach_account`

### `src/telegram/proxy.py`
پروکسی و Xray

`_b64d, _truthy, _stream, _uri_parts, _parse_vless, _parse_trojan, _parse_vmess, _parse_ss, _xray_config, parse_proxy_config, _find_xray, _download_xray, _port_open, _die_with_parent, XrayProc, _proxy_tuple, proxy_probe, _reconnect_all, proxy_view, _proxy_boot, _proxy_boot_retry, _valid_api, _api_creds, _load_missing_accounts, _make_user_client, spawn, warn_once`

### `src/telegram/text_and_buttons.py`
پردازش متن فارسی و فشردن دکمه‌ها

`squash, keepsp, flat, _secs, parse_lock, parse_next_ball, parse_mine, parse_level_lock, parse_too_small, parse_levelup, fmt_left, all_buttons, find_button, find_button_exact, day_buttons, _sig, _full, press, PRESS_SILENCE/PRESS_MAX/STABLE_MAX/PRESS_SETTLE, _Clicker, press_hard (صبور: stable/PRESS_MAX)، wait_stable, resolve_chat, get_chat`

### `src/telegram/bot_menu.py`
پیدا کردن گروه و باز کردن پنل ربات

`_gg_peer, _gg_peer_owners, _foreign_garden, _main_cid, assert_may_send, own_reply, press_once, _is_main_view, _back_button, _reuse_panel, open_panel`

### `src/game/christmas_events.py`
کریسمس میویی، تقویم، نبرد برفی، درخت گروه. تقویم وقتی در آماده‌ای نمانده تا پایان تایمر «در بعدی» سر نمی‌زند.

`_xmas_own, xmas_chat, xmas_session, xmas_run, xmas_ok, calendar_job, parse_calendar, _calendar_job, snow_job, _snow_job, tree_soon, _num, bal_of, bal_set, bal_add, parse_candy_main, parse_candy_mine, parse_tree_level, tree_job, _tree_none, _tree_job`

### `src/game/calendar_log.py`
تاریخچه‌ی تقویم از `cal_log`، `cal_opened` و خط‌های `CAL` در `data/logs/app.log*` (`GET /api/calendar`)

`cal_reward_text, cal_record, _cal_parse_file, cal_from_logs, cal_unlocked, cal_view, h_calendar`؛ آخرین روز باز شده = بیشترینِ «باز شده + آماده» از سرتیتر تقویم (`cal_unlocked`) و روزهای گرفته‌شده، مشترک بین همه‌ی اکانت‌ها

### `src/game/candy_shop.py`
فروشگاه آبنبات عصایی

`candy_ok, parse_candy_shop, parse_candy_bought, candy_plan, candy_button, _candy_open, _candy_read, cap_check_due, cap_job, cap_job_safe, candy_job, _candy_job`

### `src/game/bait_shop.py`
خرید طعمه برای ماهیگیری: «فروشگاه → طعمه → خرید 10» (اگر موجودی یا برف کمتر بود، ۵ و ۱). بعد از هر «شارژ دوباره» دوباره می‌خرد؛ برف کم باشد حداکثر ۱۰ دقیقه بعد دوباره سر می‌زند. در `panel_loop` قبل از آبنبات اجرا می‌شود. شرط: `bait_buy` و `fish_bait` روشن، ماهی اکانت روشن (`fish_on`) و `xmas_ok`. کلید روشن/خاموش در صفحه‌ی «ماهی».

`bait_ok, parse_bait_bought, bait_plan, _bait_open, bait_job, _bait_job`

**پک آیکون:** `web/js/icon_packs.js` (نمادهای `i-x-*` و `i-h-*`)؛ «پیش‌فرض» / «کریسمسی» / «هالووین» در تنظیمات، ذخیره در `localStorage` (`meowie_icons`)؛ فقط منو و تب‌های رنکینگ.

### `src/game/ranking.py`
صفحه‌ی RANKING (فقط اکانت Owner): «کریسمس میویی → برترین ها → دونه برف / آبنبات / گروه ها». تغییر برف → تب برف؛ تغییر آبنبات (خرید یا اهدا) → آبنبات و گروه‌ها (در `panel_loop` بعد از درخت گروه)؛ هر `RANK_FULL` (۱۵ دقیقه) هر سه؛ حداقل فاصله ۶۰ ثانیه. هدف = رتبه‌ی بلافاصله بالاتر (بیرون از ۱۰ تا: رتبه ۱۰). زیر آن «مقدار لازم در روز» برای رسیدن در ۱ / ۳ / ۷ روز (`daily`: اختلاف تقسیم بر روز + رشد روزانه‌ی هدف `rival` وقتی معلوم شد). تخمین زمان بعد از ۱ ساعت داده، از سرعت بسته شدن فاصله در ۶ ساعت اخیر. گروه خودی = گروهی هم‌نام گروه اصلی. داده: `data/ranking.json`. API: `GET/POST /api/ranking`؛ ظاهر: `web/js/ranking.js` و بلوک `/* RANKING */` انتهای `style.css` (سه ستون در دسکتاپ، تب در عرض زیر 1100px؛ نوار «آبنباتی» پیشرفت تا رتبه‌ی بالاتر). آیکون‌ها در `index.html`: `i-candy`, `i-candy-bow`, `i-candy-cross`, `i-flake`.

`rank_db, rank_save, parse_rank_people, parse_rank_groups, rank_parse, rank_record, rank_stats, rank_want, rank_next, rank_job, h_ranking, h_ranking_now`

صفحه‌ی «تقویم» یک جدول کلی برای همه‌ی اکانت‌ها نشان می‌دهد (`renderCalendar`).

### `src/game/meow.py`
میو کردن و زمان انتظار آن

`parse_meow_wait, parse_meow_points, probe_unlock, meow_job`

### `src/game/garden.py`
باغچه: خرید بذر، کاشت، برداشت، فروش

`ptxt, parse_garden, parse_price, seed_order, parse_shop, parse_planted, _seed_buttons, wait_buttons, garden_to_main, garden_step, garden_harvest, garden_sell, _reply_wait, BuyNoReply, garden_buy, _garden_buy_once, garden_plant, garden_job, _garden_job, _garden_active, garden_run_lock, _garden_one, _NoLock, _own_group, garden_dest, garden_ready, _garden_scope, garden_where_chat, garden_chat, _garden_run, garden_coordinator`

### `src/game/giftbox_open.py`
باز کردن گیفت باکس و آیکون گیفت‌ها

`GiftStop, GiftFull, _gb_text, gb_needs_token, gb_is_full, gb_amount, parse_gift_result, gb_emoji_id, gb_emoji_file, _gb_emoji_download, gb_fetch_emojis, _icon_missing, _gb_icons_of, gb_icons_backfill, gb_icons_kick, h_emoji, h_lottie, _gb_click, _gb_wait, _Find, gb_open_rc, gb_is_box, _gb_plain, _gb_title, _gb_open_one, _gb_key, gb_record, _gb_history, _gb_check_bot, gb_check_bots, _gb_open_boxes`

### `src/game/giftbox_buy.py`
خرید گیفت باکس و کالکشن

`_gb_start, _gb_press, _gb_is_box_page, parse_snow, snow_note, _gb_presskip, snow_gate, gb_cap_hit, gb_check_shop, _gb_shop, _gb_buy, gb_start_all, gb_sweep, giftbox_one, _gb_shop_flow, giftbox_check, GiftJob, run_giftbox, h_collection, h_giftbox, h_giftbox_reset_cap, h_giftbox_cancel`

### `src/telegram/account_worker.py`
کارگر هر اکانت، ورود QR، خروج، خاموش شدن

`_safe, _ctx, meow_loop, panel_loop, _jail_recall_job, _guard, worker, start_worker, stop_worker, handle_dead, _cleanup_dead, _render_qr_png, _warm_dialogs, _finish_login, do_logout, _watchdog, _load_account, shutdown`؛ لاگین‌ها `inbox_restore` صدا می‌زنند (بازگشت حافظه‌ی پنل از دیسک) و `worker` در شروع `_jail_recall_job` را می‌فرستد؛ `shutdown` حافظه‌ی پنل را با `inbox_flush(force=True)` روی دیسک می‌نویسد

### `src/telegram/session_converter.py`
فقط import از sessions_io.py

### `src/web_panel/frontend_files.py`
خواندن فایل‌های ظاهر پنل

`_read`

### `src/web_panel/auth.py`
ورود به پنل و ادمین محدود

`client_ip, is_https, check_password, authed, role_of, _scrypt, viewer_hash, check_viewer_password, revoke_viewer_tokens, viewer_sessions, viewer_allowed, ok, okz, fail, body, middleware, h_index, h_font, h_login, h_logout, h_me, h_events, _admin_view, h_admin_get, h_admin_set, h_admin_revoke`

### `src/web_panel/server_stats.py`
منابع سرور

`_rd, _stat_val, mem_stats, _cpu_seconds, cpu_limit_pct, net_totals, _malloc_trim, _malloc_arenas, run_optimize, sys_sampler, sys_view, _gw_view, h_gw_get, h_gw_set, h_system, h_sys_optimize, h_sys_auto`

### `src/web_panel/accounts_api.py`
API اکانت‌ها، تنظیمات و عملیات

`known_uids, account_view, h_status, h_candy, h_logs, _need_online, set_chat, do_start, do_run_now, remove_account, h_action, h_bulk, h_settings, h_proxy, h_proxy_test`

### `src/web_panel/login_api.py`
افزودن اکانت (شماره، کد، 2FA، QR)

`Login, new_client, _discard, reap_logins, tg_error, adopt_client, complete, qr_task, qr_data_url, normalize_phone, h_login_start, _get_login, h_login_get, h_login_cancel, h_login_code, h_login_2fa`

### `src/groups/join_all.py`
عضویت همه‌ی اکانت‌ها با یک لینک

`parse_invite, join_one, join_fast, join_error, JoinJob, run_join, h_join, h_join_get`

### `src/transfer/owner_to_accounts.py`
انتقال از owner به اکانت‌ها

`parse_cooldown, _is_admin_bot, _meowie_msg, _btn_list, _is_red, _green, _red, _tr_request, _tr_success_since, tr_clear_pending, _cd_strict, _tr_confirm, transfer_once, _transfer_once, TransferJob, _tr_mem_save, _tr_report, _tr_sleep, _serve_each, _tr_retry_pass, _tr_finalize, run_transfer`

### `src/transfer/smart_distribute.py`
شارژ کمبود و تقسیم هوشمند

`plan_topup, TopupJob, _serve_topup, run_topup, parse_amount, fmt_amount, _chunks, Cascade, _can_send, CascadeJob, _tr_chat, _tr_send_one, _tr_send_amount, _tr_distribute, _cascade_retry, run_cascade`

### `src/transfer/collect_to_owner.py`
جمع‌کردن امتیاز به owner

`plan_collect, CollectJob, _collect_one, run_collect, h_transfer, h_transfer_get, h_transfer_cancel`

### `src/groups/garden_groups_create.py`
ساخت گروه باغچه و افزودن ربات‌ها

`_gg_min, _gg_gate, gg_bots, _gg_call, _gg_label, _gg_entity, _flood_kind, _gg_set_flood, gg_flood_resumer, _gg_member_count, _gg_renew_link, _gg_ts, _gg_check_link, _gg_pick_owner, _gg_mark_small, _gg_autofix_soon, _gg_autofix, _gg_bots_sweep, gg_sweeper, gg_watchdog, _gg_remove_bots, _gg_setup_bots`

### `src/groups/garden_groups_join.py`
عضویت اکانت‌ها در گروه‌ها

`_gg_targets, _gg_have, _gg_pending, _gg_mark_joined, _gg_fail, _gg_join_batch, _gg_join_account, _gg_defer, _gg_refresh, _gg_wake_all, _gg_join_stream, _gg_join_phase, GGroupJob, _gg_acting, _gg_bots_phase, _gg_make, _gg_worker, run_ggroups, h_ggroups, _gg_joins_left, h_ggroups_joins, h_ggroups_fix, h_ggroups_config, h_ggroups_get, h_ggroups_cancel`

### `src/web_panel/backup_restore.py`
بکاپ و بازیابی

`import_error, ImportItem, ImportJob, parts_for, state_of, h_backup, import_one, run_import, bundle_tdata_folders, h_import, h_import_get`

### `src/web_panel/startup.py`
مسیرهای وب و اجرای برنامه

`build_app, amain, main`

## توقف، شروع و قطعی اتصال
- `stop_worker` علاوه بر worker، دور باغچه (`cancel_garden`، در `garden.py`) و پرداخت جریمه‌ی زندان (`cancel_jail`، در `jail.py`) را هم لغو می‌کند؛ خاموش کردن باغچه‌ی یک اکانت هم دور در حال اجرا را لغو می‌کند.
- `reset_backoff` (در `account_worker.py`): با شروع، «همین الان»، عوض شدن گروه اصلی و وصل شدن دوباره، کارهایی که به‌خاطر خطا عقب افتاده‌اند فوراً اجرا می‌شوند (FloodWait دست‌نخورده می‌ماند).
- قطعی اتصال خطای کار حساب نمی‌شود (هر ۱۰ ثانیه دوباره). `_watchdog` اکانت‌ها را موازی و با timeout وصل می‌کند (`_reconnect`) و هر ۱۲۰ ثانیه اکانت‌های لودنشده را دوباره لود می‌کند (`_load_account`, `_load_account_now`).
- گروه باغچه نمی‌تواند گروه اصلی شود (`.active`، پنل، و هر بار خواندن گروه اصلی در `get_chat`؛ تشخیص با `is_garden_group`: آیدی یا اسم). اگر قبلاً اشتباه ذخیره شده باشد، با گروه تنظیمات جایگزین می‌شود و اگر نشد هیچ پیامی فرستاده نمی‌شود. بازیابی گروه، گروه زیر حداقل عضو را «آماده» نمی‌کند؛ خطای موقت هم باعث ساخت گروه تازه به‌جای گروه موجود نمی‌شود.

## پیام‌های دیر و ادیت‌های قدم‌به‌قدم بات (تحمل قاطی‌کردن بات)
بات بازی بعضی صفحه‌ها را در **چند ادیت پشت‌سرهم** می‌سازد (لیست فروشگاه، برگه‌ی برداشت، «N تا کاشتی»، پلن باغچه) و جوابش گاهی **دیر** می‌رسد یا وقتی می‌رسد که هنوز هیچ منتظری ثبت نشده. پنج مکانیزم این حالت را هندل می‌کنند:
- **صندوق پیام (`INBOX` در `clients.py`)**: `_dispatch` آخرین نسخه‌ی هر پیام ورودی را برای هر اکانت نگه می‌دارد (ادیت، ورودی قبلی را جایگزین می‌کند). متن‌های ساده ۲ دقیقه (`INBOX_TTL`) و پنل‌های دارای دکمه ۱۵ دقیقه (`INBOX_PANEL_TTL`) زنده می‌مانند؛ سقف ۲۵۰ پیام در هر اکانت (`INBOX_CAP`). `inbox_put` / `inbox_scan` / `_mkey` (کلید محتوا: id + متن + لیبل دکمه‌ها — چون ادیت همان id را دارد). `forget_runtime` صندوق را و ذخیره‌ی دیسکی آن اکانت را هم پاک می‌کند.
- **`Waiter` صندوق‌آگاه**: هر منتظری علاوه بر ایونتِ زنده، صندوق را هم چک می‌کند (`_from_inbox`؛ فقط پیام‌های بعد از تولدِ منتظر، اسکن افزایشی با سریال، بدون تکرار). پس جوابی که در «فاصله‌ی بین دو انتظار» رسیده، درجا کار جاری را ادامه می‌دهد (`PERF["inbox_saved"]`). گام انتظارِ fut با `INBOX_RESCAN` (۰٫۵ ثانیه) سقف دارد تا اسکن صندوق همیشه تازه بماند.
- **فشار صبور (`press_hard`)**: هر نشانه‌ی حیات بات (هر ادیت پنل، حتی بی‌تغییر) ددلاین سکوت (`timeout`) را جلو می‌اندازد تا سقف مطلق `PRESS_MAX` (۹۰ ثانیه؛ فقط وقتی `stable>0` است) — باتِ کند دنبال می‌شود، باتِ مُرد بعد از `timeout` رها می‌شود (`PERF["press_patient"]`). پارامتر `stable`: بعد از اولین تغییر واقعی، ادیت‌های قدم‌به‌قدم بعدی جذب می‌شوند تا پیام `stable` ثانیه بی‌تغییر بماند = **صفحه‌ی نهایی** برمی‌گردد نه نیمه‌کاره.
- **`wait_stable` (در `text_and_buttons.py`)**: ادیت‌های پیام را دنبال می‌کند تا `quiet` ثانیه سکوت شود (سقف `STABLE_MAX`)؛ نسخه‌ی نهایی را می‌دهد.
- **`garden_wait` رویدادکِش**: با `uid` تا `ready` درست شدن + «جایگیری صفحه» ایونت‌محور منتظر می‌ماند (نه poll کور ۰٫۵ ثانیه‌ای)؛ صفحه‌ای که همین حالا ادیت شده با `wait_stable` جا می‌افتد. `garden_step` هم با `press_hard(stable=0.8)` ادیت‌های دومرحله‌ای را دنبال می‌کند. کاشت/برداشت/فروش/فروشگاه و زندان (`jail.py`) همه `uid` می‌دهند.
- **`_reply_wait` صبورتر**: به‌جای دوباره‌فرستادن، با تأخیر اندازه‌گیری‌شده (`lat_get("panel")`) صبرش را زیاد می‌کند؛ بعد از آخرین تلاش هم یک پنجره‌ی صبورانه‌ی دیگر جوابِ دیر را می‌گیرد (`PERF["late_reply_saved"]`) تا هیچ خرید دوباره‌ای اتفاق نیفتد.

## حافظه‌ی پنل — صفحه‌ی قدیمی هم به‌کار می‌آید (نسخه ۱۳)
متن/صفحه‌ی پنلی که «گذشت» و کهنه شد، دور ریخته نمی‌شود؛ تا وقتی معتبر است دوباره استفاده می‌شود و جریان‌ها کلیک یا تایپ اضافه نمی‌زنند:
- **حافظه‌ی بلند**: پنل‌های دارای دکمه ۱۵ دقیقه در صندوق زنده می‌مانند (`INBOX_PANEL_TTL`) حتی وقتی هیچ‌وقت منتظرشان نبودیم؛ متن‌های ساده مثل قبل ۲ دقیقه. سقف حافظه‌ی هر اکانت ۲۵۰ پیام است (`INBOX_CAP`) و قدیمی‌ها فقط وقتی جا تمام شود می‌روند.
- **ماندگاری روی دیسک**: هر چند ثانیه (فقط وقتی چیزی عوض شده) صفحات پنلی در `data/inbox_cache.json` ذخیره می‌شوند (`inbox_flush`؛ نوشتن اتمی tmp+rename، حداکثر ۴۰ صفحه برای هر اکانت، متن هر صفحه تا ۴۰۰۰ نویسه). موقع لاگین، همان صفحات به‌شکل سبک به حافظه برمی‌گردند (`inbox_restore`) — بعد از ری‌استارت، چیزی که قبل از خاموشی روی صفحه بود دوباره قابل استفاده است. خروج/سشن باطل = پاک شدن صفحه‌های همان اکانت از فایل.
- **بازاستفاده‌ی هوشمند (`inbox_find`)**: جدیدترین صفحه‌ای که گزاره‌ی جریان را بپذیرد، با سقف سن (`max_age`)، از حافظه برمی‌گردد — مهم نیست کسی منتظرش بود یا نه. اگر `client` داده شده باشد، اول محتوای **زنده‌ی** همان پیام از تلگرام گرفته می‌شود و گزاره روی محتوای فعلی دوباره چک می‌شود؛ حافظه هم با محتوای زنده به‌روز می‌شود (خودترمیمی) — پس کلیک بعدی همیشه روی کیبورد فعلی می‌افتد و صفحه‌ی کهنه هرگز اکشن نمی‌گیرد. صفحات بازسازی‌شده از دیسک (`_StubMsg`) فقط برای خواندن‌اند و اولین استفاده واقعی جایگزین زنده می‌شوند. هر بازاستفاده‌ی صفحه‌ی بالای یک دقیقه شمرده می‌شود (`PERF["inbox_retro"]`).
- **میان‌بر فروشگاه بذر**: `_garden_buy_once` قبل از زدن «فروشگاه بذر»، لیست فروشگاهِ تا `GARDEN_SHOP_REUSE` (۱۸۰ ثانیه) تازه را از حافظه برمی‌دارد و همان را می‌خواند — اگر صفحه‌ی فروشگاه هنوز همان‌جا باشد، دیگر کلیک و انتظارِ دوباره معنا ندارد (لایستِ کهنه با محتوای زنده چک می‌شود).
- **میان‌بر زندان**: `_jail_steps` پیش از تایپ دوباره‌ی «زندان میویی»، پنل پرداختِ تا `JAIL_PANEL_REUSE` (۴۵ ثانیه؛ داده‌اش زودگذر است) را از حافظه برمی‌دارد؛ موجودی/جریمه از محتوای زنده خوانده می‌شود.
- **پنل اصلی بعد از ری‌استارت**: `inbox_restore` صفحه‌های منوی اصلی (باغچه/تقویم) را دوباره در `_PANELS` می‌گذارد؛ پس حتی اولین `open_panel` بعد از ری‌استارت فقط با کلیک پنل را تازه می‌کند، نه با تایپ دستور.
- **یادآوری زندان (`jail_recall` در `jail.py`)**: اعلام زندانی که وقتی برنامه خاموش بود رسیده ولی دیده نشده، در شروع worker پیدا می‌شود (صفحه‌ی بازسازی‌شده، تا `JAIL_RECALL_MAX`)؛ اگر «مدت حبس» هنوز تمام نشده باشد، `jail_release` با زمانِ باقی‌مانده‌ی حکم خودکار ادامه را راه می‌اندازد (`PERF["jail_recall"]`). راستی‌آزمایی کامل: جواب به پیام خود اکانت + فرستنده بات میویی. اعلامِ تسویه‌شده هرگز برنمی‌گردد: اگر بعد از رسیدن آن اعلام پرداخت موفق شده باشد (`jail_paid_at`) یا یک‌بار یادآوری شده باشد (`jail_recall_at`)، نادیده گرفته می‌شود.
- **تحمل متن عوض‌شده**: شناختن «صفحه‌ی خرید بذر» دیگر به یک کلمه‌ی ثابت («ریپلای») وابسته نیست — جابجا شدن صفحه کافی است؛ فقط صفحه‌ای که هیچ تغییری نکرده و متنش هم همان نیست، گام شکست‌خورده است (`BuyNoReply` → تلاش دوباره).


## باغچه‌ی بزرگ، دکمه‌ها و اولویت owner
- دکمه‌ها با **متن** پیدا می‌شوند نه جا: `find_button` (اول برچسب دقیق)، `seed_button` (نام بذر → شماره → جا)، `garden_to_main` با `_back_button`.
- `garden_wait(client, chat, view, ready, seconds, uid, quiet)`: رویدادکش؛ تا کامل شدن صفحه‌ای که ربات مرحله‌ای ادیت می‌کند صبر می‌کند (ادیت‌ها را با `wait_stable` دنبال می‌کند تا صفحه‌ی نهایی خوانده شود، نه صفحه‌ی نیمه‌کاره).
- کاشت تا پر شدن همه‌ی کرت‌ها تکرار می‌شود (`GARDEN_FILL_TRIES`)؛ تعداد خرید: همه‌ی موجودی فروشگاه («مونده»)، محدود به امتیاز. ترتیب خرید: بذر ۱ تا ۵ (`GARDEN_SEED_PREF`)؛ بعدی وقتی خریده می‌شود که قبلی تمام شده و هنوز کرت خالی است.
- «فقط بذر بالای 200k» (`g_premium`، هر اکانت جدا، پیش‌فرض خاموش؛ از پروفایل یا صفحه‌ی «باغچه میویی»): فقط قیمت بیشتر از `GARDEN_PREMIUM_OVER`، گرون‌ترین اول (`seed_order`)؛ اگر نبود تا تازه شدن فروشگاه صبر می‌کند. بذرهای موجود همچنان کاشته می‌شوند. عملیات: `gprem-on/off/toggle`.
- `is_owner` (در `text_and_buttons.py`): اکانت owner در صف میو، `xmas_lane`، باغچه، گیفت و اتصال اولیه منتظر نمی‌ماند.
- برداشت: اگر فقط یک محصول آماده باشد و دکمه‌ی «برداشت همه» نباشد، `garden_harvest` دکمه‌ی عددی همان کرت را می‌زند.
- اگر دکمه‌ی «همه کرت» نبود، `garden_plant_numbers` دکمه‌های عددی (`_number_buttons`) را یکی‌یکی می‌زند.

## رنگ‌ها
- آیکون کاشی‌های آمار رنگ وضعیت خود کاشی را می‌گیرد (`.stat.ok/.bad/.gold`)؛ رنگ آواتار اکانت‌ها فقط در طیف آبی-بنفش است (`hue` در `account_cards.js`).

## چیدمان
- اصلاح‌های ترازبندی در انتهای `web/style.css` (بلوک `alignment fixes`)؛ داخل `.aform` به `label` فاصله‌ی عمودی نده.

## نمایش عددها
- `short()` (انتهای `web/js/common.js`): از یک میلیون به بالا `1.151M` و از میلیارد `1.658B` (بدون گرد کردن رو به بالا)؛ در پنجره‌ی جزئیات گیفت عدد کامل هم داخل پرانتز است.
- `bdi()` (بالای `web/js/common.js`): هر مقداری که عدد/واحد لاتین دارد (`7 ms`، `88 MiB`، `50%`) باید داخل `bdi()` برود تا در متن راست‌به‌چپ به‌هم نریزد؛ `tile()` خودش این کار را می‌کند.

## به‌روزرسانی UI نسخه ۱٫۶
- **جستجوی سریع**: `Ctrl+K` / `⌘K` یا دکمه‌ی ذره‌بین کنار دکمه‌های تم در پایین سایدبار (`#palBtn`): پرش به هر صفحه یا اکانت با کیبورد (↑↓ / Enter / Esc)؛ کد در `common.js` (بعد از مسیریابی)، ظاهر در بلوک `v2 UI upgrades` انتهای `style.css`.
- **پیام‌های شیشه‌ای**: `#toasts` چندتایی است (بیشترین ۴)؛ هر پیام خودش محو می‌شود و با کلیک بسته می‌شود.
- **منابع سرور**: مقدارهای `#sCpu/#sMem/#sNet` و توضیح‌ها و «آخرین بهینه‌سازی» با `bdi()` دوجهته‌اند (قبلاً در RTL به‌هم می‌ریخت)؛ چیپ روند ۵ دقیقه (`trendOf`)؛ خط سقف CPU/رم روی اسپارک‌لاین (`drawSpark` پارامتر `limAt`)؛ خط وضعیت کلی `#sysHealth`.
- **کاشی‌های آمار**: `.stat b` یک‌خطی با `text-overflow:ellipsis`؛ آپتایم کوتاه‌شده (`fmtUp`): «۳روز و ۲ساعت».
- **اکانت‌ها**: مرتب‌سازی با `#accSort` کنار فیلترها (localStorage کلید `meowie_sort`)؛ ترتیب کارت‌ها با `sortAccs`.
- **ورود**: دکمه‌ی چشم (`#pwEye`، آیکون `i-eye` در اسپرایت) و لرزش کارت روی پسورد اشتباه (`.login.shake`).

## COREs
ظاهر صفحه از همان کارت‌های `.card.sec` بقیه‌ی پنل است (کلاس‌های `core` / `csum` / `cflow` در انتهای `web/style.css`). بک‌اند فقط کلید و عدد می‌فرستد و متن‌ها در `i18n` (`cx_m_*`, `cx_r_*`, `cx_st_*`) هستند. توابع: `_core_loops`, `_core_dead`, `core_supervisor`, `core_snapshot`, `h_cores`. هشدار هسته‌ی لاگ فقط برای خطاهای ۱۵ دقیقه‌ی اخیر است.
`src/core/hub.py`: communication / management / log core status (`GET /api/cores`) and the supervisor that restarts
the watchdog, flusher and garden loops. UI: `/cores` (`web/js/cores.js`).

## مسیر داده
متغیر `DATA_DIR` در `.env` (مثلاً `DATA_DIR=/data`) محل داده‌ها را تعیین می‌کند؛ اگر خالی باشد همان `data/` کنار `app.py` است. اگر مقصد خالی باشد، داده‌ی قبلی یک بار در آن کپی می‌شود.
- نسخه‌ی ۲۵: تم کل پنل (زغالی و نیلی؛ رنگ‌ها از `--acc` / `--ok` / `--warn` / `--bad`) در انتهای `web/style.css`.
- نسخه‌ی ۲۶: تاگل زبان فارسی/انگلیسی (`web/js/i18n.js` + `web/js/i18n_en.js`؛ اول باندل در `frontend_files.py`؛ کلیدها در localStorage؛ `dir` سند عوض می‌شود و قانون‌های `html[dir=ltr]` در `style.css` جهت‌ها را درست می‌کنند)؛ سایدبار نو، مرتب با سرگروه و دکمه‌ی زبان در پانویس؛ پوسته‌ی v3 در انتهای `style.css` (سایه/فوکوس/هاور کارت‌ها، هدر صفحه با نوار رنگی، شیشه‌ای شدن مودال و توست، اسکرول‌بار وبکیت).

## گروه بازی مشترک و آیکون‌ها
- مالک پنل (`PANEL_OWNER_ID`، پیش‌فرض 338266658) در یک گروه `.activeALL` می‌نویسد: ماهی، میو و باغچه میویی همه‌ی اکانت‌ها آن‌جا اجرا می‌شود (`game_chat`). آبنبات‌ها همچنان به درخت گروه اصلی اهدا می‌شوند. `.stopALL` آن را لغو می‌کند.
- آیکون‌ها در `web/index.html` (Solar از 480 Design، CC BY 4.0؛ Phosphor، MIT؛ و طرح‌های اختصاصی) و انیمیشن‌ها در `web/style.css` هستند.
- کشور هر شماره: `src/base/phones.py` (کتابخانه‌ی `phonenumbers`)، مسیر `GET /api/phone?n=`.

## افکت برف و پرچم‌ها
- برف: `web/js/snow.js` روی یک canvas: سه لایه‌ی عمق، باد با تندباد، لایه‌ی نازک برف روی `.card`/`.stat` که با موس/انگشت می‌ریزد و محو می‌شود. پایین صفحه برف جمع نمی‌شود. دکمه‌ی دانه‌برف روشن/خاموش می‌کند.
- پرچم‌ها با فونت توکار `MFlags` نمایش داده می‌شوند؛ برای همین CSP در `src/web_panel/auth.py` باید `font-src 'self' data:` داشته باشد.

## آیکون‌ها
- آیکون‌های ادمین، COREs، منابع سرور، لاگ و بکاپ با کلاس‌های `mi-guard`, `mi-pins`, `mi-chip`, `mi-trend`, `mi-line`, `mi-disc` (انتهای `web/style.css`) متحرک‌اند.
- اندازه‌ها در بلوک `bigger icons` انتهای `web/style.css`؛ پررنگی لایه‌ی کم‌رنگ آیکون‌ها با `opacity` داخل `<symbol>`ها در `web/index.html`.
