# -*- coding: utf-8 -*-
"""
كل نصوص البوت بالعامية السورية — منقولة بالحرف من الدليل الأصلي.
القيم [بين قوسين] بالدليل تنعبى هون من config.py أو من اختيارات الزبون الفعلية.
"""
import html
from typing import Optional

import config

# ---------------------------------------------------------------------------
# أ) رسالة الترحيب
# ---------------------------------------------------------------------------

def welcome() -> str:
    return (
        f"أهلا وسهلا فيك بـ{config.SHOP_NAME} 🚬💨\n"
        "منوصلّك أجود أنواع الدخان والمعسل والفحم والإكسسوارات لباب بيتك، بكل الريف الشمالي باللاذقية."
    )


WELCOME_BUTTON = "✅ متابعة"  # ما عاد مستخدم (شلنا شرط تأكيد العمر)، تارك الثابت منشان ما نكسر أي استيراد قديم.

# ---------------------------------------------------------------------------
# ب) اختيار القسم الرئيسي
# ---------------------------------------------------------------------------

MAIN_MENU_PROMPT = "تمام، شو حابب تطلب اليوم؟ 👇"

# ---------------------------------------------------------------------------
# ج) اختيار النوع ضمن القسم
# ---------------------------------------------------------------------------

def choose_type_prompt(section: str, emoji: str) -> str:
    return f"منيح، اخترت {section} {emoji}. هلق اختار النوع يلي بدك ياه:"

# ---------------------------------------------------------------------------
# د) اختيار الصنف ضمن النوع
# ---------------------------------------------------------------------------

def choose_variant_prompt(section: str, type_: str) -> str:
    tail = "دوس على كل صنف بدك ياه (فيك تختار أكتر من وحدة سوا)، وبعدين دوس \"➕ أضف المختار للسلة\"."
    if section == "معسل":
        return f"تمام، اخترت {type_}. هلق حدد النكهة (الصنف) المطلوبة:\n{tail}"
    return f"تمام، اخترت {type_}. هلق حدد الصنف المطلوب:\n{tail}"


BTN_ADD_SELECTED = "➕ أضف المختار للسلة"
NEED_AT_LEAST_ONE_SELECTION = "اختار صنف واحد عالأقل قبل ما تضيف للسلة 🙏"

# زر عالسلة بيرجعك مباشرة لقائمة الأنواع تبع نفس القسم (منشان تبدلي النوع
# بسرعة، مثلاً من ماستر لحمراء، بدون ما ترجعي تفوتي عَ قائمة الأقسام من الصفر).
BTN_CART_BACK_TO_TYPES = "🔙 رجوع لقائمة الأنواع"

# ---------------------------------------------------------------------------
# هـ) اختيار الكمية
# ---------------------------------------------------------------------------

def choose_unit_prompt(product_name: str) -> str:
    return f"قديش الكمية يلي بدك ياها من {product_name}؟\nاختار الوحدة المناسبة:"


def enter_count_prompt(unit_name: str) -> str:
    return f"قديش العدد يلي بدك ياه من {unit_name}؟\nاكتب الرقم بس (مثلاً: 3)"


INVALID_COUNT_MESSAGE = "بس رقم صحيح أكبر من صفر لو سمحت 🙏 (مثلاً: 3)"

# ---------------------------------------------------------------------------
# و) شاشة السلة
# ---------------------------------------------------------------------------

def cart_screen(added_summary: str, cart_text: str) -> str:
    # لو أضفنا أكتر من صنف سوا (multi-select)، added_summary بيكون أكتر من سطر —
    # بهالحالة منحط ✅ جنب كل سطر لحاله بدل ما نحطها مرة وحدة بالآخر بس.
    if "\n" in added_summary:
        summary_block = "\n".join(f"{line} ✅" for line in added_summary.split("\n"))
    else:
        summary_block = f"{added_summary} ✅"
    return (
        f"تمام، ضفنالك:\n"
        f"{summary_block}\n\n"
        f"🛒 هيدي سلتك لهلق:\n"
        f"{cart_text}\n\n"
        f"شو حابب تعمل؟"
    )


