/* ---------- i18n: Persian (fa, RTL) / English (en, LTR) ----------
   - t(key) -> translated string · tf(key, {x:1}) -> {x} placeholders replaced
   - static HTML marks translatable nodes:  data-i = textContent · data-ih = innerHTML
     data-ip = placeholder · data-ia = aria-label · data-it = title
   - the choice is stored in localStorage «meowie_lang»; <html lang/dir> flips too,
     the CSS is written with logical properties so one attribute turns the whole panel */
'use strict';
const I18N = {
fa: {
  /* shell */
  nav_sec_main:'مدیریت', nav_sec_auto:'اتوماسیون', nav_sec_gifts:'گیفت‌ها', nav_sec_tools:'ابزارها', nav_sec_system:'سیستم', vw_gifts:'گیفت‌ها',
  nav_accounts:'اکانت‌ها', nav_transfer:'انتقال پوینت', nav_fish:'ماهی', nav_meow:'میو', nav_ggroups:'گروه‌های باغچه', nav_tree:'درخت گروه',
  nav_gift:'گیفت', nav_collection:'کالکشن', nav_admin:'ادمین', nav_cores:'COREs', nav_system:'منابع سرور', nav_logs:'لاگ زنده',
  nav_backup:'بکاپ و سشن', nav_settings:'تنظیمات', nav_more:'بیشتر',
  connected:'متصل', conn_lost:'ارتباط قطع است', lang_tip:'زبان / Language', snow_tip:'افکت برف', theme_tip:'تغییر تم', out_tip:'خروج',
  search_tip:'جستجوی سریع (Ctrl+K)',
  login_sub:'برای ورود، پسورد ادمین را وارد کن.', login_pw_ph:'پسورد ادمین', login_eye:'نمایش / پنهان کردن پسورد', login_btn:'ورود',
  pal_ph:'برو به صفحه یا اکانت…  (نام، آیدی، شماره)', pal_page:'صفحه', pal_acc:'اکانت', pal_empty:'چیزی پیدا نشد',
  pal_key_sel:'انتخاب', pal_key_open:'باز کردن', pal_key_close:'بستن',
  /* common */
  saved:'ذخیره شد', done_msg:'انجام شد', api_err:'خطا', no_accounts:'اکانتی وجود ندارد', ready:'آماده', in_queue:'در نوبت',
  retry_pre:'خطا، دوباره ', stopped:'متوقف', offline_short:'آفلاین', off_switch:'خاموش', waiting_level:'در انتظار سطح', running_ellipsis:'در حال اجرا…',
  online:'آنلاین', reconnecting:'اتصال مجدد…', offline_long:'آفلاین (سشن لود نشد)', nosession:'سشن حذف شده',
  locked_level:'قفل تا سطح ', running_now:'در حال اجرا', stopped_pill:'متوقف', maybe_country:'(احتمالی)',
  gfull_title:'جای گیفت‌ها پر است', all_accounts:'همه‌ی اکانت‌ها',
  copy_fail:'کپی ممکن نشد', copied_generic:'کپی شد',
  /* accounts */
  pg_accounts:'اکانت‌ها', accounts_sub:'مدیریت و وضعیت لحظه‌ای همه‌ی اکانت‌ها', acc_bulk:'عملیات گروهی', acc_add:'افزودن اکانت',
  f_all:'همه', f_run:'در حال اجرا', f_stop:'متوقف', f_bad:'نیازمند توجه',
  sort_default:'مرتب‌سازی: پیش‌فرض', sort_name:'مرتب‌سازی: نام', sort_status:'مرتب‌سازی: وضعیت',
  search_ph:'جستجو: نام، آیدی یا گروه…   ( / )',
  empty_none_t:'هنوز اکانتی اضافه نشده', empty_none_p:'با شماره تلفن، QR یا فایل سشن، اولین اکانت را اضافه کن.',
  empty_filt_t:'نتیجه‌ای پیدا نشد', empty_filt_p:'فیلتر یا عبارت جستجو را تغییر بده.',
  st_total:'کل اکانت‌ها', st_online:'آنلاین', st_running:'در حال اجرا', st_attention:'نیازمند توجه',
  acc_sub_line:'{on} آنلاین از {total} اکانت · {run} در حال اجرا',
  bulk_start:'شروع همه', bulk_stop:'توقف همه', bulk_garden_off:'خاموش کردن باغچه‌ی همه', bulk_garden_on:'روشن کردن باغچه‌ی همه', bulk_group:'گروه و جوین برای همه…',
  bulk_lbl_start:'شروع', bulk_lbl_stop:'توقف', bulk_lbl_garden:'باغچه',
  bulk_done:'{lbl}: {ok} موفق، {bad} خطا', bulk_done_all:'{lbl}: {total} اکانت',
  stop_all_title:'توقف همه‌ی اکانت‌ها؟', stop_all_text:'کار همه‌ی اکانت‌های در حال اجرا متوقف می‌شود.', stop_all_yes:'بله، متوقف کن', cancel:'انصراف',
  del_title:'حذف «{name}»؟', del_text:'قبل از حذف می‌توانی از سشن بکاپ بگیری (منوی ⋯ › دانلود سشن).',
  del_term:'حذف و خروج کامل از تلگرام (Log out)', del_keep:'فقط حذف از پنل (سشن در تلگرام بماند)',
  chat_of:'گروه — {name}', chat_required:'گروه را وارد کن', chat_ok:'گروه تنظیم شد: {title}',
  /* pages: titles + subtitles */
  pg_cores:'COREs', cores_sub:'وضعیت لحظه‌ای هسته‌ها و اتصالشان',
  cx_checking:'در حال بررسی', cx_st_ok:'سالم', cx_st_warn:'نیاز به توجه', cx_st_off:'قطع',
  cx_wait_title:'در حال دریافت وضعیت', cx_dead_title:'ارتباط با سرور برقرار نیست', cx_dead_sub:'اعداد زیر آخرین وضعیت دریافت‌شده‌اند',
  cx_bad_title:'بررسی لازم است: {list}', cx_ok_title:'همه‌ی هسته‌ها سالم‌اند', cx_updated:'آخرین به‌روزرسانی: {time}',
  cx_flow:'مسیر داده‌ها', cx_wire_clicks:'کلیک‌ها', cx_wire_acc:'رویداد اکانت', cx_wire_sys:'رویداد سیستم',
  cx_core_comm:'هسته‌ی ارتباط', cx_core_manage:'هسته‌ی مدیریت', cx_core_log:'هسته‌ی لاگ', cx_version:'نسخه {v}',
  cx_clicks_held:'کلیک نگه‌داشته‌شده', cx_tasks:'کارهای فعال', cx_gardens:'باغچه در حال کار', cx_restarts:'راه‌اندازی دوباره', cx_recent_lines:'خط‌های اخیر', cx_errors:'خطا', list_sep:'، ', cx_short_comm:'ارتباط', cx_short_manage:'مدیریت', cx_short_log:'لاگ',
  cx_comm_label:'آنلاین', cx_online_of:'{on} از {total}',
  pg_transfer:'انتقال میوپوینت',
  transfer_sub:'اکانت owner به اکانت‌های دیگر پوینت می‌فرستد (جدا جدا یا با توزیع هوشمند)، یا برعکس: اکانت‌ها پوینت اضافه‌شان را به owner می‌فرستند؛ هر انتقال تأیید بات می‌گیرد.',
  tr_setup:'تنظیم انتقال', tr_setup_desc:'owner باید یکی از اکانت‌های پنل و آنلاین باشد.',
  tr_owner_l:'آیدی عددی owner (فرستنده)', tr_owner_l_recv:'آیدی عددی owner (گیرنده)',
  tr_mode_l:'روش انتقال', tr_mode_each:'owner به همه می‌فرستد (جدا جدا)', tr_mode_smart:'توزیع هوشمند (owner ← چند اکانت ← بقیه)',
  tr_mode_topup:'تکمیل موجودی (فقط زیر حداقل، دونه‌دونه)', tr_mode_collect:'جمع‌آوری به owner (اکانت‌ها ← owner)',
  tr_amt_each:'مبلغ برای هر اکانت (مثل 100k یا 1m)', tr_amt_smart:'مبلغ نهایی هر اکانت (مثل 50k)',
  tr_amt_topup:'حداقل موجودی هر اکانت (مثل 50k)', tr_amt_collect:'مبلغی که برای هر اکانت می‌ماند (مثل 100k)',
  tr_times_l:'تعداد انتقال به هر اکانت', tr_par_l:'چند اکانت هم‌زمان بفرستند', tr_budget_l:'کل مبلغ قابل پخش بین آن‌ها (اختیاری)',
  tr_budget_ph:'خالی = همه تا حداقل پر شوند · یا مثلاً 500k',
  tr_how:'این روش چطور کار می‌کند؟', tr_go:'شروع انتقال', tr_cancel:'لغو', tr_progress:'پیشرفت',
  tr_desc_idle:'هنوز انتقالی شروع نشده.', tr_plan:'برنامه‌ی ارسال', tr_plan_ph:'با «شروع انتقال» وضعیت هر اکانت اینجا نمایش داده می‌شود.',
  tr_hint_each:'اگر بات بگوید «باید N ثانیه صبر کنی»، owner به اندازه‌ی N+1 ثانیه صبر می‌کند و همان انتقال را دوباره می‌فرستد.',
  tr_hint_smart:'فقط بگو هر اکانت در پایان چقدر داشته باشد. مجموع (مبلغ × تعداد اکانت‌ها) را owner با انتقال‌های بزرگ (حداکثر 500k) به چند اکانت می‌دهد و آن‌ها هم‌زمان بین بقیه پخش می‌کنند؛ برنامه‌ی ارسال خودکار طوری چیده می‌شود که سریع‌ترین زمان ممکن باشد. اگر اکانتی خطا بدهد، فرستنده خودش سهم آن گروه را مستقیم می‌فرستد. owner باید موجودی کل را داشته باشد.',
  tr_hint_top:'حداقل موجودی را بگو؛ فقط اکانت‌هایی که موجودی‌شان کمتر از آن است پول می‌گیرند، یکی‌یکی (به محض تمام شدن اولی، نوبت بعدی). اگر «کل مبلغ قابل پخش» بدهی، همان مبلغ بین آن‌ها پخش می‌شود (کم‌پول‌ترها اول بالا می‌آیند)؛ خالی باشد، هر کس تا حداقل پر می‌شود. موجودی هر اکانت از آخرین «میو» یا فروشگاه بذر خوانده می‌شود. انتقال‌های ناموفق در حافظه می‌مانند و آخر کار دوباره تلاش می‌شوند.',
  tr_hint_collect:'owner همان گیرنده است. «مبلغ ماندنی» را بگو (مثلاً 100k)؛ هر اکانتی که موجودی‌اش بیشتر از آن است، مازادش را داخل گروه باغچه‌ی خودش به owner می‌فرستد (اگر گروه باغچه ندارد، داخل گروه اصلی). مبلغ‌های بزرگ در انتقال‌های حداکثر 500k تکه می‌شوند و چند اکانت هم‌زمان کار می‌کنند. موجودی هر اکانت از آخرین «میو» یا فروشگاه بذر خوانده می‌شود؛ اکانتی که موجودی‌اش هنوز خوانده نشده رد می‌شود. انتقال‌های ناموفق در حافظه می‌مانند و آخر کار فقط مقدارِ مانده دوباره فرستاده می‌شود.',
  tr_st_queued:'در صف', tr_st_running:'در حال ارسال', tr_st_waiting:'صبر', tr_st_done:'دریافت شد', tr_st_error:'خطا', tr_st_skipped:'رد شد',
  tr_retry_of:'تلاش مجدد {a}/{b}', tr_head_each:'در حال انجام · مبلغ {amt} برای هر اکانت',
  tr_head_smart:'توزیع هوشمند · هر اکانت {amt} · مجموع {total} · حدود {eta}', tr_head_top:'تکمیل موجودی · حداقل {thr}{budget} · مجموع {total}',
  tr_head_collect:'جمع‌آوری به owner · برای هر اکانت {keep} می‌ماند · {c} از {total} رسید', tr_budget_part:' · سقف پخش ',
  tr_done_cancel:'انتقال لغو شد.', tr_done_fatal:'متوقف شد: {msg}', tr_done_collect:'جمع‌آوری تمام شد · {n} به owner رسید.', tr_done:'انتقال تمام شد.',
  tr_c_total:'{n} اکانت', tr_c_ok:'{n} دریافت شد', tr_c_err:'{n} خطا', tr_c_skip:'{n} رد شد', tr_c_left:'{n} در انتظار',
  tr_leftover:'⚠️ {amount} هنوز در «{name}» مانده و پخش نشد', tr_mem_done:'❌ ناموفق بعد از تلاش مجدد: ', tr_mem_wait:'🧠 در حافظه (آخر کار دوباره تلاش می‌شود): ',
  min:' دقیقه', sec:' ثانیه',
  pg_tree:'درخت گروه', tree_sub:'اکانت‌هایی که ۳ خرید گیفت باکسشان تمام شده، با دونه برف آبنبات عصایی می‌خرند و همان لحظه به درخت گروه اصلی اهدا می‌کنند.',
  tree_card:'خرید و اهدای خودکار', tree_on:'فعال باشد', tree_now:'همین الان برای همه', tree_hint:'فقط اکانت‌های «شروع‌شده» کار می‌کنند. زمان خرید بعدی = تایمر «شارژ دوباره»‌ی فروشگاه + ۲ ثانیه.',
  tree_t_eligible:'اکانت‌های واجد شرایط', tree_t_candy:'آبنبات خریده‌شده', tree_t_spent:'برف خرج‌شده', tree_t_donated:'آبنبات اهداشده', tree_t_of:'{a} از {b}',
  tree_row:'برف {snow} · مانده {left} از {max} · خریده {bought} · اهدا {donated} · سطح درخت {level}',
  tree_none:'هنوز اکانتی ۳ خرید گیفتش را تمام نکرده.',
  candy_queued:'{n} اکانت در صف خرید', candy_none:'اکانت شروع‌شده‌ای نیست',
  pg_gift:'گیفت', gift_sub:'گرفتن گیفت باکس و چک کردن پیوی ربات‌ها. گیفت‌های گرفته‌شده در «کالکشن» دیده می‌شوند.',
  gift_action:'گرفتن گیفت باکس میویی', gift_help_t:'مراحل گرفتن گیفت',
  gift_help:'هر اکانت: استارت ربات ← «کریسمس میویی» در گروه باغچه (یا گروه اصلی) ← فروشگاه ← گیفت باکس کریسمس ← خرید 1 ← «بازش کن» در پیوی. اگر توکن نداشته باشد، اول درهای بازشده‌ی تقویم را می‌گیرد.',
  gift_acc_l:'اکانت', gift_force:'برف را دوباره از بات بخوان (برف ذخیره‌شده را نادیده بگیر)', gift_full:'چک پیوی: کل تاریخچه را دوباره بخوان (کندتر)',
  gift_go:'گرفتن گیفت باکس', gift_check:'چک کردن پیوی میویی', gift_cap_reset:'پاک کردن سقف خرید',
  gift_cap:'{n} اکانت به سقف خرید رسیده‌اند و دیگر چک نمی‌شوند.', gift_all_online:'همه‌ی اکانت‌های آنلاین',
  gb_st_queued:'در صف', gb_st_run:'در حال انجام…', gb_st_done:'گرفته شد', gb_st_skip:'رد شد', gb_st_error:'خطا',
  pg_collection:'کالکشن', collection_sub:'گیفت باکس میویی: روی عنوان هر باکس بزن تا گیفت‌هایی که از آن گرفته شده را ببینی.',
  viewer_title:'گیفت‌ها', viewer_sub:'لیدربرد ارزش گیفت‌ها و گیفت باکس میویی (فقط مشاهده). روی هر گیفت بزن تا ببینی.',
  col_lead:'لیدربرد ارزش گیفت‌ها', col_sum:'{n} گیفت · مجموع ارزش {sum} · از با‌ارزش‌ترین تا کم‌ارزش‌ترین',
  col_t_count:'تعداد گیفت‌ها', col_t_value:'مجموع ارزش', col_t_best:'باارزش‌ترین', col_t_owners:'اکانت‌های دارای گیفت',
  col_box_card:'گیفت باکس میویی', col_none:'هنوز گیفتی گرفته نشده.', col_mine_total:'تو {mine} تا · در کل {total} تا',
  gift_value:'ارزش: ', close:'بستن',
  gb_start:'شروع شد', gb_check_start:'چک پیوی ربات‌ها شروع شد',
  capreset_title:'پاک کردن سقف خرید {who}؟', capreset_text:'تا بررسی دوباره‌ی فروشگاه از لیست «درخت گروه» بیرون می‌روند. فقط وقتی سقف واقعاً تازه شده (مثلاً رویداد جدید) این کار را بکن.',
  capreset_yes:'بله، پاک کن', capreset_done:'{n} اکانت پاک شد', capreset_all:'همه‌ی اکانت‌ها',
  gb_cancel_ok:'لغو شد', cancelled:'لغو شد',
  pg_admin:'ادمین', admin_sub:'یک کاربر فقط‌مشاهده: فقط «لیدربرد ارزش گیفت‌ها» و «گیفت باکس میویی» را می‌بیند. به هیچ بخش دیگری دسترسی ندارد.',
  admin_access:'دسترسی ادمین',
  admin_desc:'ادمین از همین صفحه‌ی ورود پنل وارد می‌شود و فقط رمز خودش را می‌زند. هیچ دکمه‌ی اجرایی (گرفتن گیفت باکس، انتقال، تنظیمات، لاگ، بکاپ، سشن‌ها) ندارد و سرور هم درخواست‌های غیرمجاز را رد می‌کند.',
  admin_on:'ادمین فعال باشد', admin_pw_l:'رمز جدید ادمین (حداقل ۸ کاراکتر؛ خالی = بدون تغییر)', admin_save:'ذخیره', admin_gen:'ساخت رمز تصادفی', admin_copy:'کپی رمز',
  admin_kick:'بستن همه‌ی نشست‌های ادمین', admin_kick_ok:'نشست‌های ادمین بسته شد',
  admin_has_pw:'رمز ادمین ثبت شده است.', admin_no_pw:'هنوز رمزی برای ادمین ثبت نشده.',
  admin_state:'وضعیت: {st}', admin_sess:'نشست باز: {n}', admin_last:'آخرین ورود: {when}',
  admin_en:'فعال', admin_dis:'غیرفعال',
  pw_gen_ok:'رمز ساخته و کپی شد؛ برای اعمال «ذخیره» را بزن', pw_gen_nocopy:'رمز ساخته شد؛ برای اعمال «ذخیره» را بزن (کپی خودکار ممکن نشد)',
  pw_none:'رمزی برای کپی نیست', pw_copy_ctrl:'کپی ممکن نشد؛ متن انتخاب شد، Ctrl+C بزن',
  pg_system:'منابع سرور', system_sub:'مصرف لحظه‌ای CPU، رم و شبکه‌ی همین پنل؛ هر ۲ ثانیه تازه می‌شود (فقط وقتی این صفحه باز است).',
  sys_cpu:'مصرف CPU', sys_mem:'مصرف رم', sys_net:'دریافتی / ارسالی',
  sys_cpu_lim:'سقف CPU سرور: {lim}٪ یک هسته', sys_cpu_free:'بدون سقف CPU',
  sys_mem_lim:'از سقف رم', sys_mem_all:'از رم کل سیستم (سقفی تنظیم نشده)', sys_panel_proc:'پروسه‌ی پنل: {v}', sys_net_from:'(از شروع کانتینر)',
  opt_card:'بهینه‌سازی رم',
  opt_desc:'آبجکت‌های بی‌مصرف پایتون پاک می‌شود، تاریخچه‌ی لاگ پنل کوتاه می‌شود و حافظه‌ی آزاد به سیستم‌عامل برمی‌گردد. به اکانت‌ها، سشن‌ها و کارها دست نمی‌زند و کار را قطع نمی‌کند.',
  opt_btn:'بهینه‌سازی رم', opt_auto:'وقتی رم سرور از این درصد بالاتر رفت خودکار بهینه شود', opt_pct_l:'درصد (۵۰ تا ۹۵)', opt_save:'ذخیره',
  opt_last:'آخرین بهینه‌سازی ({why}): پروسه {before} ← {after} · {objects} آبجکت · {ms}', opt_auto_why:'خودکار', opt_manual_why:'دستی', opt_never:'هنوز بهینه‌سازی انجام نشده.',
  opt_freed:'{v} رم آزاد شد', opt_nothing:'انجام شد؛ چیزی برای آزادسازی نبود',
  sys_t_lag:'تأخیر حلقه‌ی برنامه', sys_t_workers:'اکانت آنلاین / کارگر', sys_t_tasks:'تسک‌های فعال', sys_t_threads:'ترد / فایل باز',
  sys_t_botlat:'سرعت جواب بات', sys_t_retype:'تایپ تکراری / کل', sys_t_gbskip:'گیفت باکس: رد بدون پیام (برف / سقف)', sys_t_uptime:'آپتایم پنل',
  up_d:'روز', up_h:'ساعت', up_m:'دقیقه', up_and:' و ',
  health_lag:'حلقه‌ی برنامه کند است ({ms} ms)', health_mem:'رم نزدیک سقف است — «بهینه‌سازی رم» را بزن یا بهینه‌سازی خودکار را روشن کن',
  health_cpu:'CPU روی سقف است — سقف هاستینگ را بالا ببر یا بار را کم کن',
  health_ok:'وضعیت خوب است — {cpu} CPU{cpulim} · {mem} رم · تأخیر {lag}', health_ok_lim:' از سقف {lim}',
  pg_ggroups:'گروه‌های باغچه', gg_sub:'برای هر اکانت یک گروه باغچه ساخته و ربات‌ها ادمین می‌شوند.',
  gw_card:'محل فعالیت باغچه‌ی میویی',
  gw_desc:'باغچه کجا کار کند؟ «گروه باغچه‌ی خود اکانت»: هر اکانت در گروه خودش و همه هم‌زمان. «گروه اصلی»: همه در گروه اصلی تنظیمات، هم‌زمان و هر کدام سر وقت خودش. این مقدار پیش‌فرض همه است و برای هر اکانت هم می‌توان جدا تعیین کرد.',
  gw_own:'گروه باغچه‌ی خود اکانت', gw_main:'گروه اصلی', gw_name_own:'گروه خود اکانت', gw_name_main:'گروه اصلی',
  gw_per_acc:'تنظیم جداگانه برای هر اکانت', gw_bulk_l:'همه‌ی اکانت‌ها را بگذار روی', gw_bulk_def:'پیش‌فرض بالا', gw_apply:'اعمال روی همه',
  gg_build:'ساخت و راه‌اندازی', gg_links:'گروه‌ها و لینک‌ها', gg_help1_t:'راهنمای ساخت گروه‌ها',
  gg_help1:'اکانت‌هایی که می‌توانند گروه بسازند (اول owner) همه‌ی گروه‌ها را هم‌زمان می‌سازند؛ اکانتی که نتواند (محدودیت/اسپم/سقف گروه) گروهش را اکانت دیگری می‌سازد و با لینک جوین می‌شود. سازنده‌ی هر گروه ربات‌ها را اضافه و با تگ MEOWIE 1، MEOWIE 2، … ادمین می‌کند. اجرای دوباره فقط گروه‌های ناقص یا ناموجود را کامل می‌کند. ترتیب کار: اول همه‌ی گروه‌ها ساخته می‌شوند، بعد «جوین همگانی» انجام می‌شود و فقط بعد از آن ربات‌ها اضافه و ادمین می‌شوند. جوین همگانی: همه‌ی اکانت‌ها هم‌زمان (و داخل هر اکانت چند جوین کنترل‌شده با مکث تصادفی) با لینک دعوت عضو همه‌ی گروه‌ها می‌شوند؛ عضویت فقط حضور است و هیچ پیامی در گروه‌های دیگران ارسال نمی‌شود. FloodWait کوتاه صبر می‌شود، فلود بلند در حافظه می‌ماند و بعد از پایان فلود ادامه پیدا می‌کند، جوین‌های ناموفق ۳ دور تکرار می‌شوند و خطای دائمی (لینک منقضی، بن) با دلیل گزارش می‌شود. «تکمیل جوین‌ها» فقط جوین‌های باقی‌مانده را دوباره اجرا می‌کند (بعد از ری‌استارت هم ادامه می‌دهد).',
  gg_help2_t:'گروه‌ها چطور استفاده می‌شوند؟',
  gg_help2:'برای هر اکانت یک گروه «یوزرنیم | GARDEN» ساخته می‌شود و ربات‌ها ادمین می‌شوند. همه‌ی اکانت‌ها در همه‌ی گروه‌ها عضو می‌شوند ولی هر کدام فقط در گروه خودش پیام می‌دهد؛ باغچه‌ی همه هم‌زمان انجام می‌شود. «میو» و «کریسمس میویی» فقط در گروه اصلی تنظیمات اجرا می‌شوند.',
  gg_go:'ساخت گروه‌ها', gg_joins:'تکمیل جوین‌ها', gg_fix:'رفع مشکل گروه‌ها', gg_copy:'کپی لینک‌ها',
  gg_par_l:'اکانت هم‌زمان در هر گروه', gg_acc_l:'گروه هم‌زمان برای هر اکانت', gg_cr_l:'ساخت هم‌زمان هر سازنده', gg_min_l:'حداقل عضو برای افزودن ربات',
  gg_idle:'هنوز اجرا نشده.', gg_no_links:'هنوز لینکی نیست', gg_links_copied:'لینک‌ها کپی شد',
  gg_phase_join:'جوین همگانی', gg_phase_bots:'شمارش اعضا و افزودن ربات‌ها', gg_phase_links:'بررسی لینک‌ها', gg_phase_scan:'پیدا کردن گروه‌های موجود', gg_phase_create:'ساخت گروه‌ها',
  gg_done:'تمام شد · {s} ثانیه', gg_running:'در حال انجام ({phase}) · {s} ثانیه',
  gg_c_total:'{n} اکانت', gg_c_ok:'{n} آماده', gg_c_small:'{n} گروه زیر حداقل عضو (بدون ربات)', gg_c_partial:'{n} جوین ناقص',
  gg_c_err:'{n} خطا', gg_c_skip:'{n} رد شد', gg_c_left:'{n} در انتظار', gg_joins_of:'جوین {a} از {b}', gg_c_inc:'{n} اکانت ناقص', gg_c_jfail:'{n} جوین ناموفق',
  gg_bad_line:'⚠️ «{name}» نتوانست گروه بسازد ({msg}) - گروهش را اکانت دیگری ساخت',
  gg_st_queued:'در صف', gg_st_running:'در حال ساخت', gg_st_done:'آماده', gg_st_partial:'جوین ناقص', gg_st_small:'کمتر از حداقل عضو', gg_st_error:'خطا', gg_st_skipped:'رد شد',
  gg_members:'{n} عضو', gg_join_prog:'عضو {a}/{b}', gg_retry:'(دوباره تلاش می‌شود)', gg_garden_off_s:'(باغچه خاموش)',
  gg_flood:'⏳ FloodWait · {kind} · {left} · بعد از پایان خودکار ادامه پیدا می‌کند', gg_flood_left:'باقی‌مانده ', gg_flood_done:'تمام شد، در حال ادامه',
  gg_none:'اکانتی نیست.', joins_all_done:'همه‌ی جوین‌ها کامل است',
  gw_counts:'اکانت‌های روشن: {own} در گروه خودشان · {main} در گروه اصلی{wait}', gw_counts_wait:' · {n} آماده نیست (گروه ناقص)',
  gw_default:'پیش‌فرض ({v})', gw_saved:'محل باغچه ذخیره شد', gw_same:'بدون تغییر',
  pg_fish:'ماهی', fish_sub:'ماهیگیری خودکار با تایمر بات', pg_meow:'میو', meow_sub:'میو میو خودکار و زمان نوبت بعدی',
  auto_enabled_all:' فعال برای همه', auto_save:'ذخیره', auto_count:'تعداد: ', auto_on:'روشن', auto_now:'همین الان', auto_none:'هنوز اکانتی اضافه نشده.',
  fish_text_l:'متن دستور', fish_after_l:'فاصله بعد از جواب بات (ثانیه)', fish_extra_l:'تأخیر بعد از پایان تایمر (ثانیه)', fish_retry_l:'تلاش دوباره اگر جواب نداد (ثانیه)',
  fish_where_l:'کجا بنویسد', fish_where_main:'گروه اصلی', fish_where_auto:'گروه باغچه، اگر نبود گروه اصلی', fish_where_own:'فقط گروه باغچه',
  fish_catch_l:'وقتی ماهی گرفت', fish_catch_none:'دکمه‌ای نزن', fish_catch_sell:'فروش ماهی', fish_catch_feed:'بده پیشی بخوره', fish_catch_fridge:'بندازش تو یخچال',
  fish_bait_l:'وقتی ماهی‌ها خوابن «استفاده از کرم BAIT» را بزند و بعد از عوض شدن پیام دوباره ماهی بفرستد (حتی برای «ماهی» که خودت دستی بنویسی)',
  bait_buy_l:'بعد از هر شارژ فروشگاه کریسمس، با دونه برف ۱۰ طعمه بخر (فقط وقتی گزینه‌ی کرم BAIT روشن است)',
  pg_logs:'لاگ زنده', logs_sub:'رویدادهای همه‌ی اکانت‌ها، لحظه‌ای', logs_auto:'اسکرول خودکار', logs_copy:'کپی', logs_clear:'پاک کردن', logs_copied:'لاگ کپی شد',
  pg_backup:'بکاپ و سشن', backup_sub:'خروجی گرفتن از اکانت‌ها یا وارد کردن اکانت از فایل و متن سشن',
  bk_card:'بکاپ‌گیری', bk_desc:'یک فرمت انتخاب کن و فایل را دانلود کن.',
  bk_warn:'فایل بکاپ <b>دسترسی کامل به اکانت‌ها</b> می‌دهد. جای امن نگه دار و برای کسی نفرست.',
  bk_fmt_full:'بکاپ کامل پنل (ZIP)', bk_fmt_full_s:'سشن‌ها + تنظیمات اکانت‌ها + تنظیمات سراسری', bk_tag_rec:'پیشنهادی',
  bk_fmt_tel:'Telethon String (TXT)', bk_fmt_tel_s:'هر خط یک سشن', bk_fmt_pyr:'Pyrogram String (TXT)', bk_fmt_pyr_s:'فرمت Pyrogram / Kurigram',
  bk_fmt_sess:'فایل‌های .session (ZIP)', bk_fmt_sess_s:'برای هر اکانت یک فایل SQLite استاندارد Telethon',
  bk_go:'دانلود بکاپ', bk_go_n:'دانلود بکاپ ({n} اکانت)', bk_err:'خطا در ساخت بکاپ',
  bk_saved:'{n} اکانت ذخیره شد', bk_saved_skip:'{n} اکانت ذخیره شد · {s} اکانت سشن نداشت',
  rs_card:'ورود با سشن / بازیابی', rs_desc:'فرمت خودکار تشخیص داده می‌شود.',
  drop_t:'فایل‌ها را اینجا رها کن یا کلیک کن', drop_s:'چند فایل، پوشه و ZIP هم قبول است', pick_dir:'انتخاب پوشه',
  paste_sep:'یا سشن را پیست کن', paste_ph:'یک یا چند سشن (هر فرمتی؛ هر کدام در یک خط)، یا محتوای JSON', paste_go:'افزودن از متن',
  opts_sep:'گزینه‌های ورود', rs_chat_l:'گروه (اختیاری؛ برای همه‌ی اکانت‌های واردشده)', rs_chat_ph:'@username یا لینک گروه — خالی = از بکاپ',
  rs_start:'بعد از ورود، خودکار شروع شود', rs_cfg:'تنظیمات سراسری داخل بکاپ هم برگردد',
  tdata_on:'پشتیبانی از tdata (داخل ZIP) فعال است.', tdata_off:'برای وارد کردن tdata تلگرام دسکتاپ: pip install opentele',
  no_file:'فایلی پیدا نشد', paste_first:'اول سشن را پیست کن',
  imp_upload:'در حال آپلود و تشخیص فرمت…',
  imp_found:'{n} سشن پیدا شد', imp_ok:'{n} موفق', imp_dup:'{n} تکراری', imp_err:'{n} ناموفق', imp_checking:'{n} در حال بررسی…', imp_cfg:'تنظیمات سراسری برگشت',
  imp_noname:'بدون نام', imp_invalid:'سشن نامعتبر', imp_checking_one:'در حال بررسی…', imp_more:'ورود سشن‌های بیشتر',
  pg_settings:'تنظیمات', settings_sub:'هر بخش جداگانه ذخیره می‌شود و روی همه‌ی اکانت‌ها اعمال می‌شود.',
  set_api:'اتصال به تلگرام',
  set_api_desc:'از <span dir="ltr">my.telegram.org → API development tools</span> بگیر. بدون این دو، اکانت‌ها وصل نمی‌شوند. هش ذخیره‌شده دوباره نمایش داده نمی‌شود.',
  set_api_id:'API ID', set_api_hash:'API HASH', set_api_hash_saved:'•••••••• (ذخیره شده)',
  set_cmd:'دستورها و تایمر', set_cmd_desc:'متن‌هایی که اکانت‌ها در گروه می‌نویسند.',
  set_cmd_l:'متن دستور پنل', set_meow_l:'متن میو', set_snow_l:'تایمر پیش‌فرض گلوله برفی (ثانیه — وقتی تایمر خوانده نشد)',
  set_grp:'گروه بازی',
  set_grp_desc:'یک گروه یا لینک دعوت برای همه‌ی اکانت‌ها. گروه هر اکانت را جداگانه هم می‌شود از کارت خودش عوض کرد.',
  set_invite_l:'@username، لینک دعوت یا آیدی عددی گروه', set_invite_ph:'https://t.me/+xxxxxxxx  یا  @username',
  join_set:'بعد از جوین، همین گروه برای اکانت‌ها تنظیم شود', join_start:'بعد از اعمال، اتوماسیون هم شروع شود',
  join_set_all:'فقط تنظیم گروه برای همه', join_go:'جوین همه‌ی اکانت‌های آنلاین',
  join_hint:'اکانت‌هایی که از قبل عضو گروه هستند رد می‌شوند.',
  join_need_link:'لینک دعوت را وارد کن', join_need_chat:'گروه را وارد کن', join_need_acc:'اول اکانت اضافه کن',
  join_link_saved:'لینک ذخیره شد', join_chat_saved:'گروه ذخیره شد', set_chat_lbl:'تنظیم گروه',
  j_total:'{n} اکانت', j_joined:'{n} جوین شد', j_already:'{n} از قبل عضو بود', j_pending:'{n} در انتظار تأیید', j_error:'{n} ناموفق', j_left:'{n} در حال انجام…',
  set_proxy:'پروکسی (Xray)',
  set_proxy_desc:'کانفیگ را بچسبان: <span dir="ltr">vless:// · vmess:// · trojan:// · ss://</span> یا JSON کامل. همه‌ی ترافیک اکانت‌ها از همین هسته رد می‌شود؛ اگر xray قطع باشد اتصال مستقیم برقرار نمی‌شود.',
  px_ph_empty:'vless://uuid@host:443?security=reality&...', px_ph_saved:'کانفیگ ذخیره شده است — برای تغییر، کانفیگ جدید را اینجا بچسبان',
  px_on:'پروکسی فعال باشد', px_none:'کانفیگی ذخیره نشده', px_connecting:'در حال اتصال…',
  px_state_on:'🟢 فعال', px_state_norun:'🔴 فعال ولی xray اجرا نیست', px_state_off:'⚪ غیرفعال',
  px_save:'ذخیره و اتصال', px_test:'تست اتصال',
  px_off_toast:'پروکسی غیرفعال شد', px_ok_toast:'پروکسی وصل شد · {ms} ms', px_norun_toast:'xray بالا آمد ولی تست اتصال موفق نبود', px_test_ok:'اتصال سالم است · {ms} ms', px_test_fail:'تست ناموفق: {err}',
  look_card:'ظاهر گروه‌ها',
  look_desc:'عکس و اسم همه‌ی گروه‌ها. تغییرها خودکار و یکی‌یکی (با کمی فاصله، تا تلگرام محدود نکند) روی همه اعمال می‌شود.',
  look_main:'گروه اصلی', look_garden:'بقیه‌ی گروه‌ها', look_pick:'انتخاب عکس',
  look_main_l:'اسم جدید گروه اصلی (خالی = بدون تغییر)', look_tpl_l:'ترکیب اسم بقیه‌ی گروه‌ها (خالی = بدون تغییر)',
  look_hint:'{user} یوزرنیم (یا آیدی) · {id} آیدی عددی · {name} اسم اکانت. حداقل {user} یا {id} لازم است.',
  look_save:'اعمال اسم‌ها', look_restore:'برگرداندن عکس‌ها', look_remove:'حذف عکس همه‌ی گروه‌ها',
  look_groups:'{n} گروه', look_done:'{n} انجام شد', look_failed:'{n} ناموفق (دلیل در گزارش‌ها)', look_wait:'{n} منتظر محدودیت تلگرام', look_running:'در حال انجام…',
  look_saved:'ذخیره شد؛ در حال اعمال روی گروه‌ها', look_restored:'عکس‌ها دوباره گذاشته می‌شوند', look_removed:'در حال حذف عکس‌ها', look_photo_saved:'عکس ذخیره شد؛ در حال اعمال',
  look_rm_title:'حذف عکس همه‌ی گروه‌ها؟', look_rm_text:'عکس گروه اصلی و همه‌ی گروه‌های دیگر برداشته می‌شود و تا وقتی عکس جدید انتخاب نکنی یا «برگرداندن» نزنی، خالی می‌ماند.',
  look_rm_yes:'حذف همه',
  /* add-account modal */
  m_add:'افزودن اکانت', m_tab_phone:'شماره تلفن', m_tab_qr:'QR', m_chat_l:'گروه (اختیاری — بعداً هم می‌شود)',
  m_chat_ph:'@username یا لینک گروه یا -100123…', m_start:'بعد از ورود، خودکار شروع شود', m_alt:'فایل یا متن سشن داری؟ ', m_alt_btn:'ورود با سشن',
  m_phone_l:'شماره تلفن', m_phone_ph:'+989121234567 یا 0912…', m_send_code:'ارسال کد',
  m_qr_hint:'QR می‌سازیم؛ در تلگرام گوشی: <b>Settings › Devices › Link Desktop Device</b> و اسکن کن.', m_qr_make:'ساخت QR',
  m_code_sent:'کد به {phone} (داخل تلگرام) ارسال شد.', m_code_l:'کد تأیید', m_code_ph:'1 2 3 4 5', m_signin:'ورود',
  m_2fa_hint:'این اکانت رمز دومرحله‌ای (2FA) دارد.', m_2fa_l:'رمز دومرحله‌ای', m_confirm:'تأیید',
  m_qr_scan:'با گوشی اسکن کن. QR خودکار تازه می‌شود.', m_qr_warn:'این QR را برای کسی نفرست.',
  m_added:'{name} اضافه شد.', m_next:'اکانت بعدی', m_retry:'دوباره',
  /* profile */
  pf_back:'اکانت‌ها', pf_loading:'در حال بارگذاری…', pf_notfound:'این اکانت پیدا نشد.',
  pf_cal:'تقویم', pf_cal_day:'تقویم · روز {d}', pf_cal_done:'تمام شد', pf_cal_note:'باز کردن روزانه‌ی تقویم', pf_cal_from1:'از روز ۱', pf_unlock:'رفع قفل',
  pf_snow:'گلوله برفی', pf_snow_note:'پرتاب موفق {ok} · ناموفق {fail}',
  pf_meow:'میو', pf_meow_n:'{n} بار', pf_point:'پوینت {v}',
  pf_fish:'ماهی', pf_fish_n:'{n} ماهی',
  pf_garden:'باغچه', pf_garden_note:'کاشت {p} · برداشت {h} · خرید بذر {b}', pf_garden_off:'خاموش',
  pf_tree:'درخت گروه', pf_level:'سطح {v}', pf_tree_note:'آبنبات اهداشده {n}',
  pf_jobs:'کارها', pf_gifts:'گیفت‌ها', pf_gifts_n:'{n} تا · ارزش {v}', pf_none:'هنوز گیفتی ندارد.',
  pf_last:'آخرین وضعیت', pf_sess:'سشن و حساب', pf_copy_s:'کپی سشن', pf_dl_txt:'دانلود TXT', pf_dl_file:'فایل .session', pf_del:'حذف اکانت',
  pf_main_chat:'گروه اصلی', pf_no_chat:'گروه تنظیم نشده', pf_change:'تغییر', pf_set:'تنظیم',
  pf_gfull:'جای گیفتات پره؛ خالیش کن', pf_gfull_ok:'خالی کردم',
  pf_all_off:'برای همه خاموش است · ', pf_settings:'تنظیمات', pf_level_s:'سطح ',
  pf_copyid:'آیدی کپی شد', pf_sess_copied:'سشن کپی شد', pf_stop:'توقف', pf_start:'شروع', pf_runnow:'اجرای الان',
  /* fish / meow pages + misc timers */
  /* added */
  no_server:'سرور پنل جواب نمی‌دهد. مطمئن شو برنامه در حال اجراست و صفحه را از آدرس سرور باز کرده‌ای (نه با دوبار کلیک روی index.html).',
  pct:'٪', of_value:' از ', tr_manual_check:'(دستی چک شود)', pf_copy_id:'کپی آیدی',
  m_chat_hint:'گروهی که پنل «کریسمس میویی» داخلش کار می‌کند. اکانت باید عضو گروه باشد.',
  m_chat_label:'@username / لینک / آیدی عددی', m_chat_start:'بعد از تنظیم، شروع شود',
  pal_acc_n:'اکانت {n}',
  m_close_x:'بستن',
} };
/* ---------- engine ---------- */
Object.assign(I18N.fa, {"nav_calendar": "تقویم", "nav_garden": "باغچه میویی", "pg_calendar": "تقویم", "pg_garden": "باغچه میویی", "cal_locked": "قفل", "calendar_sub": "جایزه‌های روز ۱ تا ۱۵ هر اکانت؛ از روی حافظه‌ی تقویم و لاگ‌ها", "cal_s_acc": "اکانت‌ها", "cal_s_got": "جایزه‌ی گرفته‌شده", "cal_s_left": "باقی‌مانده", "cal_count": "{n} از {total} روز", "cal_check": "بررسی دوباره", "cal_day_n": "روز {d}", "cal_no_text": "گرفته شده؛ متن جایزه در لاگ نیست", "cal_not_yet": "هنوز گرفته نشده", "garden_sub": "انتخاب کن کدام اکانت فقط بذرهای گرون بخرد", "gp_card": "بذرهای گرون", "gp_desc": "وقتی روشن باشد، آن اکانت فقط بذرهای با قیمت بالای 200k را می‌خرد (گرون‌ترین اول). اگر در فروشگاه نبود صبر می‌کند. بذرهایی که از قبل دارد همچنان کاشته می‌شوند.", "gp_garden": "باغچه", "gp_only": "فقط بذر 200k به بالا", "loc_code": "fa-IR", "cx_st_idle": "بدون اکانت", "cx_m_online": "اکانت آنلاین", "cx_m_loops": "حلقه‌های اصلی فعال", "cx_m_errors": "خطا در ۱۵ دقیقه‌ی اخیر", "cx_r_offline": "آفلاین", "cx_r_latency": "سرعت جواب دکمه", "cx_r_clicks": "کلیک‌ها", "cx_r_clicks_held": "کلیک نگه‌داشته‌شده", "cx_r_running": "اکانت در حال اجرا", "cx_r_gardens": "باغچه در حال کار", "cx_r_failing": "اکانت با خطای پیاپی", "cx_r_jailed": "در زندان", "cx_r_restarts": "راه‌اندازی دوباره", "cx_r_warnings": "هشدار", "cx_r_lines": "خط‌های لاگ", "cx_uptime": "روشن از {t} پیش"});
Object.assign(I18N.fa, {"nav_ranking": "RANKING", "ranking_sub": "جایگاه اکانت Owner در «برترین ها» و فاصله تا رتبه‌ی بالاتر", "rk_now": "همین الان بررسی کن", "rk_queued": "در صف بررسی قرار گرفت", "rk_no_owner": "آیدی Owner در تنظیمات مشخص نشده یا اکانتش در پنل نیست", "rk_none": "هنوز خوانده نشده", "rk_t_snow": "دونه برف", "rk_t_candy": "آبنبات", "rk_t_group": "گروه‌ها", "rk_name": "نام", "rk_level": "سطح", "rk_snow": "دونه برف", "rk_candy": "آبنبات", "rk_group": "آبنبات", "rk_members": "اعضا", "rk_mine": "مال تو", "rk_my_group": "گروه اصلی تو", "rk_at": "خوانده‌شده در", "rk_gap": "تا رتبه {pos} ({name}) اختلاف {gap}", "rk_first": "رتبه‌ی اول هستی؛ {gap} جلوتر از نفر بعدی", "rk_eta": "تخمین رسیدن: {t}", "rk_early": "تخمین زمان {t} دیگر", "rk_never": "با سرعت فعلی نمی‌رسی", "rk_unknown": "مقدار تو در این جدول معلوم نیست (گروه اصلی در ۱۰ تای اول نیست)", "rk_d": "{n} روز", "rk_h": "{n} ساعت", "rk_m": "{n} دقیقه", "rk_and": " و ", "calendar_sub": "جایزه‌ی روز ۱ تا ۱۵ (برای همه‌ی اکانت‌ها یکسان)", "cal_of_acc": "{n} از {total} اکانت", "cal_check_all": "بررسی دوباره‌ی همه"});
Object.assign(I18N.fa, {"rk_to": "مونده تا رتبه {pos}", "rk_lead": "جلوتر از نفر دوم", "rk_you": "تو", "rk_gmeta": "سطح {level}، {n} عضو"});
let LANG = 'fa';
try { LANG = localStorage.getItem('meowie_lang') === 'en' ? 'en' : 'fa'; } catch {}
/* en dictionary is merged by i18n_en.js (loaded right after this file) */
const t = k => (I18N[LANG] && I18N[LANG][k]) ?? I18N.fa[k] ?? I18N.en?.[k] ?? k;
const tf = (k, v) => { let s = String(t(k)); for (const x in (v || {})) s = s.split('{' + x + '}').join(v[x]); return s; };
t.loc = () => LANG === 'fa' ? 'fa-IR' : 'en-GB';

