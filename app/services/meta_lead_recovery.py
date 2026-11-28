from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.db.session import SessionLocal
from app.db import repo

logger = logging.getLogger("meta_lead_recovery")


async def meta_lead_recovery_worker(bot: Bot) -> None:
    """
    Background worker that runs every 3 minutes to recover cold Meta ad leads.
    Step 0 -> 1: Follow-up at 1 hour after landing without order
    Step 1 -> 2: Follow-up at 24 hours with special prompt pack bonus
    """
    await asyncio.sleep(30)  # Initial grace period on bot boot
    logger.info("Meta Lead Recovery background worker started.")

    while True:
        try:
            now = datetime.now(timezone.utc)
            async with SessionLocal() as session:
                # 1. Look up active Gemini products for direct payment buttons
                gemini_products = await repo.search_products(session, "Gemini", limit=10)
                product_12m = next(
                    (
                        p for p in gemini_products
                        if "gemini" in p.name.lower()
                        and ("12" in p.name.lower() or "pro" in p.name.lower() or "year" in p.name.lower())
                    ),
                    None,
                )
                product_6m = next(
                    (
                        p for p in gemini_products
                        if "gemini" in p.name.lower()
                        and ("6" in p.name.lower() or "plus" in p.name.lower())
                    ),
                    None,
                )
                if not product_12m and gemini_products:
                    product_12m = gemini_products[0]
                if not product_6m and len(gemini_products) > 1:
                    product_6m = gemini_products[1]

                p12_id = product_12m.id if product_12m else None
                p6_id = product_6m.id if product_6m else None

                # 2. Check 1-hour abandoned leads (Step 0 -> Step 1)
                cutoff_1h = now - timedelta(hours=1)
                leads_1h = await repo.get_pending_meta_leads_for_followup(session, step=0, cutoff_time=cutoff_1h)

                for lead in leads_1h:
                    name = escape(lead.first_name or "there")
                    text = (
                        f"👋 <b>Hey {name}, noticed you were checking out Google Gemini AI plans!</b>\n\n"
                        "Did you have any questions about activation or need help with payment?\n\n"
                        "⚡ <b>Available Official Plans:</b>\n"
                        "• <b>Gemini AI Plus 6 Months — ₹249</b> (No Card Needed, 400GB + 250 Flow Credits)\n"
                        "• <b>Gemini AI Pro 12 Months — ₹599</b> (5TB Storage + 1,000 Flow Credits + Antigravity)\n\n"
                        "🛡️ <i>Includes 2-Hour Hold Link Warranty & 7-Day Warranty After Activation!</i>\n"
                        "⚠️ <i>Works strictly on fresh/clean Gmail accounts.</i>"
                    )

                    buttons = []
                    if p12_id:
                        buttons.append([InlineKeyboardButton(text="🚀 Buy Gemini Pro 12M — ₹599", callback_data=f"paymenu:{p12_id}:1")])
                    if p6_id:
                        buttons.append([InlineKeyboardButton(text="⚡ Buy Gemini Plus 6M (No Card) — ₹249", callback_data=f"paymenu:{p6_id}:1")])
                    buttons.append([
                        InlineKeyboardButton(text="💬 Talk to Live Support", callback_data="help:home"),
                        InlineKeyboardButton(text="🛍 View All Plans", callback_data="shop"),
                    ])
                    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

                    try:
                        await bot.send_message(lead.id, text, reply_markup=kb, parse_mode="HTML")
                        await repo.mark_meta_followup_step(session, lead.id, 1)
                        logger.info(f"Sent 1-hour Meta follow-up to user {lead.id}")
                    except (TelegramForbiddenError, TelegramBadRequest):
                        await repo.mark_meta_followup_step(session, lead.id, 99)
                    except Exception as exc:
                        logger.warning(f"Error sending 1h follow-up to {lead.id}: {exc}")
                    await asyncio.sleep(1.0)

                # 3. Check 24-hour leads (Step 1 -> Step 2)
                cutoff_24h = now - timedelta(hours=24)
                leads_24h = await repo.get_pending_meta_leads_for_followup(session, step=1, cutoff_time=cutoff_24h)

                for lead in leads_24h:
                    name = escape(lead.first_name or "there")
                    text = (
                        f"🎁 <b>Special Follow-Up Gift for you, {name}!</b>\n\n"
                        "Complete your <b>Google Gemini AI</b> order today and receive our exclusive "
                        "<b>AI Master Prompts & Workflows Bundle</b> (Value ₹1,499) completely free!\n\n"
                        "🔥 Includes 200+ curated prompts for coding, automated research, and creative workflows.\n\n"
                        "• <b>Gemini Plus 6 Months (No Card Needed):</b> ₹249\n"
                        "• <b>Gemini Pro 12 Months (5TB + Antigravity):</b> ₹599\n\n"
                        "Tap below to claim your plan + bonus pack:"
                    )

                    buttons = []
                    if p12_id:
                        buttons.append([InlineKeyboardButton(text="🎁 Claim 12M Pro + Bonus (₹599)", callback_data=f"paymenu:{p12_id}:1")])
                    if p6_id:
                        buttons.append([InlineKeyboardButton(text="🎁 Claim 6M Plus + Bonus (₹249)", callback_data=f"paymenu:{p6_id}:1")])
                    buttons.append([
                        InlineKeyboardButton(text="💬 Ask Support Questions", callback_data="help:home"),
                        InlineKeyboardButton(text="🏠 Main Menu", callback_data="home"),
                    ])
                    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

                    try:
                        await bot.send_message(lead.id, text, reply_markup=kb, parse_mode="HTML")
                        await repo.mark_meta_followup_step(session, lead.id, 2)
                        logger.info(f"Sent 24-hour Meta follow-up to user {lead.id}")
                    except (TelegramForbiddenError, TelegramBadRequest):
                        await repo.mark_meta_followup_step(session, lead.id, 99)
                    except Exception as exc:
                        logger.warning(f"Error sending 24h follow-up to {lead.id}: {exc}")
                    await asyncio.sleep(1.0)

        except Exception as err:
            logger.exception(f"Unexpected error in meta_lead_recovery_worker: {err}")

        # Sleep for 3 minutes before checking again
        await asyncio.sleep(180)