BTN_ADD_MORE = "➕ ضيف صنف تاني"
BTN_UNDO = "↩️ تراجع عن آخر إضافة"
BTN_CLEAR = "🗑️ امسح السلة وابدأ من جديد"
BTN_PRICE_INQUIRY = "💰 استعلام عن السعر"
BTN_BACK = "🔙 رجوع"

# زر سريع بيرجع مباشرة لقائمة الأقسام من الصفر (موجود بقوائم الأنواع والأصناف،
# منشان لو بدها تبدل قسم بالكامل ما تضطر تدوس "🔙 رجوع" أكتر من مرة).
BTN_ALL_CATEGORIES = "🏠 القائمة الرئيسية"

EMPTY_CART_WARNING = "السلة لسا فاضية، ضيف صنف الأول 🙏"

# ---------------------------------------------------------------------------
# ز) مسار استعلام السعر
# ---------------------------------------------------------------------------

PRICE_INQUIRY_RECEIVED = (
    "تمام، وصلنا استفسارك 📩\n"
    "رح نبعتلك سعر الفاتورة خلال دقايق عالخاص هون بنفس الشات."
)

# إذا تأخر التاجر بالرد (شوف PRICE_CUSTOMER_PATIENCE_SECONDS بملف handlers.py)
# بنبعت هاي الرسالة تلقائياً للزبون منشان يحس إنه ما تم تجاهله.
PRICE_WAIT_PATIENCE_MESSAGE = (
    "لسا عم نراجع سعر طلبك 🙏\n"
    "شوي وبنرجعلك بالسعر، ترقب الرسالة هون بنفس الشات."
)

CONFIRM_ORDER_MESSAGE = (
    "تمام يا صاحبي، طلبك مؤكد ✅\n"
    "هلق خلينا نرتب طريقة الدفع:"
)

CANCEL_ORDER_MESSAGE = (
    "ولا يهمك، ألغينالك الطلب 🙏\n"
    "إذا بدك تطلب من جديد أي وقت، دوس على \"🛒 اطلب من جديد\" من القائمة."
)

NEED_PRICE_INQUIRY_FIRST = (
    "لسا ما سويت استعلام عن السعر 🤔\n"
    "دوس \"💰 استعلام عن السعر\" من شاشة السلة الأول."
)

NOTHING_TO_CONFIRM = "ما في طلب مفتوح حالياً تأكدو. دوس /start تبلش طلب جديد 🙏"


def price_reply_footer(admin_text: str) -> str:
    """بيتضاف تلقائياً على رد التاجر وقت ما يوصل للزبون."""
    return (
        f"{admin_text}\n\n"
        "لو موافق دوس الزر \"✅ تأكيد الطلب\" تحت.\n"
        "لو بدك تراجع دوس \"❌ إلغاء الطلب\"."
    )


BTN_CONFIRM_ORDER = "✅ تأكيد الطلب"
BTN_CANCEL_ORDER = "❌ إلغاء الطلب"

# ---------------------------------------------------------------------------
# ح) اختيار طريقة الدفع
# ---------------------------------------------------------------------------

PAYMENT_METHOD_PROMPT = "كيف بدك تسدد قيمة الطلب؟"
BTN_PAY_PREPAID = "💳 دفع مسبق"
BTN_PAY_COD = "💵 الدفع عند الاستلام"
BTN_PAY_DEPOSIT = "🔖 دفع رعبون (جزء هلق + الباقي عند الاستلام)"

# ---------------------------------------------------------------------------
# ح-٢) اختيار وسيلة التحويل (شام كاش أو سيريتل كاش) — بيظهر بعد ما الزبون يختار
# "دفع مسبق" أو "دفع رعبون"، منشان نعرضله معلومات حساب وحدة بس (مو الاثنين سوا).
# ---------------------------------------------------------------------------

CHOOSE_CASH_SERVICE_PROMPT = "اختار الطريقة يلي بدك تحوّل فيها:"
BTN_SHAMCASH = "شام كاش"
BTN_SYRIATELCASH = "سيريتل كاش"

# ---------------------------------------------------------------------------
# ط) الدفع المسبق
# ---------------------------------------------------------------------------

