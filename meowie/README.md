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
| `src/game/meow_gate.py` | حداکثر `MEOW_BATCH` (پیش‌فرض ۱۰) میو هم‌زمان (`meow_turn`)؛ هر جای خالی فوراً به اکانت بعدی می‌رسد |
| `src/game/jail.py` | تشخیص و خروج خودکار از «زندان میویی» (`is_jail_text`, `jail_term`, `jail_watch`, `jail_pay`, `jail_release`)؛ پنل پرداختِ دستورِ دستی هم تشخیص داده می‌شود؛ هر دکمه تا عوض شدن صفحه دوباره زده می‌شود؛ تا پرداخت یا تمام شدن «مدت حبس» با فاصله‌های `JAIL_BACKOFF` دوباره تلاش می‌کند؛ جریمه با «پرداخت معمولی» از «میو پوینت هات» داده می‌شود (نه موجودی حساب)؛ کارهای اکانت تا آزادی متوقف می‌مانند (`Jailed`)؛ چه دستور از کد باشد چه دستی، و اگر زندان در چتی خارج از گروه اصلی و باغچه‌ی خود اکانت اعلام شود، جریمه در گروه اصلی (وگرنه باغچه) پرداخت می‌شود (`_jail_chat`)؛ هر اکانت جریمه را در **گروه باغچه‌ی خودش** می‌دهد؛ «زندان میویی» دستی همیشه دیده می‌شود (حتی وسط فاصله‌ی تلاش دوباره، `_JAIL_OWN`)؛ «پس زندانی نیستی» یعنی آزاد |
| `src/groups/group_logo.py` | عکس و اسم همه‌ی گروه‌ها (کارت «ظاهر گروه‌ها» در تنظیمات، `/api/look`): گروه اصلی `assets/main_logo.jpg`، بقیه `assets/group_logo.jpg` (عکس آپلودی در `data/logo_*.jpg` اولویت دارد)؛ حذف عکس همه، اسم گروه اصلی و الگوی اسم گروه‌های باغچه (`{user}`/`{id}`/`{name}`، کلیدهای `gg_title_tpl`, `gg_title_old`, `main_title`, `photo_off_*`)؛ `gg_title`, `gg_is_garden_title` برای ساخت و بازیابی؛ وضعیت در `data/group_logo.json` |
| `src/groups/garden_groups_recover.py` | پیدا کردن دوباره‌ی گروه باغچه‌ی هر اکانت (`gg_recover`، ۲۰ تا همزمان): در شروع برنامه، قبل از هر ساخت گروه، و هر ۱۰ دقیقه برای اکانت‌های بدون گروه |
| `src/game/points_shop.py` | خرید میو پوینت با برف (`points_job`)، بعد از طعمه و آبنبات (`points_ready`)، فقط اکانت‌های سقف گیفت؛ صفحه‌ی `/points` و `/api/points` |
| خرید بعد از ری‌استارت | در اولین بارگذاری هر اکانت (`ust`) تایمرهای طعمه/آبنبات/میو پوینت صفر می‌شوند تا فروشگاه فوراً چک شود |
| پیش‌فرض ماهیگیری | روشن برای همه (`fish_enabled`)؛ برای نصب‌های قبلی یک بار روشن می‌شود (`fish_default_rev`, `fish_rev`) و بعد از آن خاموش کردن حفظ می‌شود |
| بکاپ کامل | همه‌ی `CONFIG`، همه‌ی کلیدهای state هر اکانت (`DEFAULTS`) و فایل‌های `paneldata/` (`pack_panel_files`, `restore_panel_files`)؛ شماره حساب ذخیره‌شده دوباره خوانده نمی‌شود |
| `src/game/bank.py` | «بانک میویی»: باز کردن حساب و خواندن شماره حساب (`bank_job`)؛ تا موفقیت در صف می‌ماند (`bank_want`)؛ صفحه‌ی `/bank` و `/api/bank` |
| `src/game/bank.py` → `bank_money_job` | «واریز» (`_bank_deposit`: همه‌ی نقدی منهای `BANK_CASH_KEEP`=۵۰۰k؛ «کافی نیست» → بستن و باز کردن دوباره) و «کارت به کارت» (`_bank_money`: اول واریز، بعد `bank_send_amount` = موجودی منهای کارمزد ۲٪ تا سقف ۱۰۰k)؛ پیام «استراحت» کارت → صبر و تکرار؛ قبل از تأیید، شماره و مبلغ چک می‌شوند و بعد از زدن ✔ کار دیگر خودکار تکرار نمی‌شود؛ مقصد در `bank_dest`؛ API: `/api/bank/money` (`h_bank_money`)؛ بکاپ کار مالی صف‌شده را برنمی‌گرداند |
| ظاهر «HobitSelf» | انتهای `web/style.css` (بلوک v4: رنگ‌های سبز روشن/تیره، فونت Plus Jakarta Sans به‌صورت data:، نوار بالا `.topbar`، دونات‌های صفحه‌ی اکانت‌ها `#donuts`، ورود تمام‌صفحه `.auth` / `.auth-box`)؛ تم سه‌حالته‌ی روشن / سیستم / تیره (`applyTheme`، پیش‌فرض روشن) |
| بانک: حداقل و تأیید | زیر `BANK_MIN`=۱ میلیون (نقدی از آخرین جواب «میو»، `bal_of`) تلاشی نمی‌شود؛ ✔ تا ۳ دور زده می‌شود (`_bank_confirm`)؛ اگر رسید نیامد موجودی حساب ملاک است (`bank_pend`)؛ موجودی حساب روی کارت (`bank_bal`) |
| بانک: حساب تازه | «حساب بانکیت هنوز تازه است» (`parse_bank_new`)؛ کارت به کارت در صف می‌ماند و `BANK_NEW_AFTER`=۶۰ ثانیه بعد از زمان اعلام‌شده خودکار اجرا می‌شود (`bank_new_until`) |
| بانک: برداشت شبانه | `bank_withdraw_job`: هر شب ساعت `bank_wd_time` (تهران، پیش‌فرض 00:00، روشن/خاموش از صفحه‌ی بانک) کل موجودی بانک به ولت؛ موفقیت فقط با کم شدن موجودی؛ بیشتر از `BANK_WD_LATE`=۶ ساعت دیر شده باشد تا شب بعد صبر می‌کند |
| زمان‌بندی | بانک حلقه‌ی جدا دارد (`bank_loop`) و با `bank_run` همیشه در **گروه خود اکانت** و با قفل جدا (`_BANK_LOCKS`) فوراً اجرا می‌شود (بدون انتظار برای باغچه یا اکانت‌های دیگر)؛ ✔ هر `BANK_CONFIRM_EVERY` ثانیه، خطا بعد از `BANK_RETRY`=۲ ثانیه دوباره؛ در گروه اصلی `XMAS_PARALLEL` (۵) اکانت هم‌زمان؛ اول قفل اکانت (`plock`) بعد نوبت مشترک |
| پشت کارت بانک | با hover کارت، پشت آن نرم محو-ظاهر می‌شود و موجودی حساب (`bank_bal` / `bank_bal_at`, `bankBack`) را نشان می‌دهد؛ دکمه‌ی «خواندن موجودی‌ها» (`op: bal`) فقط موجودی را می‌خواند |
| نمودارها و تم | `renderInsights` (`account_cards.js`): دونات‌های کلیک‌پذیر + نام اکانت‌های استثنا + جمع نقدی / بانک / آماده‌ی واریز؛ تغییر تم با انیمیشن دایره‌ای `switchTheme` (View Transitions) |
| `web/js/points_bank.js` | صفحه‌های «میو پوینت» و «بانک میویی» |
| `src/game/fish.py` | ماهیگیری خودکار (`fish_parse`, `fish_buy_hook`, `fish_bait`, `fish_handle`, `fish_job`, `fish_loop`)؛ پیش‌فرض محل: گروه اصلی؛ اگر قلاب نداشت، دکمه‌ی خرید قلاب را می‌زند؛ وقتی ماهی‌ها خوابن دکمه‌ی «استفاده از کرم BAIT» را مکرر می‌زند تا پیام عوض شود و بعد دوباره ماهی می‌فرستد (`fish_bait`)؛ «ماهی» که خود اکانت دستی بنویسد هم همین رفتار را دارد (`fish_tap` → `fish_manual`) |
| `src/web_panel/auto_api.py` | API صفحه‌های «ماهی» و «میو» (`/api/auto`) |
| `web/js/fish_meow.js` | صفحه‌های «ماهی» و «میو» |
| `src/base/timing.py` | وضعیت زنده‌ی کارهای زمان‌دار (`job_mark`)؛ نمایش تایمرها: `setTimer` در `web/js/account_cards.js` |
| `assets/` | فونت، lottie، عکس گروه‌ها (`main_logo.jpg`, `group_logo.jpg`)، لوگوی وسط QR (`qr_logo.png`)؛ لوگوی پنل نوشته‌ی `MEOWIE.` با کلاس `.wm` |

