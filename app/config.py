from pydantic_settings import BaseSettings
from pydantic import field_validator


class _UpdateChatList(list):
    def __call__(self) -> list:
        return self


class Settings(BaseSettings):
    BOT_TOKEN: str
    ADMIN_IDS: str = "6606638945"
    DATABASE_URL: str
    PUBLIC_URL: str = "https://primehubbotv3clean-production.up.railway.app"
    WEBHOOK_PATH: str = "/nowpayments-webhook"
    NOWPAYMENTS_API_KEY: str = ""
    NOWPAYMENTS_IPN_SECRET: str = ""
    STORE_NAME: str = "Prime Hub Store"
    CURRENCY: str = "usd"
    SUPPORT_USERNAME: str = ""
    REVIEWS_TEXT: str = "⭐ 4.9/5 Customer Rating\n✅ Instant delivery\n🛡 Friendly replacement support\n💬 Fast support"
    WELCOME_IMAGE_FILE_ID: str = ""
    META_PIXEL_ID: str = "2035067993878515"
    TELEGRAM_BOT_USERNAME: str = "PrimeHubUs_Bot"
    WHATSAPP_NUMBER: str = "919867040500"

    # Loot Paglu supplier integration (only the mapped Prime Hub product uses this)
    LOOTPAGLU_API_KEY: str = "LootPaglu_a9deef3d11f71b579a28b0ad0fc9e24849a032eff709b395"
    LOOTPAGLU_BASE_URL: str = "https://lootpaglu.in"
    LOOTPAGLU_PRODUCT_ID: int = 6
    LOOTPAGLU_SERVICE_ID: str = "Paglu_8"
    LOOTPAGLU_CURRENCY: str = "inr"
    LOOTPAGLU_TIMEOUT_SECONDS: int = 8

    # Community updates and optional AI assistant
    UPDATE_CHAT_IDS: str = ""
    COMMUNITY_LINK: str = ""
    TELEGRAM_CHANNEL: str = "Primehubus"
    CHANNEL_LINK: str = "https://t.me/Primehubus"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-5-mini"

    # Manual payment destinations
    WALLET_ADDRESS: str = ""
    BINANCE_PAY_ID: str = ""
    BINANCE_API_KEY: str = ""
    BINANCE_API_SECRET: str = ""
    BINANCE_API_BASE_URL: str = "https://api.binance.com"
    BINANCE_PAYMENT_TIMEOUT_MINUTES: int = 30
    BINANCE_POLL_SECONDS: int = 15
    UPI_ID: str = "Q05299307@ybl"
    UPI_NAME: str = "Prime Hub"
    UPI_INR_PER_USD: float = 86.5

    # Paytm Business Gateway integration
    PAYTM_MID: str = "sZtrTY94683718733047"
    PAYTM_MERCHANT_KEY: str = ""

    # EkQR Automated UPI Gateway integration
    EKQR_API_KEY: str = ""
    EKQR_BASE_URL: str = "https://api.ekqr.in"

    # VenteBot / StoreBat Reseller API integration
    VENTEBOT_BASE_URL: str = "https://batman.sarl"
    VENTEBOT_API_KEY: str = "vbr_live_9c2b868baf_7J8vPSHrTYzYK0pLfBU76_v7v2rC3muyp87ApiYcomU"
    VENTEBOT_PRODUCT_ID: int = 0
    VENTEBOT_SERVICE_ID: int = 0
    VENTEBOT_TIMEOUT_SECONDS: int = 5
    VENTEBOT_CACHE_SECONDS: int = 180

    # Cuppon'sHub Reseller API integration
    CUPPONSHUB_BASE_URL: str = "https://cupponhub.shop/reseller/api"
    CUPPONSHUB_API_KEY: str = "ch_live_VamK8i2UJQ71s_2uNFUajYUvBV2apIJYa8skAm4pswk"
    CUPPONSHUB_TIMEOUT_SECONDS: int = 5
    CUPPONSHUB_CACHE_SECONDS: int = 180

    # Direct USDT TRC20 payment verification
    TRC20_RECEIVE_ADDRESS: str = ""
    TRONGRID_API_KEY: str = ""
    TRC20_PAYMENT_TIMEOUT_MINUTES: int = 10
    TRC20_POLL_SECONDS: int = 15

    # Direct USDT BEP20 payment verification on BNB Smart Chain
    BEP20_RECEIVE_ADDRESS: str = ""
    BSC_RPC_URL: str = ""
    BEP20_PAYMENT_TIMEOUT_MINUTES: int = 30
    BEP20_POLL_SECONDS: int = 10
    BEP20_CONFIRMATIONS: int = 3
    BEP20_BACKFILL_BLOCKS: int = 10000

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_db_url(cls, value: str) -> str:
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @property
    def admin_ids_set(self) -> set[int]:
        ids: set[int] = {6606638945}
        for part in self.ADMIN_IDS.replace(" ", "").split(","):
            if part and part.isdigit():
                ids.add(int(part))
        return ids

    @property
    def admin_ids(self) -> list[int]:
        # Compatibility alias used by the delivery service.
        return sorted(self.admin_ids_set)

    @property
    def webhook_url(self) -> str:
        return self.PUBLIC_URL.rstrip("/") + self.WEBHOOK_PATH

    @property
    def update_chat_ids(self) -> _UpdateChatList:
        values = _UpdateChatList()
        for raw in self.UPDATE_CHAT_IDS.split(","):
            value = raw.strip()
            if not value:
                continue
            if value.lstrip("-").isdigit():
                values.append(int(value))
            else:
                values.append(value if value.startswith("@") else f"@{value}")
        return values

    @property
    def community_link(self) -> str | None:
        value = self.COMMUNITY_LINK.strip()
        if not value:
            return None
        if value.startswith("http://") or value.startswith("https://"):
            return value
        return f"https://t.me/{value.lstrip('@')}"

    @property
    def support_link(self) -> str | None:
        username = self.SUPPORT_USERNAME.strip().lstrip("@")
        return f"https://t.me/{username}" if username else None

    @property
    def channel_link(self) -> str:
        value = (self.CHANNEL_LINK or self.COMMUNITY_LINK or "").strip()
        if not value:
            chan = self.TELEGRAM_CHANNEL.strip().lstrip("@")
            return f"https://t.me/{chan}" if chan else "https://t.me/Primehubus"
        if value.startswith("http://") or value.startswith("https://"):
            return value
        return f"https://t.me/{value.lstrip('@')}"



settings = Settings()