SHAMCASH_QR_CAPTION = "📷 أو امسح باركود شام كاش بتطبيقك 👆"


def html_with_copyable(text: str, copy_value: str) -> str:
    """
    بيحوّل نص الرسالة لـ HTML آمن (escape)، وبيلف copy_value بوسم <code> منشان الزبون
    يضغط عليه بتلغرام وينسخ رقم الحساب بضغطة وحدة. إذا القيمة مش موجودة بالنص بيرجع النص كما هو.
    """
    escaped_text = html.escape(text, quote=False)
    escaped_value = html.escape(copy_value, quote=False)
    if not escaped_value or escaped_value not in escaped_text:
        return escaped_text
    return escaped_text.replace(escaped_value, f"<code>{escaped_value}</code>", 1)


SHAMCASH_FEE_LABEL = "ضريبة سحب شام كاش 1%"
SHAMCASH_FEE_NOTE = (
    "⚠️ ملاحظة: شام كاش بتفرض ضريبة سحب 1%، وبتنضاف على المبلغ يلي بتحوّلو "
    "(المبلغ المؤكد + 1%).\n\n"
)


def prepaid_instructions(
    amount_text: str,
    service_label: str,
    account_number: str,
    account_name: str,
    base_amount: Optional[int] = None,
    fee: Optional[int] = None,
    fee_note: bool = False,
) -> str:
    """
    base_amount + fee: دفع عبر شام كاش ومعنا رقم واضح — منفصّل الضريبة ومنعرض المجموع.
    fee_note: دفع عبر شام كاش بس ما فهمنا رقم واضح من رد التاجر — منكتفي بتنبيه الـ 1%.
    """
    if base_amount is not None and fee is not None:
        return (
            f"تمام 👌 قيمة الطلب {base_amount}\n"
            f"➕ {SHAMCASH_FEE_LABEL}: {fee}\n"
            f"💰 المبلغ المطلوب تحويله: {base_amount + fee}\n\n"
            f"حوّل المبلغ عبر {service_label} عالرقم التالي:\n\n"
            f"📱 {account_number}\n"
            f"👤 باسم: {account_name}\n\n"
            "بعد ما تحوّل، ابعتلنا صورة سكرين شوت لإشعار/إيصال التحويل هون بالشات 📸\n"
            "منستنى الصورة لنأكدلك الطلب."
        )
    note = SHAMCASH_FEE_NOTE if fee_note else ""
    return (
        f"{note}تمام 👌 حوّل مبلغ {amount_text} عبر {service_label} عالرقم التالي:\n\n"
        f"📱 {account_number}\n"
        f"👤 باسم: {account_name}\n\n"
        "بعد ما تحوّل، ابعتلنا صورة سكرين شوت لإشعار/إيصال التحويل هون بالشات 📸\n"
        "منستنى الصورة لنأكدلك الطلب."
    )


INVALID_PAYMENT_PROOF = (
    "هاد مو سكرين شوت تحويل واضح 🤔 منيح لو تبعتلنا صورة واضحة لإشعار التحويل من التطبيق."
)

# ---------------------------------------------------------------------------
# ط-٢) دفع رعبون — جزء من المبلغ هلق (تحويل + صورة)، والباقي نقداً عند الاستلام.
# منشان هيك، بتجمع بين معلومات التوصيل (اسم/عنوان/هاتف) متل الدفع عند الاستلام،
# وصورة إثبات التحويل متل الدفع المسبق.
# ---------------------------------------------------------------------------

DEPOSIT_INTRO = (
    "تمام، خيار دفع رعبون ✅\n"
    "بس منحتاج ثلاث معلومات لتأكيد التوصيل، اكتبهم إلنا وحدة وحدة:\n\n"
    "1️⃣ اكتب اسمك الكامل"
)


