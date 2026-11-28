from __future__ import annotations

from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select, or_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
import uuid

from app.config import settings
from app.db.models import Order, Product, StockItem, User, SupportTicket, StockSubscription, Coupon, CouponRedemption, ReferralReward, LoyaltyTransaction, FlashSale, WishlistItem, ProductReview, ProductView, ScheduledBroadcast, AdminAuditLog, IncomingUpiPayment, BotSetting

MANUAL_METHODS = {"wallet", "binance", "upi"}


async def upsert_user(session: AsyncSession, tg_user, source: str | None = None) -> User:
    user = await session.get(User, tg_user.id)
    now = datetime.now(timezone.utc)
    if not user:
        is_meta = bool(source and ("meta" in source.lower() or "gemini" in source.lower()))
        user = User(
            id=tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            source=source,
            last_meta_lead_at=now if is_meta else None,
            meta_followup_step=0,
        )
        session.add(user)
    else:
        user.username = tg_user.username
        user.first_name = tg_user.first_name
        if source:
            if not user.source:
                user.source = source
            if "meta" in source.lower() or "gemini" in source.lower():
                user.last_meta_lead_at = now
    await session.commit()
    return user


async def create_product(session: AsyncSession, category: str, name: str, price: float, description: str,
                         delivery: str, is_file_id: bool, image_file_id: str | None = None) -> Product:
    product = Product(category=category, name=name, price=price, description=description,
                      delivery=delivery, is_file_id=is_file_id, image_file_id=image_file_id)
    session.add(product)
    await session.commit()
    await session.refresh(product)
    return product


async def list_products(session: AsyncSession, only_active: bool = True) -> list[Product]:
    stmt = select(Product).order_by(Product.id.desc())
    if only_active:
        stmt = stmt.where(Product.active.is_(True))
    return list((await session.execute(stmt)).scalars().all())


async def list_categories(session: AsyncSession) -> list[str]:
    rows = (await session.execute(
        select(Product.category)
        .where(Product.active.is_(True), Product.category != "Vente Services")
        .distinct()
        .order_by(Product.category)
    )).all()
    return [r[0] for r in rows if r[0] and r[0] != "Vente Services"]


async def category_stock_totals(session: AsyncSession) -> tuple[dict[str, int], int]:
    """Return live available stock totals for each active category and all products."""
    try:
        from app.handlers.user import product_stock_map
        products = await list_products(session, only_active=True)
        stock_counts = await product_stock_map(session, products)
        totals: dict[str, int] = {}
        all_stock = 0
        for p in products:
            if p.category and str(p.category) != "Vente Services":
                stk = max(0, int(stock_counts.get(p.id, 0)))
                totals[p.category] = max(0, int(totals.get(p.category, 0)) + stk)
                all_stock += stk
        return totals, all_stock
    except Exception:
        stmt = (
            select(Product.category, func.count(StockItem.id))
            .select_from(Product)
            .outerjoin(
                StockItem,
                (StockItem.product_id == Product.id) & (StockItem.status == "available"),
            )
            .where(Product.active.is_(True), Product.category != "Vente Services")
            .group_by(Product.category)
            .order_by(Product.category)
        )
        rows = (await session.execute(stmt)).all()
        totals = {str(category): int(count or 0) for category, count in rows if category and str(category) != "Vente Services"}
        return totals, sum(totals.values())


async def list_products_by_category(session: AsyncSession, category: str) -> list[Product]:
    stmt = select(Product).where(Product.active.is_(True), Product.category == category).order_by(Product.id.desc())
    return list((await session.execute(stmt)).scalars().all())


async def get_product(session: AsyncSession, product_id: int) -> Product | None:
    return await session.get(Product, product_id)


async def update_product_field(session: AsyncSession, product_id: int, field: str, value) -> Product | None:
    allowed = {"name", "price", "category", "description", "image", "delivery", "delivery_note", "delivery_mode"}
    if field not in allowed:
        raise ValueError("Unsupported product field")
    product = await session.get(Product, product_id)
    if not product:
        return None
    model_field = "image_file_id" if field == "image" else field
    setattr(product, model_field, value)
    await session.commit()
    await session.refresh(product)
    return product


async def toggle_product_active(session: AsyncSession, product_id: int) -> Product | None:
    product = await session.get(Product, product_id)
    if not product:
        return None
    product.active = not product.active
    await session.commit()
    await session.refresh(product)
    return product


async def deactivate_product(session: AsyncSession, product_id: int) -> bool:
    product = await session.get(Product, product_id)
    if not product:
        return False
    product.active = False
    await session.commit()
    return True


async def available_stock_count(session: AsyncSession, product_id: int) -> int:
    stmt = select(func.count(StockItem.id)).where(
        StockItem.product_id == product_id,
        StockItem.status == "available",
    )
    return int((await session.execute(stmt)).scalar() or 0)


async def available_stock_counts(session: AsyncSession, product_ids: list[int]) -> dict[int, int]:
    """Batch fetch available stock counts for multiple products in a single fast query."""
    if not product_ids:
        return {}
    stmt = (
        select(StockItem.product_id, func.count(StockItem.id))
        .where(StockItem.product_id.in_(product_ids), StockItem.status == "available")
        .group_by(StockItem.product_id)
    )
    rows = (await session.execute(stmt)).all()
    return {pid: int(count or 0) for pid, count in rows}


async def add_stock_items(session: AsyncSession, product_id: int, items: list[str], is_file_id: bool = False) -> int:
    product = await session.get(Product, product_id)
    if not product:
        raise ValueError("Product not found")
    cleaned = [item.strip() for item in items if item and item.strip()]
    if not cleaned:
        return 0
    session.add_all([
        StockItem(product_id=product_id, content=item, is_file_id=is_file_id, status="available")
        for item in cleaned
    ])
    product.stock_enabled = True
    await session.commit()
    return len(cleaned)


async def remove_available_stock(session: AsyncSession, product_id: int, quantity: int) -> int:
    quantity = max(1, int(quantity))
    stmt = (
        select(StockItem)
        .where(StockItem.product_id == product_id, StockItem.status == "available")
        .order_by(StockItem.id.desc())
        .limit(quantity)
        .with_for_update(skip_locked=True)
    )
    items = list((await session.execute(stmt)).scalars().all())
    for item in items:
        await session.delete(item)
    await session.commit()
    return len(items)


async def disable_stock_mode(session: AsyncSession, product_id: int) -> bool:
    product = await session.get(Product, product_id)
    if not product:
        return False
    product.stock_enabled = False
    await session.commit()
    return True


