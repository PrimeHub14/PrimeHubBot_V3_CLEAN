import asyncio
import logging
import os

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings
from app.db.session import init_db
from app.handlers import (
    admin,
    navigation,
    wallet,
    user,
    support,
    assistant,
    community,
    growth,
    reports,
    sales_ledger,
    trc20,
    bep20,
    binance_test,
    binance_pay,
    upi_pay,
    enterprise,
)
from app.webhook import create_app
from app.services.order_expiry import order_expiry_worker
from app.services.tron_monitor import monitor_loop as tron_monitor_loop
from app.services.bsc_monitor import monitor_loop as bsc_monitor_loop
from app.services.binance_monitor import monitor_loop as binance_monitor_loop
from app.handlers.enterprise import scheduled_broadcast_worker
from app.services.meta_lead_recovery import meta_lead_recovery_worker
from app.services.restock_monitor import supplier_restock_monitor_loop
from app.services.abandoned_view_reminder import abandoned_view_reminder_worker

logging.basicConfig(level=logging.INFO)


async def start_bot() -> None:
    try:
        await init_db()
    except Exception as exc:
        logging.exception(f"Error during database initialization: {exc}")

    # Load dynamic supplier overrides persisted in database
    try:
        from app.db.session import SessionLocal
        from app.db import repo
        from app.services.ventebot import ventebot_client
        async with SessionLocal() as session:
            db_v_url = await repo.get_setting(session, "ventebot_base_url")
            if db_v_url:
                ventebot_client.set_base_url(db_v_url)
            db_v_key = await repo.get_setting(session, "ventebot_api_key")
            if db_v_key:
                ventebot_client.set_api_key(db_v_key)
            db_upi = await repo.get_setting(session, "upi_id")
            if db_upi:
                settings.UPI_ID = db_upi
    except Exception as exc:
        logging.warning(f"Could not load dynamic settings on startup: {exc}")

    bot = Bot(settings.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    from app.utils.security import BlockedUserMiddleware
    dp.message.outer_middleware(BlockedUserMiddleware())
    dp.callback_query.outer_middleware(BlockedUserMiddleware())

    # Navigation first so global commands work from any active flow.
    dp.include_router(navigation.router)
    dp.include_router(support.router)
    dp.include_router(assistant.router)
    dp.include_router(community.router)
    dp.include_router(growth.router)
    dp.include_router(reports.router)
    dp.include_router(sales_ledger.router)
    dp.include_router(enterprise.router)
    dp.include_router(admin.router)
    dp.include_router(binance_test.router)
    dp.include_router(wallet.router)

    # Direct blockchain, exchange, and UPI payment callbacks must be registered before the general user router.
    dp.include_router(trc20.router)
    dp.include_router(bep20.router)
    dp.include_router(binance_pay.router)
    dp.include_router(upi_pay.router)
    dp.include_router(user.router)

    app = create_app(bot)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        "0.0.0.0",
        int(os.environ.get("PORT", "8080")),
    )
    await site.start()

    logging.info("Prime Hub V3 started with direct TRC20 + BEP20 + Binance Pay auto verification.")

    expiry_task = asyncio.create_task(order_expiry_worker(bot))
    trc20_task = asyncio.create_task(tron_monitor_loop(bot))
    bep20_task = asyncio.create_task(bsc_monitor_loop(bot))
    binance_task = asyncio.create_task(binance_monitor_loop(bot))
    broadcast_task = asyncio.create_task(scheduled_broadcast_worker(bot))
    meta_recovery_task = asyncio.create_task(meta_lead_recovery_worker(bot))
    restock_task = asyncio.create_task(supplier_restock_monitor_loop(bot))
    abandoned_view_task = asyncio.create_task(abandoned_view_reminder_worker(bot))

    async def _startup_autolink():
        await asyncio.sleep(15)
        try:
            from app.handlers.admin import perform_autolink
            from app.db.session import SessionLocal
            async with SessionLocal() as session:
                cnt, _ = await perform_autolink(session)
                if cnt > 0:
                    logging.info(f"Startup autolink successfully connected {cnt} products to live supplier stock.")
        except Exception as exc:
            logging.warning(f"Startup autolink encountered warning: {exc}")

    autolink_task = asyncio.create_task(_startup_autolink())

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot)
    finally:
        expiry_task.cancel()
        trc20_task.cancel()
        bep20_task.cancel()
        binance_task.cancel()
        broadcast_task.cancel()
        meta_recovery_task.cancel()
        restock_task.cancel()
        abandoned_view_task.cancel()
        autolink_task.cancel()
        await asyncio.gather(
            expiry_task,
            trc20_task,
            bep20_task,
            binance_task,
            broadcast_task,
            meta_recovery_task,
            restock_task,
            abandoned_view_task,
            autolink_task,
            return_exceptions=True,
        )


def main() -> None:
    asyncio.run(start_bot())


if __name__ == "__main__":
    main()