def deposit_instructions(
    amount_text: str, service_label: str, account_number: str, account_name: str, fee_note: bool = False
) -> str:
    """
    نسخة احتياطية بس — بتستخدم لما ما نقدر نفهم رقم واضح من رد التاجر
    (شوف deposit_instructions_split للحالة العادية: نص المبلغ بالضبط رعبون).
    """
    note = SHAMCASH_FEE_NOTE if fee_note else ""
    return (
        f"{note}تمام 👌 هلق حوّل جزء من المبلغ الإجمالي ({amount_text}) كرعبون (متل ما تتفقو عليه)، "
        f"عبر {service_label} عالرقم التالي:\n\n"
        f"📱 {account_number}\n"
        f"👤 باسم: {account_name}\n\n"
        "بعد ما تحوّل، ابعتلنا صورة سكرين شوت لإشعار/إيصال التحويل هون بالشات 📸\n"
        "الباقي من المبلغ بتسدده نقداً عند استلام الطلب."
    )


def deposit_instructions_split(
    total_amount: int,
    deposit_amount: int,
    remaining_amount: int,
    service_label: str,
    account_number: str,
    account_name: str,
    fee: Optional[int] = None,
) -> str:
    """الحالة العادية: فهمنا رقم واضح من رد التاجر، فمنحسب نص المبلغ بالضبط تلقائياً."""
    if fee is not None:
        pay_block = (
            f"هلق حوّل مبلغ الرعبون {deposit_amount}\n"
            f"➕ {SHAMCASH_FEE_LABEL}: {fee}\n"
            f"💰 المبلغ المطلوب تحويله هلق: {deposit_amount + fee}\n"
            f"عبر {service_label} عالرقم التالي:\n\n"
        )
    else:
        pay_block = f"هلق حوّل مبلغ الرعبون {deposit_amount} عبر {service_label} عالرقم التالي:\n\n"
    return (
        f"تمام 👌 قيمة الطلب الإجمالية {total_amount}.\n"
        f"{pay_block}"
        f"📱 {account_number}\n"
        f"👤 باسم: {account_name}\n\n"
        "بعد ما تحوّل، ابعتلنا صورة سكرين شوت لإشعار/إيصال التحويل هون بالشات 📸\n"
        f"الباقي {remaining_amount} بتسدده نقداً عند استلام الطلب."
    )


PAYMENT_LABEL_DEPOSIT = "رعبون (جزء هلق + الباقي عند الاستلام)"


def _payment_summary_line(
    payment_method: Optional[str],
    paid_amount: Optional[int],
    remaining_amount: Optional[int],
    for_admin: bool,
    fee: Optional[int] = None,
) -> str:
    """
    سطر واحد يلخّص المدفوع والباقي، حسب طريقة الدفع. بترجع "" (بلا أي سطر) لو ما
    عندنا رقم مبلغ واضح (يعني ما قدرنا نفهم رقم من رد التاجر) — منشان ما نطلع رقم غلط.
    """
    if payment_method is None or paid_amount is None or remaining_amount is None:
        return ""

    fee_text = f" + {SHAMCASH_FEE_LABEL} ({fee})" if fee else ""
    if payment_method == "prepaid":
        if for_admin:
            return f"💰 دفع الزبون المبلغ كامل: {paid_amount}{fee_text} (ما في باقي)."
        return f"💰 دفعت المبلغ كامل ({paid_amount}){fee_text} ✅ — ما عليك شي باقي."

    if payment_method == "deposit":
        if for_admin:
            return f"💰 دفع الزبون رعبون: {paid_amount}{fee_text} — الباقي عليه: {remaining_amount}."
        return f"💰 دفعت رعبون {paid_amount}{fee_text}، وباقي عليك {remaining_amount} بتدفعه عند الاستلام."

    # cod
    if for_admin:
        return f"💰 المطلوب تحصيله عند التسليم: {remaining_amount} (الزبون ما دفع شي مسبقاً)."
    return f"💰 المبلغ المطلوب عند الاستلام: {remaining_amount} (نقداً)."

# ---------------------------------------------------------------------------
# ي) الدفع عند الاستلام
# ---------------------------------------------------------------------------

COD_INTRO = (
    "تمام، خيار الدفع عند الاستلام ✅\n"
    "بس منحتاج ثلاث معلومات لتأكيد التوصيل، اكتبهم إلنا وحدة وحدة:\n\n"
    "1️⃣ اكتب اسمك الكامل"
)