## فایل‌های JS (به ترتیب بارگذاری)
| فایل | توضیح |
|---|---|
| `i18n.js` | موتور دوزبانه: دیکشنری فارسی + `t(key)` / `tf(key,{x})` + `applyLang`؛ ترجمه‌ی گره‌های استاتیک با `data-i` (متن)، `data-ih` (HTML)، `data-ip` (placeholder)، `data-ia` (aria-label)، `data-it` (title)؛ زبان در localStorage «meowie_lang» و `<html lang/dir>` (rtl/ltr) |
| `i18n_en.js` | دیکشنری انگلیسی (با `Object.assign` به `I18N` اضافه می‌شود)؛ دکمه‌ی تغییر زبان (آیکون `i-lang`): کلاس `js-lang` در سایدبار، نوار بالای گوشی و کارت ورود |
| `common.js` | تم، پیام‌های شیشه‌ای تودرتو، API (با timeout و یک تلاش دوباره‌ی خودکار)، مسیریابی، ورود (نمایش/پنهان کردن پسورد + لرزش روی خطا؛ `window.__VER` بعد از ورود ست می‌شود و اگر سرور بیلد تازه‌ای داشته باشد صفحه خودش رفرش می‌شود)، پنجره‌ی جستجوی سریع `Ctrl+K` (`#pal`) |
| `account_cards.js` | وضعیت و کارت اکانت‌ها؛ مرتب‌سازی لیست (پیش‌فرض / نام / وضعیت؛ `#accSort`، در localStorage)؛ `refresh` نسخه‌ی بیلد سرور را هم چک می‌کند (fallback وقتی SSE قطع است) |
| `menus_and_dialogs.js` | به‌روزرسانی زنده، منوها، عملیات گروهی، پنجره‌ها؛ `checkVer` در `startLive`: هر پینگ SSE هش بیلد را هم می‌برد و تبِ باز بعد از ری‌استارت سرور خودش رفرش می‌شود |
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
وضعیت ذخیره‌شده‌ی هر اکانت — `_flusher` علاوه بر state اکانت‌ها، نشست‌های پنل را هم فلاش می‌کند (`sessions_flush`، throttle داخلی)؛ `PERF` سه شمارنده‌ی تازه دارد: `btn_fuzzy` / `btn_alias` (تطبیق هوشمند دکمه) و `unblocked` (خروج خودکار از بلاک)

