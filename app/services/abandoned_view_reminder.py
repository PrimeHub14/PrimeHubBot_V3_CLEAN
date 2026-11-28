from __future__ import annotations

import asyncio
import logging
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.db.session import SessionLocal
from app.db import repo

logger = logging.getLogger("abandoned_view_reminder")


async def abandoned_view_reminder_worker(bot: Bot) -> None:
    """
    Background worker that runs every 3 minutes.
    Sends a beautiful reminder 3-4 hours after a customer views a product
    without completing an order.
    """
    await asyncio.sleep(45)  # Initial grace period on bot startup
    logger.info("Abandoned View Reminder worker started.")

    while True:
        try:
            async with SessionLocal() as session:
                # Find product views between 3 and 24 hours old that have not been reminded
                abandoned_views = await repo.get_unreminded_abandoned_views(
                    session, min_hours=3.0, max_hours=24.0, limit=12
                )

                if abandoned_views:
                    from app.handlers.user import product_available_stock

                    for view, product, user in abandoned_views:
                        user_id = user.id
                        product_id = product.id

                        # 1. Skip if user has already bought this product
                        has_bought = await repo.has_user_purchased_product(session, user_id, product_id)
                        if has_bought:
                            await repo.mark_product_view_reminded(session, user_id, product_id)
                            continue

                        # 2. Check live stock - only remind if product is currently available
                        try:
                            stock = await product_available_stock(session, product)
                        except Exception:
                            stock = 0

                        if stock <= 0:
                            # Product is out of stock; mark reminded so user isn't prompted for unavailable item
                            await repo.mark_product_view_reminded(session, user_id, product_id)
                            continue

                        # 3. Construct attractive, high-converting reminder message
                        safe_user_name = escape(user.first_name or "there")
                        safe_product_name = escape(product.name or "your item")
                        price_str = f"${float(product.price):.2f}"

                        text = (
                            f"🔔 <b>Hey {safe_user_name}, you left something behind!</b>\n\n"
                            f"Earlier today, you were checking out:\n"
                            f"🔥 <b>{safe_product_name}</b> — <b>{price_str} USD</b>\n"
                            f"📦 Live Stock Available: <b>{stock} units</b>\n\n"
                            f"⚡ <b>Why order with Prime Hub?</b>\n"
                            f"• 🚀 <b>Instant 24/7 Automated Delivery</b> right here in chat\n"
                            f"• 🛡️ <b>Guaranteed Warranty</b> with friendly replacement support\n"
                            f"• 💬 <b>Instant Verification</b> for UPI, Binance Pay & Crypto\n\n"
                            f"👇 <i>Tap below to complete your order before inventory sells out:</i>"
                        )

                        kb = InlineKeyboardMarkup(
                            inline_keyboard=[
                                [InlineKeyboardButton(text=f"⚡ Complete Order — {price_str}", callback_data=f"paymenu:{product_id}:1")],
                                [
                                    InlineKeyboardButton(text="🛍 View Store", callback_data="shop"),
                                    InlineKeyboardButton(text="💬 Live Support", callback_data="help:home"),
                                ],
                            ]
                        )

                        try:
                            await bot.send_message(user_id, text, reply_markup=kb, parse_mode="HTML")
                            logger.info(f"Sent 3-4h abandoned view reminder to user {user_id} for product #{product_id}")
                        except (TelegramForbiddenError, TelegramBadRequest):
                            # User blocked or deleted the chat
                            pass
                        except Exception as exc:
                            logger.warning(f"Failed to send abandoned view reminder to user {user_id}: {exc}")
                        finally:
                            await repo.mark_product_view_reminded(session, user_id, product_id)

                        await asyncio.sleep(1.5)  # Telegram API rate limit protection

        except asyncio.CancelledError:
            logger.info("Abandoned View Reminder worker cancelled.")
            break
        except Exception as exc:
            logger.exception(f"Unexpected error in abandoned_view_reminder_worker: {exc}")

        await asyncio.sleep(180)  # Check every 3 minutes
