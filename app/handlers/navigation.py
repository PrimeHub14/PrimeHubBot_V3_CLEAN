from __future__ import annotations

import logging
from html import escape
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.config import settings
from app.db import repo
from app.db.session import SessionLocal
from app.i18n import tr
from app.keyboards import order_history_kb, categories_kb, main_menu_kb, wallet_home_kb, product_kb, meta_gemini_landing_kb, meta_gemini_dual_kb, meta_coursera_dual_kb
from app.services.loot_paglu import live_stock
from app.utils.security import is_admin

router = Router()


def _welcome_text(first_name: str | None = None) -> str:
    name = first_name or "friend"
    return (
        f"👋 Welcome, <b>{name}</b>!\n\n"
        f"🛍️ <b>{settings.STORE_NAME.replace('PrimeHub', 'Prime Hub')}</b>\n"
        "Premium digital products with fast delivery.\n\n"
        "⚡ <b>Instant Auto Verification</b> for Crypto, Binance Pay & UPI\n"
        "📦 <b>24/7 Instant Delivery</b> immediately after payment\n"
        "🛡️ Dedicated order history and customer support\n\n"
        "Choose an option below 👇"
    )


async def _register_user(message: Message, source: str | None = None) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        await repo.upsert_user(session, message.from_user, source=source)
        text = message.text or ''
        if text.startswith('/start ref_'):
            await repo.set_referrer_from_code(session, message.from_user.id, text.split('ref_', 1)[1].strip())
        elif source and ("meta" in source.lower() or "gemini" in source.lower()):
            await repo.record_meta_lead(session, message.from_user.id, source)


async def _show_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _register_user(message)

    first_name = message.from_user.first_name if message.from_user else None
    name = first_name or "friend"

    text = (
        f"👋 Welcome, <b>{escape(name)}</b>!\n\n"
        "🛍 <b>Prime Hub Store</b>\n"
        "Premium digital products with fast delivery.\n\n"
        "⚡ <b>Instant Auto Verification</b> for Crypto, Binance Pay & UPI\n"
        "📦 <b>24/7 Instant Delivery</b> immediately after payment\n"
        "🛡️ Dedicated order history and customer support\n\n"
        "Choose an option below 👇"
    )

    if settings.WELCOME_IMAGE_FILE_ID:
        try:
            await message.answer_photo(
                settings.WELCOME_IMAGE_FILE_ID,
                caption=text,
                reply_markup=main_menu_kb(),
                parse_mode="HTML",
            )
        except Exception:
            await message.answer(
                text,
                reply_markup=main_menu_kb(),
                parse_mode="HTML",
            )
    else:
        await message.answer(
            text,
            reply_markup=main_menu_kb(),
            parse_mode="HTML",
        )