`_state_file, ust, bus_bump, lat_note, lat_get, perf_view, ust_save, _write_state, flush_states, _flusher, note`

### `src/telegram/clients.py`
سشن‌ها، کلاینت‌ها و انتظار برای جواب ربات

`user_session_file, save_user_session, load_user_session, drop_user_session, list_stored_users, Runtime, ulock, forget_runtime, plock, _ev, garden_evt, wake, sleep_until, INBOX, inbox_put, inbox_scan, _mkey, Waiter (صندوق‌آگاه: born/_upto/_seen/_from_inbox), _cid, send_fix (ارسال مقاوم به بلاک), _unblock_peer, auto_unblock_bots (خروج خودکار از بلاک بات‌های بازی در بوت), attach_account`

**بلاک خودکار**: هر ارسالِ مهم با `send_fix` انجام می‌شود (`open_panel`، میو، ماهی، باغچه، زندان، خرید گیفت، بنر فعال‌سازی، انتقال‌ها). اگر تلگرام `USER_IS_BLOCKED` بدهد، اکانت خودش طرف را از بلاک درمی‌آورد (`UnblockRequest`، حداکثر یک بار در ۴۵ ثانیه برای هر هم‌چت، `PERF["unblocked"]`) و همان پیام را دوباره می‌فرستد؛ اگر طرف مقابل اکانت را بلاک کرده باشد (از داخل تلگرام قابل اجبار نیست) با لاگ واضح خطا می‌رود به backoff معمول. در شروع برنامه هم هر اکانت یک بار بی‌صدا لیست بلاک خودش را می‌خواند و بات‌های بازی (`garden_bots`) را از بلاک درمی‌آورد — هیچ چیزی در پنل ندارد، کاملاً خودکار.

### `src/telegram/proxy.py`
پروکسی و Xray

`_b64d, _truthy, _stream, _uri_parts, _parse_vless, _parse_trojan, _parse_vmess, _parse_ss, _xray_config, parse_proxy_config, _find_xray, _download_xray, _port_open, _die_with_parent, XrayProc, _proxy_tuple, proxy_probe, _reconnect_all, proxy_view, _proxy_boot, _proxy_boot_retry, _valid_api, _api_creds, _load_missing_accounts, _make_user_client, spawn, warn_once`

### `src/telegram/text_and_buttons.py`
پردازش متن فارسی و فشردن دکمه‌ها — **تطبیق هوشمند با متن‌های قدیمی/عوض‌شده‌ی بات**: `squash` / `keepsp` حالا حروف عربی را هم یکسان می‌کنند (أإآٱ→ا، ة→ه، ؤ→و، ئ→ی) و `lru_cache` دارند (مسیر گرم اسکن صندوق). `find_button` پنج‌لایه‌ای است: ۱) برچسب کامل = کلید، ۲) برچسب شامل کلید، ۳) تطبیق کلمه‌به‌کلمه با استم/پیشوند/فازی (`_word_match`, `_close_word`, `_stem`, پسوندهای فارسی «ها/تر/ترین/ام/…»)، ۴) شباهت کل برچسب (`_sim` با difflib و میان‌برهای سریع)، ۵) مترادف‌های شناخته‌شده (`_ALIASES`). لایه‌های فازی هرگز دکمه‌ی بازگشت/بستن را نمی‌زنند (`_is_back`) و هر تطبیق فازی با `PERF["btn_fuzzy"]` / `PERF["btn_alias"]` شمرده و هر ۱۵ دقیقه یک بار در لاگ (`PANEL-TEXT`) ثبت می‌شود — اگر بات برچسب‌ها را عوض کند، ربات بدون هیچ تغییری به کارش ادامه می‌دهد. `parse_lock` حالا بدون کلمه‌ی «قفل» هم (تایمر + «باز میشه» یا 🔒) قفل را می‌فهمد؛ `parse_levelup` «به سطح N رسیدی» را هم می‌فهمد.

`squash, keepsp, flat, _secs, parse_lock, parse_next_ball, parse_mine, parse_level_lock, parse_too_small, parse_levelup, fmt_left, all_buttons, find_button, find_button_exact (گارد عددی + فازی کلمه‌ای), day_buttons, _sig, _full, press, PRESS_SILENCE/PRESS_MAX/STABLE_MAX/PRESS_SETTLE, _Clicker, press_hard (صبور: stable/PRESS_MAX)، wait_stable, resolve_chat, get_chat, _stem, _sim, _close_word, _word_match, _is_back, _ALIASES`

### `src/telegram/bot_menu.py`
پیدا کردن گروه و باز کردن پنل ربات

`_gg_peer, _gg_peer_owners, _foreign_garden, _main_cid, assert_may_send, own_reply, press_buy, _is_main_view, _back_button, _reuse_panel, open_panel`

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
باغچه: خواندن صفحه‌ها، انتخاب چت و زمان‌بندی اکانت‌ها