COD_ASK_ADDRESS = "2️⃣ منيح، هلق اكتب عنوانك بالتفصيل (المنطقة، أقرب نقطة دالة أو معلم مشهور)"
COD_ASK_PHONE = "3️⃣ تمام، آخر شي، اكتب رقم موبايلك للتواصل معك وقت التوصيل"

# ---------------------------------------------------------------------------
# ك) رسالة تثبيت الطلب
# ---------------------------------------------------------------------------

def order_confirmation(
    cart_text: str,
    payment_method: Optional[str] = None,
    paid_amount: Optional[int] = None,
    remaining_amount: Optional[int] = None,
    fee: Optional[int] = None,
) -> str:
    summary_block = ""
    line = _payment_summary_line(payment_method, paid_amount, remaining_amount, for_admin=False, fee=fee)
    if line:
        summary_block = f"\n{line}\n"

    return (
        "تمام يا صاحبي، طلبك وصلنا وصار قيد التجهيز ✅🎉\n\n"
        "🧾 ملخص طلبك:\n"
        f"{cart_text}\n"
        f"{summary_block}\n"
        "🚚 التوصيل بيمشي على جولتين باليوم:\n"
        "🕐 جولة الظهر: الساعة ١٢:٠٠ ظهراً\n"
        "🌆 جولة المسا: الساعة ٦:٠٠ مساءً\n\n"
        "📌 إذا طلبك دخل قبل الساعة ١١ الصبح، بيوصلك بجولة الظهر.\n"
        "📌 إذا دخل بعدها، بيوصلك بجولة المسا.\n\n"
        "أي استفسار أو تعديل، راسلنا مباشرة عهالبوت 🙏\n"
        "يعطيك العافية على ثقتك فينا 🌿"
    )

# ---------------------------------------------------------------------------
# ل) رسائل مساعدة إضافية
# ---------------------------------------------------------------------------

IDLE_REMINDER = (
    "لسا مستنينك تكمل طلبك 🙂 إذا بدك تكمل دوس \"متابعة\"، أو \"إلغاء\" إذا بدك تبلش من جديد."
)

BTN_IDLE_CANCEL = "❌ إلغاء"
IDLE_CONTINUE_ACK = "تمام 🙂 كمل من وين ما وقفت."

# ---------------------------------------------------------------------------
# ٣-أ) إشعار "استفسار سعر جديد" للتاجر
# ---------------------------------------------------------------------------

def auto_price_quote(priced_cart_text: str, total: int) -> str:
    """رد السعر التلقائي (بدون انتظار التاجر) — البوت حسبو لحاله من الأسعار
    يلي حاططا التاجر."""
    return (
        "💰 هيدي أسعار طلبك (محسوبة تلقائياً):\n\n"
        f"{priced_cart_text}\n\n"
        f"💵 المجموع الكلي: {total} ل.س\n\n"
        "لو موافق دوس الزر \"✅ تأكيد الطلب\" تحت.\n"
        "لو بدك تراجع دوس \"❌ إلغاء الطلب\"."
    )


def admin_auto_priced_notice(customer_label: str, priced_cart_text: str, total: int, timestamp: str) -> str:
    """إشعار معلوماتي بس للتاجر — السعر انحسب تلقائياً وانبعت للزبون فوراً،
    ما بيحتاج التاجر يرد عليه إطلاقاً."""
    return (
        "💰 استفسار سعر — انحسب تلقائياً ✅ (ما بتحتاج ترد عليه)\n\n"
        f"👤 الزبون: {customer_label}\n\n"
        "📦 تفاصيل السلة والأسعار:\n"
        f"{priced_cart_text}\n\n"
        f"💵 المجموع الكلي: {total} ل.س\n"
        f"🕐 وقت الاستفسار: {timestamp}"
    )


def admin_price_inquiry_notice(customer_label: str, cart_text: str, timestamp: str) -> str:
    return (
        "💰 استفسار سعر جديد!\n\n"
        f"👤 الزبون: {customer_label}\n\n"
        "📦 تفاصيل السلة:\n"
        f"{cart_text}\n\n"
        f"🕐 وقت الاستفسار: {timestamp}\n\n"
        "👉 رد (Reply) على هالرسالة بالضبط بمجموع السعر — البوت رح يوصّل ردك تلقائياً لنفس الزبون."
    )