@router.message(CommandStart())
async def start_command(message: Message, state: FSMContext) -> None:
    text = message.text or ""
    payload = text.split(maxsplit=1)[1].strip().lower() if len(text.split(maxsplit=1)) > 1 else ""

    if payload in {"shop", "catalog", "store", "tools", "all"}:
        await shop_command(message, state)
        return

    is_meta_coursera = bool(
        payload
        and (
            "coursera" in payload
            or "edx" in payload
        )
    )

    if is_meta_coursera:
        await state.clear()
        await _register_user(message, source=payload)

        async with SessionLocal() as session:
            coursera_products = await repo.search_products(session, "Coursera", limit=10)
            edx_products = await repo.search_products(session, "edX", limit=10)

            coursera_prod = next(
                (p for p in coursera_products if "coursera" in p.name.lower()),
                coursera_products[0] if coursera_products else None,
            )
            edx_prod = next(
                (p for p in edx_products if "edx" in p.name.lower()),
                edx_products[0] if edx_products else None,
            )

        first_name = message.from_user.first_name if message.from_user else "friend"
        safe_first_name = escape(first_name)

        c_id = coursera_prod.id if coursera_prod else None
        e_id = edx_prod.id if edx_prod else None

        caption = (
            f"🎓 <b>COURSERA &amp; EDX PREMIUM (12 MONTHS) — PRIMEHUB</b>\n"
            f"<i>⚡ Instant Ready Private Account Delivery • 1-Month Warranty</i>\n\n"
            f"Welcome, <b>{safe_first_name}</b>! Unlock world-class learning from Stanford, Google, Yale, IBM &amp; Meta:\n\n"
            f"🏆 <b>Coursera Premium 12 Months (Org+) — ₹650</b>\n"
            f"• <b>12 Months</b> of Coursera Premium access\n"
            f"• <b>Private Ready Account</b> (dedicated Email &amp; Password)\n"
            f"• <b>Certificates on Your Name</b> upon completion\n"
            f"• <b>1-Month Replacement Warranty</b> included\n\n"
            f"📘 <b>edX Premium Org+ 12 Months — ₹450</b>\n"
            f"• <b>12 Months</b> private ready account (Email &amp; Password)\n"
            f"• Premium courses + Certificates on your own name\n"
            f"• <b>1-Month Replacement Warranty</b> included\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"🛍️ <i>We also stock ChatGPT Plus, Canva Pro, Cursor, Office 365, Udemy, YouTube &amp; 25+ tools!</i>\n\n"
            f"👇 <i>Tap a plan below to pay via UPI (PhonePe, GPay, Paytm) or Crypto:</i>"
        )

        kb = meta_coursera_dual_kb(
            coursera_id=c_id,
            inr_coursera=650,
            edx_id=e_id,
            inr_edx=450,
        )

        sent = False
        import os
        local_static_img = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "coursera_banner.jpg")
        if os.path.exists(local_static_img):
            from aiogram.types import FSInputFile
            try:
                if len(caption) <= 1024:
                    await message.answer_photo(
                        FSInputFile(local_static_img),
                        caption=caption,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
                else:
                    await message.answer_photo(FSInputFile(local_static_img))
                    await message.answer(caption, reply_markup=kb, parse_mode="HTML")
                sent = True
            except Exception as exc:
                logging.warning(f"Failed to send Coursera navigation photo ({exc}), falling back to text.")

        if not sent:
            await message.answer(caption, reply_markup=kb, parse_mode="HTML")
        return

    is_meta_gemini = bool(
        payload
        and (
            payload.startswith("gemini")
            or payload.startswith("meta")
            or "gemini" in payload
        )
    )

    if is_meta_gemini:
        await state.clear()
        await _register_user(message, source=payload)

        async with SessionLocal() as session:
            products = await repo.search_products(session, "Gemini", limit=20)

            product_12m = next(
                (
                    p for p in products
                    if "gemini" in p.name.lower()
                    and ("12" in p.name.lower() or "pro" in p.name.lower() or "year" in p.name.lower())
                ),
                None,
            )
            product_6m = next(
                (
                    p for p in products
                    if "gemini" in p.name.lower()
                    and ("6" in p.name.lower() or "plus" in p.name.lower())
                ),
                None,
            )

            if not product_12m and products:
                product_12m = products[0]
            if not product_6m and len(products) > 1:
                product_6m = products[1]

        first_name = message.from_user.first_name if message.from_user else "friend"
        safe_first_name = escape(first_name)

        p12_id = product_12m.id if product_12m else None
        p6_id = product_6m.id if product_6m else None

        price_12m = float(product_12m.price) if product_12m else 6.99
        price_6m = float(product_6m.price) if product_6m else 2.89

        caption = (
            f"✨ <b>GOOGLE GEMINI AI PLANS — PRIMEHUB</b>\n"
            f"<i>⚡ Instant Auto Delivery • Verified Official Plans</i>\n\n"
            f"Welcome, <b>{safe_first_name}</b>! Select your exclusive plan below:\n\n"
            f"🚀 <b>Gemini AI Pro 12 Months — ₹599</b>\n"
            f"• <b>5TB Cloud Storage</b> (Drive, Photos & Gmail)\n"
            f"• <b>1,000 Google Flow Credits</b> Every Month\n"
            f"• <b>Antigravity Access</b> (3.8 Flash High Model)\n"
            f"• Add up to 5 family members\n"
            f"• <i>💳 Requires any valid Visa/Mastercard debit or credit card, or virtual card</i>\n\n"
            f"⚡ <b>Gemini AI Plus 6 Months — ₹249</b>\n"
            f"• <b>400GB Cloud Storage</b> + 250 Flow Credits\n"
            f"• <b>Gemini Advanced:</b> 3.1 Pro, 3.5 & 3.6 Flash\n"
            f"• Add up to 5 family members\n"
            f"• <b>✅ NO CARD NEEDED</b> (Single-click activation)\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ <b>Important:</b> Works on <b>Fresh Gmail accounts only</b>.\n"
            f"🛡️ <b>2-Hour Hold Link Warranty</b> | <b>7-Day Warranty After Activation</b>\n\n"
            f"👇 <i>Choose your plan to pay instantly via UPI, Binance, USDT or Wallet:</i>"
        )

        kb = meta_gemini_dual_kb(
            product_12m_id=p12_id,
            price_12m=price_12m,
            inr_12m=599,
            product_6m_id=p6_id,
            price_6m=price_6m,
            inr_6m=249,
        )

        sent = False
        photo_to_send = None
        import os
        local_static_img = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "gemini_banner.jpg")
        if not os.path.exists(local_static_img):
            local_static_img = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "gemini_poster.jpg")
        if not os.path.exists(local_static_img):
            local_static_img = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "gemini_model.jpg")
        if os.path.exists(local_static_img):
            from aiogram.types import FSInputFile
            photo_to_send = FSInputFile(local_static_img)

        if photo_to_send:
            try:
                if len(caption) <= 1024:
                    await message.answer_photo(
                        photo_to_send,
                        caption=caption,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
                else:
                    await message.answer_photo(photo_to_send)
                    await message.answer(
                        caption,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
                sent = True
            except Exception as exc:
                logging.warning(f"Failed to send Gemini navigation photo ({exc}), falling back to text.")

        if not sent:
            try:
                await message.answer(
                    caption,
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            except Exception as exc:
                logging.warning(f"Failed to send HTML navigation message ({exc}), falling back to plain text.")
                plain_caption = (
                    "🔥 GOOGLE GEMINI AI PLANS — PRIMEHUB\n\n"
                    "1. Gemini AI Pro 12 Months — ₹599 (5TB + Antigravity)\n"
                    "2. Gemini AI Plus 6 Months — ₹249 (No Card Needed)\n\n"
                    "Works on fresh Gmail accounts only.\n"
                    "Instant Delivery • Full Replacement Warranty"
                )
                await message.answer(plain_caption, reply_markup=kb)
        return

    # 2. Universal Product / Category Deep Link (e.g. ?start=p_12, ?start=chatgpt, ?start=spotify)
    if payload and not payload.startswith("ref_"):
        await state.clear()
        await _register_user(message, source=payload)

        matched_product = None
        target_category = None

        if payload.startswith("cat_"):
            target_category = payload[4:].strip()

        async with SessionLocal() as session:
            pid = None
            if payload.startswith("p_") and payload[2:].isdigit():
                pid = int(payload[2:])
            elif payload.startswith("prod_") and payload[5:].isdigit():
                pid = int(payload[5:])
            elif payload.isdigit():
                pid = int(payload)

            if pid:
                p = await repo.get_product(session, pid)
                if p and p.active:
                    matched_product = p
            elif not target_category:
                clean_term = payload.replace("_", " ").replace("-", " ").strip()
                candidates = await repo.search_products(session, clean_term, limit=10)
                if candidates:
                    matched_product = candidates[0]

            if matched_product:
                from app.handlers.user import product_available_stock, product_caption
                available_stock = await product_available_stock(session, matched_product)
                caption = product_caption(matched_product, available_stock)
                kb = product_kb(matched_product.id, available_stock, category=matched_product.category)

                sent = False
                if matched_product.image_file_id:
                    try:
                        await message.answer_photo(
                            photo=matched_product.image_file_id,
                            caption=caption,
                            reply_markup=kb,
                            parse_mode="HTML",
                        )
                        sent = True
                    except Exception as exc:
                        logging.warning(f"Failed to send deep link photo for #{matched_product.id}: {exc}")

                if not sent:
                    await message.answer(
                        text=caption,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
                return

            if target_category:
                from app.handlers.user import product_stock_map, product_list_kb
                cat_products = await repo.list_products_by_category(session, target_category)
                if cat_products:
                    stock_counts = await product_stock_map(session, cat_products)
                    hide_oos = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
                    visible_prods = [p for p in cat_products if stock_counts.get(p.id, 0) > 0] if hide_oos else cat_products
                    msg_text = f"📂 <b>{escape(target_category)}</b>"
                    if not visible_prods:
                        msg_text += "\n\n<i>⚠️ All items in this category are currently out of stock. Check back soon or browse All Products!</i>"
                    await message.answer(
                        msg_text,
                        reply_markup=product_list_kb(visible_prods, stock_counts, hide_out_of_stock=hide_oos),
                        parse_mode="HTML",
                    )
                    return


    await _show_home(message, state)

@router.message(Command("menu"))
async def menu_command(message: Message, state: FSMContext) -> None:
    await _show_home(message, state)


@router.message(Command("shop"))
async def shop_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _register_user(message)
    from app.handlers.user import product_stock_map
    async with SessionLocal() as session:
        categories = await repo.list_categories(session)
        all_prods = await repo.list_products(session, only_active=True)
        try:
            stock_counts = await product_stock_map(session, all_prods)
        except Exception as exc:
            logging.warning(f"Error fetching stock counts in shop_command: {exc}")
            stock_counts = {}
        stock_totals: dict[str, int] = {}
        all_stock = 0
        for p in all_prods:
            stk = max(0, int(stock_counts.get(p.id, 0)))
            stock_totals[p.category] = max(0, int(stock_totals.get(p.category, 0)) + stk)
            all_stock += stk
    if not categories:
        await message.answer("No products are available yet.", reply_markup=main_menu_kb())
        return
    await message.answer(
        "📂 <b>Choose a category</b>",
        reply_markup=categories_kb(categories, stock_totals, all_stock),
        parse_mode="HTML",
    )


@router.message(Command("wallet"))
async def wallet_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _register_user(message)
    async with SessionLocal() as session:
        balance = await repo.wallet_balance(session, message.from_user.id)
    await message.answer(
        "💰 <b>Prime Hub Wallet</b>\n\n"
        f"Available balance: <b>${balance:.2f}</b>\n\n"
        "Wallet purchases are confirmed and delivered instantly.",
        reply_markup=wallet_home_kb(),
        parse_mode="HTML",
    )


@router.message(Command("order", "orders"))
async def orders_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    parts = (message.text or "").split()
    if len(parts) >= 2 and parts[1].isdigit() and message.from_user and is_admin(message.from_user.id):
        from app.handlers.admin import render_order_card
        order_id = int(parts[1])
        async with SessionLocal() as session:
            text, markup = await render_order_card(session, order_id)
        await message.answer(text, reply_markup=markup, parse_mode="HTML")
        return

    await _register_user(message)
    async with SessionLocal() as session:
        orders = await repo.user_orders(session, message.from_user.id, limit=20)

    if not orders:
        await message.answer(
            "📦 <b>Order History</b>\n\nYou do not have any completed purchases yet.",
            reply_markup=main_menu_kb(),
            parse_mode="HTML",
        )
        return

    await message.answer(
        "📦 <b>Order History</b>\n\nSelect a completed order to view full details:",
        reply_markup=order_history_kb(orders),
        parse_mode="HTML",
    )


@router.message(Command("profile"))
async def profile_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _register_user(message)
    async with SessionLocal() as session:
        balance = await repo.wallet_balance(session, message.from_user.id)
        orders = await repo.user_orders(session, message.from_user.id, limit=100)

    username = f"@{message.from_user.username}" if message.from_user.username else "Not set"
    completed = sum(1 for order in orders if order.status in {"paid", "finished", "delivered"} or order.delivered)
    await message.answer(
        "👤 <b>My Profile</b>\n\n"
        f"Name: <b>{message.from_user.full_name}</b>\n"
        f"Username: <b>{username}</b>\n"
        f"Telegram ID: <code>{message.from_user.id}</code>\n"
        f"Wallet balance: <b>${balance:.2f}</b>\n"
        f"Total orders: <b>{len(orders)}</b>\n"
        f"Completed orders: <b>{completed}</b>",
        parse_mode="HTML",
    )




@router.callback_query(F.data == "growth:referral")
async def growth_referral_callback(call: CallbackQuery):
    async with SessionLocal() as session:
        await repo.upsert_user(session, call.from_user)
        code = await repo.ensure_referral_code(session, call.from_user.id)
        invited, earned = await repo.referral_stats(session, call.from_user.id)
    me = await call.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{code}"
    await call.message.answer(
        f"🎁 <b>Referral Program</b>\n\n<code>{link}</code>\n\nInvited: <b>{invited}</b>\nEarned: <b>${earned:.2f}</b>",
        parse_mode="HTML",
    )
    await call.answer()


@router.message(Command("channel"))
async def channel_command(message: Message):
    chan_link = settings.channel_link
    await message.answer(
        "📢 <b>Prime Hub Official Channel</b>\n\n"
        "Join our official Telegram channel for exclusive flash sales, restock updates, and coupon codes!\n\n"
        f"👉 <a href='{chan_link}'>Tap here to join @Primehubus</a>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Open Prime Hub Channel", url=chan_link)],
            [InlineKeyboardButton(text="🏠 Home", callback_data="home")],
        ]),
        parse_mode="HTML",
    )


