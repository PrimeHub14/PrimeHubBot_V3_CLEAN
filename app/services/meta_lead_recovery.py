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
                # 1. Look up active products for direct payment buttons
                coursera_products = await repo.search_products(session, "Coursera", limit=5)
                edx_products = await repo.search_products(session, "edX", limit=5)
                gemini_products = await repo.search_products(session, "Gemini", limit=10)

                coursera_prod = next(
                    (p for p in coursera_products if "coursera" in p.name.lower()),
                    coursera_products[0] if coursera_products else None,
                )
                edx_prod = next(
                    (p for p in edx_products if "edx" in p.name.lower()),
                    edx_products[0] if edx_products else None,
                )
                product_6m = next(
                    (
                        p for p in gemini_products
                        if "gemini" in p.name.lower()
                        and ("6" in p.name.lower() or "plus" in p.name.lower())
                    ),
                    gemini_products[0] if gemini_products else None,
                )

                coursera_id = coursera_prod.id if coursera_prod else None
                edx_id = edx_prod.id if edx_prod else None
                p6_id = product_6m.id if product_6m else None

                # 2. Check 1-hour abandoned leads (Step 0 -> Step 1)
                cutoff_1h = now - timedelta(hours=1)
                leads_1h = await repo.get_pending_meta_leads_for_followup(session, step=0, cutoff_time=cutoff_1h)

                for lead in leads_1h:
                    name = escape(lead.first_name or "there")
                    src = (lead.source or "").lower()
                    is_edu_lead = "coursera" in src or "edx" in src

                    if is_edu_lead:
                        text = (
                            f"👋 <b>Hey {name}, noticed you checked out Coursera &amp; edX 12-Month Plans!</b>\n\n"
                            "Still deciding or have questions before ordering?\n\n"
                            "🎓 <b>Coursera Premium 12 Months (Org+) — ₹650</b>\n"
                            "• Private ready account (dedicated Email &amp; Password)\n"
                            "• Certificates on your own name + 1-Month Warranty\n\n"
                            "📘 <b>edX Premium Org+ 12 Months — ₹450</b>\n"
                            "• Dedicated private credentials + 1-Month Warranty\n\n"
                            "🛍️ <i>Also check our store for ChatGPT Plus, Canva Pro, Cursor &amp; more!</i>"
                        )
                        buttons = []
                        if coursera_id:
                            buttons.append([InlineKeyboardButton(text="🎓 Buy Coursera 12M — ₹650", callback_data=f"paymenu:{coursera_id}:1")])
                        if edx_id:
                            buttons.append([InlineKeyboardButton(text="📘 Buy edX Org+ 12M — ₹450", callback_data=f"paymenu:{edx_id}:1")])
                        buttons.append([
                            InlineKeyboardButton(text="💬 Talk to Live Support", callback_data="help:home"),
                            InlineKeyboardButton(text="🛍 Explore All Tools", callback_data="shop"),
                        ])
                    else:
                        text = (
                            f"👋 <b>Hey {name}, noticed you checked out PrimeHub Digital Plans!</b>\n\n"
                            "Did you have any questions about activation or need help with payment?\n\n"
                            "⚡ <b>Popular Offers Live Now:</b>\n"
                            "• <b>Gemini AI Plus 6 Months — ₹249</b> (No Card Needed, Fresh Gmail)\n"
                            "• <b>Coursera Premium 12 Months — ₹650</b> (Private Ready Account)\n"
                            "• <b>edX Premium Org+ 12 Months — ₹450</b> (Private Ready Account)\n\n"
                            "🛡️ <i>Instant automated delivery via UPI &amp; Crypto!</i>"
                        )
                        buttons = []
                        if p6_id:
                            buttons.append([InlineKeyboardButton(text="⚡ Buy Gemini Plus 6M (No Card) — ₹249", callback_data=f"paymenu:{p6_id}:1")])
                        if coursera_id:
                            buttons.append([InlineKeyboardButton(text="🎓 Buy Coursera 12M — ₹650", callback_data=f"paymenu:{coursera_id}:1")])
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
                    src = (lead.source or "").lower()
                    is_edu_lead = "coursera" in src or "edx" in src

                    if is_edu_lead:
                        text = (
                            f"🎁 <b>Special Follow-Up Bonus for you, {name}!</b>\n\n"
                            "Complete your <b>Coursera Premium 12M (₹650)</b> or <b>edX Org+ 12M (₹450)</b> order today and get:\n"
                            "✅ Instant dedicated private Email &amp; Password\n"
                            "✅ Certificates in your own name + 1-Month Warranty\n"
                            "✅ Free <b>Career &amp; Resume Prompts Guide</b> on delivery!\n\n"
                            "Tap below to grab your ready account before current stock sells out:"
                        )
                        buttons = []
                        if coursera_id:
                            buttons.append([InlineKeyboardButton(text="🎓 Claim Coursera 12M — ₹650", callback_data=f"paymenu:{coursera_id}:1")])
                        if edx_id:
                            buttons.append([InlineKeyboardButton(text="📘 Claim edX Org+ 12M — ₹450", callback_data=f"paymenu:{edx_id}:1")])
                        buttons.append([
                            InlineKeyboardButton(text="🛍 Browse Other Tools", callback_data="shop"),
                            InlineKeyboardButton(text="💬 Ask Support", callback_data="help:home"),
                        ])
                    else:
                        text = (
                            f"🎁 <b>Special Follow-Up Gift for you, {name}!</b>\n\n"
                            "Complete your order today and receive our exclusive "
                            "<b>AI Master Prompts &amp; Workflows Bundle</b> completely free!\n\n"
                            "• <b>Gemini AI Plus 6 Months (No Card Needed):</b> ₹249\n"
                            "• <b>Coursera Premium 12 Months (Private Org+):</b> ₹650\n"
                            "• <b>edX Premium Org+ 12 Months (Private):</b> ₹450\n\n"
                            "Tap below to claim your plan + bonus pack:"
                        )
                        buttons = []
                        if p6_id:
                            buttons.append([InlineKeyboardButton(text="🎁 Claim Gemini 6M Plus (₹249)", callback_data=f"paymenu:{p6_id}:1")])
                        if coursera_id:
                            buttons.append([InlineKeyboardButton(text="🎓 Claim Coursera 12M (₹650)", callback_data=f"paymenu:{coursera_id}:1")])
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