`ptxt, parse_garden, parse_price, seed_order, parse_shop, parse_planted, _seed_buttons, wait_buttons, garden_wait, press_to, all_button, garden_step, seed_button, _number_buttons, garden_dest, garden_ready, garden_where_chat, garden_chat, _garden_run, garden_coordinator`

### `src/game/garden_engine.py`
چرخه‌ی باغچه (برداشت، فروش، کاشت، خرید): ایونت‌محور، بدون مکث ثابت، ۳ تلاش ← پنل جدید، لاگ زمان (`TIMING`). راهنما: `INSTALL_GARDEN.md`.

`g_click, g_open, g_main, g_harvest, g_sell, g_shop, g_buy, g_plant, _g_cycle, garden_job`

### `src/game/giftbox_open.py`
باز کردن گیفت باکس و آیکون گیفت‌ها

`GiftStop, GiftFull, _gb_text, gb_needs_token, gb_is_full, gb_amount, parse_gift_result, gb_emoji_id, gb_emoji_file, _gb_emoji_download, gb_fetch_emojis, _icon_missing, _gb_icons_of, gb_icons_backfill, gb_icons_kick, h_emoji, h_lottie, _gb_click, _gb_wait, _Find, gb_open_rc, gb_is_box, _gb_plain, _gb_title, _gb_open_one, _gb_key, gb_record, _gb_history, _gb_check_bot, gb_check_bots, _gb_open_boxes`

### `src/game/giftbox_buy.py`
خرید گیفت باکس و کالکشن

`_gb_start, _gb_press, _gb_is_box_page, parse_snow, snow_note, _gb_presskip, snow_gate, gb_cap_hit, gb_check_shop, _gb_shop, _gb_buy, gb_start_all, gb_sweep, giftbox_one, _gb_shop_flow, giftbox_check, GiftJob, run_giftbox, h_collection, h_giftbox, h_giftbox_reset_cap, h_giftbox_cancel`

### `src/game/heist.py`
«سرقت میویی» (صفحه‌ی `/heist`، `web/js/heist.js`، `GET/POST /api/heist`). پیش‌فرض خاموش (`heist_on`).
- **تیم:** دائمی (`data/heist.json`؛ در بکاپ نیست). قبل از ساخت تیم، مهارت هر اکانت از «مدیریت مهارت ها» خوانده می‌شود (`hs_scan`، `hs_skills`) و جایش را تعیین می‌کند (`hs_pick`: صاحب مهارت ← بدون مهارت ← مازاد). اسم‌ها `NAME | 1..4` (`heist_rename`). «انحلال» اسم‌ها را برمی‌گرداند و مهارت‌ها دوباره خوانده می‌شوند.
- **گروه تیم (`_hs_group`):** گروه باغچه‌ی یک عضو که لینک دعوت سالم دارد (لینک خراب دوباره ساخته می‌شود) و ترجیحاً قابل تغییر نام به `… | THEFT` است؛ نبودِ دسترسی ادمین جلوی سرقت را نمی‌گیرد.
- **ارتقا:** امتیازها فقط در صفحه‌ی مدیریت مهارت نوشته شده‌اند، پس همیشه واردش می‌شود. خطا تا ۳ بار تکرار می‌شود.
- **پیام «منتظر …»:** ذخیره نمی‌شود؛ `heist_view` همان لحظه حسابش می‌کند و فقط وقتی کاری آماده‌ی اجراست نشان داده می‌شود.
- **اکانت بدون مهارت:** همه‌ی سطح‌ها یک ▪ و دکمه‌ها بدون + / − هستند؛ دکمه‌ی مهارتِ جایگاهش زده می‌شود و اگر ربات تأیید خواست تأیید می‌شود (`_hs_choose`, `_hs_confirm`). بعد صفحه‌ی مهارت دوباره باز و نتیجه چک می‌شود (تا ۳ تلاش). صفحه‌ی بعد از انتخاب هنوز دیده نشده و در لاگ `HEIST` ثبت می‌شود.
- **صفحه‌ی وب:** `/heist` (کاشی‌ها، کارت تیم‌ها، رویدادها، تنظیمات) و پروفایل هر تیم `/heist/<id>` (`data-page="team"`): فرآیند زنده، اعضا، مکان‌ها، تاریخچه. وقتی تیمی مشغول است هر ۱ ثانیه تازه می‌شود. ظاهر از همان `.stats/.acc/.phero/.job/.card` بقیه‌ی پنل.
- **پیشرفت زنده:** `_HS_LIVE` (فقط در حافظه) با `hs_live_start, hs_live, hs_live_end, hs_live_info` پر می‌شود.
- **آژیر:** اگر صندوقِ بازشده دوباره بسته شود یا تعداد وسایل کم شود، صندوق‌ها از اول (رندوم) باز می‌شوند.
- **نقش‌ها (ترتیب پیوستن):** ۱ شاه کلید/گاوصندوق، ۲ قدرت پنگول/صندوق‌ها، ۳ سرعت فرار/جابه‌جایی، ۴ رانندگی. فقط `+` مهارت خودِ نقش زده می‌شود (`hs_plus`)، هیچ‌وقت `−`.
- **بازی:** همه روی همان پنلی که نفر ۱ باز کرده؛ وضعیت‌محور (خواندن صفحه ← یک کلیک ← انتظار تغییر): `_hs_play`. صندوق‌ها تا `heist_boxes` صندوق پر (پیش‌فرض ۳)؛ با `heist_boxes_on` خاموش، تا وقتی وسیله یا صندوقی مانده باشد. با نگهبان هیچ‌وقت جابه‌جا نمی‌کند.
- **مکان‌ها و اولویت (`HEIST_LOCS`):** سوپرمارکت (۲س) ← بانک (۵س، سطح ۳ همه) ← جواهری (۸س، سطح ۵ همه).
- **تایمرها فقط از بات:** شمارش معکوس از دکمه‌های صفحه‌ی مکان (`🔜 50:15`، به ترتیب سوپرمارکت/بانک/جواهری) خوانده می‌شود (`_hs_slots`, `hs_read_timers`)؛ بعد از هر سرقت `hs_sync_timers` دوباره می‌خواند. عدد ساعت `HEIST_LOCS` برای زمان‌بندی استفاده نمی‌شود.
- **بدون مکث اضافه:** تکرار کلیک بی‌جواب `HEIST_CLICK_WAIT`=۱ ثانیه (گاوصندوق و جابه‌جایی `HEIST_CAREFUL_WAIT`=۲)، دور هماهنگ‌کننده ۰٫۳ ثانیه، بعد از خطا ۱۰ ثانیه.
- **اولویت بر همه‌ی کارها:** `heist_pause` ورکر و دور باغچه‌ی اعضا را لغو می‌کند (`HEIST_BUSY`) و `heist_resume` دوباره راه می‌اندازد.
- **سرقتِ در جریان (ری‌استارت / خطا):** `team["run"] = {loc, mid, at}` در `data/heist.json` ذخیره می‌شود. قبل از هر ارسال «سرقت میویی»، `hs_find_panel` اول پیام ذخیره‌شده و بعد ۲۰۰ پیام آخر گروه تیم را می‌گردد و همان پنل را ادامه می‌دهد. تا `run` باز است اعضا به کار دیگری برنمی‌گردند (`hs_boot` قبل از لود اکانت‌ها). جواب «وسط یه سرقت دیگه» (`HeistBusyReply`) باعث ارسال دوباره نمی‌شود؛ تا `HEIST_BUSY_WAIT` فقط دنبال پنل می‌گردد.
- گروه THEFT برای اعضای تیم «گروه بیگانه» نیست (`heist_cid` در `_foreign_garden` / `assert_may_send`).
- متن‌های شکست سرقت و صفحه‌ی بانک/جواهری از روی نمونه‌ی واقعی دیده نشده‌اند؛ صفحه‌ی ناشناخته با تگ `HEIST` در لاگ ثبت می‌شود.