async def allocate_stock_items(session: AsyncSession, order: Order) -> list[StockItem]:
    """Return stock already reserved for this order; reserve only as a fallback."""
    quantity = max(1, int(order.quantity or 1))
    reserved_stmt = (
        select(StockItem)
        .where(
            StockItem.product_id == order.product_id,
            StockItem.reserved_order_id == order.id,
            StockItem.status == "reserved",
        )
        .order_by(StockItem.id.asc())
    )
    reserved = list((await session.execute(reserved_stmt)).scalars().all())
    if len(reserved) == quantity:
        return reserved

    stmt = (
        select(StockItem)
        .where(
            StockItem.product_id == order.product_id,
            StockItem.status == "available",
        )
        .order_by(StockItem.id.asc())
        .limit(quantity)
        .with_for_update(skip_locked=True)
    )
    items = list((await session.execute(stmt)).scalars().all())
    if len(items) != quantity:
        await session.rollback()
        return []
    for item in items:
        item.status = "reserved"
        item.reserved_order_id = order.id
    await session.commit()
    return items


async def complete_stock_items(session: AsyncSession, order_id: int) -> None:
    stmt = select(StockItem).where(StockItem.reserved_order_id == order_id, StockItem.status == "reserved")
    items = list((await session.execute(stmt)).scalars().all())
    now = datetime.now(timezone.utc)
    for item in items:
        item.status = "delivered"
        item.delivered_at = now
    await session.commit()


async def release_stock_items(session: AsyncSession, order_id: int) -> None:
    stmt = select(StockItem).where(StockItem.reserved_order_id == order_id, StockItem.status == "reserved")
    items = list((await session.execute(stmt)).scalars().all())
    for item in items:
        item.status = "available"
        item.reserved_order_id = None
    await session.commit()


async def cancel_open_orders_for_user(session: AsyncSession, user_id: int) -> list[int]:
    """Cancel the user's older unpaid orders. Inventory is never held at checkout."""
    stmt = (
        select(Order)
        .where(
            Order.user_id == user_id,
            Order.delivered.is_(False),
            Order.status.in_(["pending", "awaiting_proof", "waiting_payment", "waiting_trc20", "waiting_bep20", "waiting_binance", "waiting_upi"]),
        )
        .with_for_update(skip_locked=True)
    )
    orders = list((await session.execute(stmt)).scalars().all())
    cancelled_ids: list[int] = []
    for order in orders:
        order.status = "cancelled"
        order.expires_at = None
        cancelled_ids.append(order.id)
    await session.commit()
    return cancelled_ids


async def cancel_open_checkout_orders_for_user(session: AsyncSession, user_id: int) -> list[Order]:
    """Cancel all unpaid checkout orders and return them for UI cleanup."""
    stmt = (
        select(Order)
        .where(
            Order.user_id == user_id,
            Order.delivered.is_(False),
            Order.status.in_(["pending", "awaiting_proof", "waiting_payment", "waiting_trc20", "waiting_bep20", "waiting_binance", "waiting_upi"]),
        )
        .order_by(Order.id.desc())
        .with_for_update(skip_locked=True)
    )
    orders = list((await session.execute(stmt)).scalars().all())
    for order in orders:
        order.status = "cancelled"
        order.expires_at = None
    await session.commit()
    return orders


async def cancel_order(session: AsyncSession, order_id: int, user_id: int | None = None) -> Order | None:
    """Cancel an unpaid order. No stock release is needed because stock is not held."""
    stmt = select(Order).where(Order.id == order_id).with_for_update()
    order = (await session.execute(stmt)).scalar_one_or_none()
    if not order or (user_id is not None and order.user_id != user_id):
        return None
    if order.status not in {"pending", "awaiting_proof", "waiting_payment", "waiting_trc20", "waiting_bep20", "waiting_binance", "waiting_upi"}:
        return order
    order.status = "cancelled"
    order.expires_at = None
    await session.commit()
    return order