# إذا فات وقت معين (شوف PRICE_ADMIN_REMINDER_SECONDS بملف handlers.py) ولسا
# ما في رد على استفسار السعر، بنبعت هالتذكير تلقائياً للتاجر منشان ما ينسى الطلب.
def admin_price_reminder_notice(customer_label: str) -> str:
    return (
        "⏰ تذكير: لسا في استفسار سعر مستنيك رد ولا لسا!\n\n"
        f"👤 الزبون: {customer_label}\n\n"
        "رجع لرسالة \"💰 استفسار سعر جديد!\" الأصلية وعمل عليها Reply بالسعر."
    )

# ---------------------------------------------------------------------------
# /setprices — للتاجر بس: تحديث أسعار الأصناف من جوا تلغرام مباشرة
# ---------------------------------------------------------------------------

SET_PRICES_INTRO = (
    "💵 تحديث الأسعار\n\n"
    "هيدي قائمة الأصناف الفعالة عندك حالياً، مع رقم كل صنف وسعره الحالي (رح توصلك بكذا رسالة):"
)

SET_PRICES_INSTRUCTIONS = (
    "✏️ لتحديث سعر أي صنف، ابعتيلي رقمه والسعر الجديد سوا بسطر واحد، متل:\n"
    "12 55000\n\n"
    "وإذا بدك تحدث أكتر من صنف مرة وحدة، ضيفي كل صنف بسطر لحاله بنفس الرسالة:\n"
    "12 55000\n30 0\n45 48000\n\n"
    "(السعر 0 معناه الصنف ما إلو سعر لهلق، وما رح يظهر للزبون بـ /prices لحد ما تحطيلو سعر حقيقي)\n\n"
    "دوسي /setprices بأي وقت لو حبيتي تشوفي القائمة كاملة من جديد."
)

# ---------------------------------------------------------------------------
# /usdprices — للتاجرة بس: نشرة + تعديل أسعار الدولار من جوا تلغرام مباشرة
# ---------------------------------------------------------------------------

USD_PRICES_INSTRUCTIONS = (
    "✏️ لتعديل سعر دولار أي صنف، ابعتيلي رقمه والسعر الجديد بالدولار سوا بسطر "
    "واحد، لازم تحطي علامة $ قبل السعر (منشان ما يتلخبط مع تحديث أسعار الليرة)، متل:\n"
    "387 $11\n\n"
    "وإذا بدك تحدثي أكتر من صنف مرة وحدة، ضيفي كل صنف بسطر لحاله بنفس الرسالة:\n"
    "387 $11\n213 $3.5\n\n"
    "كل تعديل بيتحفظ فوراً وبشكل دائم (حتى لو السيرفر أعاد التشغيل).\n\n"
    "دوسي /usdprices بأي وقت لو حبيتي تشوفي النشرة كاملة من جديد."
)


USD_RATE_PROMPT = (
    "💱 سعر تصريف اليوم الحالي: {current}\n\n"
    "ابعتيلي هلق سعر التصريف الجديد (كم ليرة مقابل ١ دولار) كرقم بس، مثلاً:\n"
    "15000\n\n"
    "أو مباشرة بنفس الأمر: /usdrate 15000"
)
USD_RATE_NOT_SET = "لسا ما انحط سعر تصريف"
USD_RATE_INVALID = "ما فهمت الرقم 🤔 ابعتيه رقم بس (مثلاً 15000)."
USD_RATE_SAVED = "✅ انحفظ سعر تصريف اليوم: {rate} ل.س مقابل ١ دولار."

# ---------------------------------------------------------------------------
# ٣-ج) "🧾 استعلام عن سلتي" — بيطلعلو آخر طلب مؤكد إلو، وسلته الحالية (سواء لسا
# قيد التجهيز، أو بانتظار رد التاجر عَ استفسار السعر، أو وصلها السعر وبانتظار
# قرارها).
# ---------------------------------------------------------------------------