توابع: `hs_data, hs_save, hs_team_of, hs_live_start, hs_live, hs_live_end, hs_live_info, heist_cid, heist_host_title, heist_pause, heist_resume, hs_stage, hs_answer, hs_filled, hs_lane, hs_duration, hs_page_wait, _hs_slots, hs_read_timers, _hs_places, hs_sync_timers, hs_is_live, hs_find_panel, hs_boot, _hs_click, _hs_until, _hs_open, hs_plus, hs_skill_levels, hs_scan, _hs_confirm, hs_upgrade, hs_pick, hs_form, hs_setup, hs_disband, hs_due, _hs_lobby, _hs_join, _hs_play, hs_run, heist_coordinator, heist_view, h_heist_get, h_heist_set`

### `src/telegram/account_worker.py`
کارگر هر اکانت، ورود QR، خروج، خاموش شدن — بعد از لود/ورود هر اکانت `auto_unblock_bots` اجرا می‌شود؛ `shutdown` نشست‌های پنل را هم روی دیسک می‌گذارد (`sessions_flush(force=True)`)

`_safe, _ctx, meow_loop, panel_loop, _guard, worker, start_worker, stop_worker, handle_dead, _cleanup_dead, _render_qr_png, _warm_dialogs, _finish_login, do_logout, _watchdog, _load_account, shutdown`

### `src/telegram/session_converter.py`
فقط import از sessions_io.py

### `src/web_panel/frontend_files.py`
خواندن فایل‌های ظاهر پنل + **نسخه‌ی بیلد و ارسال فشرده‌شده از قبل**: `INDEX_GZ` (gzip -9 یک بار در شروع)، `ETAG` (پاسخ ۳۰۴ مجانی)، `PANEL_VER` (هش HTML دقیقِ همین سرور)

`_read`

### `src/web_panel/auth.py`
ورود به پنل و ادمین محدود — **نشست‌ها ری‌استارت را می‌گذرند**: توکن‌ها در `data/panel_sessions.json` ذخیره می‌شوند (`_load_sessions` در شروع، `sessions_flush` با فاصله‌ی ۲ ثانیه‌ای از فلاشر + بعد از هر ورود/خروج/ابطال + هنگام خاموشی؛ حداکثر ۱۰۰ نشست، دسترسی فایل ۰۶۰۰)؛ بعد از خاموش/روشن شدن سرور، تب‌های باز دوباره صفحه‌ی ورود نمی‌بینند. **رفرش خودکار**: `/api/auth/me` و `/api/auth/login` و هر پینگ SSE (`data: <busver>.<panelver>`) و `/api/status` نسخه‌ی بیلد را می‌دهند؛ تبِ باز نسخه را با `checkVer` مقایسه می‌کند و بعد از ری‌استارت با ظاهرِ جدید، صفحه خودش رفرش می‌شود تا آپدیت‌های ظاهری اعمال شوند. **خروج همیشه جواب می‌دهد**: مسیرهای `/api/auth/login` و `/api/auth/logout` از چک احراز هویت معاف‌اند (کوکی منقضی/بی‌اعتبار هم پاک می‌شود، نه ۴۰۱) و خروج بلافاصله روی دیسک هم ثبت می‌شود. صفحه‌ی پنل از قبل gzip شده و با `ETAG` پاسخ ۳۰۴ می‌دهد (`h_index`)؛ `Cache-Control` ریشه `no-cache` است تا اعتبارسنجی ETag انجام شود.