function _i18nStatic(){
  const walk = sel => fn => { for (const el of document.querySelectorAll(sel)) fn(el); };
  walk('[data-i]')(el => { const v = t(el.dataset.i); if (el.textContent !== v) el.textContent = v; });
  walk('[data-ih]')(el => { const v = t(el.dataset.ih); if (el.innerHTML !== v) el.innerHTML = v; });
  walk('[data-ip]')(el => { const v = t(el.dataset.ip); if (el.placeholder !== v) el.placeholder = v; });
  walk('[data-ia]')(el => el.setAttribute('aria-label', t(el.dataset.ia)));
  walk('[data-it]')(el => el.setAttribute('title', t(el.dataset.it)));
}
function applyLang(l, first){
  if (I18N[l]) LANG = l;
  if (!I18N[LANG]) LANG = 'fa';
  try { localStorage.setItem('meowie_lang', LANG); } catch {}
  const html = document.documentElement;
  html.lang = LANG; html.dir = LANG === 'fa' ? 'rtl' : 'ltr'; html.dataset.lang = LANG;
  _i18nStatic();
  document.querySelectorAll('.js-lang').forEach(b => b.title = t('lang_tip'));
  const lt = document.querySelector('#liveT');
  if (lt && !first && !lt.closest('.conn')?.querySelector('.live')?.classList.contains('off')) lt.textContent = t('connected');
  if (first) return;
  /* dynamic re-render of the visible page (functions live in the shared bundle scope) */
  try {
    if (typeof route === 'function') route();
    if (typeof render === 'function'){ if (typeof cards !== 'undefined') for (const c of cards.values()) c.sig = ''; render(); renderCounts(); tick(); }
    if (typeof AUTO !== 'undefined' && AUTO && AUTO[page] && typeof autoFill === 'function') autoFill(page);
    if (typeof renderTree === 'function') renderTree();
    if (typeof renderGG === 'function') renderGG(typeof ggJob !== 'undefined' ? (ggJob || status_gg) : null);
    if (typeof renderGW === 'function') renderGW();
    if (typeof loadCores === 'function' && page === 'cores') loadCores();
    if (typeof renderProxy === 'function') renderProxy();
    if (typeof setLive === 'function' && typeof sseOn !== 'undefined') setLive(true);
  } catch {}
}
document.addEventListener('click', e => { if (e.target.closest('.js-lang')) applyLang(LANG === 'fa' ? 'en' : 'fa'); });
document.addEventListener('DOMContentLoaded', () => applyLang(LANG, true));
Object.assign(I18N.fa, {"rk_daily_snow": "برف لازم در روز تا رتبه {pos}", "rk_daily_candy": "آبنبات لازم در روز تا رتبه {pos}", "rk_in": "در {n} روز", "rk_rival": "با رشد رقیب: روزی حدود {n}", "rk_rival_unknown": "رشد رقیب هنوز معلوم نیست؛ فقط اختلاف حساب شده"});
Object.assign(I18N.fa, {"ip_card": "پک آیکون", "ip_desc": "آیکون‌های منو و تب‌های رنکینگ. انتخاب روی همین مرورگر ذخیره می‌شود.", "ip_def": "پیش‌فرض", "ip_xmas": "کریسمسی"});
Object.assign(I18N.fa, {"ip_hw": "هالووین"});
Object.assign(I18N.fa, {"nav_points": "میو پوینت", "nav_bank": "بانک میویی", "points_sub": "بعد از خرید طعمه و آبنبات، با برف باقی‌مانده «خرید همه»‌ی میو پوینت زده می‌شود و بعد از تایمر دوباره.", "points_hint": "فقط اکانت‌هایی که ۳ خرید گیفت باکسشان تمام شده.", "points_t_got": "میو پوینت خریده‌شده", "points_row": "برف: {snow} · مانده: {left} از {max} · خریده: {got}", "bank_sub": "حساب بانکی را (اگر نباشد) باز می‌کند و شماره حساب هر اکانت را می‌گیرد.", "bank_hint": "باز کردن حساب ۵٬۰۰۰ میو پوینت هزینه دارد و سطح ۴ می‌خواهد. اکانت متوقف یا در FloodWait بعداً خودکار انجام می‌دهد.", "bank_on": "فعال‌سازی بانک", "bank_again": "خواندن دوباره", "bank_copy": "کپی", "bank_copy_all": "کپی همه", "bank_copied": "کپی شد", "bank_none": "هنوز گرفته نشده", "bank_queued": "در صف", "bank_wait_run": "در صف · بعد از شروع اکانت", "bank_started": "{n} اکانت در صف بانک"});
Object.assign(I18N.fa, {bank_count:"{n} از {total} حساب ذخیره شده", bank_get:"دریافت", bk_fmt_full_s:"همه‌ی داده‌های پنل: سشن‌ها، اکانت‌ها، تنظیمات و فایل‌ها"});
Object.assign(I18N.fa, {bank_hint:"برای کپی شماره، روی کارت بزن. باز کردن حساب ۵٬۰۰۰ میو پوینت هزینه دارد و سطح ۴ می‌خواهد."});
Object.assign(I18N.fa, {bank_dest_ph:"شماره حساب مقصد", bank_dest_save:"ذخیره‌ی مقصد", bank_dep:"واریز", bank_dep_all:"واریز به حساب خودم", bank_send_all:"کارت به کارت", bank_stop:"لغو صف", bank_send_yes:"بفرست", bank_send_q:"پول اکانت‌ها به حساب {d} فرستاده می‌شود و برگشت ندارد.", bank_money_hint:"همیشه ۵۰۰k میو پوینت نقد روی اکانت می‌ماند. کارت به کارت اول نقدی را واریز می‌کند و بعد موجودی حساب (منهای کارمزد ۲٪، حداکثر ۱۰۰k) را به مقصد می‌فرستد."});
Object.assign(I18N.fa, {tb_search:"جستجو…   (Ctrl+K)", tb_quick:"تنظیمات سریع", tb_hello:"سلام،", dn_title:"وضعیت اکانت‌ها", dn_sub:"سهم هر وضعیت از همه‌ی اکانت‌ها", auth_hero:"به پنل میویی خوش برگشتی", auth_hero_p:"اکانت‌ها، بانک، باغچه و گیفت‌ها را از یک پنل ساده مدیریت کن."});
Object.assign(I18N.fa, {bank_bal:"موجودی حساب", bank_money_hint:"همیشه ۵۰۰k میو پوینت نقد روی اکانت می‌ماند. زیر ۱ میلیون تلاشی نمی‌شود. کارت به کارت اول نقدی را واریز می‌کند و بعد موجودی حساب (منهای کارمزد ۲٪، حداکثر ۱۰۰k) را به مقصد می‌فرستد."});
Object.assign(I18N.fa, {bank_read_bal:"خواندن موجودی‌ها"});
Object.assign(I18N.fa, {dn_sub:"روی نمودار بزن تا لیست فیلتر شود؛ روی اسم بزن تا صفحه‌ی اکانت باز شود", dn_show:"نمایش در لیست", dn_offline:"آفلاین", dn_check:"بررسی کن", dn_all_run:"همه در حال اجرا", dn_all_on:"همه آنلاین", dn_all_ok:"همه سالم", dn_cash:"کل میو پوینت نقد", dn_cash_n:"از آخرین جواب «میو»", dn_bank:"کل موجودی بانک", dn_bank_n:"خوانده‌شده: {n} از {total} اکانت", dn_ready:"آماده‌ی واریز", dn_ready_n:"نقدی ۱ میلیون یا بیشتر"});
Object.assign(I18N.fa, {login_h:"ورود به پنل", login_label:"پسورد ادمین", login_caps:"Caps Lock روشن است", login_secure:"فقط ادمین دسترسی دارد", auth_f1:"مدیریت اکانت‌ها", auth_f1d:"وضعیت لحظه‌ای همه در یک جا", auth_f2:"بانک میویی", auth_f2d:"واریز و کارت به کارت گروهی", auth_f3:"اتوماسیون", auth_f3d:"ماهی، میو، باغچه و گیفت"});
Object.assign(I18N.fa, { login_badge: 'پنل مدیریت' });
Object.assign(I18N.fa, { bank_wd: 'برداشت خودکار به ولت هر شب (به وقت تهران)' });
Object.assign(I18N.fa, { tp_h: 'ساعت', tp_m: 'دقیقه' });
Object.assign(I18N.fa, {"nav_heist": "سرقت میویی", "hs_sub": "تیم‌های ۴ نفره خودکار ساخته می‌شوند و هر وقت سرقت آماده باشد، قبل از هر کار دیگری آن را انجام می‌دهند.", "hs_on": "سرقت خودکار", "hs_rename": "تغییر اسم اکانت‌ها به «NAME | 1..4»", "hs_boxes": "صندوقِ پر قبل از «کافیه»", "hs_boxes_on": "محدودیت تعداد صندوقِ پر", "hs_hint": "عضو هر تیم باید روشن باشد و گروه باغچه‌اش آماده باشد. گروه یکی از چهار نفر «… | THEFT» می‌شود و سرقت آن‌جا بازی می‌شود. ترتیب: سوپرمارکت (هر ۲ ساعت)، بانک (هر ۵ ساعت، سطح ۳)، جواهری (هر ۸ ساعت، سطح ۵).", "hs_count": "{n} تیم · {free} اکانت بدون تیم ({ok} آماده)", "hs_busy": "در حال کار", "hs_wait": "آماده", "hs_setup": "در حال آماده‌سازی", "hs_role1": "قفل باز کن", "hs_role2": "دزد وسایل", "hs_role3": "جابه‌جایی", "hs_role4": "راننده", "hs_lvl": "سطح {n}", "hs_super": "سوپرمارکت", "hs_bank": "بانک", "hs_jewel": "جواهری", "hs_locked": "سطح {n} لازم است", "hs_ready_now": "آماده", "hs_stats": "{w} موفق · {f} ناموفق · {e} میو پوینت", "hs_now": "همین الان", "hs_disband": "انحلال تیم", "hs_disband_q": "اسم قبلی اکانت‌ها و گروه برمی‌گردد. اگر سرقت خودکار روشن بماند، تیم تازه ساخته می‌شود.", "hs_on_q": "اکانت‌های روشنی که گروه باغچه‌ی آماده دارند ۴تا۴تا تیم می‌شوند. اسم پروفایلشان (اگر گزینه‌اش روشن باشد) و اسم گروه یکی از آن‌ها تغییر می‌کند.", "hs_on_yes": "روشن کن", "hs_none": "هنوز تیمی ساخته نشده؛ حداقل ۴ اکانت روشن با گروه باغچه‌ی آماده لازم است.", "hs_off": "سرقت خودکار خاموش است."});
Object.assign(I18N.fa, {"hs_teams": "وضعیت تیم‌ها", "hs_events": "رویدادهای اخیر", "hs_c_team": "تیم", "hs_c_state": "وضعیت", "hs_c_next": "نوبت بعد", "hs_c_skills": "مهارت اعضا (۱ تا ۴)", "hs_c_earned": "درآمد", "hs_waiting": "در انتظار عضو", "hs_k_teams": "تیم‌ها", "hs_k_run": "در حال سرقت", "hs_k_wins": "سرقت موفق", "hs_k_earned": "درآمد کل (میو پوینت)", "hs_no_events": "هنوز رویدادی ثبت نشده."});
Object.assign(I18N.fa, {"hs_settings": "تنظیمات سرقت", "hs_live": "فرآیند زنده", "hs_live_on": "زنده", "hs_last_run": "آخرین اجرا", "hs_idle": "الان کاری در حال اجرا نیست. با شروع سرقت، مرحله‌ها همین‌جا زنده نشان داده می‌شوند.", "hs_notfound": "این تیم پیدا نشد (شاید منحل شده).", "hs_loading": "در حال بارگذاری…", "hs_members": "اعضا", "hs_places": "مکان‌ها", "hs_history": "تاریخچه‌ی تیم", "hs_k_fails": "ناموفق", "hs_st_lobby": "لابی", "hs_st_join": "پیوستن", "hs_st_safe": "گاوصندوق", "hs_st_boxes": "صندوق‌ها", "hs_st_move": "جابه‌جایی", "hs_st_drive": "فرار", "hs_st_setup": "آماده‌سازی تیم", "hs_st_upgrade": "بررسی مهارت‌ها", "hs_police": "تا رسیدن پلیس", "hs_answer": "جواب معما", "hs_progress": "پیشرفت", "hs_lane": "مسیر امن", "hs_guard": "نگهبان", "hs_clear": "مسیر امن است", "hs_here": "در مسیر است", "hs_won": "موفق", "hs_failed": "ناموفق", "hs_done": "انجام شد"});
Object.assign(I18N.fa, {"opt_more": "{c} مورد کش · {i} پیام قدیمی · {e} رکورد تکراری تلگرام · {l} خط لاگ پاک شد", "opt_btn": "بهینه‌سازی کامل"});
