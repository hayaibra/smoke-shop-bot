"""
إعدادات البوت — بتقرأ القيم من ملف .env
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_CHAT_ID_RAW = os.getenv("ADMIN_CHAT_ID", "")
SHOP_NAME = os.getenv("SHOP_NAME", "[اسم المحل]")
PAYMENT_SHAMCASH_NUMBER = os.getenv("PAYMENT_SHAMCASH_NUMBER", "[رقم حساب شام كاش]")
PAYMENT_SHAMCASH_NAME = os.getenv("PAYMENT_SHAMCASH_NAME", "[اسم صاحب حساب شام كاش]")
PAYMENT_SYRIATELCASH_NUMBER = os.getenv("PAYMENT_SYRIATELCASH_NUMBER", "[رقم حساب سيريتل كاش]")
PAYMENT_SYRIATELCASH_NAME = os.getenv("PAYMENT_SYRIATELCASH_NAME", "[اسم صاحب حساب سيريتل كاش]")
DAILY_BROADCAST_HOUR = int(os.getenv("DAILY_BROADCAST_HOUR", "9"))
DAILY_BROADCAST_MINUTE = int(os.getenv("DAILY_BROADCAST_MINUTE", "0"))
TIMEZONE = "Asia/Damascus"

# --- إعدادات خاصة بنشر البوت على Render (وضع Webhook) ---
# رابط سري لتشغيل نشرة الأسعار اليومية من خدمة تنبيه خارجية (cron-job.org مثلاً)
# لازم يكون نص عشوائي صعب التخمين — شوف README قسم "النشر على Render"
BROADCAST_SECRET = os.getenv("BROADCAST_SECRET", "")
# الرابط العام يلي Render بيعطيه تلقائياً لخدمتك (بيتعبى لحاله، ما تلمسه)
RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL", "")

CATALOG_PATH = BASE_DIR / "data" / "catalog.json"
PRICE_SHEET_PATH = BASE_DIR / "data" / "price_sheet.json"
SUBSCRIBERS_PATH = BASE_DIR / "data" / "subscribers.json"
PENDING_REPLIES_PATH = BASE_DIR / "data" / "pending_price_replies.json"
QUOTES_PATH = BASE_DIR / "data" / "last_quotes.json"
ORDERS_LOG_PATH = BASE_DIR / "data" / "orders_log.jsonl"
SHAMCASH_QR_PATH = BASE_DIR / "assets" / "shamcash_qr.png"  # صورة باركود شام كاش (بتنبعت مع تعليمات الدفع)

# --- حفظ تعديلات أسعار الدولار (/usdprices) بشكل دائم على GitHub ---
# لازم تتعبى بمتغيرات البيئة (Render → Environment) — شوف github_sync.py.
# بدونها، تعديل سعر الدولار من جوا تلغرام بيشتغل مباشرة بس ممكن يضيع لو
# Render أعاد تشغيل السيرفر (لأنو ما رح يكون محفوظ بشكل دائم).
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")  # مثلاً "haya123/smoke_shop_bot"
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main")
USD_PRICES_GITHUB_PATH = "data/usd_prices.json"  # نفس مسار الملف جوا الريبو
USD_RATE_GITHUB_PATH = "data/usd_rate.json"  # سعر تصريف اليوم (/usdrate)


def get_admin_chat_id() -> int:
    """بيرجع آيدي شات التاجر كرقم. بيطلع خطأ واضح إذا ما كان معبّى صح بـ .env"""
    if not ADMIN_CHAT_ID_RAW or ADMIN_CHAT_ID_RAW == "REPLACE_ME":
        raise RuntimeError(
            "لازم تعبي ADMIN_CHAT_ID بملف .env قبل ما تشغل البوت. "
            "شوف دليل التشغيل (README) خطوة ٢."
        )
    try:
        return int(ADMIN_CHAT_ID_RAW)
    except ValueError:
        raise RuntimeError("ADMIN_CHAT_ID لازم يكون رقم صحيح (مثال: 123456789).")


def validate_token() -> str:
    if not BOT_TOKEN or BOT_TOKEN == "REPLACE_ME":
        raise RuntimeError(
            "لازم تعبي BOT_TOKEN بملف .env قبل ما تشغل البوت. "
            "شوف دليل التشغيل (README) خطوة ١."
        )
    return BOT_TOKEN


def validate_render_webhook_settings() -> tuple[str, str]:
    """يستخدمها bot_webhook.py بس (نشر Render). بيرجع (RENDER_EXTERNAL_URL, BROADCAST_SECRET)."""
    if not RENDER_EXTERNAL_URL:
        raise RuntimeError(
            "متغير RENDER_EXTERNAL_URL مو موجود. هاد المفروض Render يعبيه تلقائياً — "
            "تأكد إنك عم تشغل bot_webhook.py فعلاً من جوا Render (مو من جهازك الشخصي)."
        )
    if not BROADCAST_SECRET or len(BROADCAST_SECRET) < 8:
        raise RuntimeError(
            "لازم تعبي BROADCAST_SECRET بمتغيرات البيئة على Render (نص عشوائي طويل، ٨ محارف عالأقل). "
            "شوف README قسم \"النشر على Render\"."
        )
    return RENDER_EXTERNAL_URL, BROADCAST_SECRET