`client_ip, is_https, check_password, authed, role_of, _scrypt, viewer_hash, check_viewer_password, revoke_viewer_tokens, viewer_sessions, viewer_allowed, ok, okz, fail, body, middleware, h_index, h_font, h_login, h_logout, h_me, h_events, _admin_view, h_admin_get, h_admin_set, h_admin_revoke, _load_sessions, sessions_flush`

### `src/web_panel/server_stats.py`
منابع سرور

`_rd, _stat_val, mem_stats, _cpu_seconds, cpu_limit_pct, net_totals, _malloc_trim, _malloc_arenas, run_optimize, sys_sampler, sys_view, _gw_view, h_gw_get, h_gw_set, h_system, h_sys_optimize, h_sys_auto`

### `src/web_panel/accounts_api.py`
API اکانت‌ها، تنظیمات و عملیات — `h_status` حداکثر یک بار در ثانیه ساخته و فشرده می‌شود (`_STATUS_GZ`؛ چند تب/موج پینگ از یک بیلد مشترک استفاده می‌کنند) و `ver` هم در payload است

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
- **صندوق پیام (`INBOX` در `clients.py`)**: `_dispatch` آخرین نسخه‌ی هر پیام ورودی را برای هر اکانت نگه می‌دارد (ادیت، ورودی قبلی را جایگزین می‌کند؛ TTL دو دقیقه؛ حداکثر ۳۰ پیام). `inbox_put` / `inbox_scan` / `_mkey` (کلید محتوا: id + متن + لیبل دکمه‌ها — چون ادیت همان id را دارد). `forget_runtime` صندوق را هم خالی می‌کند.
- **`Waiter` صندوق‌آگاه**: هر منتظری علاوه بر ایونتِ زنده، صندوق را هم چک می‌کند (`_from_inbox`؛ فقط پیام‌های بعد از تولدِ منتظر، اسکن افزایشی با سریال، بدون تکرار). پس جوابی که در «فاصله‌ی بین دو انتظار» رسیده، درجا کار جاری را ادامه می‌دهد (`PERF["inbox_saved"]`). گام انتظارِ fut با `INBOX_RESCAN` (۰٫۵ ثانیه) سقف دارد تا اسکن صندوق همیشه تازه بماند.
- **فشار صبور (`press_hard`)**: هر نشانه‌ی حیات بات (هر ادیت پنل، حتی بی‌تغییر) ددلاین سکوت (`timeout`) را جلو می‌اندازد تا سقف مطلق `PRESS_MAX` (۹۰ ثانیه؛ فقط وقتی `stable>0` است) — باتِ کند دنبال می‌شود، باتِ مُرد بعد از `timeout` رها می‌شود (`PERF["press_patient"]`). پارامتر `stable`: بعد از اولین تغییر واقعی، ادیت‌های قدم‌به‌قدم بعدی جذب می‌شوند تا پیام `stable` ثانیه بی‌تغییر بماند = **صفحه‌ی نهایی** برمی‌گردد نه نیمه‌کاره.
- **`wait_stable` (در `text_and_buttons.py`)**: ادیت‌های پیام را دنبال می‌کند تا `quiet` ثانیه سکوت شود (سقف `STABLE_MAX`)؛ نسخه‌ی نهایی را می‌دهد.
- **`garden_wait` رویدادکِش**: با `uid` تا `ready` درست شدن + «جایگیری صفحه» ایونت‌محور منتظر می‌ماند (نه poll کور ۰٫۵ ثانیه‌ای)؛ صفحه‌ای که همین حالا ادیت شده با `wait_stable` جا می‌افتد. `garden_step` هم با `press_hard(stable=0.8)` ادیت‌های دومرحله‌ای را دنبال می‌کند. کاشت/برداشت/فروش/فروشگاه و زندان (`jail.py`) همه `uid` می‌دهند.
- **`_reply_wait` صبورتر**: به‌جای دوباره‌فرستادن، با تأخیر اندازه‌گیری‌شده (`lat_get("panel")`) صبرش را زیاد می‌کند؛ بعد از آخرین تلاش هم یک پنجره‌ی صبورانه‌ی دیگر جوابِ دیر را می‌گیرد (`PERF["late_reply_saved"]`) تا هیچ خرید دوباره‌ای اتفاق نیفتد.