@router.callback_query(F.data.in_(["growth:loyalty", "growth:channel"]))
async def growth_channel_callback(call: CallbackQuery):
    chan_link = settings.channel_link
    await call.message.answer(
        "📢 <b>Prime Hub Official Channel</b>\n\n"
        "Join our official Telegram channel for flash sales and daily updates:\n"
        f"👉 <a href='{chan_link}'>Join Prime Hub Channel</a>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Open Prime Hub Channel", url=chan_link)],
        ]),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(F.data == "gemini_guide")
async def cb_gemini_guide(call: CallbackQuery):
    await call.answer()
    guide_text = (
        "📖 <b>STEP-BY-STEP ACTIVATION GUIDE</b>\n\n"
        "🚨 <b>RULE #1 — READ BEFORE STARTING:</b>\n"
        "All activation links work <b>ONLY on clean / fresh Google accounts</b> (no active Google One subscription).\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡ <b>PLAN 1: GEMINI AI PLUS 6 MONTHS (₹249)</b>\n"
        "<i>✅ NO CREDIT OR DEBIT CARD NEEDED</i>\n\n"
        "1️⃣ Copy the activation link delivered to you in this bot.\n"
        "2️⃣ Open Google Chrome on your device with your <b>fresh Gmail account</b> logged in.\n"
        "3️⃣ Paste the link into Chrome and press Enter.\n"
        "4️⃣ Click <b>Activate Plan / Redeem</b> — Done! Your 6-month plan is active immediately.\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "🚀 <b>PLAN 2: GEMINI AI PRO 12 MONTHS (₹599)</b>\n"
        "<i>💳 Requires any valid Visa/Mastercard debit or credit card, or virtual card</i>\n\n"
        "1️⃣ <b>Connect to a USA VPN</b> on your phone or laptop (Keep connected throughout).\n"
        "2️⃣ Open Google Student Offer: <code>https://gemini.google/students/</code>\n"
        "3️⃣ Sign in with your fresh Google account & click <b>Claim Student Offer</b>.\n"
        "4️⃣ You will be redirected to the SheerID verification page. <b>Copy the FULL URL</b> from your browser's address bar.\n"
        "5️⃣ Open: <code>https://www.geminipass.si/</code>\n"
        "6️⃣ Paste the CDK key received in bot into 'Access Key (CDKey)' field.\n"
        "7️⃣ Paste your copied SheerID URL into 'SheerID Verification Link' field & click <b>Start Verification</b>.\n"
        "8️⃣ Once approved, click <b>Open Student Offer Claim Link</b>.\n"
        "9️⃣ Add your card details, confirm subscription, and enjoy 5TB + Gemini Advanced!\n\n"
        "🛡️ <b>WARRANTIES:</b>\n"
        "• <b>2-Hour Hold Link Warranty:</b> Please redeem within 6 hours of purchase.\n"
        "• <b>7-Day Warranty After Activation:</b> Replacement guarantee if any issue arises."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Need Help? Contact Live Support", callback_data="help:home")],
        [InlineKeyboardButton(text="🛍 Browse All Products", callback_data="shop")],
    ])
    await call.message.answer(guide_text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "coursera_guide")
