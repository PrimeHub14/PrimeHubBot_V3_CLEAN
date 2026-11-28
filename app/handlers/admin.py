from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from html import escape
import logging
import re

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import repo
from app.db.session import SessionLocal
from app.services.delivery import deliver_order
from app.services.loot_paglu import LootPagluClient, LootPagluError, live_stock, is_paglu_product
from app.services.announcements import notify_restock
from app.utils.security import is_admin

router = Router()


class AddProduct(StatesGroup):
    category = State()
    name = State()
    price = State()
    description = State()
    image = State()
    delivery = State()
    is_file_id = State()


class EditProduct(StatesGroup):
    value = State()


class ManualDelivery(StatesGroup):
    content = State()


EDITABLE_FIELDS = {
    "name": "Name",
    "price": "Price",
    "category": "Category",
    "description": "Description",
    "image": "Image",
    "delivery": "Delivery content",
    "delivery_note": "Delivery note",
}


def admin_only(message: Message) -> bool:
    return bool(message.from_user and is_admin(message.from_user.id))


async def existing_categories() -> list[str]:
    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)
    return sorted({p.category.strip() for p in products if p.category and p.category.strip() and not p.category.strip().startswith("/")})


def category_choice_kb(categories: list[str], prefix: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"📂 {category}", callback_data=f"{prefix}:{index}")] for index, category in enumerate(categories)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def edit_product_kb(product_id: int, active: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📝 Name", callback_data=f"editproduct:{product_id}:name"),
                InlineKeyboardButton(text="💵 Price", callback_data=f"editproduct:{product_id}:price"),
            ],
            [
                InlineKeyboardButton(text="📂 Category", callback_data=f"editproduct:{product_id}:category"),
                InlineKeyboardButton(text="📄 Description", callback_data=f"editproduct:{product_id}:description"),
            ],
            [
                InlineKeyboardButton(text="🖼 Image", callback_data=f"editproduct:{product_id}:image"),
                InlineKeyboardButton(text="📦 Delivery", callback_data=f"editproduct:{product_id}:delivery"),
            ],
            [
                InlineKeyboardButton(text="📘 Delivery Note", callback_data=f"editproduct:{product_id}:delivery_note"),
            ],
            [
                InlineKeyboardButton(
                    text="🔴 Disable" if active else "🟢 Enable",
                    callback_data=f"toggleproduct:{product_id}",
                )
            ],
            [InlineKeyboardButton(text="✖ Close", callback_data="editproduct:close")],
        ]
    )


def admin_main_dashboard_kb(hide_oos: bool = False) -> InlineKeyboardMarkup:
    oos_text = "🙈 Auto-Hide 0-Stock: ON" if hide_oos else "👀 Auto-Hide 0-Stock: OFF"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Growth & Sales KPI", callback_data="admin_nav:growth"),
                InlineKeyboardButton(text="👥 Customer Analytics", callback_data="admin_nav:customers"),
            ],
            [
                InlineKeyboardButton(text="📦 Out-of-Stock Manager", callback_data="admin_nav:oos"),
                InlineKeyboardButton(text="💰 Wallet Users", callback_data="admin_nav:walletusers"),
            ],
            [
                InlineKeyboardButton(text="🚀 Viral Promo Tools", callback_data="admin_nav:promotools"),
                InlineKeyboardButton(text="👥 Traffic Attribution", callback_data="admin_nav:sources"),
            ],
            [
                InlineKeyboardButton(text=oos_text, callback_data="admin_oos:toggle_autohide_main"),
                InlineKeyboardButton(text="🛒 Recent Orders", callback_data="admin_nav:orders"),
            ],
            [
                InlineKeyboardButton(text="🤖 Paglu Bot Status", callback_data="admin_nav:paglustatus"),
                InlineKeyboardButton(text="🔄 Check Restock Now", callback_data="admin_nav:checkrestock"),
            ],
            [
                InlineKeyboardButton(text="🤖 Cuppon'sHub Status", callback_data="admin_nav:cupponstatus"),
                InlineKeyboardButton(text="🛒 Cuppon Catalog", callback_data="admin_nav:cupponlist"),
            ],
            [
                InlineKeyboardButton(text="⚡ Smart Auto-Link All", callback_data="admin_nav:autolink"),
                InlineKeyboardButton(text="🌐 All Suppliers Status", callback_data="admin_nav:suppliers"),
            ],
            [
                InlineKeyboardButton(text="🚫 Blocked Users", callback_data="admin_nav:blockedusers"),
                InlineKeyboardButton(text="📢 Broadcast to Users", callback_data="admin_nav:broadcast"),
            ],
            [
                InlineKeyboardButton(text="✖ Close", callback_data="admin_nav:close"),
            ],
        ]
    )


async def render_outofstock_dashboard(session: AsyncSession) -> tuple[str, InlineKeyboardMarkup]:
    all_products = await repo.list_products(session, only_active=False)
    from app.handlers.user import product_stock_map
    stock_map = await product_stock_map(session, all_products)
    hide_oos = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)

    in_stock = []
    out_of_stock = []
    for p in all_products:
        stk = int(stock_map.get(p.id, 0))
        if stk > 0:
            in_stock.append((p, stk))
        else:
            out_of_stock.append((p, stk))

    status_badge = "🟢 ENABLED (Auto-Hidden from Store)" if hide_oos else "🔴 DISABLED (Showing with 'OUT OF STOCK' tag)"

    text = (
        "📦 <b>Out-of-Stock Management Dashboard</b>\n\n"
        "📊 <b>Inventory Health:</b>\n"
        f"• Total Products: <b>{len(all_products)}</b>\n"
        f"• 🟢 In Stock: <b>{len(in_stock)}</b>\n"
        f"• 🔴 Out of Stock: <b>{len(out_of_stock)}</b>\n\n"
        f"⚙️ <b>Store Auto-Hide 0-Stock:</b> {status_badge}\n"
        "<i>When Enabled, buyers will only see in-stock products in the shop!</i>\n\n"
        f"👇 <b>Manage Out-of-Stock Products ({len(out_of_stock)}):</b>\n"
    )

    if not out_of_stock:
        text += "🎉 <i>All products currently have stock! Nothing is out of stock.</i>\n"
    else:
        for p, _ in out_of_stock[:15]:
            status_text = "🟢 Active in DB" if p.active else "🔴 Disabled in DB"
            text += f"• <b>{escape(p.name)}</b> (ID #{p.id}) — ${float(p.price):.2f} [{status_text}]\n"
        if len(out_of_stock) > 15:
            text += f"<i>...and {len(out_of_stock) - 15} more.</i>\n"

    rows = [
        [
            InlineKeyboardButton(
                text="🙈 Auto-Hide: Turn ON" if not hide_oos else "👀 Auto-Hide: Turn OFF",
                callback_data="admin_oos:toggle_autohide",
            ),
        ],
        [
            InlineKeyboardButton(text="🚫 Bulk Disable All 0-Stock", callback_data="admin_oos:bulk_disable"),
            InlineKeyboardButton(text="✅ Bulk Enable All Products", callback_data="admin_oos:bulk_enable"),
        ],
    ]

    for p, _ in out_of_stock[:12]:
        btn_action = "🔴 Disable" if p.active else "🟢 Enable"
        rows.append([
            InlineKeyboardButton(
                text=f"{btn_action} #{p.id} {p.name[:20]}",
                callback_data=f"admin_oos:toggle:{p.id}",
            ),
            InlineKeyboardButton(
                text="➕ Add Stock",
                callback_data=f"admin_oos:addstock:{p.id}",
            ),
        ])

    rows.append([
        InlineKeyboardButton(text="🔄 Refresh", callback_data="admin_oos:refresh"),
        InlineKeyboardButton(text="🔙 Admin Panel", callback_data="admin_nav:main"),
    ])

    return text, InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(Command("admin"))
async def admin(message: Message):
    if not admin_only(message):
        uid = message.from_user.id if message.from_user else "unknown"
        await message.answer(
            f"⛔ <b>Access Restricted</b>\n\n"
            f"Your Telegram ID is <code>{uid}</code>.\n"
            f"You are not configured as an administrator in ADMIN_IDS.\n"
            f"Contact the bot owner or add your ID in Railway environment variables.",
            parse_mode="HTML",
        )
        return
    async with SessionLocal() as session:
        hide_oos = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
    oos_indicator = "🟢 Auto-Hidden from Store" if hide_oos else "🔴 Visible with 'OUT OF STOCK' badge"
    await message.answer(
        "👤 <b>Prime Hub Admin Control Center</b>\n\n"
        f"⚙️ <b>Auto-Hide 0-Stock:</b> <b>{oos_indicator}</b>\n\n"
        "📦 <b>Order & Delivery Management:</b>\n"
        "/adminorders - Recent orders dashboard\n"
        "/order ORDER_ID - Inspect order details & customer info\n"
        "/deliver ORDER_ID - Instant delivery of any order\n"
        "/delivermanual ORDER_ID [text] - Send custom credentials\n"
        f"/setupi UPI_ID - Update receiving UPI ID (Current: <code>{escape(settings.UPI_ID)}</code>)\n"
        "/stats - Store sales & user statistics\n"
        "/reports - Sales reports by date range\n"
        "/solddata - Exact sold-item ledger & CSV export\n\n"
        "🛍️ <b>Catalog & Out-of-Stock Controls:</b>\n"
        "/outofstock - <b>Out-of-Stock Manager</b> (disable/enable/hide)\n"
        "/toggleoutofstock - Quick toggle auto-hiding 0-stock products\n"
        "/addproduct - Add product\n"
        "/listproducts - List products\n"
        "/editproduct PRODUCT_ID - Edit product\n"
        "/moveproduct PRODUCT_ID - Move product to category\n"
        "/delproduct PRODUCT_ID - Disable product\n"
        "/addstock PRODUCT_ID - Add stock (paste text or upload .txt file)\n"
        "/importstock PRODUCT_ID - Import stock from file\n"
        "/stock PRODUCT_ID - Check available stock\n"
        "/removestock PRODUCT_ID QTY - Reduce stock\n"
        "/disablestock PRODUCT_ID - Use reusable delivery\n"
        "/editnote PRODUCT_ID - Set customer instructions\n"
        "/viewnote PRODUCT_ID - View customer instructions\n\n"
        "🚀 <b>Growth & Marketing (Fast Scaling):</b>\n"
        "/growth - Growth & Sales KPI Dashboard\n"
        "/promotools - Trackable promo links & copy-paste offer templates\n"
        "/sources - Traffic acquisition & revenue per channel\n"
        "/hotdemand - High-demand out-of-stock items customers want\n"
        "/leads - Recover abandoned / unpaid orders\n\n"
        "👥 <b>Customer Analytics & Retargeting:</b>\n"
        "/customers - Sales funnel metrics (Buyers, Cart Abandoners, Non-Buyers)\n"
        "/walletusers - View users with unspent wallet balances\n"
        "/block USER_ID [reason] - Suspend user from bot\n"
        "/unblock USER_ID - Unblock/restore user\n"
        "/blockedusers - List all suspended users\n"
        "/broadcast_wallet MESSAGE - Send special deal to wallet balance holders\n"
        "/broadcast_abandoned MESSAGE - Send discount note to cart abandoners\n"
        "/broadcast_nonbuyers MESSAGE - Send welcome note to users who haven't ordered\n\n"
        "📢 <b>Broadcasts & Support:</b>\n"
        "/announceproduct PRODUCT_ID - Announce new product to channels\n"
        "/announcerestock PRODUCT_ID [UNITS] - Send restock alert to channels & subscribers\n"
        "/postchannel MESSAGE - Post offer/update to Prime Hub channel\n"
        "/announce MESSAGE - Post to all update chats\n"
        "/broadcast - Send broadcast to users\n"
        "/ticketsadmin - Open support tickets\n"
        "/replyticket ID MESSAGE - Reply to a ticket\n\n"
        "🌐 <b>VenteBot Integration:</b>\n"
        "/ventelist [search] - Browse & search VenteBot products\n"
        "/venteinfo ID - View item details & supplier stock\n"
        "/ventelink PRIMEHUB_ID VENTE_ID - Connect product\n"
        "/venteunlink PRIMEHUB_ID - Unlink product\n"
        "/venteme - Check VenteBot balance & status\n"
        "/ventetest - Run live connection & latency diagnostic\n"
        "/venteseturl URL - Update VenteBot API URL\n"
        "/ventesetkey KEY - Update VenteBot API Key\n"
        "/venterecheck ORDER_ID - Check status & auto-deliver pending activation order\n"
        "/ventestatus - Overview of all products & live link status\n"
        "/ventefile - Download full catalogue as .txt file\n\n"
        "🤖 <b>Paglu Shop Bot Integration:</b>\n"
        "/paglustatus - Smart Fallback status & all linked products\n"
        "/paglulist - Browse all Paglu services, stock & wholesale rates\n"
        "/paglulink auto - Auto-link Adobe, Apple Music, Spotify, Gemini\n"
        "/paglulink PRIMEHUB_ID SERVICE_ID - Connect product manually\n"
        "/pagluunlink [PRIMEHUB_ID] - Disconnect Paglu bot\n"
        "/paglutest - Test Paglu API connectivity & wallet balance\n\n"
        "⚡ <b>Unified Supplier Management:</b>\n"
        "/autolink - Automatically connect all products to live suppliers with stock\n"
        "/suppliers - Health & connection overview of Cuppon, Paglu & Vente\n\n"
        "🛒 <b>Cuppon'sHub Bot Integration (@Cupponbot):</b>\n"
        "/cupponstatus - Overview of all products & live Cuppon stock\n"
        "/cupponlist [search] - Browse Cuppon products, keys & rates\n"
        "/cupponlink PRIMEHUB_ID CUPPON_KEY - Link Prime Hub product to Cuppon'sHub\n"
        "/cupponunlink PRIMEHUB_ID - Unlink product\n"
        "/cupponme - Check Cuppon'sHub USDT wallet balance & status\n"
        "/cupponrecheck ORDER_ID - Re-check or retry pending Cuppon order\n\n"
        "🔄 <b>Supplier Stock Monitor (15-min auto):</b>\n"
        "/checkrestock - Manually check Paglu, Vente & Cuppon'sHub for new stock & trigger alerts\n\n"
        "👇 <i>Use interactive buttons below for 1-tap navigation:</i>",
        reply_markup=admin_main_dashboard_kb(hide_oos),
        parse_mode="HTML",
    )


@router.message(Command("outofstock", "stockmanager", "oos"))
async def outofstock_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        text, kb = await render_outofstock_dashboard(session)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("toggleoutofstock", "hideoutofstock"))
async def toggle_outofstock_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        current = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
        new_val = not current
        await repo.set_setting_bool(session, "hide_out_of_stock", new_val)
    status_str = "ENABLED 🟢 (0-stock products are hidden from customers)" if new_val else "DISABLED 🔴 (0-stock products show in store with OUT OF STOCK badge)"
    await message.answer(f"✅ Auto-Hide Out-of-Stock is now: <b>{status_str}</b>", parse_mode="HTML")


@router.callback_query(F.data == "admin_oos:toggle_autohide")
async def cb_toggle_autohide(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        current = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
        new_val = not current
        await repo.set_setting_bool(session, "hide_out_of_stock", new_val)
        text, kb = await render_outofstock_dashboard(session)
    alert_msg = "✅ Auto-Hide ON: Out-of-stock items hidden from store!" if new_val else "✅ Auto-Hide OFF: Out-of-stock items visible in store."
    await call.answer(alert_msg, show_alert=True)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data == "admin_oos:toggle_autohide_main")