## باغچه‌ی بزرگ، دکمه‌ها و اولویت owner
- دکمه‌ها با **متن** پیدا می‌شوند نه جا: `find_button` (اول برچسب دقیق)، `seed_button` (نام بذر → شماره → جا)، `garden_to_main` با `_back_button`.
- `garden_wait(client, chat, view, ready, seconds, uid, quiet)`: رویدادکش؛ تا کامل شدن صفحه‌ای که ربات مرحله‌ای ادیت می‌کند صبر می‌کند (ادیت‌ها را با `wait_stable` دنبال می‌کند تا صفحه‌ی نهایی خوانده شود، نه صفحه‌ی نیمه‌کاره).
- تعداد خرید: فقط به اندازه‌ی کرت‌های خالی، محدود به موجودی فروشگاه و امتیاز. ترتیب خرید: بذر ۱ تا ۵ (`GARDEN_SEED_PREF`)؛ بعدی وقتی خریده می‌شود که قبلی تمام شده و هنوز کرت خالی است.
- «فقط بذر 200k به بالا» (`g_premium`، هر اکانت جدا، پیش‌فرض خاموش؛ از پروفایل یا صفحه‌ی «باغچه میویی»): فقط قیمت `GARDEN_PREMIUM_OVER` و بالاتر، گرون‌ترین اول (`seed_order`)؛ اگر نبود تا تازه شدن فروشگاه صبر می‌کند. بذرهای موجود همچنان کاشته می‌شوند. عملیات: `gprem-on/off/toggle`.
- `is_owner` (در `text_and_buttons.py`): اکانت owner در صف میو، `xmas_lane`، باغچه، گیفت و اتصال اولیه منتظر نمی‌ماند.
- برداشت (`g_harvest`): اگر فقط یک محصول آماده باشد و دکمه‌ی «برداشت همه» نباشد، دکمه‌ی عددی همان کرت را می‌زند.
- اگر دکمه‌ی «همه کرت» نبود، بزرگ‌ترین دکمه‌ی عددی (`_number_buttons`) زده می‌شود.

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
- برف: `web/js/snow.js` روی یک canvas: سه لایه‌ی دانه‌ی در حال بارش، باد با تندباد. **کلاهک‌های سفید روی کارت‌ها حذف شده‌اند** (روی صفحه‌ی تیره مثل خطا/اشکال دیده می‌شدند و CPU می‌گرفتند: هر کارت در هر فریم اندازه‌گیری می‌شد)؛ دیگر هیچ چیز جمع نمی‌شود. دکمه‌ی دانه‌برف روشن/خاموش می‌کند.
- پرچم‌ها با فونت توکار `MFlags` نمایش داده می‌شوند؛ برای همین CSP در `src/web_panel/auth.py` باید `font-src 'self' data:` داشته باشد.

## نسخه ۱٫۷ — هوشمندسازی، بلاک خودکار و بهینه‌سازی
- **متن‌های قدیمی/عوض‌شده‌ی بات**: تطبیق پنج‌لایه‌ی دکمه‌ها + مترادف‌ها + یکسان‌سازی حروف عربی + کش `squash` (بخش `src/telegram/text_and_buttons.py`) — اگر بات برچسب‌ها یا جمله‌ها را تغییر بدهد ربات بدون تغییر کد به کار ادامه می‌دهد؛ شمارنده و لاگ برای دیدن اینکه کجا با متن جدید کار شد.
- **بلاک خودکار** (`send_fix` + `auto_unblock_bots` در `clients.py`): اگر اکانت و باتِ بازی یکدیگر را بلاک کنند، از بلاک در می‌آیند — هم پیش‌گیرانه در شروع برنامه، هم واکنشی روی خطای ارسال؛ هیچ UIی در پنل ندارد.
- **نشست پنل بعد از ری‌استارت**: توکن‌ها روی دیسک؛ تب‌های باز دیگر صفحه‌ی ورود نمی‌بینند.
- **رفرش خودکار ظاهر**: نسخه‌ی بیلد در SSE/`me`/`login`/`status`؛ تبِ باز بعد از ری‌استارت با ظاهر جدید خودش رفرش می‌شود.
- **خروج درست شد**: با کوکی مرده هم ۲۰۰ می‌دهد و پاک می‌شود؛ حذف کوکی با همان صفات set شده؛ حذف روی دیسک بلافاصله ثبت می‌شود.
- **سرعت**: صفحه‌ی پنل از قبل gzip و با ETag/304؛ `/api/status` حداکثر یک ساخت در ثانیه؛ کش `squash`/`keepsp` برای حلقه‌های داغ تلگرام؛ حذف کلاهک برف (CPU مرورگر).
- **ری‌استارت فوری (خاموش/روشن)**: استریم‌های SSE با سیگنال توقف بسته می‌شوند (`RT.stop_evt` داخل `h_events`)، `shutdown_timeout` وب‌سرور ۳ ثانیه است و دیسکانکت اکانت‌ها با سقف زمانی — خاموشی زیر ۱ ثانیه (قبل از این با تبِ باز ~۶۰ ثانیه معلق می‌ماند و پورت آزاد نمی‌شد؛ نتیجه‌اش «پنل کامل خرابه» بعد از هر ری‌استارت بود). `TCPSite` هم روی خطای bind تا ~۴ ثانیه دوباره تلاش می‌کند تا ری‌استارت پشت‌سرهم هرگز port-in-use ندهد.
- **هرگز روی استارت نمی‌میرد**: `DATA_DIR` غیرقابل‌نوشتن (مثل `/data` با کاربر غیر root) به‌جای کرش، خودکار به `data/` کنار برنامه می‌رود؛ اگر `ADMIN_PASSWORD` تنظیم نشده باشد یک رمز قوی ساخته و در `.env` و `data/PANEL_PASSWORD.txt` ذخیره و در کنسول چاپ می‌شود — اولین اجرا بدون هیچ تنظیمی کار می‌کند.
- `/api/status` الان به `Accept-Encoding` احترام می‌گذارد (کلاینت بدون gzip جیسون خام می‌گیرد) و `Vary: Accept-Encoding` می‌فرستد.

