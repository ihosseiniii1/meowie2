

# ===========================================================================
# APP / BOOT
# ===========================================================================
def build_app() -> web.Application:
    app = web.Application(middlewares=[middleware], client_max_size=4 * 1024 * 1024)
    r = app.router
    r.add_get("/", h_index)
    for p in ("accounts", "transfer", "ggroups", "tree", "gift", "collection", "fish", "meow", "admin", "system",
              "logs", "backup", "settings", "cores", "calendar", "garden", "ranking", "points", "bank", "heist"):                # every page of the panel has its own address
        r.add_get(f"/{p}", h_index)
    r.add_get(r"/accounts/{uid:\d+}", h_index)                  # one account
    r.add_get(r"/heist/{tid:[0-9a-f]+}", h_index)              # one heist team
    r.add_get("/font.woff2", h_font)
    r.add_get("/lottie.js", h_lottie)
    r.add_get("/api/emoji/{eid}", h_emoji)
    r.add_post("/api/auth/login", h_login)
    r.add_post("/api/auth/logout", h_logout)
    r.add_get("/api/auth/me", h_me)
    r.add_get("/api/events", h_events)
    r.add_get("/api/system", h_system)
    r.add_get("/api/garden/where", h_gw_get)
    r.add_post("/api/garden/where", h_gw_set)
    r.add_post("/api/system/optimize", h_sys_optimize)
    r.add_post("/api/system/auto", h_sys_auto)
    r.add_get("/api/admin", h_admin_get)
    r.add_post("/api/admin", h_admin_set)
    r.add_post("/api/admin/revoke", h_admin_revoke)
    r.add_get("/api/status", h_status)
    r.add_get("/api/cores", h_cores)
    r.add_get("/api/calendar", h_calendar)
    r.add_get("/api/ranking", h_ranking)
    r.add_post("/api/ranking", h_ranking_now)
    r.add_get("/api/logs", h_logs)
    r.add_get("/api/auto", h_auto_get)
    r.add_post("/api/auto", h_auto_set)
    r.add_post("/api/settings", h_settings)
    r.add_get("/api/look", h_look_get)
    r.add_post("/api/look", h_look_set)
    r.add_get("/api/look/photo/{kind}", h_look_photo_get)
    r.add_post("/api/look/photo/{kind}", h_look_photo_set)
    r.add_post("/api/proxy", h_proxy)
    r.add_post("/api/proxy/test", h_proxy_test)
    r.add_post("/api/join", h_join)
    r.add_get("/api/join/{jid}", h_join_get)
    r.add_post("/api/transfer", h_transfer)
    r.add_get("/api/transfer/{jid}", h_transfer_get)
    r.add_post("/api/transfer/{jid}/cancel", h_transfer_cancel)
    r.add_post("/api/ggroups", h_ggroups)
    r.add_post("/api/ggroups/joins", h_ggroups_joins)
    r.add_post("/api/ggroups/fix", h_ggroups_fix)
    r.add_post("/api/ggroups/config", h_ggroups_config)
    r.add_get("/api/ggroups/{jid}", h_ggroups_get)
    r.add_post("/api/ggroups/{jid}/cancel", h_ggroups_cancel)
    r.add_post("/api/bulk", h_bulk)
    r.add_post("/api/candy", h_candy)
    r.add_post("/api/points", h_points)
    r.add_post("/api/bank", h_bank)
    r.add_get("/api/heist", h_heist_get)
    r.add_get("/nodes", h_nodes_page)
    r.add_get("/api/cluster", h_cluster)
    r.add_post("/api/cluster", h_cluster)
    r.add_post("/api/node/sync", h_node_sync)
    r.add_post("/api/heist", h_heist_set)
    r.add_post("/api/bank/money", h_bank_money)
    r.add_get("/api/phone", h_phone_country)
    r.add_get("/api/collection", h_collection)
    r.add_post("/api/giftbox", h_giftbox)
    r.add_post("/api/giftbox/cancel", h_giftbox_cancel)
    r.add_post("/api/giftbox/reset-cap", h_giftbox_reset_cap)
    r.add_post("/api/accounts/{uid}/{action}", h_action)
    r.add_post("/api/login/start", h_login_start)
    r.add_get("/api/login/{lid}", h_login_get)
    r.add_delete("/api/login/{lid}", h_login_cancel)
    r.add_post("/api/login/{lid}/code", h_login_code)
    r.add_post("/api/login/{lid}/2fa", h_login_2fa)
    r.add_get("/api/backup", h_backup)
    r.add_post("/api/import", h_import)
    r.add_get("/api/import/{jid}", h_import_get)
    return app