async def cb_toggle_autohide_main(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        current = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
        new_val = not current
        await repo.set_setting_bool(session, "hide_out_of_stock", new_val)
    alert_msg = "✅ Auto-Hide ON: Out-of-stock items hidden from store!" if new_val else "✅ Auto-Hide OFF: Out-of-stock items visible in store."
    await call.answer(alert_msg, show_alert=True)
    try:
        await call.message.edit_reply_markup(reply_markup=admin_main_dashboard_kb(new_val))
    except Exception:
        pass


@router.callback_query(F.data == "admin_oos:bulk_disable")
async def cb_bulk_disable_oos(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        all_products = await repo.list_products(session, only_active=False)
        from app.handlers.user import product_stock_map
        stock_map = await product_stock_map(session, all_products)
        oos_ids = [p.id for p in all_products if int(stock_map.get(p.id, 0)) <= 0 and p.active]
        updated = await repo.bulk_set_products_active(session, oos_ids, False)
        text, kb = await render_outofstock_dashboard(session)
    await call.answer(f"🚫 Disabled {updated} out-of-stock products in DB.", show_alert=True)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data == "admin_oos:bulk_enable")
async def cb_bulk_enable_all(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        all_products = await repo.list_products(session, only_active=False)
        all_ids = [p.id for p in all_products if not p.active]
        updated = await repo.bulk_set_products_active(session, all_ids, True)
        text, kb = await render_outofstock_dashboard(session)
    await call.answer(f"✅ Enabled {updated} products in DB.", show_alert=True)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data.startswith("admin_oos:toggle:"))
async def cb_toggle_single_product(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    pid = int(call.data.split(":")[2])
    async with SessionLocal() as session:
        prod = await repo.toggle_product_active(session, pid)
        text, kb = await render_outofstock_dashboard(session)
    if not prod:
        await call.answer("Product not found.", show_alert=True)
        return
    status_label = "ENABLED 🟢" if prod.active else "DISABLED 🔴"
    await call.answer(f"#{prod.id} {prod.name[:20]} is now {status_label}", show_alert=True)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data.startswith("admin_oos:addstock:"))
async def cb_addstock_prompt(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    pid = int(call.data.split(":")[2])
    async with SessionLocal() as session:
        prod = await repo.get_product(session, pid)
    p_name = prod.name if prod else f"Product #{pid}"
    await call.answer()
    await call.message.answer(
        f"📦 <b>To add stock for {escape(p_name)} (ID #{pid}):</b>\n\n"
        f"<b>Option 1: Add Credentials via text or file:</b>\n"
        f"<code>/addstock {pid}</code> (paste stock credentials or upload .txt file)\n\n"
        f"<b>Option 2: Link with Paglu Shop Bot API:</b>\n"
        f"<code>/paglulink {pid} SERVICE_ID</code>\n\n"
        f"<b>Option 3: Use Reusable/Manual Delivery:</b>\n"
        f"<code>/disablestock {pid}</code>",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin_oos:refresh")
async def cb_oos_refresh(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        text, kb = await render_outofstock_dashboard(session)
    await call.answer("🔄 Out-of-stock data refreshed!")
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data == "admin_nav:main")
async def cb_admin_nav_main(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        hide_oos = await repo.get_setting_bool(session, "hide_out_of_stock", default=False)
    oos_indicator = "🟢 Auto-Hidden from Store" if hide_oos else "🔴 Visible with 'OUT OF STOCK' badge"
    msg_text = (
        "👤 <b>Prime Hub Admin Control Center</b>\n\n"
        f"⚙️ <b>Auto-Hide 0-Stock:</b> <b>{oos_indicator}</b>\n\n"
        "📦 <b>Order & Delivery Management:</b>\n"
        "/adminorders - Recent orders dashboard\n"
        "/order ORDER_ID - Inspect order details & customer info\n"
        "/deliver ORDER_ID - Instant delivery of any order\n"
        "/delivermanual ORDER_ID [text] - Send custom credentials\n"
        f"/setupi UPI_ID - Update receiving UPI ID (Current: <code>{escape(settings.UPI_ID)}</code>)\n"
        "/stats - Store sales & user statistics\n"
        "/reports - Sales reports by date range\n"
        "/solddata - Exact sold-item ledger & CSV export\n\n"
        "🛍️ <b>Catalog & Out-of-Stock Controls:</b>\n"
        "/outofstock - <b>Out-of-Stock Manager</b> (disable/enable/hide)\n"
        "/toggleoutofstock - Quick toggle auto-hiding 0-stock products\n"
        "/addproduct - Add product\n"
        "/listproducts - List products\n"
        "/editproduct PRODUCT_ID - Edit product\n"
        "/delproduct PRODUCT_ID - Disable product\n"
        "/addstock PRODUCT_ID - Add stock\n\n"
        "🚀 <b>Growth & Marketing (Fast Scaling):</b>\n"
        "/growth - Growth & Sales KPI Dashboard\n"
        "/promotools - Trackable promo links & copy-paste offer templates\n"
        "/sources - Traffic acquisition & revenue per channel\n"
        "/hotdemand - High-demand out-of-stock items customers want\n"
        "/leads - Recover abandoned / unpaid orders\n\n"
        "👇 <i>Use interactive buttons below for 1-tap navigation:</i>"
    )
    await call.answer()
    try:
        await call.message.edit_text(msg_text, reply_markup=admin_main_dashboard_kb(hide_oos), parse_mode="HTML")
    except Exception:
        await call.message.answer(msg_text, reply_markup=admin_main_dashboard_kb(hide_oos), parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:oos")
async def cb_admin_nav_oos(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        text, kb = await render_outofstock_dashboard(session)
    await call.answer()
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await call.message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:orders")
async def cb_admin_nav_orders(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    async with SessionLocal() as session:
        orders = await repo.list_recent_orders(session, limit=10)
    if not orders:
        await call.message.answer("📦 No recent orders found.")
        return
    lines = ["📦 <b>Recent Orders Dashboard:</b>\n"]
    for o in orders:
        dt = o.created_at.strftime("%d %b %H:%M") if o.created_at else ""
        p_name = o.product.name if o.product else f"ID #{o.product_id}"
        lines.append(f"• <b>Order #{o.id}</b> — {escape(p_name[:20])} (${float(o.amount):.2f}) [{escape(o.status)}] {dt}\n  👉 Inspect: /order {o.id}")
    await call.message.answer("\n".join(lines), parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:paglustatus")
async def cb_admin_nav_paglustatus(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    client = LootPagluClient()
    wallet_info = await client.get_wallet_balance()
    services = await client.get_services()
    async with SessionLocal() as session:
        linked_prods = await repo.list_paglu_linked_products(session)
    text = (
        "🤖 <b>Loot Paglu Supplier Status:</b>\n\n"
        f"API URL: <code>{escape(client.base_url)}</code>\n"
        f"Wallet Balance: <b>{wallet_info.get('formatted_balance', 'N/A')}</b>\n"
        f"Wholesale Services: <b>{len(services)} available</b>\n"
        f"Prime Hub Linked Products: <b>{len(linked_prods)} active</b>\n\n"
        "Commands:\n"
        "/paglulist - View all services & live stock\n"
        "/paglulink - Connect product"
    )
    await call.message.answer(text, parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:checkrestock")
async def cb_admin_nav_checkrestock(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer("Checking restock...")
    from app.services.restock_monitor import check_and_notify_restocks
    notified = await check_and_notify_restocks(call.bot)
    await call.message.answer(f"🔄 Restock scan complete! Sent alerts for <b>{notified}</b> products.", parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:cupponstatus")
async def cb_admin_nav_cupponstatus(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    from app.services.cupponshub import cupponshub_client
    if not cupponshub_client.is_configured():
        await call.message.answer("⚠️ Cuppon'sHub API Key is not set in Railway.\nPlease add <code>CUPPONSHUB_API_KEY</code>.", parse_mode="HTML")
        return

    try:
        balance = await cupponshub_client.get_balance()
        cuppon_prods = await cupponshub_client.get_products(force_refresh=True)
    except Exception as exc:
        await call.message.answer(f"❌ Could not connect to Cuppon'sHub: <code>{exc}</code>", parse_mode="HTML")
        return

    cuppon_dict = {str(p.get("key", "")).strip(): p for p in cuppon_prods if isinstance(p, dict) and p.get("key")}

    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)

    lines = [
        "🤖 <b>Cuppon'sHub Supplier Status (@Cupponbot):</b>\n",
        f"API URL: <code>{escape(cupponshub_client.base_url)}</code>",
        f"Wallet Balance: <b>${balance:.2f} USDT</b>",
        f"Wholesale Catalog: <b>{len(cuppon_prods)} products</b>\n",
    ]
    linked_count = 0
    for p in products:
        ch_key = getattr(p, "cupponshub_product_id", None)
        if ch_key and str(ch_key).strip() in cuppon_dict:
            linked_count += 1
            cp = cuppon_dict[str(ch_key).strip()]
            stock_val = cp.get("stock", 0)
            lines.append(f"• <b>#{p.id} {escape(p.name)}</b> ➔ <code>{escape(str(ch_key))}</code> ({stock_val} in stock)")

    lines.append(f"\nTotal Linked Products: <b>{linked_count}</b>\n")
    lines.append("Commands:")
    lines.append("/cupponlist - View all products, keys & live stock")
    lines.append("/cupponlink PRIMEHUB_ID CUPPON_KEY - Link product")
    lines.append("/cupponme - View account status")

    await call.message.answer("\n".join(lines), parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:cupponlist")
async def cb_admin_nav_cupponlist(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    from app.services.cupponshub import cupponshub_client
    if not cupponshub_client.is_configured():
        await call.message.answer("⚠️ Set <code>CUPPONSHUB_API_KEY</code> in Railway first.", parse_mode="HTML")
        return
    try:
        products = await cupponshub_client.get_products(force_refresh=False)
        lines = [
            f"🛒 <b>Cuppon'sHub Catalog</b> ({len(products)} products)\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        ]
        for p in products[:25]:
            key = p.get("key", "")
            name = p.get("name", "Unknown")
            stock = p.get("stock", 0)
            price = p.get("price_usdt_from") or p.get("price_usdt") or 0.0
            stock_str = f"🟢 {stock}" if stock and int(stock) > 0 else "🔴 0"
            lines.append(f"• <b>{escape(str(name))}</b> (${float(price):.2f} USDT, {stock_str})\n  Key: <code>{escape(str(key))}</code>")
        lines.append("\n👉 Link with: <code>/cupponlink PRIMEHUB_ID CUPPON_KEY</code>")
        await call.message.answer("\n".join(lines), parse_mode="HTML")
    except Exception as exc:
        await call.message.answer(f"❌ Error fetching catalogue: <code>{exc}</code>", parse_mode="HTML")


async def perform_autolink(session: AsyncSession) -> tuple[int, list[str]]:
    """Automatically maps unlinked or disconnected products to active suppliers with stock."""
    from app.services.cupponshub import cupponshub_client
    from app.services.loot_paglu import loot_paglu_client
    from app.services.ventebot import ventebot_client

    cuppon_prods = await cupponshub_client.get_products(force_refresh=True) if cupponshub_client.is_configured() else []
    paglu_prods = await loot_paglu_client.products(force_refresh=True) if loot_paglu_client.is_configured() else []
    vente_prods = await ventebot_client.get_products(force_refresh=True) if ventebot_client.is_configured() else []

    cuppon_by_key = {str(p.get("key", "")).strip().lower(): p for p in cuppon_prods if isinstance(p, dict) and p.get("key")}
    paglu_by_id = {str(s.get("service_id", "")).strip().lower(): s for s in paglu_prods if isinstance(s, dict) and s.get("service_id")}
    vente_by_id = {int(p.get("id")): p for p in vente_prods if isinstance(p, dict) and p.get("id")}

    all_products = await repo.list_products(session, only_active=False)
    linked_count = 0
    logs = []

    # Rules: (keywords, cuppon_keys, paglu_ids, vente_ids)
    # Ordered specific to general: matching more specific duration/variant first!
    catalog_rules = [
        # Gemini AI Plans
        (["gemini", "6 month"], ["gemini_plus_6_months"], [], [121, 117]),
        (["gemini", "6m"], ["gemini_plus_6_months"], [], [121, 117]),
        (["gemini", "12 month"], ["gemini_plus_12m_links"], [], [117, 121]),
        (["gemini", "12m"], ["gemini_plus_12m_links"], [], [117, 121]),
        (["gemini", "1 year"], ["gemini_plus_12m_links"], [], [117, 121]),
        (["gemini", "google one", "google ai"], ["gemini_plus_12m_links", "gemini_plus_6_months"], [], [121, 117]),

        # Apple Music & Services
        (["apple music", "5 month"], ["apple_music_5m"], ["paglu_2"], [127]),
        (["apple music", "5m"], ["apple_music_5m"], ["paglu_2"], [127]),
        (["apple music"], ["apple_music_5m"], ["paglu_2"], [127]),
        (["apple tv"], ["apple_tv_12_months", "apple_tv_plus_12m"], [], []),

        # Adobe Plans
        (["adobe express", "12 month"], ["adobe_express_12_month"], ["paglu_3"], []),
        (["adobe express", "12m"], ["adobe_express_12_month"], ["paglu_3"], []),
        (["adobe express"], ["adobe_express_12_month"], ["paglu_3"], []),
        (["adobe creative cloud", "3 month"], ["adobe_creative_cloud_pro_3m"], [], []),
        (["adobe creative cloud", "1 month"], ["adobe_creative_cloud_pro_1m"], [], []),
        (["adobe creative cloud"], ["adobe_creative_cloud_pro_3m", "adobe_creative_cloud_pro_1m"], [], []),
        (["adobe"], ["adobe_express_12_month"], ["paglu_3"], []),

        # CapCut
        (["capcut", "7 day"], ["capcut_pro_7d_500_crd_fw"], [], []),
        (["capcut", "7d"], ["capcut_pro_7d_500_crd_fw"], [], []),
        (["capcut", "1 month"], ["capcut_pro_1_month_fw"], [], []),
        (["capcut", "1m"], ["capcut_pro_1_month_fw"], [], []),
        (["capcut", "6 month"], ["capcut_pro_6_month_private"], [], []),
        (["capcut", "6m"], ["capcut_pro_6_month_private"], [], []),
        (["capcut"], ["capcut_pro_1_month_fw", "capcut_pro_7d_500_crd_fw", "capcut_pro_6_month_private"], [], []),

        # Canva
        (["canva", "admin"], ["canva_pro_admin_500_invitations"], [], []),
        (["canva", "panel"], ["canva_pro_admin_500_invitations"], [], []),
        (["canva", "private"], ["canva_pro_private_1_year"], [], []),
        (["canva", "1 year"], ["canva_pro_private_1_year"], [], []),
        (["canva"], ["canva_pro_1_month_team_invite", "canva_pro_admin_500_invitations"], [], []),

        # ElevenLabs
        (["elevenlabs", "12 month"], ["elevenreader_ultra_12_months"], [], [2, 119]),
        (["elevenlabs", "3 month"], [], [], [2, 119]),
        (["elevenlabs", "creator"], ["elevenreader_ultra_12_months"], [], [2, 119]),
        (["elevenlabs"], ["elevenreader_ultra_12_months"], [], [2, 119]),
        (["elevenreader", "eleven reader"], ["elevenreader_ultra_12_months"], [], [119]),

        # NordVPN & Surfshark
        (["nord vpn", "nordvpn"], ["nord_vpn_3m_account"], [], []),
        (["surfshark"], ["surfshark_vpn_2m"], [], []),

        # YouTube Premium
        (["youtube", "3m"], ["youtube_premium_3m_redeem"], [], [128]),
        (["youtube", "3 month"], ["youtube_premium_3m_redeem"], [], [128]),
        (["youtube"], ["youtube_premium_3m_redeem", "youtube_premium_1m"], [], [128]),

        # Spotify
        (["spotify"], ["spotify_3m_reedem_link"], [], []),

        # Notion
        (["notion"], ["notion_plus_12m", "notion_business_3m_coupon"], ["paglu_12"], []),

        # Office & Windows
        (["office 365", "microsoft 365", "m365", "ms office"], ["microsoft_office_365_plus_1_year", "microsoft_office_ltsc_professional_plus_2024_key_global"], [], []),
        (["windows 11", "win 11", "windows 10"], ["windows_11_pro_retail_key_global"], [], []),

        # ChatGPT & Claude
        (["chatgpt plus", "chatgpt 1 month"], ["chatgpt_plus_1_month"], [], []),
        (["chatgpt", "chat gpt", "openai", "codex"], ["chatgpt_plus_1_month", "api_chatgpt_codex_10m_token_1_day", "chatgpt_go_3_months"], [], []),
        (["claude", "5x"], ["api_claude_10m_token_1_day"], [], [125]),
        (["claude", "20x"], ["api_claude_50m_token_2_day"], [], [126]),
        (["claude"], ["api_claude_10m_token_1_day", "api_claude_50m_token_2_day"], [], [125, 126]),

        # AI & Developer Tools
        (["cursor"], [], [], [3, 120]),
        (["gamma"], [], [], [6, 122]),
        (["manus"], [], [], [9, 123]),
        (["lovable"], [], [], [4, 124]),
        (["replit"], [], [], [5]),
        (["framer"], [], [], [7]),
        (["granola"], [], [], [8]),
        (["linear"], [], [], [10]),
        (["picsart"], [], [], [118]),

        # Education & Media
        (["ilovepdf"], ["ilovepdf_premium_1y"], [], []),
        (["coursera"], ["coursera_premium_12_months"], [], []),
        (["duolingo"], ["duolingo_super_12m"], ["paglu_1"], []),
        (["udemy"], ["udemy_personal_plan_1m"], [], []),
        (["edx"], ["edx_premium_12months"], [], []),
        (["figma"], ["figma_pro_edu_2yrs"], [], []),
        (["meesho"], [], ["paglu_8"], []),
        (["hotmail"], ["hotmail_trust_private"], [], []),
        (["outlook"], ["outlook_mail_trust_private"], [], []),
        (["icloud"], ["icloud_mail_account_no_api_only_web"], [], []),
    ]

    for prod in all_products:
        name_lower = str(prod.name).lower()

        # Check if already linked and working with stock
        has_active_link = False
        if prod.cupponshub_product_id:
            c_info = cuppon_by_key.get(str(prod.cupponshub_product_id).strip().lower())
            if c_info and int(c_info.get("stock") or 0) > 0:
                has_active_link = True
        elif prod.paglu_service_id:
            p_info = paglu_by_id.get(str(prod.paglu_service_id).strip().lower())
            if p_info and int(p_info.get("available_stock") or 0) > 0:
                has_active_link = True
        elif prod.ventebot_product_id:
            v_info = vente_by_id.get(int(prod.ventebot_product_id))
            if v_info and int(v_info.get("stock") or 0) > 0:
                has_active_link = True

        if has_active_link:
            continue

        matched = False
        for item in catalog_rules:
            keywords = item[0]
            cuppon_keys = item[1]
            paglu_ids = item[2]
            vente_ids = item[3] if len(item) > 3 else []

            if all(kw in name_lower for kw in keywords):
                candidates = []

                for ckey in cuppon_keys:
                    c_info = cuppon_by_key.get(ckey.lower())
                    if c_info and int(c_info.get("stock") or 0) > 0:
                        candidates.append(("cuppon", c_info.get("key"), int(c_info.get("stock") or 0)))
                        break

                for psid in paglu_ids:
                    p_info = paglu_by_id.get(psid.lower())
                    if p_info and int(p_info.get("available_stock") or 0) > 0:
                        candidates.append(("paglu", p_info.get("service_id"), int(p_info.get("available_stock") or 0)))
                        break

                for vid in vente_ids:
                    v_info = vente_by_id.get(int(vid))
                    if v_info and int(v_info.get("stock") or 0) > 0:
                        candidates.append(("vente", int(v_info.get("id")), int(v_info.get("stock") or 0)))
                        break

                if candidates:
                    # Pick supplier with highest live stock
                    candidates.sort(key=lambda x: x[2], reverse=True)
                    best_supplier, best_id, best_stock = candidates[0]

                    if best_supplier == "cuppon":
                        prod.cupponshub_product_id = best_id
                        prod.paglu_service_id = None
                        prod.ventebot_product_id = None
                        logs.append(f"• <b>#{prod.id} {escape(prod.name)}</b> ➔ 🛒 Cuppon'sHub: <code>{best_id}</code> ({best_stock} stock)")
                    elif best_supplier == "paglu":
                        prod.paglu_service_id = best_id
                        prod.cupponshub_product_id = None
                        prod.ventebot_product_id = None
                        logs.append(f"• <b>#{prod.id} {escape(prod.name)}</b> ➔ 🤖 Paglu: <code>{best_id}</code> ({best_stock} stock)")
                    elif best_supplier == "vente":
                        prod.ventebot_product_id = best_id
                        prod.cupponshub_product_id = None
                        prod.paglu_service_id = None
                        logs.append(f"• <b>#{prod.id} {escape(prod.name)}</b> ➔ 🌐 VenteBot: <code>#{best_id}</code> ({best_stock} stock)")

                    linked_count += 1
                    matched = True
                    break

        if matched:
            prod.stock_enabled = False
            prod.delivery_mode = "instant"

    await session.commit()
    return linked_count, logs


async def render_suppliers_dashboard(session: AsyncSession) -> tuple[str, InlineKeyboardMarkup]:
    """Build unified status card for all suppliers and product links."""
    from app.services.cupponshub import cupponshub_client
    from app.services.loot_paglu import loot_paglu_client
    from app.services.ventebot import ventebot_client
    from app.handlers.user import product_stock_map

    # 1. Cuppon'sHub status
    cuppon_online = False
    cuppon_prods_count = 0
    cuppon_bal = 0.0
    if cupponshub_client.is_configured():
        try:
            cuppon_bal = await cupponshub_client.get_balance()
            c_prods = await cupponshub_client.get_products()
            cuppon_prods_count = len(c_prods)
            cuppon_online = True
        except Exception:
            pass

    # 2. LootPaglu status
    paglu_online = False
    paglu_services_count = 0
    paglu_bal_str = "N/A"
    if loot_paglu_client.is_configured():
        try:
            p_wallet = await loot_paglu_client.me()
            paglu_bal_str = str(p_wallet.get("formatted_balance") or p_wallet.get("balance") or "Active")
            p_prods = await loot_paglu_client.products()
            paglu_services_count = len(p_prods)
            paglu_online = True
        except Exception:
            pass

    # 3. VenteBot status
    vente_online = False
    vente_prods_count = 0
    if ventebot_client.is_configured():
        try:
            v_prods = await ventebot_client.get_products()
            vente_prods_count = len(v_prods)
            vente_online = True
        except Exception:
            pass

    products = await repo.list_products(session, only_active=False)
    stock_map = await product_stock_map(session, products)

    c_linked = sum(1 for p in products if p.cupponshub_product_id)
    p_linked = sum(1 for p in products if p.paglu_service_id)
    v_linked = sum(1 for p in products if p.ventebot_product_id)
    unlinked = sum(1 for p in products if not p.cupponshub_product_id and not p.paglu_service_id and not p.ventebot_product_id)

    c_status = f"🟢 Online ({cuppon_prods_count} items | ${cuppon_bal:.2f} USDT)" if cuppon_online else "🔴 Offline / API key not set"
    p_status = f"🟢 Online ({paglu_services_count} services | {paglu_bal_str})" if paglu_online else "🔴 Offline / API key not set"
    v_err = ventebot_client.last_error
    if vente_online:
        v_status = f"🟢 Online ({vente_prods_count} products)"
    elif not ventebot_client.is_configured():
        v_status = "🔴 Key not set (use /ventesetkey)"
    elif v_err and "404" in v_err:
        v_status = "🔴 Railway 404: App Not Found (use /venteseturl)"
    else:
        v_status = f"🔴 Offline: {v_err[:40]}" if v_err else "🔴 Server Unreachable"

    lines = [
        "🌐 <b>All Supplier Bots — Real-time Status</b>",
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"🛒 <b>Cuppon'sHub (@Cupponbot):</b> {c_status}",
        f"   ↳ Linked in Store: <b>{c_linked} product(s)</b>",
        f"🤖 <b>LootPaglu:</b> {p_status}",
        f"   ↳ Linked in Store: <b>{p_linked} product(s)</b>",
        f"🌐 <b>VenteBot:</b> {v_status}",
        f"   ↳ Linked in Store: <b>{v_linked} product(s)</b>",
        f"📦 <b>Unlinked / Local:</b> <b>{unlinked} product(s)</b>",
        "━━━━━━━━━━━━━━━━━━━━━━",
        "📋 <b>Current Store Connections & Live Stock:</b>",
    ]

    for p in products:
        total_stk = stock_map.get(p.id, 0)
        stk_badge = f"🟢 {total_stk}" if total_stk > 0 else "🔴 0"
        if p.cupponshub_product_id:
            lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ 🛒 Cuppon: <code>{p.cupponshub_product_id}</code> | Stock: {stk_badge}")
        elif p.paglu_service_id:
            lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ 🤖 Paglu: <code>{p.paglu_service_id}</code> | Stock: {stk_badge}")
        elif p.ventebot_product_id:
            lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ 🌐 Vente: <code>#{p.ventebot_product_id}</code> | Stock: {stk_badge}")
        else:
            local_cnt = await repo.available_stock_count(session, p.id)
            if local_cnt > 0:
                lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ 🏠 Local Stock: {local_cnt} units")
            elif getattr(p, "delivery_mode", "instant") == "manual" or (not p.stock_enabled and bool(p.delivery and p.delivery.strip())):
                lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ ♾ Reusable / Manual")
            else:
                lines.append(f"• <b>#{p.id} {escape(p.name)}</b>\n  ↳ ⚠️ Unlinked (🔴 OUT OF STOCK)")

    lines.append("\n💡 <i>Tap 'Smart Auto-Link All' below to automatically connect unlinked items!</i>")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⚡ Smart Auto-Link All", callback_data="admin_nav:autolink"),
            InlineKeyboardButton(text="🔄 Refresh Status", callback_data="admin_nav:suppliers"),
        ],
        [
            InlineKeyboardButton(text="🛒 Cuppon Catalog", callback_data="admin_nav:cupponlist"),
            InlineKeyboardButton(text="🤖 Paglu Services", callback_data="admin_nav:paglustatus"),
        ],
        [
            InlineKeyboardButton(text="📦 Products Catalog", callback_data="admin_nav:products"),
            InlineKeyboardButton(text="« Admin Menu", callback_data="admin_nav:main"),
        ],
    ])

    return "\n".join(lines), kb


@router.message(Command("autolink", "smartlink"))
async def autolink_cmd(message: Message):
    if not admin_only(message):
        return
    await message.answer("⏳ <i>Scanning store products and mapping to active suppliers with stock...</i>", parse_mode="HTML")
    async with SessionLocal() as session:
        linked_count, logs = await perform_autolink(session)
    if linked_count > 0:
        res = f"🎉 <b>Successfully Auto-Linked {linked_count} Product(s)!</b>\n\n" + "\n".join(logs)
        await message.answer(res, parse_mode="HTML")
    else:
        await message.answer("✅ <b>Scan Complete!</b>\nAll products are already connected to active suppliers or have local stock.", parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:autolink")
async def cb_admin_nav_autolink(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer("Auto-linking products...")
    await call.message.answer("⏳ <i>Scanning store products and mapping to active suppliers with stock...</i>", parse_mode="HTML")
    async with SessionLocal() as session:
        linked_count, logs = await perform_autolink(session)
    if linked_count > 0:
        res = f"🎉 <b>Successfully Auto-Linked {linked_count} Product(s)!</b>\n\n" + "\n".join(logs)
        await call.message.answer(res, parse_mode="HTML")
    else:
        await call.message.answer("✅ <b>Scan Complete!</b>\nAll products are already connected to active suppliers or have local stock.", parse_mode="HTML")


@router.message(Command("suppliers", "supplierstatus"))
async def suppliers_cmd(message: Message):
    if not admin_only(message):
        return
    await message.answer("⏳ <i>Querying live supplier bots...</i>", parse_mode="HTML")
    async with SessionLocal() as session:
        text, kb = await render_suppliers_dashboard(session)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:suppliers")
async def cb_admin_nav_suppliers(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer("Fetching supplier status...")
    async with SessionLocal() as session:
        text, kb = await render_suppliers_dashboard(session)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await call.message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:products")
async def cb_admin_nav_products(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    await admin_products(call.message)


@router.callback_query(F.data == "admin_nav:broadcast")
async def cb_admin_nav_broadcast(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    await call.message.answer(
        "📢 <b>Broadcast to All Users:</b>\n\n"
        "To broadcast an announcement or deal to all registered bot users, run:\n"
        "<code>/broadcast Your message text here</code>\n\n"
        "Or to post directly to your channel:\n"
        "<code>/postchannel Your offer message</code>",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin_nav:close")
async def cb_admin_nav_close(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    try:
        await call.message.delete()
    except Exception:
        pass



@router.callback_query(F.data.startswith("adminapprove:"))
async def approve_payment(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await call.answer("Order not found.", show_alert=True)
            return
        if order.delivered or order.status == "delivered":
            await call.answer("This order was already delivered.", show_alert=True)
            return

        await repo.set_order_status(session, order, "approved")
        try:
            await deliver_order(call.bot, session, order)
        except Exception as exc:
            message = str(exc)
            if "Not enough stock" in message:
                await repo.set_order_status(session, order, "paid_out_of_stock")
                try:
                    await call.bot.send_message(
                        order.user_id,
                        f"⚠️ Payment was confirmed for order #{order.id}, but the live stock sold out before confirmation. "
                        "Please contact support for a replacement or refund."
                    )
                except Exception:
                    pass
                await call.message.answer(
                    f"⚠️ Order #{order.id} is paid but live stock is unavailable. Arrange a replacement or refund."
                )
                await call.answer("Paid, but out of stock.", show_alert=True)
            else:
                await repo.set_order_status(session, order, "delivery_failed")
                await call.message.answer(f"⚠️ Payment approved, but delivery failed for order #{order.id}:\n{exc}")
                await call.answer("Delivery failed. Check the message.", show_alert=True)
            return

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    if getattr(order.product, "delivery_mode", "instant") == "manual":
        await call.message.answer(f"✅ Order #{order_id} approved. Waiting for manual delivery; use /delivermanual {order_id}.")
        await call.answer("Approved; manual delivery pending.")
    else:
        await call.message.answer(f"✅ Order #{order_id} approved and delivered successfully to customer!")
        await call.answer("Approved and delivered.")


@router.callback_query(F.data.startswith("adminreject:"))
async def reject_payment(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await call.answer("Order not found.", show_alert=True)
            return
        if order.delivered:
            await call.answer("Delivered orders cannot be rejected.", show_alert=True)
            return
        await repo.set_order_status(session, order, "rejected")
        try:
            await call.bot.send_message(
                order.user_id,
                f"❌ Payment verification for Order #{order.id} could not be confirmed.\n\n"
                "Please check the amount/reference and contact support via /help or create a new order.",
                parse_mode="HTML",
            )
        except Exception:
            pass

    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(f"❌ Order #{order_id} rejected.")
    await call.answer("Rejected.")


@router.message(Command("addproduct"))
async def add_product(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    categories = await existing_categories()
    if not categories:
        await state.set_state(AddProduct.category)
        await message.answer("No existing categories found. Type the category name.")
        return
    await state.update_data(category_options=categories)
    await state.set_state(AddProduct.category)
    await message.answer(
        "📂 Choose the product category:",
        reply_markup=category_choice_kb(categories, "addcat"),
    )


@router.callback_query(AddProduct.category, F.data.startswith("addcat:"))
async def add_category_choice(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    data = await state.get_data()
    categories = data.get("category_options", [])
    try:
        category = categories[int(call.data.split(":")[1])]
    except (IndexError, ValueError):
        await call.answer("Category not found.", show_alert=True)
        return
    await state.update_data(category=category)
    await state.set_state(AddProduct.name)
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(f"✅ Category: {category}\n\nProduct name? Example: Coursera Premium 12M")
    await call.answer()


@router.message(AddProduct.category)
async def add_category(message: Message, state: FSMContext):
    # Fallback only when the store has no categories yet.
    category = (message.text or "").strip()
    if not category or category.startswith("/"):
        await message.answer("Please type a valid category name without a slash.")
        return
    await state.update_data(category=category)
    await state.set_state(AddProduct.name)
    await message.answer("Product name? Example: Coursera Premium 12M")


@router.message(AddProduct.name)
async def add_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddProduct.price)
    await message.answer("Price in USD? Example: 4.50")


@router.message(AddProduct.price)
async def add_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.strip())
        if price <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Please send a valid positive number, like 4.50")
        return
    await state.update_data(price=price)
    await state.set_state(AddProduct.description)
    await message.answer("Product description? Make it attractive.")


@router.message(AddProduct.description)
async def add_desc(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AddProduct.image)
    await message.answer("Send product image/photo now, or type `skip`.", parse_mode="Markdown")


@router.message(AddProduct.image)
async def add_image(message: Message, state: FSMContext):
    image_file_id = None
    if message.photo:
        image_file_id = message.photo[-1].file_id
    elif message.text and message.text.strip().lower() == "skip":
        image_file_id = None
    else:
        await message.answer("Please send a photo, or type `skip`.")
        return
    await state.update_data(image_file_id=image_file_id)
    await state.set_state(AddProduct.delivery)
    await message.answer("Delivery content? Paste account/key/link/text to send after payment.")


@router.message(AddProduct.delivery)
async def add_delivery(message: Message, state: FSMContext):
    await state.update_data(delivery=message.text.strip())
    await state.set_state(AddProduct.is_file_id)
    await message.answer("Is this delivery a Telegram file_id? Reply yes or no.")


@router.message(AddProduct.is_file_id)
async def add_is_file(message: Message, state: FSMContext):
    answer = message.text.strip().lower()
    is_file_id = answer in {"yes", "y", "true", "1"}
    data = await state.get_data()
    async with SessionLocal() as session:
        product = await repo.create_product(
            session=session,
            category=data["category"],
            name=data["name"],
            price=data["price"],
            description=data["description"],
            delivery=data["delivery"],
            is_file_id=is_file_id,
            image_file_id=data.get("image_file_id"),
        )
    await state.clear()

    # If manual delivery, announce immediately since stock is ready
    if data.get("delivery") == "manual":
        from app.services.announcements import notify_new_product
        try:
            _, chats_notified = await notify_new_product(message.bot, product, available=0)
            await message.answer(
                f"✅ <b>Product #{product.id} created!</b>\n\n"
                f"📦 <b>{escape(product.name)}</b> (${float(product.price):.2f})\n"
                f"🚚 Delivery Mode: <b>Manual</b>\n\n"
                f"📢 <i>Automatic announcement card dispatched to {chats_notified} channel(s)/group(s)!</i>",
                parse_mode="HTML",
            )
            return
        except Exception as exc:
            logging.warning(f"Could not announce manual product #{product.id}: {exc}")

    # For instant delivery products:
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 Announce New Product Now", callback_data=f"announceprod:{product.id}")],
            [InlineKeyboardButton(text="📢 Blast to All Bot Users", callback_data=f"announceprodall:{product.id}")],
        ]
    )
    await message.answer(
        f"✅ <b>Product #{product.id} created successfully!</b>\n\n"
        f"📦 <b>{escape(product.name)}</b> (${float(product.price):.2f})\n"
        f"⚠️ Stock is currently 0.\n\n"
        f"1. Add your stock items with: <code>/addstock {product.id}</code>\n"
        f"   <i>(Adding stock will also automatically dispatch the clean restock card to channels & subscribers!)</i>\n\n"
        f"2. Or tap below to announce this new product to channels/groups immediately:",
        reply_markup=markup,
        parse_mode="HTML",
    )




@router.message(Command("paglustatus"))
async def paglu_status_command(message: Message):
    if not admin_only(message):
        return

    from app.services.loot_paglu import (
        is_paglu_enabled,
        get_paglu_service_id_for_product,
        LootPagluClient,
    )

    is_enabled = is_paglu_enabled()
    status_icon = "🟢 ACTIVE" if is_enabled else "⚪ UNLINKED / DISABLED"

    lines = [
        "🤖 <b>Paglu Shop Bot Integration Status</b>",
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"• <b>Connection Status:</b> {status_icon}",
        "• <b>Mode:</b> 🚀 <b>Smart Fallback</b> (Own Stock First ➔ Paglu Supplier Fallback)",
    ]

    client = LootPagluClient()
    wallet_info = "N/A"
    services_map: dict[str, dict] = {}
    if is_enabled:
        try:
            me = await client.me()
            wallet_info = f"₹{me.get('wallet_inr', 0)} INR | {me.get('wallet_crypto', 0)} Crypto"
            for s in await client.products():
                if isinstance(s, dict) and s.get("service_id"):
                    services_map[str(s.get("service_id")).strip().lower()] = s
        except Exception as exc:
            lines.append(f"⚠️ <i>Paglu API notice: {escape(str(exc))}</i>")

    lines.append(f"• <b>Paglu Wallet Balance:</b> <b>{wallet_info}</b>\n")

    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)

        linked_products = []
        unlinked_candidates = []
        for p in products:
            sid = get_paglu_service_id_for_product(p.id, p)
            if sid:
                local_stk = await repo.available_stock_count(session, p.id)
                supp_stk = 0
                s_obj = services_map.get(sid.lower())
                if s_obj:
                    supp_stk = max(0, int(s_obj.get("available_stock") or 0))
                else:
                    try:
                        supp_stk = await client.stock(sid)
                    except Exception:
                        supp_stk = 0
                tot = local_stk + supp_stk
                linked_products.append((p, sid, local_stk, supp_stk, tot, s_obj))
            else:
                p_name_lower = p.name.lower()
                if any(kw in p_name_lower for kw in ["adobe", "apple", "spotify", "gemini", "duolingo", "meesho"]):
                    unlinked_candidates.append(p)

    if linked_products:
        lines.append("📦 <b>Linked Products:</b>")
        for p, sid, local_stk, supp_stk, tot, s_obj in linked_products:
            p_name = escape(p.name)
            s_name = escape(str(s_obj.get("name") if s_obj else sid))
            lines.append(
                f"• <b>#{p.id} {p_name}</b> (${float(p.price):.2f})\n"
                f"   🔗 Service: <code>{sid}</code> ({s_name})\n"
                f"   📊 Own Stock: <b>{local_stk}</b> | Paglu: <b>{supp_stk}</b> (Total: <b>{tot}</b>)"
            )
    else:
        lines.append("⚠️ <i>No products are currently linked to Paglu services.</i>")

    if unlinked_candidates:
        lines.append("\n💡 <b>Unlinked Products Found in Your Store:</b>")
        for up in unlinked_candidates:
            lines.append(f"• <b>#{up.id} {escape(up.name)}</b> — Run <code>/paglulink auto</code> to link automatically!")

    lines.append("\n━━━━━━━━━━━━━━━━━━━━━━\n💡 <b>Helpful Commands:</b>")
    lines.append("• <code>/paglulist</code> — View all available Paglu products, live stock & wholesale rates")
    lines.append("• <code>/paglulink auto</code> — Auto-detect & link Adobe, Apple Music, Spotify, Gemini")
    lines.append("• <code>/paglulink PRIMEHUB_ID SERVICE_ID</code> — Link specific product")
    lines.append("• <code>/pagluunlink [PRIMEHUB_ID]</code> — Unlink product")
    lines.append("• <code>/paglutest</code> — Test Paglu API connectivity")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("paglulist"))
async def paglu_list_command(message: Message):
    if not admin_only(message):
        return

    from app.services.loot_paglu import LootPagluClient, LootPagluError

    client = LootPagluClient()
    try:
        services = await client.products(force_refresh=True)
        me = await client.me()
    except LootPagluError as exc:
        await message.answer(
            f"❌ <b>Paglu API Connection Error:</b>\n<code>{escape(str(exc))}</code>\n\n"
            f"💡 Make sure <code>LOOTPAGLU_BASE_URL</code> and <code>LOOTPAGLU_API_KEY</code> are configured in Railway.",
            parse_mode="HTML",
        )
        return
    except Exception as exc:
        await message.answer(f"❌ Failed to fetch Paglu services: {escape(str(exc))}")
        return

    if not services:
        await message.answer("⚠️ No services returned by Paglu API. Please check your supplier bot setup.")
        return

    lines = [
        "🌐 <b>Paglu Shop Bot — Available Catalogue</b>\n"
        f"💰 Wallet: <b>₹{me.get('wallet_inr', 0)} INR</b> | <b>{me.get('wallet_crypto', 0)} Crypto</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    ]

    async with SessionLocal() as session:
        primehub_prods = await repo.list_products(session, only_active=False)

    for idx, s in enumerate(services, start=1):
        s_id = s.get("service_id", "N/A")
        s_name = s.get("name", "Unknown")
        stock = s.get("available_stock", 0)
        slots = s.get("slots") or []
        price_str = ""
        if slots and isinstance(slots, list):
            first_slot = slots[0]
            upi_p = first_slot.get("upiPrice")
            cry_p = first_slot.get("cryptoPrice")
            price_str = f"₹{upi_p} / {cry_p} USDT"

        stk_badge = f"🟢 <b>{stock} in stock</b>" if int(stock) > 0 else "🔴 <i>Out of stock</i>"

        matched = next(
            (p for p in primehub_prods if getattr(p, "paglu_service_id", None) == s_id or (s_id in {"Paglu_1", "Paglu_8"} and "gemini" in p.name.lower())),
            None,
        )
        match_info = f"✅ Linked to <b>#{matched.id} {escape(matched.name)}</b>" if matched else "⚪ <i>Not linked</i>"

        lines.append(
            f"<b>{idx}. {escape(str(s_name))}</b>\n"
            f"   • Service ID: <code>{s_id}</code>\n"
            f"   • Live Stock: {stk_badge}\n"
            + (f"   • Wholesale: <b>{price_str}</b>\n" if price_str else "")
            + f"   • Status: {match_info}"
        )

    lines.append("\n━━━━━━━━━━━━━━━━━━━━━━\n👉 <b>How to Link:</b>")
    lines.append("• <code>/paglulink auto</code> — Auto-link matching products (Adobe, Apple Music, Spotify, Gemini)")
    lines.append("• <code>/paglulink PRIMEHUB_ID SERVICE_ID</code> — Link manually (e.g. <code>/paglulink 7 Paglu_2</code>)")

    full_text = "\n".join(lines)
    if len(full_text) <= 4000:
        await message.answer(full_text, parse_mode="HTML")
    else:
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) + 1 > 3800:
                await message.answer(chunk, parse_mode="HTML")
                chunk = line + "\n"
            else:
                chunk += line + "\n"
        if chunk:
            await message.answer(chunk, parse_mode="HTML")


@router.message(Command("pagluunlink"))
async def paglu_unlink_command(message: Message):
    if not admin_only(message):
        return

    from app.services.loot_paglu import set_product_paglu_service, set_paglu_enabled

    parts = (message.text or "").split()

    if len(parts) >= 2 and parts[1].isdigit():
        pid = int(parts[1])
        async with SessionLocal() as session:
            product = await repo.get_product(session, pid)
            if not product:
                await message.answer(f"❌ Product #{pid} not found.")
                return
            product.paglu_service_id = None
            product.stock_enabled = True
            set_product_paglu_service(pid, None)
            await session.commit()
            p_name = product.name
        await message.answer(
            f"🔌 <b>Product Unlinked!</b>\n\n"
            f"Product <b>#{pid} {escape(p_name)}</b> is now disconnected from Paglu shop bot.\n"
            f"It will now only use your own uploaded stock from <code>/addstock {pid}</code>.",
            parse_mode="HTML",
        )
        return

    if len(parts) >= 2 and parts[1].lower() == "all":
        set_paglu_enabled(False)
        async with SessionLocal() as session:
            products = await repo.list_products(session, only_active=False)
            for p in products:
                p.paglu_service_id = None
                set_product_paglu_service(p.id, None)
            await session.commit()
        await message.answer("🔌 <b>All products have been disconnected from Paglu Shop Bot.</b>", parse_mode="HTML")
        return

    await message.answer(
        "Usage:\n"
        "• <code>/pagluunlink PRODUCT_ID</code> — Unlink a specific product\n"
        "• <code>/pagluunlink all</code> — Disconnect all products from Paglu\n\n"
        "Tip: Check linked products with <code>/paglustatus</code>.",
        parse_mode="HTML",
    )


@router.message(Command("paglulink"))
async def paglu_link_command(message: Message):
    if not admin_only(message):
        return

    from app.services.loot_paglu import (
        set_paglu_enabled,
        set_product_paglu_service,
        LootPagluClient,
    )

    set_paglu_enabled(True)
    parts = (message.text or "").split()

    # Case 1: Auto link
    if len(parts) == 2 and parts[1].lower() in {"auto", "all"}:
        client = LootPagluClient()
        try:
            services = await client.products(force_refresh=True)
        except Exception as exc:
            await message.answer(f"❌ Failed to reach Paglu API: {escape(str(exc))}")
            return

        if not services:
            await message.answer("⚠️ No Paglu services available to link.")
            return

        linked_count = 0
        report = ["🚀 <b>Auto-Linking Prime Hub Products to Paglu Shop Bot:</b>\n"]

        # Map keyword patterns to services
        keyword_map = [
            (["adobe", "express"], "Adobe Express"),
            (["apple", "music"], "Apple Music"),
            (["spotify"], "Spotify"),
            (["gemini"], "Gemini"),
            (["duolingo"], "Duolingo"),
            (["meesho"], "Meesho"),
        ]

        async with SessionLocal() as session:
            products = await repo.list_products(session, only_active=False)

            for keywords, label in keyword_map:
                # Find matching product in Prime Hub
                matched_p = next(
                    (p for p in products if any(kw in p.name.lower() for kw in keywords)),
                    None,
                )
                if not matched_p:
                    continue

                # Find matching service in Paglu (prefer in-stock services if multiple match, e.g. Paglu_8 over Paglu_10)
                matched_s = next(
                    (s for s in services if any(kw in str(s.get("name", "")).lower() for kw in keywords) and int(s.get("available_stock", 0)) > 0),
                    next((s for s in services if any(kw in str(s.get("name", "")).lower() for kw in keywords)), None)
                )
                if not matched_s:
                    continue

                sid = str(matched_s.get("service_id") or "").strip()
                if not sid:
                    continue

                matched_p.paglu_service_id = sid
                set_product_paglu_service(matched_p.id, sid)
                linked_count += 1
                stock = matched_s.get("available_stock", 0)
                report.append(
                    f"✅ <b>{escape(matched_p.name)}</b> (ID <code>#{matched_p.id}</code>)\n"
                    f"   ➔ Linked to: <code>{sid}</code> ({escape(str(matched_s.get('name', '')))} | {stock} in stock)\n"
                )

            await session.commit()

        if linked_count > 0:
            report.append(f"🎉 <b>Successfully linked {linked_count} product(s)!</b>")
            report.append("Smart Fallback is active: your local stock sells first, then Paglu bot delivers automatically.")
            report.append("\n💡 <i>View status anytime with <code>/paglustatus</code></i>")
            await message.answer("\n".join(report), parse_mode="HTML")
        else:
            await message.answer(
                "⚠️ No automatic keyword matches found.\n"
                "Please use manual linking:\n"
                "<code>/paglulink PRIMEHUB_ID SERVICE_ID</code>\n"
                "Tip: Run <code>/paglulist</code> to view all Service IDs.",
                parse_mode="HTML",
            )
        return

    # Case 2: Manual link: /paglulink PRODUCT_ID SERVICE_ID
    if len(parts) >= 3 and parts[1].isdigit():
        pid = int(parts[1])
        sid = parts[2].strip()

        async with SessionLocal() as session:
            product = await repo.get_product(session, pid)
            if not product:
                await message.answer(f"❌ Product #{pid} not found in your store.")
                return

            product.paglu_service_id = sid
            set_product_paglu_service(pid, sid)
            await session.commit()
            prod_name = product.name
            local_stock = await repo.available_stock_count(session, pid)

        # Check stock from Paglu
        client = LootPagluClient()
        supp_stock = 0
        s_name = sid
        try:
            s_obj = await client.service(sid)
            if s_obj:
                supp_stock = max(0, int(s_obj.get("available_stock") or 0))
                s_name = s_obj.get("name") or sid
        except Exception:
            pass

        await message.answer(
            f"✅ <b>Paglu Shop Bot Successfully Linked!</b>\n\n"
            f"📦 <b>Prime Hub Product:</b> <b>{escape(prod_name)}</b> (<code>#{pid}</code>)\n"
            f"🔗 <b>Paglu Service:</b> <code>{sid}</code> ({escape(str(s_name))})\n"
            f"📊 <b>Live Supplier Stock:</b> <b>{supp_stock} units</b>\n"
            f"🏠 <b>Your Local Stock:</b> <b>{local_stock} units</b>\n"
            f"🛒 <b>Total Available to Customers:</b> <b>{local_stock + supp_stock} units</b>\n\n"
            f"⚡ <b>Smart Fallback Mode:</b> <b>ACTIVE</b>\n"
            f"• If you add local stock (<code>/addstock {pid}</code>), customers get your stock first (100% pure profit!).\n"
            f"• If your stock runs out, the bot automatically purchases from Paglu shop bot with zero downtime!\n\n"
            f"💡 <i>Check status anytime with <code>/paglustatus</code></i>",
            parse_mode="HTML",
        )
        return

    # Case 3: Show usage
    await message.answer(
        "📋 <b>Paglu Shop Bot Linking:</b>\n\n"
        "⚡ <b>Fastest Way (Auto Link):</b>\n"
        "<code>/paglulink auto</code> — Automatically connects Adobe Express, Apple Music, Spotify, and Gemini!\n\n"
        "✍️ <b>Manual Link:</b>\n"
        "<code>/paglulink PRIMEHUB_ID SERVICE_ID</code>\n"
        "<i>Example:</i> <code>/paglulink 7 Paglu_2</code>\n\n"
        "💡 <i>Run <code>/paglulist</code> to view all available Paglu Service IDs and stock.</i>\n"
        "💡 <i>Run <code>/listproducts</code> to view your Prime Hub product IDs.</i>",
        parse_mode="HTML",
    )


@router.message(Command("paglutest"))
async def paglu_test(message: Message):
    if not admin_only(message):
        return
    from app.services.loot_paglu import LootPagluClient, LootPagluError
    client = LootPagluClient()
    try:
        me = await client.me()
        services = await client.products(force_refresh=True)
    except LootPagluError as exc:
        await message.answer(f"❌ Paglu API test failed:\n<code>{escape(str(exc))}</code>", parse_mode="HTML")
        return
    except Exception as exc:
        await message.answer(f"❌ Paglu API test connection error:\n<code>{escape(str(exc))}</code>", parse_mode="HTML")
        return

    lines = [
        "✅ <b>Paglu API Connected Successfully!</b>\n",
        f"• Base URL: <code>{client.base_url}</code>",
        f"• INR Wallet: <b>₹{me.get('wallet_inr', 0)}</b>",
        f"• Crypto Wallet: <b>{me.get('wallet_crypto', 0)}</b>",
        f"• Total Services in Catalogue: <b>{len(services)}</b>\n",
        "<b>Available Services Summary:</b>",
    ]
    for s in services[:8]:
        lines.append(f"• <code>{s.get('service_id')}</code> — <b>{escape(str(s.get('name')))}</b> ({s.get('available_stock', 0)} in stock)")

    lines.append("\n💡 Run <code>/paglulink auto</code> to link your products!")
    await message.answer("\n".join(lines), parse_mode="HTML")

@router.message(Command("listproducts"))
async def list_products(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)
        vente_stock_map: dict[int, int] = {}
        try:
            from app.services.ventebot import ventebot_client
            if ventebot_client.is_configured():
                vente_stock_map = await ventebot_client.get_all_stock_map()
        except Exception:
            pass

        cuppon_stock_map: dict[str, int] = {}
        try:
            from app.services.cupponshub import cupponshub_client
            if cupponshub_client.is_configured():
                cuppon_stock_map = await cupponshub_client.get_all_stock_map()
        except Exception:
            pass

        paglu_stock_map: dict[str, int] = {}
        try:
            from app.services.loot_paglu import loot_paglu_client
            if loot_paglu_client.is_configured():
                paglu_stock_map = await loot_paglu_client.get_all_stock_map()
        except Exception:
            pass

        if not products:
            await message.answer("No products yet.")
            return

        lines = ["📦 <b>Prime Hub Products Catalog:</b>\n"]
        for p in products:
            status = "🟢" if p.active else "🔴"
            image = "🖼️" if p.image_file_id else "—"
            local_stk = await repo.available_stock_count(session, p.id)

            if getattr(p, "cupponshub_product_id", None):
                ch_key = str(p.cupponshub_product_id).strip()
                ch_stk = cuppon_stock_map.get(ch_key, 0)
                tot_stk = local_stk + ch_stk
                stk_str = f"🟢 Total: {tot_stk} (Cuppon: {ch_stk} + Own: {local_stk})" if tot_stk > 0 else "🔴 Stock: 0 (Cuppon)"
                link_info = f"🛒 Cuppon <code>{ch_key}</code> ({stk_str})"
            elif getattr(p, "paglu_service_id", None):
                sid = str(p.paglu_service_id).strip().lower()
                p_stk = paglu_stock_map.get(sid, 0)
                tot_stk = local_stk + p_stk
                stk_str = f"🟢 Total: {tot_stk} (Paglu: {p_stk} + Own: {local_stk})" if tot_stk > 0 else "🔴 Stock: 0 (Paglu)"
                link_info = f"🤖 Paglu <code>{p.paglu_service_id}</code> ({stk_str})"
            elif getattr(p, "ventebot_product_id", None):
                v_stk = vente_stock_map.get(int(p.ventebot_product_id), 0)
                tot_stk = local_stk + v_stk
                stk_str = f"🟢 Total: {tot_stk} (Vente: {v_stk} + Own: {local_stk})" if tot_stk > 0 else "🔴 Stock: 0 (Vente)"
                link_info = f"🔗 Vente #{p.ventebot_product_id} ({stk_str})"
            elif local_stk > 0:
                link_info = f"🏠 Local Stock: 🟢 {local_stk} units"
            elif getattr(p, "delivery_mode", "instant") == "manual" or (not p.stock_enabled and bool(p.delivery and p.delivery.strip())):
                link_info = "♾ Reusable / Manual"
            else:
                link_info = "⚠️ Unlinked (🔴 OUT OF STOCK)"

            lines.append(
                f"<b>#{p.id}</b> {status} | {image} | <b>{escape(p.name)}</b>\n"
                f"   📂 {escape(p.category or 'General')} | 💵 ${float(p.price):.2f} | {link_info}"
            )

        lines.append("\n💡 <b>Helpful Commands:</b>")
        lines.append("• <code>/autolink</code> — ⚡ Automatically link all products to best live supplier")
        lines.append("• <code>/suppliers</code> — Overview of all suppliers & product connections")
        lines.append("• <code>/cupponlink PRIMEHUB_ID CUPPON_KEY</code> — Link to Cuppon'sHub")
        lines.append("• <code>/paglulink PRIMEHUB_ID SERVICE_ID</code> — Link to LootPaglu")
        lines.append("• <code>/ventelink PRIMEHUB_ID VENTE_ID</code> — Link to VenteBot")

    full_text = "\n".join(lines)
    if len(full_text) <= 4000:
        await message.answer(full_text, parse_mode="HTML")
    else:
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) + 1 > 3800:
                await message.answer(chunk, parse_mode="HTML")
                chunk = line + "\n"
            else:
                chunk += line + "\n"
        if chunk:
            await message.answer(chunk, parse_mode="HTML")


@router.message(Command("moveproduct"))
async def move_product_command(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /moveproduct PRODUCT_ID\nExample: /moveproduct 12")
        return
    product_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, product_id)
    if not product:
        await message.answer("Product not found.")
        return
    categories = await existing_categories()
    categories = [c for c in categories if c != product.category]
    if not categories:
        await message.answer("No other category is available.")
        return
    await state.update_data(move_product_id=product_id, move_category_options=categories)
    await message.answer(
        f"📦 <b>{product.name}</b>\nCurrent category: {product.category}\n\nChoose the new category:",
        reply_markup=category_choice_kb(categories, "movecat"),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("movecat:"))
async def move_product_category(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    data = await state.get_data()
    categories = data.get("move_category_options", [])
    product_id = data.get("move_product_id")
    try:
        category = categories[int(call.data.split(":")[1])]
    except (IndexError, ValueError):
        await call.answer("Category not found.", show_alert=True)
        return
    if not product_id:
        await call.answer("Move session expired. Run /moveproduct again.", show_alert=True)
        return
    async with SessionLocal() as session:
        product = await repo.update_product_field(session, int(product_id), "category", category)
    await state.clear()
    if not product:
        await call.answer("Product not found.", show_alert=True)
        return
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(f"✅ <b>{product.name}</b> moved to <b>{category}</b>.", parse_mode="HTML")
    await call.answer("Product moved.")


@router.message(Command("deletecategory"))
async def delete_category_command(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    categories = await existing_categories()
    if not categories:
        await message.answer("No categories found.")
        return
    await state.update_data(delete_category_options=categories)
    await message.answer(
        "🗑 Choose a category to remove.\n\nOnly an empty category can be removed safely.",
        reply_markup=category_choice_kb(categories, "delcat"),
    )


@router.callback_query(F.data.startswith("delcat:"))
async def delete_category_choice(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    data = await state.get_data()
    categories = data.get("delete_category_options", [])
    try:
        category = categories[int(call.data.split(":")[1])]
    except (IndexError, ValueError):
        await call.answer("Category not found.", show_alert=True)
        return
    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)
        assigned = [p for p in products if p.category == category]
    if assigned:
        await call.answer(
            f"{len(assigned)} product(s) still use this category. Move them first.",
            show_alert=True,
        )
        return
    await state.clear()
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(
        f"✅ Category <b>{category}</b> removed from the menu.\n"
        "Categories are generated from product category values, so an empty category disappears automatically.",
        parse_mode="HTML",
    )
    await call.answer("Category removed.")


@router.message(Command("editproduct"))
async def edit_product(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /editproduct PRODUCT_ID\nExample: /editproduct 1")
        return

    product_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, product_id)

    if not product:
        await message.answer("Product not found.")
        return

    await message.answer(
        f"✏️ <b>Edit Product #{product.id}</b>\n\n"
        f"Name: {product.name}\n"
        f"Price: ${float(product.price):.2f}\n"
        f"Category: {product.category}\n"
        f"Status: {'Active' if product.active else 'Disabled'}\n\n"
        "Choose what to edit:",
        reply_markup=edit_product_kb(product.id, product.active),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "editproduct:close")
async def close_edit_product(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await state.clear()
    await call.message.edit_reply_markup(reply_markup=None)
    await call.answer("Closed.")


@router.callback_query(F.data.startswith("editproduct:"))
async def choose_edit_field(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return

    parts = call.data.split(":")
    if len(parts) != 3:
        return
    product_id = int(parts[1])
    field = parts[2]
    if field not in EDITABLE_FIELDS:
        await call.answer("Unknown field.", show_alert=True)
        return

    await state.update_data(product_id=product_id, field=field)
    await state.set_state(EditProduct.value)

    if field == "image":
        prompt = "Send the new product photo, or type `remove` to delete the current image."
    elif field == "price":
        prompt = "Send the new price as a positive number, for example: 10.00"
    elif field == "delivery_note":
        prompt = (
            "Send the customer instructions for this product.\n\n"
            "You may use: {product_name}, {quantity}, {order_id}, {support_username}.\n"
            "Type `remove` to clear the note."
        )
    else:
        prompt = f"Send the new {EDITABLE_FIELDS[field].lower()}."

    await call.message.answer(prompt, parse_mode="Markdown")
    await call.answer()


@router.message(EditProduct.value)
async def save_edited_value(message: Message, state: FSMContext):
    if not admin_only(message):
        await state.clear()
        return

    data = await state.get_data()
    product_id = int(data["product_id"])
    field = data["field"]

    if field == "image":
        if message.photo:
            value = message.photo[-1].file_id
        elif message.text and message.text.strip().lower() == "remove":
            value = None
        else:
            await message.answer("Send a photo, or type `remove`.")
            return
    else:
        if not message.text:
            await message.answer("Please send text.")
            return
        value = message.text.strip()
        if field == "delivery_note" and value.lower() == "remove":
            value = ""
        if field == "price":
            try:
                value = float(value)
                if value <= 0:
                    raise ValueError
            except ValueError:
                await message.answer("Please send a valid positive number, for example: 10.00")
                return

    async with SessionLocal() as session:
        product = await repo.update_product_field(session, product_id, field, value)

    await state.clear()
    if not product:
        await message.answer("Product not found.")
        return

    display_value = f"${float(product.price):.2f}" if field == "price" else ("updated" if field == "image" else str(value))
    await message.answer(
        f"✅ {EDITABLE_FIELDS[field]} updated to: {display_value}\n\n"
        f"Use /editproduct {product_id} to edit another field."
    )


@router.callback_query(F.data.startswith("toggleproduct:"))
async def toggle_product(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    product_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        product = await repo.toggle_product_active(session, product_id)
    if not product:
        await call.answer("Product not found.", show_alert=True)
        return
    await call.message.edit_reply_markup(reply_markup=edit_product_kb(product.id, product.active))
    await call.answer("Product enabled." if product.active else "Product disabled.")


@router.message(Command("delproduct"))
async def del_product(message: Message):
    if not admin_only(message):
        return
    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /delproduct PRODUCT_ID")
        return
    async with SessionLocal() as session:
        ok = await repo.deactivate_product(session, int(parts[1]))
    await message.answer("✅ Disabled." if ok else "Product not found.")


async def render_order_card(session: AsyncSession, order_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    order = await repo.get_order_with_product(session, order_id)
    if not order:
        return f"❌ Order #{order_id} not found.", None

    p_name = order.product.name if order.product else f"Product #{order.product_id}"
    user = order.user
    customer_name = " ".join(filter(None, [user.first_name, user.last_name])) if user else f"User {order.user_id}"
    username = f"@{user.username}" if user and user.username else "No username"

    inr_rate = float(getattr(settings, "UPI_INR_PER_USD", 86.5))
    inr_val = float(order.amount) * inr_rate
    created_str = order.created_at.strftime("%d %b %Y, %H:%M UTC") if order.created_at else "Unknown"

    status_icon = "✅" if order.delivered else ("⌛" if order.status == "expired" else ("🔍" if order.payment_proof_value else "⏳"))

    lines = [
        f"🧾 <b>Order #{order.id} Details</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📦 Product: <b>{escape(p_name)}</b>",
        f"🔢 Quantity: <b>{order.quantity or 1}</b>",
        f"💵 Total: <b>${float(order.amount):.2f}</b> (approx ₹{inr_val:,.2f})",
        f"💳 Method: <b>{escape(order.payment_method or 'Not set')}</b>",
        f"📊 Status: {status_icon} <b>{escape(order.status)}</b> (Delivered: {'Yes' if order.delivered else 'No'})",
        f"🕒 Created: <code>{created_str}</code>",
    ]

    if order.payment_proof_value:
        lines.append(f"🔢 UTR / Proof: <code>{escape(str(order.payment_proof_value))}</code>")
    if order.supplier_source:
        lines.append(f"🌐 Supplier: <b>{escape(order.supplier_source)}</b> (Ref #{order.supplier_order_id})")
    if order.delivery_record:
        snippet = str(order.delivery_record)[:120] + "..." if len(str(order.delivery_record)) > 120 else str(order.delivery_record)
        lines.append(f"🎁 Delivered Content:\n<code>{escape(snippet)}</code>")

    user_blocked = getattr(user, "is_blocked", False) if user else False
    lines.extend([
        "",
        f"👤 <b>Customer Details:</b>",
        f"• Name: <b>{escape(customer_name)}</b>",
        f"• Username: <b>{escape(username)}</b>",
        f"• Telegram ID: <code>{order.user_id}</code>",
        f"• Account Status: <b>{'🔴 SUSPENDED' if user_blocked else '🟢 Active'}</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ])

    buttons = []
    if not order.delivered:
        buttons.append([InlineKeyboardButton(text=f"🚀 Deliver Order #{order.id}", callback_data=f"adminapprove:{order.id}")])
        buttons.append([InlineKeyboardButton(text=f"✍️ Manual Deliver #{order.id}", callback_data=f"manualdeliverprompt:{order.id}")])
    else:
        buttons.append([InlineKeyboardButton(text="🔄 Force Re-deliver", callback_data=f"adminforcedeliver:{order.id}")])

    if order.supplier_source == "ventebot":
        buttons.append([InlineKeyboardButton(text="🔄 Re-Check VenteBot Status", callback_data=f"venterecheck:{order.id}")])

    if order.supplier_source == "cupponshub":
        buttons.append([InlineKeyboardButton(text="🔄 Re-Check Cuppon'sHub Status", callback_data=f"cupponrecheck:{order.id}")])

    action_row = []
    if user_blocked:
        action_row.append(InlineKeyboardButton(text="✅ Unblock User", callback_data=f"admin_unblock_user:{order.user_id}"))
    else:
        action_row.append(InlineKeyboardButton(text="🚫 Block User", callback_data=f"admin_block_user:{order.user_id}"))

    action_row.append(InlineKeyboardButton(text="💬 Message Customer", url=f"tg://user?id={order.user_id}"))
    buttons.append(action_row)

    buttons.append([
        InlineKeyboardButton(text="🔙 Back to Orders", callback_data="refreshadminorders"),
    ])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(Command("adminorders"))
async def orders(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        orders_list = await repo.recent_orders(session, limit=15)
    if not orders_list:
        await message.answer("No orders yet.")
        return

    lines = ["🧾 <b>Recent Orders Dashboard</b>\n"]
    buttons = []
    current_row = []

    for o in orders_list:
        p_name = o.product.name[:22] if o.product else f"Product #{o.product_id}"
        username = f"@{o.user.username}" if o.user and o.user.username else f"ID:{o.user_id}"

        status_icon = "✅" if o.delivered else ("⌛" if o.status == "expired" else ("🔍" if o.payment_proof_value else "⏳"))
        utr_str = f" [UTR: {str(o.payment_proof_value)[:12]}]" if o.payment_proof_value else ""

        lines.append(
            f"{status_icon} <b>#{o.id}</b> · <b>{escape(p_name)}</b>\n"
            f"   👤 {escape(username)} · <b>${float(o.amount):.2f}</b> · {escape(o.status)}{utr_str}"
        )

        btn_text = f"{status_icon} #{o.id}"
        current_row.append(InlineKeyboardButton(text=btn_text, callback_data=f"adminorder:{o.id}"))
        if len(current_row) == 3:
            buttons.append(current_row)
            current_row = []

    if current_row:
        buttons.append(current_row)

    lines.append("\n<i>Tap any order button below to view details or deliver:</i>")
    await message.answer("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")


@router.callback_query(F.data == "refreshadminorders")
async def refresh_admin_orders(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    async with SessionLocal() as session:
        orders_list = await repo.recent_orders(session, limit=15)
    if not orders_list:
        await call.answer("No orders yet.", show_alert=True)
        return

    lines = ["🧾 <b>Recent Orders Dashboard</b>\n"]
    buttons = []
    current_row = []

    for o in orders_list:
        p_name = o.product.name[:22] if o.product else f"Product #{o.product_id}"
        username = f"@{o.user.username}" if o.user and o.user.username else f"ID:{o.user_id}"

        status_icon = "✅" if o.delivered else ("⌛" if o.status == "expired" else ("🔍" if o.payment_proof_value else "⏳"))
        utr_str = f" [UTR: {str(o.payment_proof_value)[:12]}]" if o.payment_proof_value else ""

        lines.append(
            f"{status_icon} <b>#{o.id}</b> · <b>{escape(p_name)}</b>\n"
            f"   👤 {escape(username)} · <b>${float(o.amount):.2f}</b> · {escape(o.status)}{utr_str}"
        )

        btn_text = f"{status_icon} #{o.id}"
        current_row.append(InlineKeyboardButton(text=btn_text, callback_data=f"adminorder:{o.id}"))
        if len(current_row) == 3:
            buttons.append(current_row)
            current_row = []

    if current_row:
        buttons.append(current_row)

    lines.append("\n<i>Tap any order button below to view details or deliver:</i>")
    try:
        await call.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("adminorder:"))
async def admin_order_callback(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        text, markup = await render_order_card(session, order_id)
    await call.message.answer(text, reply_markup=markup, parse_mode="HTML")
    await call.answer()


@router.message(Command("adminorder"))
async def admin_inspect_order_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("ℹ️ <b>Usage:</b> <code>/order ORDER_ID</code>\nExample: <code>/order 193</code>", parse_mode="HTML")
        return
    order_id = int(parts[1])
    async with SessionLocal() as session:
        text, markup = await render_order_card(session, order_id)
    await message.answer(text, reply_markup=markup, parse_mode="HTML")


@router.message(Command("deliver"))
async def admin_instant_deliver_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("ℹ️ <b>Usage:</b> <code>/deliver ORDER_ID</code>\nExample: <code>/deliver 193</code>", parse_mode="HTML")
        return
    order_id = int(parts[1])

    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await message.answer(f"❌ Order #{order_id} not found.")
            return
        if order.delivered:
            await message.answer(f"⚠️ Order #{order_id} was already delivered.")
            return

        await message.answer(f"⏳ Delivering Order #{order_id} to customer <code>{order.user_id}</code>...")
        try:
            await deliver_order(message.bot, session, order)
            p_name = order.product.name if order.product else f"Product #{order.product_id}"
            await message.answer(
                f"✅ <b>Order #{order_id} Delivered Successfully!</b>\n\n"
                f"📦 Product: <b>{escape(p_name)}</b>\n"
                f"👤 Customer ID: <code>{order.user_id}</code>\n"
                f"Product credentials delivered straight to customer's chat.",
                parse_mode="HTML",
            )
        except Exception as exc:
            await message.answer(f"❌ Delivery failed for Order #{order_id}:\n{exc}")


@router.message(Command("delivermanual"))
async def admin_deliver_manual_command(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("ℹ️ <b>Usage:</b> <code>/delivermanual ORDER_ID [content]</code>\nExample: <code>/delivermanual 193 user:pass</code>", parse_mode="HTML")
        return
    order_id = int(parts[1])

    if len(parts) >= 3 and parts[2].strip():
        content = parts[2].strip()
        async with SessionLocal() as session:
            order = await repo.get_order_with_product(session, order_id)
            if not order:
                await message.answer(f"❌ Order #{order_id} not found.")
                return
            order.delivery_record = content
            await message.bot.send_message(
                order.user_id,
                f"✅ <b>Order #{order.id} Delivered</b>\n\n<code>{escape(content)}</code>\n\nThank you for choosing Prime Hub! 💛",
                parse_mode="HTML",
            )
            await repo.mark_delivered(session, order)
            try:
                from app.services.admin_notifications import notify_admins_new_sale
                await notify_admins_new_sale(message.bot, session, order)
            except Exception:
                pass
        await message.answer(f"✅ <b>Order #{order_id} manually delivered to customer!</b>", parse_mode="HTML")
    else:
        await state.set_state(ManualDelivery.content)
        await state.update_data(manual_order_id=order_id)
        await message.answer(f"Send the manual delivery content for Order #{order_id} now (text, photo, or document).")


@router.callback_query(F.data.startswith("manualdeliverprompt:"))
async def manual_deliver_prompt_callback(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    await state.set_state(ManualDelivery.content)
    await state.update_data(manual_order_id=order_id)
    await call.message.answer(f"Send the manual delivery content for Order #{order_id} now (text, photo, or document).")
    await call.answer()


@router.callback_query(F.data.startswith("adminforcedeliver:"))
async def admin_forcedeliver_callback(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await call.answer("Order not found.", show_alert=True)
            return
        order.delivered = False
        try:
            await deliver_order(call.bot, session, order)
            await call.message.answer(f"✅ Order #{order_id} re-delivered to customer.")
            await call.answer("Delivered!")
        except Exception as exc:
            await call.message.answer(f"❌ Re-delivery failed: {exc}")
            await call.answer("Failed", show_alert=True)


@router.message(Command("postchannel"))
async def post_to_channel_command(message: Message):
    if not admin_only(message):
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text:
        await message.answer("ℹ️ <b>Usage:</b> <code>/postchannel Your announcement or offer message</code>", parse_mode="HTML")
        return
    targets = settings.update_chat_ids() if callable(settings.update_chat_ids) else settings.update_chat_ids
    if not targets:
        await message.answer(
            "⚠️ No channel is configured yet.\n\n"
            "To connect your channel:\n"
            "1. Add this bot as Admin to your Telegram channel.\n"
            "2. In Railway Variables, set <code>UPDATE_CHAT_IDS=@YourChannelUsername</code> (or channel ID).\n"
            "3. Redeploy.",
            parse_mode="HTML",
        )
        return
    from app.services.announcements import send_to_update_chats
    sent, failed = await send_to_update_chats(message.bot, text)
    await message.answer(f"📢 Channel broadcast sent to {sent} target(s). Failed: {failed}.")


@router.message(Command("stats"))
async def stats_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        users, orders_count, revenue = await repo.stats(session)
    await message.answer(f"📊 Stats\nUsers: {users}\nOrders: {orders_count}\nRevenue: ${revenue:.2f}")


@router.message(Command("editnote"))
async def edit_note_command(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /editnote PRODUCT_ID\nExample: /editnote 1")
        return
    product_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, product_id)
    if not product:
        await message.answer("Product not found.")
        return
    await state.update_data(product_id=product_id, field="delivery_note")
    await state.set_state(EditProduct.value)
    await message.answer(
        f"📘 Send the delivery instructions for <b>{product.name}</b>.\n\n"
        "Example:\n"
        "• Login at https://example.com\n"
        "• Do not change the recovery email\n"
        "• Replacement support: 24 hours\n\n"
        "Available placeholders: <code>{product_name}</code>, <code>{quantity}</code>, "
        "<code>{order_id}</code>, <code>{support_username}</code>.\n"
        "Type <code>remove</code> to clear the note.",
        parse_mode="HTML",
    )


@router.message(Command("viewnote"))
async def view_note_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /viewnote PRODUCT_ID\nExample: /viewnote 1")
        return
    product_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, product_id)
    if not product:
        await message.answer("Product not found.")
        return
    note = product.delivery_note or "No delivery note is configured."
    await message.answer(
        f"📘 <b>Delivery note for {product.name}</b>\n\n<pre>{note}</pre>",
        parse_mode="HTML",
    )


class AddStock(StatesGroup):
    items = State()


@router.message(Command("addstock"))
async def add_stock_command(message: Message, state: FSMContext):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "📋 <b>Usage:</b> <code>/addstock PRODUCT_ID</code>\n"
            "<i>Example:</i> <code>/addstock 6</code> (for Gemini)\n\n"
            "💡 <i>Tip: Run <code>/stock</code> or <code>/listproducts</code> to view all product IDs.</i>",
            parse_mode="HTML",
        )
        return
    product_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, product_id)
        current_stock = await repo.available_stock_count(session, product_id) if product else 0
    if not product:
        await message.answer("❌ Product not found.")
        return
    await state.update_data(stock_product_id=product_id)
    await state.set_state(AddStock.items)
    await message.answer(
        f"📦 <b>Add Stock for {escape(product.name)}</b> (ID: <code>#{product.id}</code>)\n"
        f"📊 Current Available Stock: <b>{current_stock}</b>\n\n"
        "Choose how to upload your stock:\n\n"
        "📄 <b>Method 1 (Recommended for Bulk / 10+ items):</b>\n"
        "Upload a <b>.txt</b> file containing your links or keys (one per line). "
        "There is <b>NO LIMIT</b> — you can upload 20, 50, 100, or 1,000+ links at once!\n\n"
        "✍️ <b>Method 2 (Small amount):</b>\n"
        "Paste your links directly in this chat (one per line).",
        parse_mode="HTML",
    )


@router.message(AddStock.items)
async def receive_stock_items(message: Message, state: FSMContext):
    if not admin_only(message):
        await state.clear()
        return

    data = await state.get_data()
    product_id = int(data.get("stock_product_id", 0))
    if not product_id:
        await state.clear()
        await message.answer("❌ Session expired. Please run <code>/addstock PRODUCT_ID</code> again.", parse_mode="HTML")
        return

    items: list[str] = []
    source_label = "chat text"

    if message.document:
        doc = message.document
        file_name = doc.file_name or "stock.txt"
        source_label = f"file <code>{escape(file_name)}</code>"
        try:
            tg_file = await message.bot.get_file(doc.file_id)
            raw = await message.bot.download_file(tg_file.file_path)
            raw_bytes = raw.read() if hasattr(raw, "read") else raw
            try:
                content = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                content = raw_bytes.decode("latin-1", errors="replace")

            if file_name.lower().endswith(".csv"):
                import csv
                import io
                for row in csv.reader(io.StringIO(content)):
                    if row and row[0].strip():
                        val = row[0].strip()
                        if val.lower() not in {"stock", "item", "content", "link", "links", "url", "redeem_link"}:
                            items.append(val)
            else:
                for line in content.splitlines():
                    val = line.strip()
                    if val and val.lower() not in {"stock", "item", "content", "link", "links", "url", "redeem_link"}:
                        items.append(val)
        except Exception as exc:
            await message.answer(f"❌ Failed to read document: {exc}")
            return
    elif message.text:
        items = [line.strip() for line in message.text.splitlines() if line.strip()]
    else:
        await message.answer(
            "⚠️ Please upload a <b>.txt / .csv</b> file or paste stock items as text (one item per line).",
            parse_mode="HTML",
        )
        return

    if not items:
        await message.answer("❌ No valid stock items found. Please check your text or file.")
        return

    async with SessionLocal() as session:
        added = await repo.add_stock_items(session, product_id, items)
        total = await repo.available_stock_count(session, product_id)
        product = await repo.get_product(session, product_id)

    await state.clear()
    await message.answer(
        f"✅ <b>Successfully added {added} stock item(s)</b> from {source_label}!\n"
        f"📦 <b>Available stock now:</b> {total}\n"
        f"🏷️ <b>Product:</b> {product.name if product else f'#{product_id}'}",
        parse_mode="HTML",
    )
    if product and added > 0:
        try:
            users_notified, chats_notified = await notify_restock(
                message.bot, product, added, total
            )
            if users_notified or chats_notified:
                await message.answer(
                    f"🔔 Restock notifications sent to {users_notified} subscriber(s) "
                    f"and {chats_notified} update chat(s)."
                )
        except Exception as exc:
            logging.warning(f"Restock notification failed: {exc}")


@router.message(Command("stock"))
async def stock_status(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    async with SessionLocal() as session:
        if len(parts) == 1:
            rows = await repo.all_product_stock(session)
            if not rows:
                await message.answer("No products found.")
                return
            lines = ["📦 <b>All Product Stock</b>"]
            for product, available, reserved in rows:
                available = await live_stock(product.id, available, product=product)
                mode = getattr(product, "delivery_mode", "instant")
                source = "Automated" if is_paglu_product(product.id, product) else mode
                status = "✅" if available > 0 else "❌"
                lines.append(f"{status} #{product.id} {product.name} | ${float(product.price):.2f} | Available: {available} | {source}")
            await message.answer("\n".join(lines), parse_mode="HTML")
            return
        if len(parts) != 2 or not parts[1].isdigit():
            await message.answer("Usage: /stock or /stock PRODUCT_ID")
            return
        product_id = int(parts[1])
        product = await repo.get_product(session, product_id)
        if not product:
            await message.answer("Product not found.")
            return
        local_available = await repo.available_stock_count(session, product_id)
        available = await live_stock(product_id, local_available, product=product)
    await message.answer(f"📦 <b>{product.name}</b>\nPrice: <b>${float(product.price):.2f}</b>\nAvailable stock: <b>{available}</b>\nDelivery: <b>{getattr(product, 'delivery_mode', 'instant')}</b>", parse_mode="HTML")


@router.message(Command("deliverymode"))
async def delivery_mode_command(message: Message):
    if not admin_only(message): return
    parts=(message.text or "").split()
    if len(parts)!=3 or not parts[1].isdigit() or parts[2].lower() not in {"instant","manual"}:
        await message.answer("Usage: /deliverymode PRODUCT_ID instant|manual")
        return
    async with SessionLocal() as session:
        product=await repo.set_delivery_mode(session,int(parts[1]),parts[2].lower())
    await message.answer(f"✅ Delivery mode set to {parts[2].lower()}" if product else "Product not found.")


@router.message(Command("setmanualstock"))
async def set_manual_stock(message: Message):
    if not admin_only(message): return
    parts=(message.text or "").split()
    if len(parts)!=3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer("Usage: /setmanualstock PRODUCT_ID QTY")
        return
    async with SessionLocal() as session:
        product=await repo.set_delivery_mode(session,int(parts[1]),"manual")
        if not product:
            await message.answer("Product not found."); return
        added=await repo.add_manual_stock_slots(session,int(parts[1]),int(parts[2]))
        total=await repo.available_stock_count(session,int(parts[1]))
    await message.answer(f"✅ Added {added} manual-delivery unit(s). Available: {total}")


@router.message(Command("deliverorder"))
async def deliver_order_command(message: Message, state: FSMContext):
    if not admin_only(message): return
    parts=(message.text or "").split()
    if len(parts)!=2 or not parts[1].isdigit():
        await message.answer("Usage: /deliverorder ORDER_ID")
        return
    async with SessionLocal() as session:
        order=await repo.get_order_with_product(session,int(parts[1]))
        if not order or order.delivered:
            await message.answer("Order not found or already delivered."); return
    await state.update_data(manual_order_id=int(parts[1]))
    await state.set_state(ManualDelivery.content)
    await message.answer("Send the manual delivery content now (text, photo, or document).")


@router.message(ManualDelivery.content)
async def send_manual_delivery(message: Message, state: FSMContext):
    if not admin_only(message): await state.clear(); return
    data=await state.get_data(); order_id=int(data["manual_order_id"])
    async with SessionLocal() as session:
        order=await repo.get_order_with_product(session,order_id)
        if not order or order.delivered:
            await message.answer("Order is already delivered."); await state.clear(); return
        if message.photo:
            order.delivery_record = f"PHOTO_FILE_ID:{message.photo[-1].file_id}"
            await message.bot.send_photo(order.user_id,message.photo[-1].file_id,caption=f"✅ Manual delivery for order #{order.id}")
        elif message.document:
            order.delivery_record = f"DOCUMENT_FILE_ID:{message.document.file_id}"
            await message.bot.send_document(order.user_id,message.document.file_id,caption=f"✅ Manual delivery for order #{order.id}")
        elif message.text:
            order.delivery_record = message.text
            await message.bot.send_message(order.user_id,f"✅ <b>Order #{order.id} delivered</b>\n\n{message.text}",parse_mode="HTML")
        else:
            await message.answer("Send text, photo, or document."); return
        await repo.mark_delivered(session,order)
        try:
            from app.services.admin_notifications import notify_admins_new_sale
            await notify_admins_new_sale(message.bot, session, order)
        except Exception:
            pass
    await state.clear(); await message.answer(f"✅ Order #{order_id} manually delivered.")


@router.message(Command("removestock"))
async def remove_stock_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer("Usage: /removestock PRODUCT_ID QUANTITY\nExample: /removestock 1 5")
        return
    product_id, quantity = int(parts[1]), int(parts[2])
    async with SessionLocal() as session:
        removed = await repo.remove_available_stock(session, product_id, quantity)
        remaining = await repo.available_stock_count(session, product_id)
    await message.answer(f"✅ Removed {removed} item(s).\n📦 Remaining stock: {remaining}")


@router.message(Command("disablestock"))
async def disable_stock_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /disablestock PRODUCT_ID")
        return
    async with SessionLocal() as session:
        ok = await repo.disable_stock_mode(session, int(parts[1]))
    await message.answer("✅ Stock mode disabled; reusable delivery content will be used." if ok else "Product not found.")


@router.message(Command("venteme"))
async def vente_me_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client, VenteBotError
    if not ventebot_client.is_configured():
        await message.answer(
            "⚠️ <b>VenteBot API Key is not set.</b>\n\n"
            "Please add <code>VENTEBOT_API_KEY</code> in your Railway project Variables.",
            parse_mode="HTML",
        )
        return
    try:
        data = await ventebot_client.me()
        balance = data.get("wallet_balance", 0.0)
        username = data.get("username") or "N/A"
        key_name = data.get("key_name") or "Reseller Key"
        user_id = data.get("user_telegram_id") or "N/A"
        await message.answer(
            "🤖 <b>VenteBot Reseller Account Status</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 User ID: <code>{user_id}</code> (@{username})\n"
            f"🔑 Key Name: <b>{key_name}</b>\n"
            f"💰 Wallet Balance: <b>${float(balance):.2f} USD</b>\n"
            f"🌐 API URL: <code>{ventebot_client.base_url}</code>\n\n"
            "⚡ <i>Connected and ready for automated fulfillment!</i>",
            parse_mode="HTML",
        )
    except Exception as exc:
        await message.answer(f"❌ Failed to connect to VenteBot: <code>{exc}</code>", parse_mode="HTML")


def make_vente_catalog_file(products: list[dict]) -> BufferedInputFile:
    lines = [
        "=" * 80,
        "VENTEBOT COMPLETE RESELLER CATALOGUE",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"Total Products Available: {len(products)}",
        "=" * 80,
        "",
        f"{'ID':<6} | {'Price USD':<10} | {'Stock':<10} | {'Warranty':<10} | {'Product Name'}",
        "-" * 80,
    ]
    for p in products:
        p_id = p.get("id")
        p_name = p.get("name", "Unknown")
        p_price = p.get("price_usd") or p.get("reseller_price_usd") or 0.0
        p_stock = p.get("stock")
        stock_str = "Unlimited" if p_stock is None else str(p_stock)
        warranty = f"{p.get('warranty_days', 0)}d"
        lines.append(f"#{p_id:<5} | ${float(p_price):<9.2f} | {stock_str:<10} | {warranty:<10} | {p_name}")

    lines.extend([
        "",
        "=" * 80,
        "HOW TO LINK A PRODUCT IN PRIMEHUB:",
        "1. Create your product in Prime Hub (via /admin -> /addproduct or admin panel)",
        "2. Note your Prime Hub product ID (e.g. #7)",
        "3. Find the matching VenteBot ID from this list (e.g. #180 for Warp)",
        "4. Run: /ventelink PRIMEHUB_ID VENTEBOT_ID (e.g. /ventelink 7 180)",
        "=" * 80,
    ])
    payload = "\n".join(lines).encode("utf-8")
    return BufferedInputFile(payload, filename="VenteBot_Complete_Catalog.txt")


def format_vente_page(products: list[dict], page: int = 1, page_size: int = 15) -> tuple[str, InlineKeyboardMarkup | None]:
    total = len(products)
    if total == 0:
        return "No products found.", None

    total_pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * page_size
    page_products = products[start_idx : start_idx + page_size]

    lines = [
        f"📦 <b>VenteBot Products</b> (Page {page}/{total_pages} · {total} total)\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    ]
    for p in page_products:
        p_id = p.get("id")
        p_name = p.get("name")
        p_price = p.get("price_usd") or p.get("reseller_price_usd") or 0.0
        p_stock = p.get("stock")
        stock_str = "Unlimited" if p_stock is None else f"{p_stock} in stock"
        lines.append(f"• <code>#{p_id}</code> <b>{escape(str(p_name))}</b> — ${float(p_price):.2f} ({stock_str})")

    lines.append("\n💡 <b>Link:</b> <code>/ventelink PRIMEHUB_ID VENTE_ID</code>")
    lines.append("🔍 <b>Search:</b> <code>/ventelist &lt;keyword&gt;</code> (e.g. <code>/ventelist capcut</code>)")
    lines.append("📄 <b>Full export:</b> <code>/ventefile</code>")

    kb_rows = []
    nav_row = []
    if page > 1:
        nav_row.append(InlineKeyboardButton(text="⬅️ Prev", callback_data=f"ventepage:{page - 1}"))
    nav_row.append(InlineKeyboardButton(text=f"📄 {page}/{total_pages}", callback_data="ventepage:noop"))
    if page < total_pages:
        nav_row.append(InlineKeyboardButton(text="Next ➡️", callback_data=f"ventepage:{page + 1}"))
    kb_rows.append(nav_row)

    kb_rows.append([
        InlineKeyboardButton(text="📥 Download Full Catalog (.txt)", callback_data="ventepage:export"),
    ])

    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=kb_rows)


def _extract_keywords(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", (text or "").lower())
    words = cleaned.split()
    stop_words = {
        "a", "an", "the", "and", "or", "for", "with", "of", "to", "in", "on", "at",
        "private", "admin", "access", "premium", "standard", "official", "lifetime",
        "months", "month", "year", "years", "days", "day", "subscription", "account",
    }
    res = set()
    for w in words:
        if w not in stop_words and len(w) > 1:
            res.add(w)
    return res


def suggest_vente_match(prod_name: str, vente_products: list[dict]) -> dict | None:
    target_kw = _extract_keywords(prod_name)
    p_lower = prod_name.lower().strip()

    # 1. Exact or substring match first
    for vp in vente_products:
        v_name = str(vp.get("name", "")).lower().strip()
        if p_lower == v_name or p_lower in v_name or v_name in p_lower:
            return vp

    # 2. Keyword overlap match
    best_candidate = None
    best_score = 0
    for vp in vente_products:
        v_name = str(vp.get("name", "")).lower()
        v_kw = _extract_keywords(v_name)
        shared = target_kw.intersection(v_kw)
        score = len(shared)
        if score > best_score and score >= 1:
            best_score = score
            best_candidate = vp

    return best_candidate if best_score >= 1 else None


@router.message(Command("ventestatus"))
async def vente_status_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client
    if not ventebot_client.is_configured():
        await message.answer("⚠️ Set <code>VENTEBOT_API_KEY</code> in Railway first.", parse_mode="HTML")
        return

    try:
        vente_products = await ventebot_client.get_products(force_refresh=True)
    except Exception as exc:
        await message.answer(f"❌ Could not connect to VenteBot: <code>{exc}</code>", parse_mode="HTML")
        return

    vente_dict = {int(p["id"]): p for p in vente_products if isinstance(p, dict) and "id" in p}

    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)

    if not products:
        await message.answer("No products found in Prime Hub database.")
        return

    lines = ["📊 <b>Prime Hub ⟷ VenteBot Integration Status</b>\n━━━━━━━━━━━━━━━━━━━━━━"]
    unlinked = []
    linked_active = 0
    linked_out_of_stock = 0

    for p in products:
        v_id = p.ventebot_product_id
        if v_id and int(v_id) in vente_dict:
            vp = vente_dict[int(v_id)]
            v_name = vp.get("name", "Unknown")
            v_stock = vp.get("stock")
            stock_val = 999 if v_stock is None else int(v_stock)
            stock_str = "Unlimited" if v_stock is None else f"{stock_val} in stock"
            v_cost = vp.get("reseller_price_usd") or vp.get("price_usd") or 0.0

            if stock_val > 0:
                linked_active += 1
                icon = "🟢"
            else:
                linked_out_of_stock += 1
                icon = "🔴"

            lines.append(
                f"{icon} <b>#{p.id} {escape(p.name)}</b> (${float(p.price):.2f})\n"
                f"   ↳ Linked to: <code>#{v_id}</code> {escape(str(v_name))}\n"
                f"   ↳ Supplier Stock: <b>{stock_str}</b> (Wholesale: ${float(v_cost):.2f})\n"
            )
        elif v_id:
            lines.append(
                f"⚠️ <b>#{p.id} {escape(p.name)}</b> (${float(p.price):.2f})\n"
                f"   ↳ Linked to: <code>#{v_id}</code> (NOT FOUND in supplier catalog)\n"
            )
            unlinked.append(p)
        else:
            unlinked.append(p)

    if unlinked:
        lines.append("━━━━━━━━━━━━━━━━━━━━━━\n⚠️ <b>UNLINKED PRODUCTS (Showing OUT OF STOCK):</b>\n")
        for up in unlinked:
            match = suggest_vente_match(up.name, vente_products)
            lines.append(f"❌ <b>#{up.id} {escape(up.name)}</b> (${float(up.price):.2f})")
            if match:
                m_id = match.get("id")
                m_name = match.get("name")
                m_stock = match.get("stock")
                m_cost = match.get("reseller_price_usd") or match.get("price_usd") or 0.0
                stk_lbl = "Unlimited" if m_stock is None else f"{m_stock} in stock"
                lines.append(f"   💡 Suggested Match: <code>#{m_id}</code> <b>{escape(str(m_name))}</b> ({stk_lbl} | ${float(m_cost):.2f})")
                lines.append(f"   👉 Run to link: <code>/ventelink {up.id} {m_id}</code>\n")
            else:
                clean_search = re.sub(r"[^a-zA-Z0-9]+", " ", up.name).strip().split()[0] if up.name else "search"
                lines.append(f"   🔍 Find ID: <code>/ventelist {escape(clean_search)}</code>\n   👉 Run: <code>/ventelink {up.id} VENTE_ID</code>\n")

    lines.append(
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 Total: <b>{len(products)}</b> | Linked In-Stock: <b>{linked_active}</b> | "
        f"Supplier OOS: <b>{linked_out_of_stock}</b> | Unlinked: <b>{len(unlinked)}</b>\n\n"
        f"🔄 <i>Cache was forcefully refreshed from supplier.</i>"
    )

    full_text = "\n".join(lines)
    if len(full_text) <= 4000:
        await message.answer(full_text, parse_mode="HTML")
    else:
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) + 1 > 3800:
                await message.answer(chunk, parse_mode="HTML")
                chunk = line + "\n"
            else:
                chunk += line + "\n"
        if chunk:
            await message.answer(chunk, parse_mode="HTML")


@router.message(Command("venteseturl", "ventebaseurl"))
async def vente_set_url_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().startswith(("http://", "https://")):
        await message.answer(
            f"ℹ️ <b>VenteBot Base URL Manager</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Current URL:</b> <code>{escape(ventebot_client.base_url)}</code>\n\n"
            f"<b>To change:</b> <code>/venteseturl NEW_BASE_URL</code>\n"
            f"<b>Example:</b> <code>/venteseturl https://my-vente-bot.up.railway.app</code>\n\n"
            f"<i>Setting this updates the URL instantly and saves it to the database.</i>",
            parse_mode="HTML",
        )
        return
    new_url = parts[1].strip().rstrip("/")
    ventebot_client.set_base_url(new_url)
    async with SessionLocal() as session:
        await repo.set_setting(session, "ventebot_base_url", new_url)

    ping_status = "Connecting..."
    try:
        data = await ventebot_client.me()
        bal = data.get("wallet_balance", 0.0)
        ping_status = f"✅ Connected! Reseller Balance: ${float(bal):.2f} USD"
    except Exception as exc:
        ping_status = f"⚠️ URL updated, but connection check returned: <code>{escape(str(exc))}</code>"

    await message.answer(
        f"🌐 <b>VenteBot Base URL Updated</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• <b>New Endpoint:</b> <code>{escape(new_url)}</code>\n"
        f"• <b>Status:</b> {ping_status}\n\n"
        f"<i>Run <code>/ventetest</code> to inspect full connectivity or <code>/ventelist</code> to browse products.</i>",
        parse_mode="HTML",
    )


@router.message(Command("ventesetkey"))
async def vente_set_key_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        curr_status = "Set (Configured)" if ventebot_client.is_configured() else "Not Set"
        await message.answer(
            f"ℹ️ <b>VenteBot API Key Manager</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Status:</b> {curr_status}\n\n"
            f"<b>Usage:</b> <code>/ventesetkey YOUR_API_KEY</code>",
            parse_mode="HTML",
        )
        return
    new_key = parts[1].strip()
    ventebot_client.set_api_key(new_key)
    async with SessionLocal() as session:
        await repo.set_setting(session, "ventebot_api_key", new_key)
    await message.answer(
        f"🔑 <b>VenteBot API Key Updated</b>\n\n"
        f"Key registered ({len(new_key)} chars). Run <code>/ventetest</code> to verify account connectivity.",
        parse_mode="HTML",
    )


@router.message(Command("setupi", "set_upi", "changeupi"))
async def set_upi_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            f"ℹ️ <b>UPI Payment ID Manager</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Current UPI ID:</b> <code>{escape(settings.UPI_ID)}</code>\n\n"
            f"<b>To change:</b> <code>/setupi NEW_UPI_ID</code>\n"
            f"<b>Example:</b> <code>/setupi Q05299307@ybl</code>\n\n"
            f"<i>Updates immediately and saves to bot database permanently.</i>",
            parse_mode="HTML",
        )
        return
    new_upi = parts[1].strip()
    settings.UPI_ID = new_upi
    async with SessionLocal() as session:
        await repo.set_setting(session, "upi_id", new_upi)
    await message.answer(
        f"✅ <b>UPI Payment ID Updated Successfully</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• <b>New UPI ID:</b> <code>{escape(new_upi)}</code>\n"
        f"• <b>Payee Name:</b> <code>{escape(settings.UPI_NAME)}</code>\n\n"
        f"<i>All customers checking out via UPI or topping up wallet will now pay to this new UPI ID immediately!</i>",
        parse_mode="HTML",
    )


@router.message(Command("ventetest", "venteping"))
async def vente_test_command(message: Message):
    if not admin_only(message):
        return
    import time
    from app.services.ventebot import ventebot_client
    url = ventebot_client.base_url
    has_key = bool(ventebot_client.api_key)
    masked_key = (ventebot_client.api_key[:6] + "..." + ventebot_client.api_key[-4:]) if len(ventebot_client.api_key) > 10 else ("Configured" if has_key else "Missing")

    msg = await message.answer(f"🔍 <b>Testing VenteBot API...</b>\n\nTarget: <code>{escape(url)}</code>", parse_mode="HTML")
    try:
        t0 = time.time()
        me_data = await ventebot_client.me()
        elapsed = int((time.time() - t0) * 1000)
        bal = me_data.get("wallet_balance", 0.0)
        user_tg = me_data.get("user_telegram_id") or "N/A"
        prods = await ventebot_client.get_products(force_refresh=True, raise_for_error=True)
        await msg.edit_text(
            "✅ <b>VenteBot Diagnostic: 100% HEALTHY</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 Endpoint: <code>{escape(url)}</code>\n"
            f"⚡ Latency: <b>{elapsed} ms</b>\n"
            f"🔑 API Key: <code>{masked_key}</code>\n"
            f"👤 Reseller ID: <code>{user_tg}</code>\n"
            f"💰 Wallet Balance: <b>${float(bal):.2f} USD</b>\n"
            f"📦 Live Products: <b>{len(prods)} items available</b>\n\n"
            "🎉 <i>Connection is active and ready for live linking and order delivery!</i>",
            parse_mode="HTML",
        )
    except Exception as exc:
        err_str = str(exc)
        cause = "Server is not responding or unreachable."
        if "404" in err_str:
            cause = "The Railway deployment is offline, expired, or the domain has changed."
        elif "401" in err_str or "403" in err_str:
            cause = "The API key is invalid, expired, or missing permissions."
        elif "timeout" in err_str.lower():
            cause = "Network connection timed out reaching the server."

        await msg.edit_text(
            "❌ <b>VenteBot Diagnostic: CONNECTION FAILED</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 <b>Endpoint:</b> <code>{escape(url)}</code>\n"
            f"🔑 <b>API Key:</b> <code>{masked_key}</code>\n"
            f"⚠️ <b>Error:</b> <code>{escape(err_str)}</code>\n\n"
            f"💡 <b>Root Cause:</b> {cause}\n\n"
            "🔧 <b>How to fix:</b>\n"
            "1. If VenteBot was redeployed to a new URL: <code>/venteseturl NEW_URL</code>\n"
            "2. If you need to update the API key: <code>/ventesetkey NEW_KEY</code>\n"
            "3. Check your Railway dashboard to confirm the VenteBot service is running.\n\n"
            "🛒 <i>Tip: Cuppon'sHub (@Cupponbot) is online with 54 products ready! Use <code>/cupponlist</code>.</i>",
            parse_mode="HTML",
        )


@router.message(Command("ventelist"))
async def vente_list_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client
    if not ventebot_client.is_configured():
        await message.answer(
            "⚠️ <b>VenteBot API Key is missing.</b>\n\n"
            "Set it via <code>/ventesetkey YOUR_KEY</code> or via Railway variable <code>VENTEBOT_API_KEY</code>.",
            parse_mode="HTML",
        )
        return

    parts = (message.text or "").split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""

    try:
        products = await ventebot_client.get_products(force_refresh=True, raise_for_error=True)
        if not products:
            await message.answer(
                f"ℹ️ VenteBot returned 0 products.\n\n"
                f"Endpoint: <code>{escape(ventebot_client.base_url)}</code>\n"
                f"Check <code>/ventetest</code> to test connection.",
                parse_mode="HTML",
            )
            return

        if query and query.lower() not in {"all", "file", "export"}:
            q_lower = query.lower()
            filtered = [
                p for p in products
                if q_lower in str(p.get("name", "")).lower()
                or q_lower in str(p.get("description", "")).lower()
                or q_lower == str(p.get("id"))
            ]
            if not filtered:
                await message.answer(
                    f"🔍 No VenteBot products found matching <b>'{escape(query)}'</b>.\n\n"
                    f"• Type <code>/ventelist</code> to browse all products page by page.\n"
                    f"• Type <code>/ventefile</code> to download the full catalogue text file.",
                    parse_mode="HTML",
                )
                return

            lines = [f"🔍 <b>VenteBot Results for '{escape(query)}'</b> ({len(filtered)} found):\n━━━━━━━━━━━━━━━━━━━━━━"]
            for p in filtered[:40]:
                p_id = p.get("id")
                p_name = p.get("name")
                p_price = p.get("price_usd") or p.get("reseller_price_usd") or 0.0
                p_stock = p.get("stock")
                stock_str = "Unlimited" if p_stock is None else f"{p_stock} in stock"
                lines.append(f"• <code>#{p_id}</code> <b>{escape(str(p_name))}</b> — ${float(p_price):.2f} ({stock_str})")

            lines.append("\n💡 <b>How to link:</b>")
            lines.append("<code>/ventelink PRIMEHUB_ID VENTE_ID</code> (e.g. <code>/ventelink 7 142</code>)")
            await message.answer("\n".join(lines), parse_mode="HTML")
            return

        if query.lower() in {"file", "export"}:
            doc = make_vente_catalog_file(products)
            await message.answer_document(
                doc,
                caption=f"📦 <b>VenteBot Complete Catalogue</b> ({len(products)} products)",
                parse_mode="HTML",
            )
            return

        text, kb = format_vente_page(products, page=1)
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
    except Exception as exc:
        await message.answer(
            f"❌ <b>Could not load VenteBot catalogue:</b> <code>{escape(str(exc))}</code>\n\n"
            f"🌐 <b>Current URL:</b> <code>{escape(ventebot_client.base_url)}</code>\n\n"
            f"💡 <b>Why this happened:</b> The VenteBot Railway server returned <code>404 Not Found (Application not found)</code>.\n"
            f"This means the Railway deployment hosting VenteBot is offline, expired, or has a new URL.\n\n"
            f"🔧 <b>Fix options:</b>\n"
            f"• <code>/venteseturl NEW_URL</code> — Update VenteBot API URL\n"
            f"• <code>/ventesetkey NEW_KEY</code> — Update VenteBot API Key\n"
            f"• <code>/ventetest</code> — Run live connection test\n\n"
            f"🛒 <i>Tip: Cuppon'sHub (@Cupponbot) is online with 54 products ready! Use <code>/cupponlist</code>.</i>",
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("ventepage:"))
async def vente_page_callback(call: CallbackQuery):
    if not (call.from_user and is_admin(call.from_user.id)):
        await call.answer("Admins only.", show_alert=True)
        return
    action = call.data.split(":", 1)[1]
    if action == "noop":
        await call.answer()
        return
    if action == "export":
        await call.answer("Generating catalogue file...")
        from app.services.ventebot import ventebot_client
        products = await ventebot_client.get_products(force_refresh=False)
        doc = make_vente_catalog_file(products)
        await call.message.answer_document(
            doc,
            caption=f"📄 <b>VenteBot Full Catalogue</b> ({len(products)} products)",
            parse_mode="HTML",
        )
        return

    try:
        page = int(action)
    except ValueError:
        await call.answer()
        return

    await call.answer()
    from app.services.ventebot import ventebot_client
    products = await ventebot_client.get_products(force_refresh=False)
    text, kb = format_vente_page(products, page=page)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass


@router.message(Command("ventefile"))
async def vente_file_command(message: Message):
    if not admin_only(message):
        return
    from app.services.ventebot import ventebot_client
    if not ventebot_client.is_configured():
        await message.answer("⚠️ Set <code>VENTEBOT_API_KEY</code> in Railway first.", parse_mode="HTML")
        return
    try:
        await message.answer("⏳ Generating complete VenteBot product catalogue file...")
        products = await ventebot_client.get_products(force_refresh=True)
        if not products:
            await message.answer("No products returned from VenteBot.")
            return
        doc = make_vente_catalog_file(products)
        await message.answer_document(
            doc,
            caption=(
                f"📦 <b>VenteBot Complete Catalogue</b>\n"
                f"Total Products: <b>{len(products)}</b>\n\n"
                f"Open this text file to view all product IDs, names, prices, and live stock!\n"
                f"Use <code>/ventelink PRIMEHUB_ID VENTE_ID</code> to link any product."
            ),
            parse_mode="HTML",
        )
    except Exception as exc:
        await message.answer(f"❌ Error generating catalogue file: <code>{exc}</code>", parse_mode="HTML")


@router.message(Command("venteinfo"))
async def vente_info_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /venteinfo VENTEBOT_PRODUCT_ID\nExample: /venteinfo 16")
        return
    v_id = int(parts[1])
    from app.services.ventebot import ventebot_client
    if not ventebot_client.is_configured():
        await message.answer("⚠️ Set <code>VENTEBOT_API_KEY</code> in Railway first.", parse_mode="HTML")
        return
    try:
        products = await ventebot_client.get_products(force_refresh=False)
        target = next((p for p in products if int(p.get("id") or 0) == v_id), None)
        if not target:
            await message.answer(f"VenteBot product #{v_id} not found.")
            return

        name = target.get("name", "Unknown")
        desc = target.get("description", "No description")
        price = target.get("price_usd") or target.get("reseller_price_usd") or 0.0
        std_price = target.get("standard_price_usd")
        stock = target.get("stock")
        stock_str = "Unlimited" if stock is None else str(stock)
        warranty = target.get("warranty_days", 0)
        delivery_type = target.get("delivery_type", "instant")

        text = (
            f"ℹ️ <b>VenteBot Product Details:</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🆔 VenteBot ID: <code>#{v_id}</code>\n"
            f"📦 Name: <b>{escape(str(name))}</b>\n"
            f"💵 Wholesale Cost: <b>${float(price):.2f} USD</b>\n"
            + (f"🏷️ Standard Cost: <b>${float(std_price):.2f} USD</b>\n" if std_price else "")
            + f"📦 Live Stock: <b>{stock_str}</b>\n"
            f"🛡️ Warranty: <b>{warranty} days</b>\n"
            f"⚡ Delivery Type: <b>{delivery_type}</b>\n"
            f"📝 Description: {escape(str(desc))}\n\n"
            f"💡 <b>To link to Prime Hub:</b>\n"
            f"<code>/ventelink &lt;PrimeHub_Product_ID&gt; {v_id}</code>"
        )
        await message.answer(text, parse_mode="HTML")
    except Exception as exc:
        await message.answer(f"❌ Error fetching product info: <code>{exc}</code>", parse_mode="HTML")


@router.message(Command("ventelink"))
async def vente_link_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer("Usage: /ventelink PRIMEHUB_PRODUCT_ID VENTEBOT_PRODUCT_ID\nExample: /ventelink 5 12")
        return
    primehub_id, ventebot_id = int(parts[1]), int(parts[2])
    async with SessionLocal() as session:
        product = await repo.get_product(session, primehub_id)
        if not product:
            await message.answer(f"Prime Hub product #{primehub_id} not found.")
            return
        product.ventebot_product_id = ventebot_id
        product.stock_enabled = False
        product.delivery_mode = "instant"
        await session.commit()
    await message.answer(
        f"✅ <b>Linked successfully!</b>\n\n"
        f"Prime Hub Product: <b>{product.name}</b> (<code>#{primehub_id}</code>)\n"
        f"VenteBot Wholesale ID: <code>#{ventebot_id}</code>\n"
        f"Selling Price: <b>${float(product.price):.2f} USD</b>\n"
        f"Category: <b>{product.category}</b>\n\n"
        "⚡ <i>Live stock and automated delivery are now connected to VenteBot!</i>",
        parse_mode="HTML",
    )


@router.message(Command("deletecategory"))
async def delete_category_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: /deletecategory CATEGORY_NAME\nExample: /deletecategory Vente Services")
        return
    target_category = parts[1].strip()
    async with SessionLocal() as session:
        stmt = select(Product).where(Product.category.ilike(target_category))
        prods = list((await session.execute(stmt)).scalars().all())
        if not prods:
            await message.answer(f"No products found in category '{target_category}'.")
            return
        count = len(prods)
        for p in prods:
            await session.delete(p)
        await session.commit()
    await message.answer(f"🗑️ <b>Deleted category '{target_category}'</b> and removed {count} product(s).", parse_mode="HTML")


@router.message(Command("clearventeproducts"))
async def clear_vente_products_command(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        stmt = select(Product).where(Product.category == "Vente Services")
        prods = list((await session.execute(stmt)).scalars().all())
        count = len(prods)
        for p in prods:
            await session.delete(p)
        await session.commit()
    await message.answer(f"🗑️ Cleaned up {count} auto-imported products from 'Vente Services'.\nYour custom categories are untouched.", parse_mode="HTML")


@router.message(Command("venteunlink"))
async def vente_unlink_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /venteunlink PRIMEHUB_PRODUCT_ID\nExample: /venteunlink 5")
        return
    primehub_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, primehub_id)
        if not product:
            await message.answer(f"Product #{primehub_id} not found.")
            return
        product.ventebot_product_id = None
        product.stock_enabled = True
        await session.commit()
    await message.answer(f"✅ Product #{primehub_id} ({product.name}) unlinked from VenteBot.")


@router.message(Command("checkrestock"))
async def check_restock_command(message: Message):
    if not admin_only(message):
        return
    await message.answer("⏳ <i>Checking automated stock levels for all connected products...</i>", parse_mode="HTML")
    from app.services.restock_monitor import check_supplier_restocks, _last_known_stock
    try:
        report = await check_supplier_restocks(message.bot)
        tracked_count = len(_last_known_stock)
        if report:
            items_str = "\n".join(f"• {escape(r)}" for r in report)
            await message.answer(
                f"🎉 <b>New Stock Detected & Alerts Sent!</b>\n\n"
                f"{items_str}\n\n"
                f"📊 Currently monitoring {tracked_count} product(s) every 15 minutes.",
                parse_mode="HTML",
            )
        else:
            await message.answer(
                f"✅ <b>Stock check complete.</b>\n\n"
                f"No new restocks detected at this time.\n"
                f"📊 Currently tracking <b>{tracked_count}</b> connected product(s).\n"
                f"⏱️ Automated background check runs every <b>15 minutes</b>.",
                parse_mode="HTML",
            )
    except Exception as exc:
        await message.answer(f"❌ Error during restock check: <code>{escape(str(exc))}</code>", parse_mode="HTML")


@router.callback_query(F.data.startswith("announceprod:"))
async def announce_product_callback(call: CallbackQuery):
    if not admin_only(call):
        return
    prod_id = int(call.data.split(":", 1)[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, prod_id)
        if not product:
            await call.answer("Product not found.", show_alert=True)
            return
        from app.services.ventebot import get_effective_product_stock
        stock = await get_effective_product_stock(session, product, force_refresh=True)

    from app.services.announcements import notify_new_product
    _, chats = await notify_new_product(call.bot, product, available=stock, broadcast_users=False)
    await call.answer(f"Dispatched announcement to {chats} chat(s)!", show_alert=True)
    await call.message.answer(
        f"📢 <b>New Product Announcement Dispatched!</b>\n\n"
        f"📦 <b>{escape(product.name)}</b>\n"
        f"✅ Clean announcement card sent to <b>{chats}</b> channel(s)/group(s) and admins.",
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("announceprodall:"))
async def announce_product_all_callback(call: CallbackQuery):
    if not admin_only(call):
        return
    prod_id = int(call.data.split(":", 1)[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, prod_id)
        if not product:
            await call.answer("Product not found.", show_alert=True)
            return
        from app.services.ventebot import get_effective_product_stock
        stock = await get_effective_product_stock(session, product, force_refresh=True)

    await call.answer("Broadcasting...", show_alert=False)
    await call.message.answer("⏳ <i>Broadcasting clean product announcement card to all bot users & channels...</i>", parse_mode="HTML")
    from app.services.announcements import notify_new_product
    users_cnt, chats_cnt = await notify_new_product(call.bot, product, available=stock, broadcast_users=True)
    await call.message.answer(
        f"✅ <b>Broadcast Complete!</b>\n\n"
        f"📦 <b>{escape(product.name)}</b>\n"
        f"👥 In-bot users notified: <b>{users_cnt}</b>\n"
        f"📢 Channels/groups: <b>{chats_cnt}</b>",
        parse_mode="HTML",
    )


@router.message(Command("announceproduct"))
async def announce_product_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/announceproduct PRODUCT_ID</code>\nExample: <code>/announceproduct 5</code>", parse_mode="HTML")
        return
    prod_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, prod_id)
        if not product:
            await message.answer(f"Product #{prod_id} not found.")
            return
        from app.services.ventebot import get_effective_product_stock
        stock = await get_effective_product_stock(session, product, force_refresh=True)

    from app.services.announcements import notify_new_product
    _, chats = await notify_new_product(message.bot, product, available=stock, broadcast_users=False)
    await message.answer(
        f"📢 <b>New Product Announcement Dispatched!</b>\n\n"
        f"📦 <b>{escape(product.name)}</b>\n"
        f"✅ Clean announcement card sent to <b>{chats}</b> channel(s)/group(s) and admins.",
        parse_mode="HTML",
    )


@router.message(Command("announcerestock"))
async def announce_restock_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/announcerestock PRODUCT_ID [UNITS]</code>\nExample: <code>/announcerestock 6 50</code>", parse_mode="HTML")
        return
    prod_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, prod_id)
        if not product:
            await message.answer(f"Product #{prod_id} not found.")
            return
        from app.services.ventebot import get_effective_product_stock
        stock = await get_effective_product_stock(session, product, force_refresh=True)

    added = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else max(1, stock)
    from app.services.announcements import notify_restock
    user_sent, chats_notified = await notify_restock(message.bot, product, added, stock)
    await message.answer(
        f"🔔 <b>Restock Announcement Dispatched!</b>\n\n"
        f"📦 <b>{escape(product.name)}</b>\n"
        f"👥 In-bot subscribers notified: <b>{user_sent}</b>\n"
        f"📢 Channels/groups broadcast: <b>{chats_notified}</b>",
        parse_mode="HTML",
    )


# ---------------------------------------------------------
# VenteBot Order Re-check & Activation Handlers
# ---------------------------------------------------------

@router.message(Command("venterecheck"))
async def venterecheck_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/venterecheck ORDER_ID</code>", parse_mode="HTML")
        return
    order_id = int(parts[1])
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await message.answer(f"❌ Order #{order_id} not found.")
            return
        from app.services.delivery import recheck_and_deliver_ventebot
        success, info = await recheck_and_deliver_ventebot(message.bot, session, order)
    await message.answer(f"🔍 <b>VenteBot Re-check Result for Order #{order_id}:</b>\n\n{info}", parse_mode="HTML")


@router.callback_query(F.data.startswith("venterecheck:"))
async def cb_venterecheck(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    await call.answer("Checking VenteBot status...")
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await call.message.answer(f"❌ Order #{order_id} not found.")
            return
        from app.services.delivery import recheck_and_deliver_ventebot
        success, info = await recheck_and_deliver_ventebot(call.bot, session, order)
    await call.message.answer(f"🔍 <b>VenteBot Re-check (Order #{order_id}):</b>\n\n{info}", parse_mode="HTML")


@router.callback_query(F.data.startswith("admin_order_inspect:"))
async def cb_admin_order_inspect(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    await call.answer()
    async with SessionLocal() as session:
        text, markup = await render_order_card(session, order_id)
    await call.message.answer(text, reply_markup=markup, parse_mode="HTML")


# ---------------------------------------------------------
# Cuppon'sHub Integration Handlers (@Cupponbot)
# ---------------------------------------------------------

@router.message(Command("cupponstatus"))
async def cuppon_status_command(message: Message):
    if not admin_only(message):
        return
    from app.services.cupponshub import cupponshub_client
    if not cupponshub_client.is_configured():
        await message.answer("⚠️ Cuppon'sHub API Key is not set.\nPlease set <code>CUPPONSHUB_API_KEY</code> in Railway.", parse_mode="HTML")
        return

    try:
        balance = await cupponshub_client.get_balance()
        cuppon_prods = await cupponshub_client.get_products(force_refresh=True)
    except Exception as exc:
        await message.answer(f"❌ Could not connect to Cuppon'sHub: <code>{exc}</code>", parse_mode="HTML")
        return

    cuppon_dict = {str(p.get("key", "")).strip(): p for p in cuppon_prods if isinstance(p, dict) and p.get("key")}

    async with SessionLocal() as session:
        products = await repo.list_products(session, only_active=False)

    if not products:
        await message.answer("No products found in Prime Hub database.")
        return

    lines = [
        "📊 <b>Prime Hub ⟷ Cuppon'sHub Integration Status</b>",
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"💰 Cuppon'sHub Wallet: <b>${balance:.2f} USDT</b>",
        f"📦 Available Wholesale Catalog: <b>{len(cuppon_prods)} products</b>\n",
    ]
    linked_active = 0
    linked_out_of_stock = 0

    for p in products:
        ch_key = getattr(p, "cupponshub_product_id", None)
        if ch_key and str(ch_key).strip() in cuppon_dict:
            cp = cuppon_dict[str(ch_key).strip()]
            cp_name = cp.get("name", "Unknown")
            cp_stock = cp.get("stock")
            stock_val = 0 if cp_stock is None else int(cp_stock)
            stock_str = "Unlimited" if cp_stock is None else f"{stock_val} in stock"
            cp_cost = cp.get("price_usdt_from") or cp.get("price_usdt") or 0.0

            if stock_val > 0:
                linked_active += 1
                icon = "🟢"
            else:
                linked_out_of_stock += 1
                icon = "🔴"

            lines.append(
                f"{icon} <b>#{p.id} {escape(p.name)}</b> (${float(p.price):.2f})\n"
                f"   ↳ Key: <code>{escape(str(ch_key))}</code> ({escape(str(cp_name))})\n"
                f"   ↳ Supplier Stock: <b>{stock_str}</b> (Wholesale: ${float(cp_cost):.2f} USDT)\n"
            )

    lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    lines.append(f"🟢 Active in Stock: <b>{linked_active}</b> | 🔴 Out of Stock: <b>{linked_out_of_stock}</b>\n")
    lines.append("💡 <b>Quick Linking Commands:</b>")
    lines.append("• <code>/cupponlink PRIMEHUB_ID CUPPON_KEY</code> — Link product")
    lines.append("• <code>/cupponunlink PRIMEHUB_ID</code> — Unlink product")
    lines.append("• <code>/cupponlist [search]</code> — Search catalog & copy keys")
    lines.append("• <code>/cupponme</code> — Check account & balance")

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("cupponlink"))
async def cuppon_link_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer(
            "<b>Usage:</b>\n<code>/cupponlink PRIMEHUB_ID CUPPON_KEY</code>\n\n"
            "<i>Example:</i>\n<code>/cupponlink 5 coursera_premium_12_months</code>\n\n"
            "💡 Use <code>/cupponlist</code> to browse all available product keys.",
            parse_mode="HTML",
        )
        return

    primehub_id = int(parts[1])
    cuppon_key = parts[2].strip()

    from app.services.cupponshub import cupponshub_client
    catalog_item = None
    if cupponshub_client.is_configured():
        try:
            prods = await cupponshub_client.get_products()
            catalog_item = next((p for p in prods if str(p.get("key", "")).strip() == cuppon_key), None)
        except Exception:
            pass

    async with SessionLocal() as session:
        product = await repo.get_product(session, primehub_id)
        if not product:
            await message.answer(f"❌ Prime Hub product #{primehub_id} not found.")
            return

        product.cupponshub_product_id = cuppon_key
        product.stock_enabled = False
        product.delivery_mode = "instant"
        await session.commit()

    cost_str = f"${float(catalog_item.get('price_usdt_from') or catalog_item.get('price_usdt') or 0):.2f} USDT" if catalog_item else "N/A"
    stock_str = str(catalog_item.get("stock", "Unknown")) if catalog_item else "Live"

    await message.answer(
        f"✅ <b>Linked to Cuppon'sHub Successfully!</b>\n\n"
        f"📦 Prime Hub Product: <b>{escape(product.name)}</b> (<code>#{primehub_id}</code>)\n"
        f"🔑 Cuppon Key: <code>{escape(cuppon_key)}</code>\n"
        f"💰 Wholesale Rate: <b>{cost_str}</b>\n"
        f"📊 Live Stock: <b>{stock_str}</b>\n"
        f"🏷️ Your Selling Price: <b>${float(product.price):.2f} USD</b>\n\n"
        "⚡ <i>Live stock and automated delivery are now connected!</i>",
        parse_mode="HTML",
    )


@router.message(Command("cupponunlink"))
async def cuppon_unlink_command(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/cupponunlink PRIMEHUB_PRODUCT_ID</code>\nExample: <code>/cupponunlink 5</code>", parse_mode="HTML")
        return
    primehub_id = int(parts[1])
    async with SessionLocal() as session:
        product = await repo.get_product(session, primehub_id)
        if not product:
            await message.answer(f"❌ Product #{primehub_id} not found.")
            return
        product.cupponshub_product_id = None
        product.stock_enabled = True
        await session.commit()
    await message.answer(f"✅ Product #{primehub_id} (<b>{escape(product.name)}</b>) unlinked from Cuppon'sHub.", parse_mode="HTML")


@router.message(Command("cupponlist"))
async def cuppon_list_command(message: Message):
    if not admin_only(message):
        return
    from app.services.cupponshub import cupponshub_client
    if not cupponshub_client.is_configured():
        await message.answer("⚠️ Set <code>CUPPONSHUB_API_KEY</code> in Railway first.", parse_mode="HTML")
        return

    parts = (message.text or "").split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""

    try:
        products = await cupponshub_client.get_products(force_refresh=True)
        if not products:
            await message.answer("No products returned from Cuppon'sHub.")
            return

        if query:
            q_lower = query.lower()
            filtered = [
                p for p in products
                if q_lower in str(p.get("name", "")).lower()
                or q_lower in str(p.get("key", "")).lower()
                or q_lower in str(p.get("description", "")).lower()
            ]
            if not filtered:
                await message.answer(f"🔍 No Cuppon'sHub products found matching <b>'{escape(query)}'</b>.\nType <code>/cupponlist</code> to view all.", parse_mode="HTML")
                return
            products = filtered

        lines = [
            f"🛒 <b>Cuppon'sHub Wholesale Catalog</b> ({len(products)} products)\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        ]
        for p in products:
            key = p.get("key", "")
            name = p.get("name", "Unknown")
            stock = p.get("stock", 0)
            price = p.get("price_usdt_from") or p.get("price_usdt") or 0.0
            stock_str = f"🟢 {stock} in stock" if stock and int(stock) > 0 else "🔴 Out of stock"

            lines.append(
                f"• <b>{escape(str(name))}</b>\n"
                f"  🔑 Key: <code>{escape(str(key))}</code>\n"
                f"  💵 Price: <b>${float(price):.2f} USDT</b> | {stock_str}\n"
                f"  👉 <code>/cupponlink PRIMEHUB_ID {escape(str(key))}</code>\n"
            )

        full_text = "\n".join(lines)
        if len(full_text) > 4000:
            chunks = [lines[i:i + 15] for i in range(0, len(lines), 15)]
            for ch in chunks:
                await message.answer("\n".join(ch), parse_mode="HTML")
        else:
            await message.answer(full_text, parse_mode="HTML")
    except Exception as exc:
        await message.answer(f"❌ Error fetching Cuppon'sHub catalogue: <code>{exc}</code>", parse_mode="HTML")


@router.message(Command("cupponme"))
async def cuppon_me_command(message: Message):
    if not admin_only(message):
        return
    from app.services.cupponshub import cupponshub_client
    if not cupponshub_client.is_configured():
        await message.answer("⚠️ Set <code>CUPPONSHUB_API_KEY</code> in Railway first.", parse_mode="HTML")
        return
    try:
        balance = await cupponshub_client.get_balance()
        products = await cupponshub_client.get_products(force_refresh=True)
        in_stock = sum(1 for p in products if p.get("stock") and int(p.get("stock")) > 0)
        await message.answer(
            "🤖 <b>Cuppon'sHub Reseller Account Status</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 USDT Balance: <b>${balance:.2f} USDT</b>\n"
            f"📦 Total Products: <b>{len(products)}</b> (🟢 {in_stock} in stock)\n"
            f"🌐 API URL: <code>{cupponshub_client.base_url}</code>\n"
            f"🤖 Telegram Bot: @Cupponbot\n"
            f"🖥️ Reseller Panel: https://cupponhub.shop/reseller/panel/\n\n"
            "⚡ <i>Connected and ready for automated fulfillment!</i>",
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
    except Exception as exc:
        await message.answer(f"❌ Failed to connect to Cuppon'sHub: <code>{exc}</code>", parse_mode="HTML")


@router.message(Command("cupponrecheck"))
async def cupponrecheck_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/cupponrecheck ORDER_ID</code>", parse_mode="HTML")
        return
    order_id = int(parts[1])
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await message.answer(f"❌ Order #{order_id} not found.")
            return
        from app.services.delivery import recheck_and_deliver_cupponshub
        success, info = await recheck_and_deliver_cupponshub(message.bot, session, order)
    await message.answer(f"🔍 <b>Cuppon'sHub Re-check Result for Order #{order_id}:</b>\n\n{info}", parse_mode="HTML")


@router.callback_query(F.data.startswith("cupponrecheck:"))
async def cb_cupponrecheck(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    order_id = int(call.data.split(":")[1])
    await call.answer("Checking Cuppon'sHub status...")
    async with SessionLocal() as session:
        order = await repo.get_order_with_product(session, order_id)
        if not order:
            await call.message.answer(f"❌ Order #{order_id} not found.")
            return
        from app.services.delivery import recheck_and_deliver_cupponshub
        success, info = await recheck_and_deliver_cupponshub(call.bot, session, order)
    await call.message.answer(f"🔍 <b>Cuppon'sHub Re-check (Order #{order_id}):</b>\n\n{info}", parse_mode="HTML")


# ---------------------------------------------------------
# User Suspension & Ban Protection Handlers (Admin Only)
# ---------------------------------------------------------

@router.message(Command("block"))
async def block_user_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/block TELEGRAM_USER_ID [reason]</code>", parse_mode="HTML")
        return
    target_id = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "Unusual activity / Admin decision"
    async with SessionLocal() as session:
        success = await repo.block_user(session, target_id)
        await repo.audit_log(session, message.from_user.id, "block_user", f"Blocked user {target_id}. Reason: {reason}")
    if success:
        await message.answer(
            f"🚫 <b>User Suspended</b>\n\n"
            f"• Telegram ID: <code>{target_id}</code>\n"
            f"• Reason: <b>{escape(reason)}</b>\n\n"
            "This user can no longer view products, place orders, or access the bot.",
            parse_mode="HTML",
        )
    else:
        await message.answer(f"❌ User <code>{target_id}</code> not found in database.", parse_mode="HTML")


@router.message(Command("unblock"))
async def unblock_user_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: <code>/unblock TELEGRAM_USER_ID</code>", parse_mode="HTML")
        return
    target_id = int(parts[1])
    async with SessionLocal() as session:
        success = await repo.unblock_user(session, target_id)
        await repo.audit_log(session, message.from_user.id, "unblock_user", f"Unblocked user {target_id}")
    if success:
        await message.answer(f"✅ User <code>{target_id}</code> has been unblocked. Full access restored.", parse_mode="HTML")
    else:
        await message.answer(f"❌ User <code>{target_id}</code> not found in database.", parse_mode="HTML")


@router.message(Command("blockedusers"))
async def blocked_users_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        users = await repo.list_blocked_users(session, limit=50)
    if not users:
        await message.answer("🎉 <i>No users are currently blocked or suspended.</i>", parse_mode="HTML")
        return
    text = f"🚫 <b>Suspended / Blocked Users ({len(users)}):</b>\n\n"
    buttons = []
    for u in users:
        uname = f"@{u.username}" if u.username else "No username"
        fname = escape(u.first_name or "User")
        text += f"• <b>{fname}</b> ({uname}) — <code>{u.id}</code>\n"
        buttons.append([InlineKeyboardButton(text=f"✅ Unblock {u.id}", callback_data=f"admin_unblock_user:{u.id}")])
    buttons.append([InlineKeyboardButton(text="🔙 Admin Menu", callback_data="admin_nav:main")])
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")


@router.callback_query(F.data.startswith("admin_block_user:"))
async def cb_admin_block_user(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    target_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        await repo.block_user(session, target_id)
        await repo.audit_log(session, call.from_user.id, "block_user", f"Blocked user {target_id}")
    await call.answer("🚫 User suspended!", show_alert=True)
    await call.message.answer(f"🚫 User <code>{target_id}</code> has been suspended from Prime Hub.", parse_mode="HTML")


@router.callback_query(F.data.startswith("admin_unblock_user:"))
async def cb_admin_unblock_user(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    target_id = int(call.data.split(":")[1])
    async with SessionLocal() as session:
        await repo.unblock_user(session, target_id)
        await repo.audit_log(session, call.from_user.id, "unblock_user", f"Unblocked user {target_id}")
    await call.answer("✅ User unblocked!", show_alert=True)
    await call.message.answer(f"✅ User <code>{target_id}</code> access restored.", parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:blockedusers")
async def cb_admin_nav_blockedusers(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    async with SessionLocal() as session:
        users = await repo.list_blocked_users(session, limit=50)
    if not users:
        await call.message.answer(
            "🎉 <i>No users are currently blocked or suspended.</i>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Admin Menu", callback_data="admin_nav:main")]]),
            parse_mode="HTML"
        )
        return
    text = f"🚫 <b>Suspended / Blocked Users ({len(users)}):</b>\n\n"
    buttons = []
    for u in users:
        uname = f"@{u.username}" if u.username else "No username"
        fname = escape(u.first_name or "User")
        text += f"• <b>{fname}</b> ({uname}) — <code>{u.id}</code>\n"
        buttons.append([InlineKeyboardButton(text=f"✅ Unblock {u.id}", callback_data=f"admin_unblock_user:{u.id}")])
    buttons.append([InlineKeyboardButton(text="🔙 Admin Menu", callback_data="admin_nav:main")])
    await call.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")


# ---------------------------------------------------------
# Customer Analytics, Wallet Management & Retargeting
# ---------------------------------------------------------

async def render_customer_analytics_view(session: AsyncSession) -> tuple[str, InlineKeyboardMarkup]:
    data = await repo.get_customer_segments_summary(session)
    inr_rate = float(getattr(settings, "UPI_INR_PER_USD", 86.5))
    wallet_inr = int(round(data["wallet_total_usd"] * inr_rate))

    text = (
        "👥 <b>Prime Hub Customer Analytics & Retargeting Funnel</b>\n\n"
        f"📊 <b>Total Registered Users:</b> <b>{data['total_users']}</b>\n"
        f"🚫 <b>Suspended Users:</b> <b>{data['blocked_users']}</b>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎯 <b>Customer Funnel Segments:</b>\n\n"
        f"🟢 <b>Active Buyers (Purchased >= 1):</b> <b>{data['buyers']}</b> ({data['conversion_rate']:.1f}%)\n"
        "<i>Customers who successfully paid and received products.</i>\n\n"
        f"🟡 <b>Cart Abandoners:</b> <b>{data['abandoned']}</b>\n"
        "<i>Users who initiated an order/checkout but didn't finish payment.</i>\n\n"
        f"🔴 <b>Never Purchased (Browsers/Leads):</b> <b>{data['never_ordered']}</b>\n"
        "<i>Users who registered or browsed catalog but never placed an order.</i>\n\n"
        f"💰 <b>Unspent Wallet Holders:</b> <b>{data['wallet_users']}</b>\n"
        f"💵 <b>Total Wallet Balance Held:</b> <b>${data['wallet_total_usd']:.2f} (~₹{wallet_inr:,})</b>\n"
        "<i>Users with deposited funds sitting in their Prime Hub wallet!</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "📢 <b>Targeted Marketing Actions:</b>\n"
        "Choose an audience below to send tailored deals and boost sales:"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"💰 Message Wallet Users ({data['wallet_users']})", callback_data="admin_target_broadcast:wallet"),
        ],
        [
            InlineKeyboardButton(text=f"🛒 Message Cart Abandoners ({data['abandoned']})", callback_data="admin_target_broadcast:abandoned"),
        ],
        [
            InlineKeyboardButton(text=f"🎁 Message Non-Buyers ({data['never_ordered']})", callback_data="admin_target_broadcast:nonbuyers"),
        ],
        [
            InlineKeyboardButton(text="📋 View Wallet Users List", callback_data="admin_nav:walletusers"),
            InlineKeyboardButton(text="🔄 Refresh", callback_data="admin_nav:customers_refresh"),
        ],
        [
            InlineKeyboardButton(text="🔙 Admin Menu", callback_data="admin_nav:main"),
        ]
    ])
    return text, kb


@router.message(Command("customers", "funnel", "segments"))
async def customers_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        text, kb = await render_customer_analytics_view(session)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.in_(["admin_nav:customers", "admin_nav:customers_refresh"]))
async def cb_admin_nav_customers(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    async with SessionLocal() as session:
        text, kb = await render_customer_analytics_view(session)
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await call.message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("walletusers"))
async def walletusers_cmd(message: Message):
    if not admin_only(message):
        return
    async with SessionLocal() as session:
        users = await repo.list_wallet_users(session, limit=50)
    inr_rate = float(getattr(settings, "UPI_INR_PER_USD", 86.5))
    if not users:
        await message.answer("💰 No users currently have wallet balances > $0.00.")
        return
    total_val = sum(float(u.wallet_balance) for u in users)
    text = (
        f"💰 <b>Users Holding Wallet Balance ({len(users)} users):</b>\n\n"
        f"💵 Total Unspent Funds: <b>${total_val:.2f} (~₹{int(round(total_val * inr_rate)):,})</b>\n\n"
    )
    for u in users[:25]:
        u_bal = float(u.wallet_balance)
        u_inr = int(round(u_bal * inr_rate))
        uname = f"@{u.username}" if u.username else "No username"
        fname = escape(u.first_name or "User")
        text += f"• <b>{fname}</b> ({uname}) [<code>{u.id}</code>]: <b>${u_bal:.2f} (~₹{u_inr:,})</b>\n"
    if len(users) > 25:
        text += f"\n<i>...and {len(users) - 25} more.</i>\n"
    text += "\n💡 <i>Tip: Run <code>/broadcast_wallet Your special offer</code> to help them spend their balance!</i>"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Send Offer to Wallet Holders", callback_data="admin_target_broadcast:wallet")],
        [InlineKeyboardButton(text="🔙 Customer Analytics", callback_data="admin_nav:customers")],
    ])
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "admin_nav:walletusers")
async def cb_admin_nav_walletusers(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    await call.answer()
    async with SessionLocal() as session:
        users = await repo.list_wallet_users(session, limit=50)
    inr_rate = float(getattr(settings, "UPI_INR_PER_USD", 86.5))
    if not users:
        await call.message.answer(
            "💰 No users currently have wallet balances > $0.00.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Customer Analytics", callback_data="admin_nav:customers")]]),
            parse_mode="HTML"
        )
        return
    total_val = sum(float(u.wallet_balance) for u in users)
    text = (
        f"💰 <b>Users Holding Wallet Balance ({len(users)} users):</b>\n\n"
        f"💵 Total Unspent Funds: <b>${total_val:.2f} (~₹{int(round(total_val * inr_rate)):,})</b>\n\n"
    )
    for u in users[:25]:
        u_bal = float(u.wallet_balance)
        u_inr = int(round(u_bal * inr_rate))
        uname = f"@{u.username}" if u.username else "No username"
        fname = escape(u.first_name or "User")
        text += f"• <b>{fname}</b> ({uname}) [<code>{u.id}</code>]: <b>${u_bal:.2f} (~₹{u_inr:,})</b>\n"
    if len(users) > 25:
        text += f"\n<i>...and {len(users) - 25} more.</i>\n"
    text += "\n💡 <i>Tip: Run <code>/broadcast_wallet Your offer</code> to help them spend their balance!</i>"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Send Offer to Wallet Holders", callback_data="admin_target_broadcast:wallet")],
        [InlineKeyboardButton(text="🔙 Customer Analytics", callback_data="admin_nav:customers")],
    ])
    await call.message.answer(text, reply_markup=kb, parse_mode="HTML")


# ---------------------------------------------------------
# Segmented Broadcast Execution Handlers
# ---------------------------------------------------------

async def _send_segmented_broadcast(bot: Bot, admin_id: int, audience: str, content: str, message: Message):
    async with SessionLocal() as session:
        ids = await repo.audience_user_ids(session, audience)
        await repo.audit_log(session, admin_id, f"broadcast_{audience}", f"Recipients={len(ids)}")
    if not ids:
        await message.answer(f"⚠️ No active users found in segment '{audience}'.")
        return
    await message.answer(f"⏳ Sending targeted note to <b>{len(ids)}</b> users in segment '{audience}'...", parse_mode="HTML")
    sent = failed = 0
    for uid in ids:
        try:
            await bot.send_message(uid, f"🔔 <b>Prime Hub Special Note</b>\n\n{escape(content)}", parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.04)
    await message.answer(f"✅ Segmented Broadcast Complete!\n\n• Target: <b>{audience}</b>\n• Delivered: <b>{sent}</b>\n• Failed/Blocked: <b>{failed}</b>", parse_mode="HTML")


@router.message(Command("broadcast_wallet"))
async def broadcast_wallet_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/broadcast_wallet Your special note/offer message here</code>", parse_mode="HTML")
        return
    await _send_segmented_broadcast(message.bot, message.from_user.id, "wallet", parts[1].strip(), message)


@router.message(Command("broadcast_abandoned"))
async def broadcast_abandoned_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/broadcast_abandoned Your note/coupon for abandoned carts</code>", parse_mode="HTML")
        return
    await _send_segmented_broadcast(message.bot, message.from_user.id, "abandoned", parts[1].strip(), message)


@router.message(Command("broadcast_nonbuyers"))
async def broadcast_nonbuyers_cmd(message: Message):
    if not admin_only(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/broadcast_nonbuyers Your welcome deal for new users</code>", parse_mode="HTML")
        return
    await _send_segmented_broadcast(message.bot, message.from_user.id, "nonbuyers", parts[1].strip(), message)


@router.callback_query(F.data.startswith("admin_target_broadcast:"))
async def cb_admin_target_broadcast(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Not authorized.", show_alert=True)
        return
    aud = call.data.split(":")[1]
    await call.answer()
    cmd_name = f"/broadcast_{aud}"
    await call.message.answer(
        f"📝 <b>Targeted Campaign to '{aud.upper()}'</b>\n\n"
        f"To send a special note or offer to this specific group of users, send:\n\n"
        f"<code>{cmd_name} Your custom message or offer text here</code>\n\n"
        "💡 <i>Example for Cart Abandoners:</i>\n"
        f"<code>{cmd_name} Hey! We noticed you left an item in your cart. Complete your purchase today and use code SAVE10 for 10% off!</code>\n\n"
        "💡 <i>Example for Wallet Balance Holders:</i>\n"
        f"<code>{cmd_name} Reminder: You have an unspent balance in your Prime Hub wallet! Check out our latest products or top-ups today.</code>",
        parse_mode="HTML",
    )