## آیکون‌ها
- آیکون‌های ادمین، COREs، منابع سرور، لاگ و بکاپ با کلاس‌های `mi-guard`, `mi-pins`, `mi-chip`, `mi-trend`, `mi-line`, `mi-disc` (انتهای `web/style.css`) متحرک‌اند.
- اندازه‌ها در بلوک `bigger icons` انتهای `web/style.css`؛ پررنگی لایه‌ی کم‌رنگ آیکون‌ها با `opacity` داخل `<symbol>`ها در `web/index.html`.

## فشردن دکمه‌ها و تطبیق متن
- **همه‌ی دکمه‌ها پشت سر هم زده می‌شوند** (هر `CLICK_EVERY` = ۰٫۵ ثانیه، تا `CLICK_INFLIGHT` = ۱۰ کلیک بی‌جواب؛ کلیک تازه جای قدیمی‌ترین را می‌گیرد) تا بات نتیجه بدهد؛ خرید و تأیید هم همین‌طور (`press_buy`، `press_hard(until=…)`). مصرف یا خرید اضافه پذیرفته شده است. تنها توقف: FloodWait تلگرام.
- `squash`/`keepsp` حرف‌های «آ أ» را «ا» و «ئ» را «ی» می‌کنند؛ پس هر متنی که با خروجی آن‌ها مقایسه می‌شود باید همین‌طور نوشته شود (`مطمین`، `ابنبات`، `اماده`).
- **میو پوینت «همین الان»** (`points_now`، `points_kick`): هر اکانت واجد شرایط درجا سراغ فروشگاه میو پوینت می‌رود؛ طعمه و آبنبات قبلش چک نمی‌شوند.
- **باغچه** (`press_to`): هر دکمه تا رسیدن خود نتیجه (رسید، صفحه‌ی خرید) پشت سر هم زده می‌شود، نه فقط تا اولین تغییر صفحه.
- **مغز فروشگاه** (`src/game/shop_brain.py`): یک بازدید برای طعمه، آبنبات و میو پوینت («پیشی خیابونی» هیچ‌وقت خریده نمی‌شود). «مونده» از خود صفحه‌ی فروشگاه خوانده می‌شود؛ هر مورد نخریده خریده می‌شود، با دکمه‌ی برگشت به فروشگاه برمی‌گردد و در آخر تا «شارژ دوباره» (`shop_at`) صبر می‌کند. `bait_job` / `candy_job` / `points_job` دیگر در حلقه صدا زده نمی‌شوند.
- باغچه: «برداشت همه» و «فروش همه» فقط با دکمه‌ای تطبیق داده می‌شوند که هر دو کلمه را دارد (`all_button`)؛ برای این دو مترادف و تطبیق تقریبی استفاده نشود.

## بهینه‌سازی (`server_stats.py`)
`run_optimize`: کش‌ها، پیام‌های قدیمی `INBOX`، ردیف تکراری entityهای تله‌تون، لاگ پنل، `gc.freeze` و `malloc_trim`. خودکار: یک بار ۱۵۰ ثانیه بعد از شروع (`boot`) و هر ۱۰ دقیقه دور سبک (`idle`). `_gc_tune` آستانه‌ی GC و malloc را تنظیم می‌کند. `uvloop` در `requirements.txt` (غیر ویندوز).

### `src/web_panel/cluster.py` (نودها و بکاپ کامل)
صفحه‌ی `/nodes`. یک پنل اصلی + نودهای خالی؛ فقط اصلی به نودها وصل می‌شود (`/api/node/sync`، هدر `X-Node-Key`). هر اکانت فقط روی یک سرور وصل است (`data/cluster.json`, `cluster_allows`). نود بدون همگام‌سازی ۶۰ث همه را قطع می‌کند؛ اصلی بعد از ۱۸۰ث پس می‌گیرد. تیم سرقت با هم می‌ماند. عملیات دسته‌جمعی پنل (انتقال، گیفت، رتبه، گروه‌ها) هنوز فقط اکانت‌های سرور اصلی را می‌بیند.
بکاپ خودکار: هر ۶ ساعت `data/backups/data-*.zip` (۱۴ تای آخر). بازیابی: همه‌ی سرورها خاموش، محتوای zip داخل پوشه‌ی `data`، روشن.

## آدرس سرور و دیپلوی (Doprax و مشابه)
- `PUBLIC_ADDR` پیش‌فرض ندارد؛ فقط اگر تنظیم شود در لاگ چاپ می‌شود.
- متغیرها: `HOST=0.0.0.0`، `PORT=8080` (همان پورت سرویس)، `TRUST_PROXY=true` (IP واقعی کاربر و کوکی HTTPS).

## مدیریت هوشمند رم
- `MEM_GATE` (در `web_panel/server_stats.py`) تعداد اکانت‌های هم‌زمانِ کارهای سنگین (گیفت باکس و اسکن گروه) را با مصرف رم تنظیم می‌کند: زیر ۶۵٪ تا ۵۰، زیر ۷۵٪ تا ۱۲، زیر ۸۵٪ تا ۴، بالاتر ۱.
- `MEM_LIMIT_MB`: رم سرویس به مگابایت (وقتی هاست محدودیت را نشان نمی‌دهد).