async def create_order(session: AsyncSession, user_id: int, product: Product, currency: str,
                       payment_method: str | None = None, quantity: int = 1) -> Order:
    """Create or reuse one unpaid checkout order.

    Changing payment method reuses the SAME order instead of creating a second
    order. Inventory is still never reserved at checkout.
    """
    quantity = max(1, int(quantity))
    from app.services.loot_paglu import is_paglu_product
    is_supplier_product = is_paglu_product(product.id, product)
    is_ventebot_product = bool(
        getattr(product, "ventebot_product_id", None)
        or (
            getattr(settings, "VENTEBOT_PRODUCT_ID", 0)
            and int(product.id) == int(getattr(settings, "VENTEBOT_PRODUCT_ID", 0))
        )
    )
    is_cupponshub_product = bool(getattr(product, "cupponshub_product_id", None))
    is_reusable_or_manual = bool(
        getattr(product, "delivery_mode", "instant") == "manual"
        or (not getattr(product, "stock_enabled", True) and bool(getattr(product, "delivery", "") and str(product.delivery).strip()))
    )

    if not is_supplier_product and not is_ventebot_product and not is_cupponshub_product and not is_reusable_or_manual:
        available = await available_stock_count(session, product.id)
        if available < quantity:
            raise ValueError(f"Only {available} item(s) are currently available. Please choose a lower quantity.")

    open_statuses = ["pending", "awaiting_proof", "waiting_payment", "waiting_trc20", "waiting_bep20", "waiting_binance", "waiting_upi"]
    stmt = (
        select(Order)
        .where(
            Order.user_id == user_id,
            Order.delivered.is_(False),
            Order.status.in_(open_statuses),
        )
        .order_by(Order.id.desc())
        .with_for_update()
    )
    open_orders = list((await session.execute(stmt)).scalars().all())

    reusable = next(
        (
            order for order in open_orders
            if order.product_id == product.id and int(order.quantity or 1) == quantity
        ),
        None,
    )

    # Cancel any other abandoned checkout silently. There is still only one live
    # checkout for this customer, but switching payment method does not create
    # another order.
    for old in open_orders:
        if reusable and old.id == reusable.id:
            continue
        old.status = "cancelled"
        old.expires_at = None

    amount = (await effective_price(session, user_id, product))[0] * quantity

    if reusable:
        reusable.currency = currency
        reusable.payment_method = payment_method
        reusable.amount = amount
        reusable.status = "pending"
        reusable.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        reusable.provider_payment_id = None
        reusable.invoice_url = None
        reusable.payment_proof_type = None
        reusable.payment_proof_value = None
        await session.commit()
        await session.refresh(reusable)
        return reusable

    order = Order(
        user_id=user_id,
        product_id=product.id,
        amount=amount,
        quantity=quantity,
        currency=currency,
        payment_method=payment_method,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    session.add(order)
    await session.commit()
    await session.refresh(order)
    return order


async def set_order_payment_message(session: AsyncSession, order_id: int, chat_id: int, message_id: int, base_text: str) -> None:
    order = await session.get(Order, order_id)
    if order:
        order.payment_message_chat_id = chat_id
        order.payment_message_id = message_id
        order.payment_message_text = base_text
        await session.commit()


async def expire_unpaid_orders(session: AsyncSession) -> list[Order]:
    """Expire unpaid orders after the full payment window.

    Inventory is unaffected because checkout never reserves stock.
    """
    now = datetime.now(timezone.utc)
    stmt = select(Order).where(
        Order.expires_at.is_not(None),
        Order.expires_at <= now,
        Order.delivered.is_(False),
        Order.payment_proof_value.is_(None),
        Order.status.in_(["pending", "awaiting_proof", "waiting_payment", "waiting_trc20", "waiting_bep20", "waiting_binance", "waiting_upi"]),
    ).with_for_update(skip_locked=True)
    orders = list((await session.execute(stmt)).scalars().all())
    for order in orders:
        order.status = "expired"
    await session.commit()
    return orders


async def all_product_stock(session: AsyncSession) -> list[tuple[Product, int, int]]:
    """Return live available inventory. Third value remains 0 for compatibility."""
    products = await list_products(session, only_active=False)
    result = []
    for product in products:
        available = await available_stock_count(session, product.id)
        result.append((product, available, 0))
    return result


async def set_delivery_mode(session: AsyncSession, product_id: int, mode: str) -> Product | None:
    if mode not in {"instant", "manual"}:
        raise ValueError("Mode must be instant or manual")
    product = await session.get(Product, product_id)
    if not product:
        return None
    product.delivery_mode = mode
    product.stock_enabled = True
    await session.commit()
    await session.refresh(product)
    return product


async def add_manual_stock_slots(session: AsyncSession, product_id: int, quantity: int) -> int:
    quantity = max(1, int(quantity))
    items = [f"MANUAL-SLOT-{product_id}-{uuid.uuid4().hex}" for _ in range(quantity)]
    return await add_stock_items(session, product_id, items)

async def get_order_with_product(session: AsyncSession, order_id: int) -> Order | None:
    stmt = select(Order).options(selectinload(Order.product), selectinload(Order.user)).where(Order.id == order_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def set_order_invoice(session: AsyncSession, order_id: int, payment_id: str, invoice_url: str) -> None:
    order = await session.get(Order, order_id)
    if order:
        order.provider_payment_id = payment_id
        order.invoice_url = invoice_url
        await session.commit()


async def latest_manual_order_waiting_for_proof(session: AsyncSession, user_id: int) -> Order | None:
    stmt = (
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user))
        .where(
            Order.user_id == user_id,
            Order.payment_method.in_(MANUAL_METHODS),
            Order.status.in_(["pending", "awaiting_proof"]),
        )
        .order_by(Order.id.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def save_payment_proof(session: AsyncSession, order: Order, proof_type: str, proof_value: str) -> None:
    order.payment_proof_type = proof_type
    order.payment_proof_value = proof_value
    order.status = "proof_submitted"
    order.expires_at = None
    await session.commit()


async def set_order_status(session: AsyncSession, order: Order, status: str) -> None:
    order.status = status
    await session.commit()


async def mark_delivered(session: AsyncSession, order: Order) -> None:
    order.delivered = True
    order.status = "delivered"
    product = await session.get(Product, order.product_id)
    if product:
        product.sold_count = (product.sold_count or 0) + max(1, order.quantity or 1)
    await session.commit()


async def recent_orders(session: AsyncSession, limit: int = 15) -> list[Order]:
    stmt = (
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user))
        .order_by(Order.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def user_all_recent_orders(session: AsyncSession, user_id: int, limit: int = 10) -> list[Order]:
    """All recent orders for user across any status (pending, waiting_upi, expired, delivered, etc.)."""
    stmt = (
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user))
        .where(Order.user_id == user_id)
        .order_by(Order.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def find_stuck_order_for_user(session: AsyncSession, user_id: int) -> Order | None:
    """Find the user's most recent order that is stuck, expired, waiting for payment, or waiting for manual delivery."""
    stmt = (
        select(Order)
        .options(selectinload(Order.product), selectinload(Order.user))
        .where(
            Order.user_id == user_id,
            Order.status.in_(["waiting_upi", "pending", "expired", "proof_submitted", "paid_manual", "paid_out_of_stock", "delivery_failed"]),
        )
        .order_by(Order.id.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def user_orders(session: AsyncSession, user_id: int, limit: int = 10) -> list[Order]:
    """Customer purchase history: delivered/completed purchases only."""
    stmt = (
        select(Order)
        .options(selectinload(Order.product))
        .where(
            Order.user_id == user_id,
            or_(Order.delivered.is_(True), Order.status.in_(["delivered", "completed"])),
        )
        .order_by(Order.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def delivered_items_for_order(session: AsyncSession, order_id: int) -> list[StockItem]:
    stmt = (
        select(StockItem)
        .where(
            StockItem.reserved_order_id == order_id,
            StockItem.status == "delivered",
        )
        .order_by(StockItem.id.asc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def stats(session: AsyncSession) -> tuple[int, int, float]:
    users = (await session.execute(select(func.count(User.id)))).scalar() or 0
    orders = (await session.execute(select(func.count(Order.id)))).scalar() or 0
    revenue = (await session.execute(select(func.coalesce(func.sum(Order.amount), 0)).where(Order.status == "delivered"))).scalar() or 0
    return int(users), int(orders), float(revenue)


# Internal wallet and top-up helpers
async def wallet_balance(session: AsyncSession, user_id: int) -> float:
    user = await session.get(User, user_id)
    return float(user.wallet_balance or 0) if user else 0.0


async def create_wallet_topup(session: AsyncSession, user_id: int, amount: float, method: str):
    from app.db.models import WalletTopUp
    topup = WalletTopUp(user_id=user_id, amount=amount, method=method, status="pending")
    session.add(topup)
    await session.commit()
    await session.refresh(topup)
    return topup


async def get_wallet_topup(session: AsyncSession, topup_id: int):
    from app.db.models import WalletTopUp
    return await session.get(WalletTopUp, topup_id)


async def set_wallet_topup_invoice(session: AsyncSession, topup_id: int, payment_id: str) -> None:
    from app.db.models import WalletTopUp
    topup = await session.get(WalletTopUp, topup_id)
    if topup:
        topup.provider_payment_id = payment_id
        topup.status = "waiting_payment"
        await session.commit()


async def latest_wallet_topup_waiting_for_proof(session: AsyncSession, user_id: int):
    from app.db.models import WalletTopUp
    stmt = select(WalletTopUp).where(
        WalletTopUp.user_id == user_id,
        WalletTopUp.method.in_(["binance", "upi"]),
        WalletTopUp.status.in_(["pending", "awaiting_proof"]),
    ).order_by(WalletTopUp.id.desc()).limit(1)
    return (await session.execute(stmt)).scalar_one_or_none()


async def save_wallet_topup_proof(session: AsyncSession, topup, proof_type: str, proof_value: str) -> None:
    topup.payment_proof_type = proof_type
    topup.payment_proof_value = proof_value
    topup.status = "proof_submitted"
    await session.commit()


async def credit_wallet_topup(session: AsyncSession, topup) -> tuple[bool, Decimal]:
    """Credit a wallet top-up exactly once, even if approval is clicked twice."""
    from app.db.models import WalletTopUp
    stmt = select(WalletTopUp).where(WalletTopUp.id == topup.id).with_for_update()
    locked = (await session.execute(stmt)).scalar_one_or_none()
    if not locked or locked.credited:
        user = await session.get(User, topup.user_id)
        return False, Decimal(str(user.wallet_balance or 0)) if user else Decimal("0.00")
    user_stmt = select(User).where(User.id == locked.user_id).with_for_update()
    user = (await session.execute(user_stmt)).scalar_one_or_none()
    if not user:
        return False, Decimal("0.00")
    amount = Decimal(str(locked.amount)).quantize(Decimal("0.01"))
    current = Decimal(str(user.wallet_balance or 0)).quantize(Decimal("0.01"))
    user.wallet_balance = current + amount
    locked.credited = True
    locked.status = "credited"
    await session.commit()
    return True, Decimal(str(user.wallet_balance)).quantize(Decimal("0.01"))


# Support tickets
async def create_support_ticket(
    session: AsyncSession,
    user_id: int,
    issue_type: str,
    message: str,
    order_id: int | None = None,
    attachment_file_id: str | None = None,
) -> SupportTicket:
    ticket = SupportTicket(
        user_id=user_id,
        order_id=order_id,
        issue_type=issue_type,
        message=message,
        attachment_file_id=attachment_file_id,
        status="open",
    )
    session.add(ticket)
    await session.commit()
    await session.refresh(ticket)
    return ticket


async def get_support_ticket(session: AsyncSession, ticket_id: int) -> SupportTicket | None:
    return await session.get(SupportTicket, ticket_id)


async def user_support_tickets(session: AsyncSession, user_id: int, limit: int = 10) -> list[SupportTicket]:
    stmt = (
        select(SupportTicket)
        .where(SupportTicket.user_id == user_id)
        .order_by(SupportTicket.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def reply_support_ticket(session: AsyncSession, ticket: SupportTicket, reply: str) -> None:
    ticket.admin_reply = reply
    ticket.status = "answered"
    await session.commit()


async def close_support_ticket(session: AsyncSession, ticket: SupportTicket) -> None:
    ticket.status = "closed"
    ticket.closed_at = datetime.now(timezone.utc)
    await session.commit()


# Restock subscriptions
async def subscribe_restock(session: AsyncSession, user_id: int, product_id: int) -> bool:
    stmt = select(StockSubscription).where(
        StockSubscription.user_id == user_id,
        StockSubscription.product_id == product_id,
    )
    subscription = (await session.execute(stmt)).scalar_one_or_none()
    if subscription:
        changed = not subscription.active
        subscription.active = True
        await session.commit()
        return changed
    session.add(StockSubscription(user_id=user_id, product_id=product_id, active=True))
    await session.commit()
    return True


async def unsubscribe_restock(session: AsyncSession, user_id: int, product_id: int) -> bool:
    stmt = select(StockSubscription).where(
        StockSubscription.user_id == user_id,
        StockSubscription.product_id == product_id,
    )
    subscription = (await session.execute(stmt)).scalar_one_or_none()
    if not subscription or not subscription.active:
        return False
    subscription.active = False
    await session.commit()
    return True


async def restock_subscribers(session: AsyncSession, product_id: int) -> list[int]:
    stmt = select(StockSubscription.user_id).where(
        StockSubscription.product_id == product_id,
        StockSubscription.active.is_(True),
    )
    return [int(row[0]) for row in (await session.execute(stmt)).all()]


# ---------- Prime Hub V4 growth helpers ----------
async def ensure_referral_code(session: AsyncSession, user_id: int) -> str:
    user = await session.get(User, user_id)
    if not user:
        raise ValueError("User not found")
    if not user.referral_code:
        user.referral_code = f"PH{user.id:x}".upper()
        await session.commit()
    return user.referral_code


async def set_referrer_from_code(session: AsyncSession, user_id: int, code: str) -> bool:
    user = await session.get(User, user_id)
    if not user or user.referrer_id or not code:
        return False
    stmt = select(User).where(User.referral_code == code.upper())
    referrer = (await session.execute(stmt)).scalar_one_or_none()
    if not referrer or referrer.id == user_id:
        return False
    user.referrer_id = referrer.id
    await session.commit()
    return True


async def referral_stats(session: AsyncSession, user_id: int) -> tuple[int, float]:
    invited = (await session.execute(select(func.count(User.id)).where(User.referrer_id == user_id))).scalar() or 0
    earned = (await session.execute(
        select(func.coalesce(func.sum(ReferralReward.amount), 0)).where(ReferralReward.referrer_id == user_id)
    )).scalar() or 0
    return int(invited), float(earned)


async def create_coupon(session: AsyncSession, code: str, percent_off: int, max_uses: int, expires_at):
    existing = (await session.execute(select(Coupon).where(Coupon.code == code.upper()))).scalar_one_or_none()
    if existing:
        existing.percent_off = percent_off
        existing.max_uses = max_uses
        existing.expires_at = expires_at
        existing.active = True
        coupon = existing
    else:
        coupon = Coupon(code=code.upper(), percent_off=percent_off, max_uses=max_uses, expires_at=expires_at)
        session.add(coupon)
    await session.commit()
    await session.refresh(coupon)
    return coupon


async def activate_coupon_for_user(session: AsyncSession, user_id: int, code: str) -> Coupon:
    now = datetime.now(timezone.utc)
    coupon = (await session.execute(select(Coupon).where(Coupon.code == code.upper(), Coupon.active.is_(True)))).scalar_one_or_none()
    if not coupon:
        raise ValueError("Coupon not found or inactive")
    if coupon.expires_at and coupon.expires_at <= now:
        raise ValueError("Coupon has expired")
    if coupon.max_uses > 0 and coupon.uses >= coupon.max_uses:
        raise ValueError("Coupon usage limit reached")
    user = await session.get(User, user_id)
    user.active_coupon_code = coupon.code
    await session.commit()
    return coupon


async def active_flash_sale(session: AsyncSession, product_id: int) -> FlashSale | None:
    now = datetime.now(timezone.utc)
    stmt = select(FlashSale).where(
        FlashSale.product_id == product_id,
        FlashSale.active.is_(True),
        FlashSale.starts_at <= now,
        FlashSale.ends_at > now,
    ).order_by(FlashSale.id.desc()).limit(1)
    return (await session.execute(stmt)).scalar_one_or_none()


async def effective_price(session: AsyncSession, user_id: int, product: Product) -> tuple[float, str | None]:
    price = float(product.price)
    label = None
    sale = await active_flash_sale(session, product.id)
    if sale:
        price = min(price, float(sale.sale_price))
        label = "flash sale"
    user = await session.get(User, user_id)
    if user and user.active_coupon_code:
        try:
            coupon = (await session.execute(
                select(Coupon).where(Coupon.code == user.active_coupon_code, Coupon.active.is_(True))
            )).scalar_one_or_none()
            now = datetime.now(timezone.utc)
            if coupon and (not coupon.expires_at or coupon.expires_at > now) and (coupon.max_uses == 0 or coupon.uses < coupon.max_uses):
                price = round(price * (100 - coupon.percent_off) / 100, 2)
                label = f"coupon {coupon.code}"
        except Exception:
            pass
    return max(price, 0.01), label


async def create_flash_sale(session: AsyncSession, product_id: int, sale_price: float, ends_at):
    await session.execute(update(FlashSale).where(FlashSale.product_id == product_id, FlashSale.active.is_(True)).values(active=False))
    sale = FlashSale(product_id=product_id, sale_price=sale_price, ends_at=ends_at, active=True)
    session.add(sale)
    await session.commit()
    await session.refresh(sale)
    return sale


async def recommendations(session: AsyncSession, user_id: int, limit: int = 5) -> list[Product]:
    recent = (await session.execute(
        select(Order).where(Order.user_id == user_id, Order.status == "delivered").order_by(Order.id.desc()).limit(5)
    )).scalars().all()
    categories = []
    for order in recent:
        product = await session.get(Product, order.product_id)
        if product and product.category not in categories:
            categories.append(product.category)
    stmt = select(Product).where(Product.active.is_(True))
    if categories:
        stmt = stmt.where(Product.category.in_(categories))
    stmt = stmt.order_by(Product.sold_count.desc(), Product.id.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def growth_dashboard(session: AsyncSession) -> dict:
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    total_users = (await session.execute(select(func.count(User.id)))).scalar() or 0
    total_orders = (await session.execute(select(func.count(Order.id)))).scalar() or 0
    delivered = (await session.execute(select(func.count(Order.id)).where(Order.status == "delivered"))).scalar() or 0
    pending = (await session.execute(select(func.count(Order.id)).where(Order.status.in_(["pending","awaiting_proof","proof_submitted"])))).scalar() or 0
    revenue = (await session.execute(select(func.coalesce(func.sum(Order.amount),0)).where(Order.status == "delivered"))).scalar() or 0
    today_revenue = (await session.execute(select(func.coalesce(func.sum(Order.amount),0)).where(Order.status == "delivered", Order.created_at >= day_start))).scalar() or 0
    open_tickets = (await session.execute(select(func.count(SupportTicket.id)).where(SupportTicket.status != "closed"))).scalar() or 0
    active_coupons = (await session.execute(select(func.count(Coupon.id)).where(Coupon.active.is_(True)))).scalar() or 0
    return {
        "users": int(total_users), "orders": int(total_orders), "delivered": int(delivered),
        "pending": int(pending), "revenue": float(revenue), "today_revenue": float(today_revenue),
        "open_tickets": int(open_tickets), "active_coupons": int(active_coupons),
    }


async def award_growth_rewards(session: AsyncSession, order: Order) -> None:
    """Idempotently award loyalty points, coupon use and referral commission."""
    user = await session.get(User, order.user_id)
    if not user:
        return
    existing_points = (await session.execute(
        select(LoyaltyTransaction).where(LoyaltyTransaction.order_id == order.id)
    )).scalar_one_or_none()
    if not existing_points:
        points = max(1, int(float(order.amount)))
        user.loyalty_points = int(user.loyalty_points or 0) + points
        session.add(LoyaltyTransaction(user_id=user.id, order_id=order.id, points=points, reason="Delivered order"))
        total = int(user.loyalty_points or 0)
        user.vip_tier = "Diamond" if total >= 1000 else "Gold" if total >= 500 else "Silver" if total >= 100 else "Bronze"

    if user.active_coupon_code:
        coupon = (await session.execute(select(Coupon).where(Coupon.code == user.active_coupon_code))).scalar_one_or_none()
        redemption = (await session.execute(select(CouponRedemption).where(CouponRedemption.order_id == order.id))).scalar_one_or_none()
        if coupon and not redemption:
            coupon.uses += 1
            session.add(CouponRedemption(coupon_id=coupon.id, user_id=user.id, order_id=order.id))
        user.active_coupon_code = None

    if user.referrer_id:
        existing_reward = (await session.execute(select(ReferralReward).where(ReferralReward.order_id == order.id))).scalar_one_or_none()
        if not existing_reward:
            commission = round(float(order.amount) * 0.03, 2)
            if commission > 0:
                referrer = await session.get(User, user.referrer_id)
                if referrer:
                    referrer.wallet_balance = float(referrer.wallet_balance or 0) + commission
                    session.add(ReferralReward(
                        referrer_id=referrer.id, referred_user_id=user.id, order_id=order.id, amount=commission
                    ))
    await session.commit()


# ---------- Prime Hub V5 Enterprise helpers ----------
async def user_profile_metrics(session: AsyncSession, user_id: int) -> dict:
    user = await session.get(User, user_id)
    paid = ["delivered", "paid", "completed", "manual_pending"]
    total_orders = (await session.execute(select(func.count(Order.id)).where(Order.user_id == user_id))).scalar() or 0
    paid_orders = (await session.execute(select(func.count(Order.id)).where(Order.user_id == user_id, Order.status.in_(paid)))).scalar() or 0
    spent = (await session.execute(select(func.coalesce(func.sum(Order.amount), 0)).where(Order.user_id == user_id, Order.status.in_(paid)))).scalar() or 0
    wishlist_count = (await session.execute(select(func.count(WishlistItem.id)).where(WishlistItem.user_id == user_id))).scalar() or 0
    invited, referral_earned = await referral_stats(session, user_id)
    return {
        "wallet": float(user.wallet_balance or 0) if user else 0.0,
        "orders": int(total_orders), "paid_orders": int(paid_orders), "spent": float(spent),
        "points": int(user.loyalty_points or 0) if user else 0,
        "vip": (user.vip_tier or "Bronze") if user else "Bronze",
        "wishlist": int(wishlist_count), "referrals": int(invited),
        "referral_earned": float(referral_earned),
        "language": (user.language or "en") if user else "en",
    }


async def search_products(session: AsyncSession, query: str, limit: int = 20) -> list[Product]:
    term = f"%{query.strip()}%"
    stmt = select(Product).where(
        Product.active.is_(True),
        or_(Product.name.ilike(term), Product.description.ilike(term), Product.category.ilike(term)),
    ).order_by(Product.sold_count.desc(), Product.id.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def toggle_wishlist(session: AsyncSession, user_id: int, product_id: int) -> bool:
    item = (await session.execute(select(WishlistItem).where(
        WishlistItem.user_id == user_id, WishlistItem.product_id == product_id
    ))).scalar_one_or_none()
    if item:
        await session.delete(item)
        await session.commit()
        return False
    session.add(WishlistItem(user_id=user_id, product_id=product_id))
    await session.commit()
    return True


async def wishlist_products(session: AsyncSession, user_id: int) -> list[Product]:
    stmt = select(Product).join(WishlistItem, WishlistItem.product_id == Product.id).where(
        WishlistItem.user_id == user_id, Product.active.is_(True)
    ).order_by(WishlistItem.id.desc())
    return list((await session.execute(stmt)).scalars().all())


async def add_product_view(session: AsyncSession, user_id: int, product_id: int) -> None:
    session.add(ProductView(user_id=user_id, product_id=product_id))
    await session.commit()


async def get_unreminded_abandoned_views(
    session: AsyncSession,
    min_hours: float = 3.0,
    max_hours: float = 24.0,
    limit: int = 15,
) -> list[tuple[ProductView, Product, User]]:
    now = datetime.now(timezone.utc)
    cutoff_min = now - timedelta(hours=min_hours)
    cutoff_max = now - timedelta(hours=max_hours)

    stmt = (
        select(ProductView, Product, User)
        .join(Product, Product.id == ProductView.product_id)
        .join(User, User.id == ProductView.user_id)
        .where(
            ProductView.reminded_at.is_(None),
            ProductView.created_at <= cutoff_min,
            ProductView.created_at >= cutoff_max,
            Product.active.is_(True),
        )
        .order_by(ProductView.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).all())


async def mark_product_view_reminded(session: AsyncSession, user_id: int, product_id: int) -> None:
    stmt = (
        update(ProductView)
        .where(
            ProductView.user_id == user_id,
            ProductView.product_id == product_id,
            ProductView.reminded_at.is_(None),
        )
        .values(reminded_at=datetime.now(timezone.utc))
    )
    await session.execute(stmt)
    await session.commit()


async def has_user_purchased_product(session: AsyncSession, user_id: int, product_id: int) -> bool:
    stmt = (
        select(func.count(Order.id))
        .where(
            Order.user_id == user_id,
            Order.product_id == product_id,
            or_(
                Order.status.in_(["delivered", "paid", "finished", "confirmed", "completed"]),
                Order.delivered.is_(True),
            ),
        )
    )
    cnt = (await session.execute(stmt)).scalar() or 0
    return cnt > 0


async def recently_viewed_products(session: AsyncSession, user_id: int, limit: int = 8) -> list[Product]:
    sub = select(ProductView.product_id, func.max(ProductView.created_at).label("last_seen")).where(
        ProductView.user_id == user_id
    ).group_by(ProductView.product_id).subquery()
    stmt = select(Product).join(sub, sub.c.product_id == Product.id).where(
        Product.active.is_(True)
    ).order_by(sub.c.last_seen.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def product_review_summary(session: AsyncSession, product_id: int) -> tuple[float, int]:
    row = (await session.execute(select(
        func.coalesce(func.avg(ProductReview.rating), 0), func.count(ProductReview.id)
    ).where(ProductReview.product_id == product_id, ProductReview.approved.is_(True)))).one()
    return float(row[0] or 0), int(row[1] or 0)


async def recent_product_reviews(session: AsyncSession, product_id: int, limit: int = 8):
    stmt = select(ProductReview, User).join(User, User.id == ProductReview.user_id).where(
        ProductReview.product_id == product_id, ProductReview.approved.is_(True)
    ).order_by(ProductReview.id.desc()).limit(limit)
    return list((await session.execute(stmt)).all())


async def create_product_review(session: AsyncSession, user_id: int, order_id: int, rating: int, comment: str):
    order = await get_order_with_product(session, order_id)
    if not order or order.user_id != user_id:
        raise ValueError("Order not found")
    if order.status != "delivered" and not order.delivered:
        raise ValueError("Only delivered orders can be reviewed")
    existing = (await session.execute(select(ProductReview).where(ProductReview.order_id == order_id))).scalar_one_or_none()
    if existing:
        raise ValueError("This order has already been reviewed")
    review = ProductReview(
        user_id=user_id, product_id=order.product_id, order_id=order_id,
        rating=max(1, min(5, int(rating))), comment=comment.strip()
    )
    session.add(review)
    await session.commit()
    await session.refresh(review)
    return review


async def set_user_language(session: AsyncSession, user_id: int, language: str):
    user = await session.get(User, user_id)
    if not user:
        return None
    user.language = language
    await session.commit()
    return user


async def inventory_enterprise_summary(session: AsyncSession) -> dict:
    products = await list_products(session, only_active=False)
    rows, total, low, out = [], 0, 0, 0
    for product in products:
        available = await available_stock_count(session, product.id)
        total += available
        if available == 0: out += 1
        elif available <= 3: low += 1
        rows.append((product, available))
    rows.sort(key=lambda x: (x[1], -int(x[0].sold_count or 0)))
    return {"total_stock": total, "low": low, "out": out, "rows": rows}


async def audience_user_ids(session: AsyncSession, audience: str) -> list[int]:
    paid_subq = (
        select(Order.user_id)
        .where(or_(Order.status.in_(["delivered", "paid", "finished", "confirmed"]), Order.delivered.is_(True)))
        .distinct()
    )
    if audience == "vip":
        stmt = select(User.id).where(User.vip_tier.in_(["Silver", "Gold", "Diamond"]), User.is_blocked.is_(False))
    elif audience == "buyers":
        stmt = select(func.distinct(Order.user_id)).join(User, User.id == Order.user_id).where(
            or_(Order.status.in_(["delivered", "paid", "finished", "confirmed"]), Order.delivered.is_(True)),
            User.is_blocked.is_(False),
        )
    elif audience in ("abandoned", "cart"):
        stmt = select(func.distinct(Order.user_id)).join(User, User.id == Order.user_id).where(
            Order.user_id.not_in(paid_subq),
            User.is_blocked.is_(False),
        )
    elif audience in ("nonbuyers", "leads", "never_bought"):
        stmt = select(User.id).where(
            User.id.not_in(paid_subq),
            User.is_blocked.is_(False),
        )
    elif audience in ("wallet", "balance"):
        stmt = select(User.id).where(User.wallet_balance > 0, User.is_blocked.is_(False))
    elif audience == "referrers":
        stmt = select(User.id).where(User.referral_code.is_not(None), User.is_blocked.is_(False))
    else:
        stmt = select(User.id).where(User.is_blocked.is_(False))
    return [int(row[0]) for row in (await session.execute(stmt)).all() if row[0]]


async def schedule_broadcast(session: AsyncSession, audience: str, message: str, scheduled_at):
    item = ScheduledBroadcast(audience=audience, message=message, scheduled_at=scheduled_at)
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def due_broadcasts(session: AsyncSession):
    now = datetime.now(timezone.utc)
    stmt = select(ScheduledBroadcast).where(
        ScheduledBroadcast.status == "scheduled", ScheduledBroadcast.scheduled_at <= now
    ).order_by(ScheduledBroadcast.scheduled_at).limit(10)
    return list((await session.execute(stmt)).scalars().all())


async def audit_log(session: AsyncSession, admin_id: int, action: str, details: str = "") -> None:
    session.add(AdminAuditLog(admin_id=admin_id, action=action, details=details))
    await session.commit()


async def recent_audit_logs(session: AsyncSession, limit: int = 20):
    return list((await session.execute(
        select(AdminAuditLog).order_by(AdminAuditLog.id.desc()).limit(limit)
    )).scalars().all())


async def record_incoming_upi(
    session: AsyncSession,
    utr: str,
    amount: float,
    sender: str | None = None,
    raw_text: str | None = None,
) -> IncomingUpiPayment:
    clean_utr = utr.strip()
    stmt = select(IncomingUpiPayment).where(IncomingUpiPayment.utr == clean_utr)
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing:
        return existing

    record = IncomingUpiPayment(
        utr=clean_utr,
        amount=amount,
        sender=sender,
        raw_text=raw_text,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record


async def find_matching_upi_payment(
    session: AsyncSession,
    utr: str,
    expected_inr: float,
    tolerance: float = 5.0,
) -> IncomingUpiPayment | None:
    clean_utr = utr.strip()
    stmt = select(IncomingUpiPayment).where(IncomingUpiPayment.utr == clean_utr)
    record = (await session.execute(stmt)).scalar_one_or_none()
    if not record:
        return None

    # Check that payment has not already been assigned to another order
    if record.order_id is not None:
        return None

    # If amount was parsed from notification, verify tolerance
    amt = float(record.amount)
    if amt > 0:
        max_diff = max(5.0, expected_inr * 0.15)
        if abs(amt - float(expected_inr)) > max_diff:
            return None

    return record


async def list_recent_upi_payments(session: AsyncSession, limit: int = 10) -> list[IncomingUpiPayment]:
    stmt = select(IncomingUpiPayment).order_by(IncomingUpiPayment.id.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def claim_upi_payment(
    session: AsyncSession,
    payment: IncomingUpiPayment,
    order: Order,
) -> None:
    payment.order_id = order.id
    order.status = "paid"
    order.provider_payment_id = f"upi:{payment.utr}"
    order.expires_at = None
    await session.commit()


async def record_meta_lead(session: AsyncSession, user_id: int, source_code: str) -> None:
    user = await session.get(User, user_id)
    if user:
        if not user.source:
            user.source = source_code
        user.last_meta_lead_at = datetime.now(timezone.utc)
        await session.commit()


async def get_pending_meta_leads_for_followup(
    session: AsyncSession,
    step: int,
    cutoff_time: datetime,
) -> list[User]:
    """Find leads acquired via Meta or Gemini campaigns eligible for automated re-engagement."""
    paid_user_ids_subq = (
        select(Order.user_id)
        .where(or_(Order.status.in_(["paid", "finished", "confirmed", "sending"]), Order.delivered.is_(True)))
        .distinct()
    )

    stmt = (
        select(User)
        .where(
            User.meta_followup_step == step,
            User.last_meta_lead_at <= cutoff_time,
            User.source.isnot(None),
            or_(User.source.ilike("%meta%"), User.source.ilike("%gemini%")),
            User.id.not_in(paid_user_ids_subq),
        )
        .limit(50)
    )
    return list((await session.execute(stmt)).scalars().all())


async def mark_meta_followup_step(session: AsyncSession, user_id: int, new_step: int) -> None:
    user = await session.get(User, user_id)
    if user:
        user.meta_followup_step = new_step
        await session.commit()


async def get_meta_funnel_stats(session: AsyncSession) -> dict:
    leads_stmt = select(func.count(User.id)).where(
        or_(User.source.ilike("%meta%"), User.source.ilike("%gemini%"))
    )
    total_leads = (await session.execute(leads_stmt)).scalar() or 0

    orders_stmt = (
        select(func.count(Order.id), func.coalesce(func.sum(Order.amount), 0))
        .join(User, Order.user_id == User.id)
        .where(
            or_(Order.status.in_(["paid", "finished", "confirmed", "sending"]), Order.delivered.is_(True)),
            or_(User.source.ilike("%meta%"), User.source.ilike("%gemini%"), Order.source.ilike("%meta%")),
        )
    )
    orders_res = (await session.execute(orders_stmt)).first()
    paid_orders = orders_res[0] if orders_res else 0
    revenue = float(orders_res[1] if orders_res else 0)

    conv_rate = (paid_orders / total_leads * 100) if total_leads > 0 else 0.0

    return {
        "total_leads": total_leads,
        "paid_orders": paid_orders,
        "revenue": revenue,
        "conversion_rate": conv_rate,
    }


async def get_setting(session: AsyncSession, key: str, default: str = "") -> str:
    stmt = select(BotSetting).where(BotSetting.key == key)
    res = (await session.execute(stmt)).scalar_one_or_none()
    return res.value if res else default


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    stmt = select(BotSetting).where(BotSetting.key == key)
    res = (await session.execute(stmt)).scalar_one_or_none()
    if res:
        res.value = str(value)
    else:
        res = BotSetting(key=key, value=str(value))
        session.add(res)
    await session.commit()


async def get_setting_bool(session: AsyncSession, key: str, default: bool = False) -> bool:
    val = await get_setting(session, key, str(default).lower())
    return val.strip().lower() in {"1", "true", "yes", "on"}


async def set_setting_bool(session: AsyncSession, key: str, value: bool) -> None:
    await set_setting(session, key, "true" if value else "false")


async def bulk_set_products_active(session: AsyncSession, product_ids: list[int], active: bool) -> int:
    if not product_ids:
        return 0
    stmt = update(Product).where(Product.id.in_(product_ids)).values(active=active)
    res = await session.execute(stmt)
    await session.commit()
    return res.rowcount or 0


async def get_traffic_source_stats(session: AsyncSession) -> list[dict]:
    users_stmt = select(func.coalesce(User.source, "direct"), func.count(User.id)).group_by(func.coalesce(User.source, "direct"))
    users_data = dict((await session.execute(users_stmt)).all())

    paid_stmt = (
        select(
            func.coalesce(User.source, Order.source, "direct"),
            func.count(Order.id),
            func.coalesce(func.sum(Order.amount), 0),
        )
        .join(User, Order.user_id == User.id)
        .where(or_(Order.status.in_(["paid", "finished", "confirmed", "sending"]), Order.delivered.is_(True)))
        .group_by(func.coalesce(User.source, Order.source, "direct"))
    )
    paid_data = {}
    for src, cnt, rev in (await session.execute(paid_stmt)).all():
        paid_data[src] = (cnt, float(rev))

    all_sources = set(users_data.keys()) | set(paid_data.keys())
    result = []
    for s in all_sources:
        src_label = str(s or "direct/organic")
        u_count = users_data.get(s, 0)
        o_count, rev = paid_data.get(s, (0, 0.0))
        result.append({
            "source": src_label,
            "users": u_count,
            "orders": o_count,
            "revenue": rev,
        })
    result.sort(key=lambda x: (x["revenue"], x["orders"], x["users"]), reverse=True)
    return result


async def get_hottest_out_of_stock_demands(session: AsyncSession, limit: int = 6) -> list[dict]:
    stmt = (
        select(Product, func.count(StockSubscription.id).label("sub_count"))
        .join(StockSubscription, StockSubscription.product_id == Product.id)
        .where(StockSubscription.active.is_(True))
        .group_by(Product.id)
        .order_by(func.count(StockSubscription.id).desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [{"product": p, "subscribers": cnt} for p, cnt in rows]


async def get_abandoned_orders(session: AsyncSession, hours: int = 24) -> list[Order]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    stmt = (
        select(Order)
        .where(
            Order.status.in_(["pending", "manual_pending"]),
            Order.created_at >= cutoff,
            Order.delivered.is_(False),
        )
        .order_by(Order.id.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_customer_segments_summary(session: AsyncSession) -> dict:
    """Provides high-level customer funnel metrics for admin retargeting."""
    total_users_cnt = (await session.execute(select(func.count(User.id)))).scalar_one() or 0
    blocked_users_cnt = (await session.execute(select(func.count(User.id)).where(User.is_blocked.is_(True)))).scalar_one() or 0

    wallet_res = (await session.execute(
        select(func.count(User.id), func.coalesce(func.sum(User.wallet_balance), 0))
        .where(User.wallet_balance > 0)
    )).one()
    wallet_users_cnt = int(wallet_res[0] or 0)
    wallet_total_usd = float(wallet_res[1] or 0.0)

    paid_subq = (
        select(Order.user_id)
        .where(or_(Order.status.in_(["delivered", "paid", "finished", "confirmed"]), Order.delivered.is_(True)))
        .distinct()
    )
    buyers_cnt = (await session.execute(select(func.count()).select_from(paid_subq.subquery()))).scalar_one() or 0

    ordered_subq = select(Order.user_id).distinct()
    abandoned_stmt = select(func.count(func.distinct(Order.user_id))).where(Order.user_id.not_in(paid_subq))
    abandoned_cnt = (await session.execute(abandoned_stmt)).scalar_one() or 0

    never_ordered_stmt = select(func.count(User.id)).where(User.id.not_in(ordered_subq))
    never_ordered_cnt = (await session.execute(never_ordered_stmt)).scalar_one() or 0

    conversion_rate = (buyers_cnt / total_users_cnt * 100) if total_users_cnt > 0 else 0.0

    return {
        "total_users": total_users_cnt,
        "blocked_users": blocked_users_cnt,
        "wallet_users": wallet_users_cnt,
        "wallet_total_usd": wallet_total_usd,
        "buyers": buyers_cnt,
        "abandoned": abandoned_cnt,
        "never_ordered": never_ordered_cnt,
        "conversion_rate": conversion_rate,
    }


async def list_wallet_users(session: AsyncSession, limit: int = 50) -> list[User]:
    """List users holding unspent wallet funds."""
    stmt = (
        select(User)
        .where(User.wallet_balance > 0)
        .order_by(User.wallet_balance.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def block_user(session: AsyncSession, user_id: int) -> bool:
    """Suspend a user from accessing bot products, orders, or broadcasts."""
    user = await session.get(User, user_id)
    if not user:
        return False
    user.is_blocked = True
    await session.commit()
    return True


async def unblock_user(session: AsyncSession, user_id: int) -> bool:
    """Restore access for a suspended user."""
    user = await session.get(User, user_id)
    if not user:
        return False
    user.is_blocked = False
    await session.commit()
    return True


async def is_user_blocked(session: AsyncSession, user_id: int) -> bool:
    """Check if a user is currently suspended."""
    user = await session.get(User, user_id)
    return bool(user and user.is_blocked)


async def list_blocked_users(session: AsyncSession, limit: int = 50) -> list[User]:
    """Retrieve list of suspended users."""
    stmt = select(User).where(User.is_blocked.is_(True)).order_by(User.id.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())