async def cb_coursera_guide(call: CallbackQuery):
    await call.answer()
    guide_text = (
        "🎓 <b>HOW YOUR COURSERA / EDX PRIVATE ACCOUNT WORKS</b>\n\n"
        "1️⃣ <b>Instant Credentials Delivery:</b>\n"
        "Right after payment via UPI or Crypto, this bot delivers your ready-to-use <b>Email &amp; Password</b>.\n\n"
        "2️⃣ <b>100% Private Access:</b>\n"
        "You receive a dedicated private account — nobody else shares your login or progress.\n\n"
        "3️⃣ <b>Certificates on Your Own Name:</b>\n"
        "Log in → Go to <b>Settings / Name Verification</b> → Enter your full name. Every course certificate you complete will display your name!\n\n"
        "🛡️ <b>1-Month Warranty:</b>\n"
        "Both <b>Coursera Premium 12 Months (₹650)</b> and <b>edX Premium Org+ 12 Months (₹450)</b> include a 1-month warranty with fast 24/7 support."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛍 Explore More Tools (ChatGPT, Canva...)", callback_data="shop")],
        [InlineKeyboardButton(text="💬 Contact Live Support", callback_data="help:home")],
    ])
    await call.message.answer(guide_text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "growth:recommend")
async def growth_recommend_callback(call: CallbackQuery):
    async with SessionLocal() as session:
        products = await repo.recommendations(session, call.from_user.id)
    rows = [[InlineKeyboardButton(text=f"{p.name} · ${float(p.price):.2f}", callback_data=f"product:{p.id}")] for p in products]
    if not rows:
        await call.answer("No recommendations yet.", show_alert=True); return
    await call.message.answer("🧠 <b>Recommended for You</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")
    await call.answer()