NO_CART_STATUS_YET = (
    "ما عندك أي طلب أو استفسار مسجل لهلق 🤔\n"
    "دوس /start منشان تبلش طلب جديد."
)

# قيم cart_state الممكنة لدالة my_cart_status:
CART_STATE_BUILDING = "building"  # لسا عم تضيف أصناف، ما استفسرت عن السعر بعد
CART_STATE_PENDING = "pending"    # استفسرت عن السعر، بانتظار رد التاجر
CART_STATE_QUOTED = "quoted"      # التاجر رد بالسعر، بانتظار تأكيد/إلغاء الزبون


def _cart_display_lines(cart_list) -> list[str]:
    """بترجع نصوص عرض أسطر السلة، سواء كانت محفوظة قديماً كنصوص مباشرة (list[str])
    أو بالشكل الجديد كبُنى (list[dict] فيها "display") — منشان طلبات قديمة
    محفوظة بـ orders_log.json من قبل هالتحديث تضل تنعرض صح."""
    lines = []
    for item in cart_list or []:
        if isinstance(item, dict):
            lines.append(item.get("display", ""))
        else:
            lines.append(str(item))
    return lines


def my_cart_status(
    cart_text: Optional[str],
    cart_state: Optional[str],
    last_order: Optional[dict],
) -> str:
    if cart_text is None and last_order is None:
        return NO_CART_STATUS_YET

    parts = []
    if cart_text is not None:
        if cart_state == CART_STATE_PENDING:
            parts.append(
                "⏳ عندك استفسار سعر قيد المراجعة، بانتظار رد التاجر:\n"
                f"{cart_text}"
            )
        elif cart_state == CART_STATE_QUOTED:
            parts.append(
                "💰 وصلك رد التاجر على استفسار السعر، وسلتك هيك:\n"
                f"{cart_text}\n\n"
                "لسا ما أكدتي ولا لغيتي — رجعي لرسالة السعر يلي وصلتك وقبل فيها ✅ تأكيد الطلب أو ❌ إلغاء الطلب."
            )
        else:
            parts.append(
                "🛒 هيدي سلتك الحالية (لسا ما استفسرتي عن سعرها):\n"
                f"{cart_text}"
            )
    if last_order is not None:
        cart_lines = "\n".join(_cart_display_lines(last_order.get("cart")))
        timestamp = last_order.get("timestamp", "")
        parts.append(
            "✅ آخر طلب مؤكد إلك:\n"
            f"{cart_lines}\n"
            f"🕐 بتاريخ: {timestamp}"
        )
    return "\n\n".join(parts)

# ---------------------------------------------------------------------------
# ٣-ب) إشعار "طلب مؤكد جديد" للتاجر
# ---------------------------------------------------------------------------

def admin_final_order_notice(
    customer_label: str,
    phone: str,
    address: str,
    cart_text: str,
    payment_method_label: str,
    has_payment_proof: bool,
    timestamp: str,
    payment_method: Optional[str] = None,
    paid_amount: Optional[int] = None,
    remaining_amount: Optional[int] = None,
    fee: Optional[int] = None,
) -> str:
    proof_line = "مرفقة تحت 👇" if has_payment_proof else "—"
    summary_line = _payment_summary_line(payment_method, paid_amount, remaining_amount, for_admin=True, fee=fee)
    summary_block = f"{summary_line}\n" if summary_line else ""
    return (
        "🔔 طلب مؤكد جديد!\n\n"
        f"👤 الزبون: {customer_label}\n"
        f"📞 الهاتف: {phone}\n"
        f"📍 العنوان: {address}\n\n"
        "📦 تفاصيل الطلب (كل الأصناف):\n"
        f"{cart_text}\n\n"
        f"💳 طريقة الدفع: {payment_method_label}\n"
        f"{summary_block}"
        f"🧾 صورة إشعار التحويل: {proof_line}\n\n"
        f"🕐 وقت التأكيد: {timestamp}"
    )


PAYMENT_LABEL_PREPAID = "مسبق (شام كاش / سيريتل كاش)"
PAYMENT_LABEL_COD = "عند الاستلام"
NOT_APPLICABLE = "—"