async def amain() -> None:
    loop = asyncio.get_running_loop()
    RT.stop_evt = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, RT.stop_evt.set)
        except (NotImplementedError, RuntimeError):
            pass

    log.info(f"MEOWIE panel v{VERSION} starting…")
    _malloc_arenas(2)
    RT.watchdog = spawn(_watchdog(), "watchdog")
    RT.flusher = spawn(_flusher(), "flusher")
    RT.garden = spawn(garden_coordinator(), "garden-coord")
    reaper = spawn(reap_logins(), "reap-logins")
    spawn(gg_watchdog(), "gg-watchdog")
    spawn(gg_flood_resumer(), "gg-flood-resumer")
    spawn(gg_sweeper(), "gg-sweeper")
    spawn(group_logo_loop(), "group-logo")
    spawn(sys_sampler(), "sys-sampler")
    cl_init()                               # before any account is loaded
    spawn(cluster_loop(), "cluster")
    spawn(backup_loop(), "auto-backup")
    hs_boot()                               # before the accounts load: a saved heist goes first
    spawn(heist_coordinator(), "heist-coord")
    spawn(core_supervisor(), "core-supervisor")

    # the panel is reachable at once; the accounts connect in parallel in the background and start working one by one
    runner = web.AppRunner(build_app(), access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, HOST, PORT, shutdown_timeout=3.0)      # no 60s linger on shutdown
    for _try in range(8):                                             # an instant restart must never die on the old socket
        try:
            await site.start()
            break
        except OSError:
            if _try == 7:
                raise
            await asyncio.sleep(0.5)
    log.info(f"panel ready → http://{HOST}:{PORT}")
    if PUBLIC_ADDR:
        log.info(f"server address → {PUBLIC_ADDR}")

    async def _boot_accounts() -> None:
        t0 = time.time()
        sem = asyncio.Semaphore(max(1, _env_int("BOOT_PAR", 10)))
        if not _valid_api(CONFIG.get("api_id"), CONFIG.get("api_hash")):
            log.error("API_ID / API_HASH not set → " + _API_MSG + " (accounts stay offline until they are set)")
        elif await _proxy_boot():
            await asyncio.gather(*[_load_account(u, sem) for u in sorted(list_stored_users(), key=lambda u: not is_owner(u))], return_exceptions=True)
        else:
            spawn(_proxy_boot_retry(), "proxy-retry")       # accounts load as soon as xray is up
        log.info(f"{len(ACCOUNTS)} account(s) loaded in {time.time() - t0:.1f}s")
        bus_bump()
        spawn(gg_recover(force=True), "gg-recover")     # lost data -> find every account's group again

    boot = spawn(_boot_accounts(), "boot-accounts")
    try:
        await RT.stop_evt.wait()
    finally:
        boot.cancel()
        reaper.cancel()
        for lg in list(LOGINS.values()):
            await _discard(lg)
        await runner.cleanup()
        await shutdown()


def main() -> int:
    if not ADMIN_PASSWORD:
        # never dead on arrival: no password set -> make one, keep it and TELL the user where it is
        pwd = secrets.token_urlsafe(12)
        os.environ["ADMIN_PASSWORD"] = pwd
        globals()["ADMIN_PASSWORD"] = pwd              # shared namespace (app.py) -> login works at once
        try:
            envp = BASE_DIR / ".env"
            lines = envp.read_text(encoding="utf-8").splitlines() if envp.exists() else []
            lines = [ln for ln in lines if not ln.strip().startswith("ADMIN_PASSWORD=")]
            lines.append(f"ADMIN_PASSWORD={pwd}")
            envp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass
        try:
            pf = DATA_DIR / "PANEL_PASSWORD.txt"
            pf.write_text(pwd + "\n", encoding="utf-8")
            os.chmod(pf, 0o600)
        except OSError:
            pass
        print("✅ رمز پنل خودکار ساخته شد:\n"
              f"   ADMIN_PASSWORD = {pwd}\n"
              f"   (در {BASE_DIR / '.env'} و {DATA_DIR / 'PANEL_PASSWORD.txt'} هم ذخیره شد — می‌توانی عوضش کنی)",
              file=sys.stderr)
    if len(ADMIN_PASSWORD) < 8:
        print("⚠️  پسورد ادمین کوتاه است؛ حداقل 8 کاراکتر پیشنهاد می‌شود.", file=sys.stderr)
    try:
        _run(amain())
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
