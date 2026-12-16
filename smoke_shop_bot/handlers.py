# -*- coding: utf-8 -*-
"""
كل معالجات (Handlers) البوت. هون بس مكان وصل منطق catalog_logic.py و storage.py
و messages.py بمكتبة تلغرام (python-telegram-bot).
"""
import asyncio
import datetime as dt
import json
import logging
import time
from typing import Optional

import pytz
from telegram import Update
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden
from telegram.ext import ApplicationHandlerStop, ContextTypes

import cart_pricing
import catalog_logic as cl
import config
import github_sync
import keyboards as kb
import messages
import price_sheet_logic as ps_logic
import prices_state
import storage
import telegram_state

CATALOG = cl.load_catalog(config.CATALOG_PATH)
TZ = pytz.timezone(config.TIMEZONE)

# (برند، اسم صنف) → فهرس بـ price_sheet — لحساب سعر السلة تلقائياً وقت استفسار
# السعر (شوف cb_cart_price_inquiry). مبني مرة وحدة وقت تحميل الموديول.
PRICE_LOOKUP = cart_pricing.build_price_lookup(prices_state.FLAT_ITEMS)

IDLE_REMINDER_SECONDS = 10 * 60  # ١٠ دقايق، متل ما ذكر بالدليل

# إذا التاجر تأخر بالرد على استفسار سعر:
# - بعد نص ساعة منبعت للزبون رسالة صبر (منشان ما يحس إنه تم تجاهله).
# - بعد ساعة منبعت للتاجر تذكير (منشان ما ينسى الطلب).
PRICE_CUSTOMER_PATIENCE_SECONDS = 30 * 60
PRICE_ADMIN_REMINDER_SECONDS = 60 * 60


# ---------------------------------------------------------------------------
# أدوات مساعدة عامة
# ---------------------------------------------------------------------------

def _now_str() -> str:
    return dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")


def _customer_label(user) -> str:
    if user.username:
        return f"{user.full_name} (@{user.username})"
    return f"{user.full_name} (id:{user.id})"


def _idle_job_name(chat_id: int) -> str:
    return f"idle_{chat_id}"


def _cancel_idle_reminder(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    if context.job_queue is None:
        return
    for job in context.job_queue.get_jobs_by_name(_idle_job_name(chat_id)):
        job.schedule_removal()


def _schedule_idle_reminder(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    if context.job_queue is None:
        return
    _cancel_idle_reminder(context, chat_id)
    context.job_queue.run_once(
        _idle_reminder_job, when=IDLE_REMINDER_SECONDS, chat_id=chat_id, name=_idle_job_name(chat_id)
    )


async def _idle_reminder_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = context.job.chat_id
    try:
        await context.bot.send_message(chat_id, messages.IDLE_REMINDER, reply_markup=kb.build_idle_keyboard())
    except (Forbidden, BadRequest):
        pass


# ---------------------------------------------------------------------------
# تذكير الصبر للزبون + تذكير التاجر، إذا تأخر الرد على استفسار سعر
# ---------------------------------------------------------------------------

def _price_customer_job_name(admin_message_id: int) -> str:
    return f"price_customer_wait_{admin_message_id}"


def _price_admin_job_name(admin_message_id: int) -> str:
    return f"price_admin_wait_{admin_message_id}"


def _cancel_price_wait_jobs(context: ContextTypes.DEFAULT_TYPE, admin_message_id: int) -> None:
    if context.job_queue is None:
        return
    for name in (_price_customer_job_name(admin_message_id), _price_admin_job_name(admin_message_id)):
        for job in context.job_queue.get_jobs_by_name(name):
            job.schedule_removal()


def _schedule_price_wait_jobs(
    context: ContextTypes.DEFAULT_TYPE, admin_message_id: int, customer_chat_id: int, customer_label: str
) -> None:
    if context.job_queue is None:
        return
    data = {
        "admin_message_id": admin_message_id,
        "customer_chat_id": customer_chat_id,
        "customer_label": customer_label,
    }
    context.job_queue.run_once(
        _price_customer_patience_job,
        when=PRICE_CUSTOMER_PATIENCE_SECONDS,
        data=data,
        name=_price_customer_job_name(admin_message_id),
    )
    context.job_queue.run_once(
        _price_admin_reminder_job,
        when=PRICE_ADMIN_REMINDER_SECONDS,
        data=data,
        name=_price_admin_job_name(admin_message_id),
    )


def _price_inquiry_still_pending(data: dict) -> bool:
    """بيتأكد إنه التاجر لسا ما رد (يعني الطلب لسا موجود بملف pending_price_replies.json)."""
    current = storage.peek_pending_reply(config.PENDING_REPLIES_PATH, data["admin_message_id"])
    return current == data["customer_chat_id"]


async def _price_customer_patience_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    data = context.job.data
    if not _price_inquiry_still_pending(data):
        return
    try:
        await context.bot.send_message(data["customer_chat_id"], messages.PRICE_WAIT_PATIENCE_MESSAGE)
    except (Forbidden, BadRequest):
        pass


async def _price_admin_reminder_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    data = context.job.data
    if not _price_inquiry_still_pending(data):
        return
    admin_chat_id = config.get_admin_chat_id()
    try:
        await context.bot.send_message(
            admin_chat_id, messages.admin_price_reminder_notice(data["customer_label"])
        )
    except (Forbidden, BadRequest):
        pass


async def cb_idle_continue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    await context.bot.send_message(chat_id, messages.IDLE_CONTINUE_ACK)
    _schedule_idle_reminder(context, chat_id)


async def cb_idle_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    await _do_cancel_order(update.effective_chat.id, context)


def _reset_cart_fields(user_data: dict) -> None:
    user_data["cart"] = []
    user_data["cart_backup"] = []
    user_data["awaiting_price_confirmation"] = False
    user_data["state"] = None
    user_data["section"] = None
    user_data["type"] = None
    user_data["variant"] = None
    user_data["category_index"] = None
    user_data["type_index"] = None
    user_data["had_variant"] = False
    user_data["unit_name"] = None
    user_data["unit_fixed"] = None
    user_data["payment_method"] = None
    user_data["cash_service"] = None
    user_data["customer_name"] = None
    user_data["customer_address"] = None
    user_data["customer_phone"] = None
    user_data["payment_photo_file_id"] = None


async def _answer(update: Update, text: str | None = None, show_alert: bool = False) -> None:
    """
    بترد على الـ callback query (منشان تقف دوامة التحميل عند الزبون فوق الزر).
    لو البوت كان نايم شوي (مثلاً استضافة مجانية بتنام بعد فترة خمول وبتاخد وقت
    لتصحى) وبطّأ بالرد، تلغرام ممكن يعتبر الـ query "قديمة/منتهية الصلاحية"
    ويرفض الرد عليها (BadRequest). قبل هالتصحيح، هالخطأ كان بيطلع من هون
    ويوقف الكود المسؤول عن باقي الشاشة (مثلاً "أضف المختار للسلة")، يعني
    الزبون يدوس ع الزر وما يصير أي شي إطلاقاً — لأنو الرد على الـ query نفسه
    مجرد لباقة (يوقف دوامة التحميل)، مش شرط لإكمال باقي الشغل، فمنتجاهل
    الخطأ ومنكمل عادي.
    """
    if update.callback_query is not None:
        try:
            await update.callback_query.answer(text=text, show_alert=show_alert)
        except (BadRequest, Forbidden):
            pass


async def _sync_state_best_effort(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    بعد أي تغيير بلائحة المشتركين أو بتعديلات الأسعار، منحدث النسخة المثبتة بشات
    التاجر بتلغرام (مهم خصوصاً على استضافات زي Render يلي بتمسح الملفات المحلية).
    لو صار خطأ، ما منوقف الزبون — بس منسجل الخطأ ومنكمل عادي.
    """
    try:
        subscribers = storage.get_subscribers(config.SUBSCRIBERS_PATH)
        await telegram_state.sync_state_to_telegram(context.bot, subscribers, prices_state.overrides)
    except Exception:
        logging.getLogger(__name__).exception("تعذر تحديث الحالة المثبتة (مشتركين/أسعار).")


def _is_admin_chat(chat_id: int) -> bool:
    return chat_id == config.get_admin_chat_id()


# ---------------------------------------------------------------------------
# شاشات العرض (يستخدمها التنقل للأمام وزر الرجوع سوا)
# ---------------------------------------------------------------------------

async def _render_welcome(context, chat_id):
    await context.bot.send_message(chat_id, messages.welcome(), reply_markup=kb.build_welcome_keyboard())


async def _render_category(context, chat_id, user_data):
    user_data["nav"] = "category"
    await context.bot.send_message(chat_id, messages.MAIN_MENU_PROMPT, reply_markup=kb.build_category_keyboard(CATALOG))


async def _render_type(context, chat_id, user_data, ci):
    categories = cl.get_categories(CATALOG)
    category = categories[ci]
    emoji = cl.get_category_emoji(CATALOG, category)
    user_data["nav"] = "type"
    user_data["category_index"] = ci
    user_data["section"] = category
    await context.bot.send_message(
        chat_id, messages.choose_type_prompt(category, emoji), reply_markup=kb.build_type_keyboard(CATALOG, ci)
    )


async def _render_variant(context, chat_id, user_data, ci, ti):
    categories = cl.get_categories(CATALOG)
    category = categories[ci]
    types_ = cl.get_types(CATALOG, category)
    type_ = types_[ti]
    user_data["nav"] = "variant"
    user_data["type_index"] = ti
    user_data["type"] = type_
    # كل ما نفوت عَ قائمة أصناف جديدة (أو نرجعلها)، منصفّر اختيار الـ multi-select
    # ومنلغي أي طابور إضافة متعددة كان شغال قبل (منشان ما تضل بقايا اختيار قديم).
    user_data["multi_selected_variants"] = set()
    user_data["multi_queue"] = None
    user_data["multi_items"] = None
    await context.bot.send_message(
        chat_id,
        messages.choose_variant_prompt(category, type_),
        reply_markup=kb.build_variant_keyboard(CATALOG, ci, ti, selected=set()),
    )


async def _render_unit(context, chat_id, user_data, ci, product_name, had_variant):
    user_data["nav"] = "unit"
    user_data["had_variant"] = had_variant
    type_ = user_data.get("type")
    variant = user_data.get("variant")
    await context.bot.send_message(
        chat_id,
        messages.choose_unit_prompt(product_name),
        reply_markup=kb.build_unit_keyboard(CATALOG, ci, type_, variant),
    )


async def _render_count_prompt(context, chat_id, user_data, unit_name):
    user_data["nav"] = "count"
    user_data["state"] = "awaiting_count"
    await context.bot.send_message(
        chat_id, messages.enter_count_prompt(unit_name), reply_markup=kb.build_back_only_keyboard()
    )


async def _render_cart(context, chat_id, user_data, header_line, added_summary=None):
    cart_text = cl.format_cart_text(user_data.get("cart", []))
    user_data["nav"] = "cart"
    if added_summary is not None:
        text = messages.cart_screen(added_summary, cart_text)
    else:
        text = f"{header_line}\n\n{messages.CART_HEADER}\n{cart_text}"
    await context.bot.send_message(chat_id, text, reply_markup=kb.build_cart_keyboard())


async def _render_previous_list(context, chat_id, user_data) -> bool:
    """
    بعد ما نضيف صنف للسلة، وبدها تضيف صنف تاني من نفس القسم (مثلاً دخان → ماستر
    طويل، وبعدين بنفس القسم دخان → ماستر كوين)، منرجعها مباشرة لنفس القائمة يلي
    اختارت منها قبل شوي (قائمة الأصناف تبع النوع، أو قائمة الأنواع تبع القسم)
    بدل ما ترجع تفوت من الأقسام من الصفر. بيرجع True لو قدر، أو False إذا ما في
    معلومات كافية (يعني لازم نرجع لقائمة الأقسام من الصفر).
    """
    ci = user_data.get("category_index")
    ti = user_data.get("type_index")
    if ci is None or ti is None:
        return False
    if user_data.get("had_variant"):
        await _render_variant(context, chat_id, user_data, ci, ti)
    else:
        await _render_type(context, chat_id, user_data, ci)
    return True


# ---------------------------------------------------------------------------
# /start — البداية، الترحيب (بلا شرط تأكيد عمر، بناءً على طلب صاحبة المحل)
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    storage.add_subscriber(config.SUBSCRIBERS_PATH, chat_id)
    await _sync_state_best_effort(context)
    context.user_data.clear()
    _reset_cart_fields(context.user_data)
    _cancel_idle_reminder(context, chat_id)
    await context.bot.send_message(chat_id, messages.welcome())
    await _render_category(context, chat_id, context.user_data)
    _schedule_idle_reminder(context, chat_id)


async def cb_age_ok(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    context.user_data["age_confirmed"] = True
    await _render_category(context, chat_id, context.user_data)
    _schedule_idle_reminder(context, chat_id)


# ---------------------------------------------------------------------------
# اختيار القسم → النوع → الصنف → الوحدة → العدد
# ---------------------------------------------------------------------------

async def cb_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    ci = int(update.callback_query.data.split(":")[1])
    user_data = context.user_data
    user_data["variant"] = None
    await _render_type(context, chat_id, user_data, ci)
    _schedule_idle_reminder(context, chat_id)


async def cb_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    _, ci_s, ti_s = update.callback_query.data.split(":")
    ci, ti = int(ci_s), int(ti_s)
    user_data = context.user_data

    categories = cl.get_categories(CATALOG)
    category = categories[ci]
    types_ = cl.get_types(CATALOG, category)
    type_ = types_[ti]
    user_data["category_index"] = ci
    user_data["type_index"] = ti
    user_data["type"] = type_

    if cl.has_variants(CATALOG, category, type_):
        await _render_variant(context, chat_id, user_data, ci, ti)
    else:
        user_data["variant"] = None
        await _render_unit(context, chat_id, user_data, ci, product_name=type_, had_variant=False)
    _schedule_idle_reminder(context, chat_id)


async def cb_variant_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Multi-select: دوسة عَ صنف بتفعّل/تلغي علامة ✅ جنبه (بدون ما نغيّر الشاشة)."""
    query = update.callback_query
    chat_id = update.effective_chat.id
    _, ci_s, ti_s, vi_s = query.data.split(":")
    ci, ti, vi = int(ci_s), int(ti_s), int(vi_s)
    user_data = context.user_data

    selected = user_data.setdefault("multi_selected_variants", set())
    if vi in selected:
        selected.discard(vi)
    else:
        selected.add(vi)
    await _answer(update)

    try:
        await query.edit_message_reply_markup(
            reply_markup=kb.build_variant_keyboard(CATALOG, ci, ti, selected=selected)
        )
    except (BadRequest, Forbidden):
        pass
    _schedule_idle_reminder(context, chat_id)


async def cb_variant_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """زر '➕ أضف المختار للسلة' — بيبلش يسأل عن الوحدة/الكمية لكل صنف اخترتيه، وحدة وحدة."""
    chat_id = update.effective_chat.id
    _, ci_s, ti_s = update.callback_query.data.split(":")
    ci, ti = int(ci_s), int(ti_s)
    user_data = context.user_data

    selected = sorted(user_data.get("multi_selected_variants") or set())
    if not selected:
        await _answer(update, text=messages.NEED_AT_LEAST_ONE_SELECTION, show_alert=True)
        return
    await _answer(update)

    categories = cl.get_categories(CATALOG)
    category = categories[ci]
    types_ = cl.get_types(CATALOG, category)
    type_ = types_[ti]
    variants = cl.get_variants(CATALOG, category, type_)
    queue = [variants[vi] for vi in selected]

    user_data["type"] = type_
    user_data["multi_items"] = []
    first_variant = queue.pop(0)
    user_data["multi_queue"] = queue
    user_data["variant"] = first_variant
    await _render_unit(context, chat_id, user_data, ci, product_name=first_variant, had_variant=True)
    _schedule_idle_reminder(context, chat_id)


async def cb_unit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    _, ci_s, ui_s = update.callback_query.data.split(":")
    ci, ui = int(ci_s), int(ui_s)
    user_data = context.user_data

    categories = cl.get_categories(CATALOG)
    category = categories[ci]
    units = cl.get_units(CATALOG, category, user_data.get("type"), user_data.get("variant"))
    unit = units[ui]
    user_data["unit_name"] = unit["name"]
    user_data["unit_fixed"] = unit["fixed"]

    if unit["fixed"]:
        await _finalize_add_to_cart(update, context, unit["name"], True, None)
    else:
        await _render_count_prompt(context, chat_id, user_data, unit["name"])
    _schedule_idle_reminder(context, chat_id)


async def _finalize_add_to_cart(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    unit_name: str,
    unit_fixed: bool,
    count,
) -> None:
    chat_id = update.effective_chat.id
    user_data = context.user_data
    section = user_data["section"]
    type_ = user_data["type"]
    variant = user_data.get("variant")
    quantity = cl.format_quantity(unit_name, unit_fixed, count)

    multi_queue = user_data.get("multi_queue")
    if multi_queue is not None:
        # وضع الاختيار المتعدد (multi-select): جمّعنا هالصنف، وإذا لسا في أصناف
        # تانية بالطابور منسأل عن وحدتها/كميتها هي كمان قبل ما نضيفهن كلهن سوا.
        user_data.setdefault("multi_items", []).append((type_, variant, unit_name, unit_fixed, count, quantity))
        if multi_queue:
            next_variant = multi_queue.pop(0)
            user_data["variant"] = next_variant
            ci = user_data["category_index"]
            await _render_unit(context, chat_id, user_data, ci, product_name=next_variant, had_variant=True)
            return

        items = user_data.pop("multi_items")
        user_data["multi_queue"] = None
        original_cart = user_data.get("cart", [])
        cart = list(original_cart)
        summaries = []
        for t_, v_, u_name, u_fixed, cnt, disp in items:
            line = cl.format_cart_line(section, t_, v_, u_name, u_fixed, cnt, disp)
            cart, _ = cl.add_to_cart(cart, line)
            summaries.append(cl.format_added_summary(t_, v_, disp))
        user_data["cart"] = cart
        user_data["cart_backup"] = original_cart
        user_data["state"] = None

        summary = "\n".join(summaries)
        await _render_cart(context, chat_id, user_data, header_line="", added_summary=summary)
        return

    line = cl.format_cart_line(section, type_, variant, unit_name, unit_fixed, count, quantity)
    new_cart, backup = cl.add_to_cart(user_data.get("cart", []), line)
    user_data["cart"] = new_cart
    user_data["cart_backup"] = backup
    user_data["state"] = None

    summary = cl.format_added_summary(type_, variant, quantity)
    await _render_cart(context, chat_id, user_data, header_line="", added_summary=summary)


# ---------------------------------------------------------------------------
# زر الرجوع — بيعتمد على user_data['nav'] لمعرفة وين نرجع بالضبط
# ---------------------------------------------------------------------------

async def cb_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    nav = user_data.get("nav")

    if nav == "type":
        await _render_category(context, chat_id, user_data)
    elif nav == "variant":
        ci = user_data["category_index"]
        await _render_type(context, chat_id, user_data, ci)
    elif nav in ("unit", "count"):
        ci = user_data["category_index"]
        ti = user_data.get("type_index")
        if user_data.get("had_variant") and ti is not None:
            await _render_variant(context, chat_id, user_data, ci, ti)
        else:
            await _render_type(context, chat_id, user_data, ci)
    else:
        await _render_category(context, chat_id, user_data)
    _schedule_idle_reminder(context, chat_id)


# ---------------------------------------------------------------------------
# شاشة السلة: ضيف صنف تاني / تراجع / امسح / استعلام عن السعر
# ---------------------------------------------------------------------------

async def cb_category_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """زر '🏠 القائمة الرئيسية' — رجوع مباشر لقائمة الأقسام من الصفر، من أي قائمة أنواع/أصناف."""
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    user_data["type"] = None
    user_data["variant"] = None
    user_data["unit_name"] = None
    user_data["state"] = None
    await _render_category(context, chat_id, user_data)
    _schedule_idle_reminder(context, chat_id)


async def cb_cart_add_more(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    user_data["variant"] = None
    user_data["unit_name"] = None
    user_data["state"] = None
    if not await _render_previous_list(context, chat_id, user_data):
        user_data["type"] = None
        await _render_category(context, chat_id, user_data)
    _schedule_idle_reminder(context, chat_id)


async def cb_cart_back_to_types(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """زر '🔙 رجوع لقائمة الأنواع' عالسلة — بيرجعك مباشرة لقائمة أنواع نفس القسم
    (مثلاً كل أنواع دخان)، منشان تبدلي النوع بسرعة بدون ما تفوتي عَ قائمة الأقسام."""
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    ci = user_data.get("category_index")
    user_data["type"] = None
    user_data["variant"] = None
    user_data["unit_name"] = None
    user_data["state"] = None
    if ci is not None:
        await _render_type(context, chat_id, user_data, ci)
    else:
        await _render_category(context, chat_id, user_data)
    _schedule_idle_reminder(context, chat_id)


async def cb_cart_undo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    backup = user_data.get("cart_backup", [])
    new_cart = cl.undo_last(backup)
    user_data["cart"] = new_cart
    user_data["cart_backup"] = list(new_cart)  # تراجع وحيد بس، متل ما بالدليل بالضبط
    await _render_cart(context, chat_id, user_data, header_line="↩️ تراجعنا عن آخر إضافة ✅")
    _schedule_idle_reminder(context, chat_id)


async def cb_cart_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    cart, backup = cl.clear_cart()
    user_data["cart"] = cart
    user_data["cart_backup"] = backup
    user_data["awaiting_price_confirmation"] = False
    await context.bot.send_message(chat_id, "تم مسح السلة")
    await _render_category(context, chat_id, user_data)
    _schedule_idle_reminder(context, chat_id)


async def cb_cart_price_inquiry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    استفسار السعر: أول شي منحاول نحسب سعر السلة تلقائياً من الأسعار يلي حاططا
    التاجر (cart_pricing.price_cart) ونردها فوراً للزبون بلا ما ننتظر التاجر.
    لو صنف واحد بالسلة ما إلو سعر محدد بعد، منرجع للمسار القديم اليدوي
    (استفسار عادي بينتظر رد التاجر بـ Reply).
    """
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    cart = user_data.get("cart", [])

    if not cart:
        await context.bot.send_message(chat_id, messages.EMPTY_CART_WARNING)
        return

    customer_label = _customer_label(update.effective_user)
    admin_chat_id = config.get_admin_chat_id()

    priced = cart_pricing.price_cart(cart, CATALOG, PRICE_LOOKUP, prices_state.current_prices())
    if priced is not None:
        line_prices, total = priced
        priced_cart_text = cl.format_priced_cart_text(cart, line_prices)

        storage.save_last_quote(config.QUOTES_PATH, chat_id, f"{total}")
        context.user_data["quote_total"] = total  # نسخة احتياطية بالذاكرة (لو ملف الأسعار انمسح/اتأخر)

        await context.bot.send_message(
            chat_id,
            messages.auto_price_quote(priced_cart_text, total),
            reply_markup=kb.build_confirm_keyboard(),
        )
        user_data["awaiting_price_confirmation"] = True
        _cancel_idle_reminder(context, chat_id)
        # ما منبعت إشعار للتاجر بهالحالة عن قصد — السعر انحسب تلقائياً وانبعت
        # للزبون فوراً، فما في داعي التاجر يعرف/يرد (خلاف الفولباك تحت، يلي
        # لسا محتاج تدخل يدوي من التاجر لأنه في صنف بلا سعر محدد).
        return

    # فولباك: صنف واحد عالأقل ما إلو سعر محدد بعد — نفس المسار اليدوي القديم بالضبط.
    await context.bot.send_message(chat_id, messages.PRICE_INQUIRY_RECEIVED)

    cart_text = cl.format_cart_text(cart)
    admin_text = messages.admin_price_inquiry_notice(customer_label, cart_text, _now_str())

    sent = await context.bot.send_message(admin_chat_id, admin_text)
    storage.save_pending_reply(config.PENDING_REPLIES_PATH, admin_message_id=sent.message_id, customer_chat_id=chat_id)
    _schedule_price_wait_jobs(context, sent.message_id, chat_id, customer_label)

    user_data["awaiting_price_confirmation"] = True
    _cancel_idle_reminder(context, chat_id)


# ---------------------------------------------------------------------------
# رد التاجر على إشعار استفسار السعر (Reply على رسالة البوت) — التوجيه التلقائي
# ---------------------------------------------------------------------------

async def on_admin_price_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    replied = message.reply_to_message
    if replied is None:
        return

    customer_chat_id = storage.pop_pending_reply(config.PENDING_REPLIES_PATH, replied.message_id)
    if customer_chat_id is None:
        await message.reply_text(
            "ما لقيت طلب استفسار مرتبط بهالرسالة 🤔\n"
            "تأكد إنك عم تعمل Reply مباشرة على رسالة \"💰 استفسار سعر جديد!\"."
        )
        return

    _cancel_price_wait_jobs(context, replied.message_id)

    admin_text = message.text or ""
    storage.save_last_quote(config.QUOTES_PATH, customer_chat_id, admin_text)
    quoted = cl.extract_amount(admin_text)
    if quoted is not None:
        context.application.user_data[customer_chat_id]["quote_total"] = quoted  # نسخة احتياطية
    full_text = messages.price_reply_footer(admin_text)

    try:
        await context.bot.send_message(customer_chat_id, full_text, reply_markup=kb.build_confirm_keyboard())
    except (Forbidden, BadRequest):
        await message.reply_text("⚠️ ما قدرت أوصل الرد للزبون (يمكن يكون حظر البوت أو مسح المحادثة).")
        return

    customer_data = context.application.user_data[customer_chat_id]
    customer_data["awaiting_price_confirmation"] = True

    await message.reply_text("✅ تم إرسال السعر للزبون. منتظرين يأكد أو يلغي.")


# ---------------------------------------------------------------------------
# /تأكيد و /الغاء — وكمان أزرار "✅ تأكيد الطلب" / "❌ إلغاء الطلب" (نفس المنطق بالضبط،
# بس اختصار للزبون لأنه أوامر عربي ما بتنسجل بقائمة ☰ الرسمية تبع تلغرام)
# ---------------------------------------------------------------------------

async def _do_confirm_order(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_data = context.user_data

    if not user_data.get("cart"):
        await context.bot.send_message(chat_id, messages.NOTHING_TO_CONFIRM)
        return

    if not user_data.get("awaiting_price_confirmation"):
        await context.bot.send_message(chat_id, messages.NEED_PRICE_INQUIRY_FIRST)
        return

    user_data["awaiting_price_confirmation"] = False
    user_data["nav"] = "payment"
    # رسالة وحدة: التأكيد + أزرار طريقة الدفع (شلنا جملة "كيف بدك تسدد قيمة الطلب؟")
    await context.bot.send_message(
        chat_id, messages.CONFIRM_ORDER_MESSAGE, reply_markup=kb.build_payment_keyboard()
    )
    _schedule_idle_reminder(context, chat_id)


async def _do_cancel_order(chat_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_data = context.user_data
    _reset_cart_fields(user_data)
    await context.bot.send_message(chat_id, messages.CANCEL_ORDER_MESSAGE)
    _cancel_idle_reminder(context, chat_id)


async def cmd_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _do_confirm_order(update.effective_chat.id, context)


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _do_cancel_order(update.effective_chat.id, context)


async def cb_confirm_yes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    await _do_confirm_order(update.effective_chat.id, context)


async def cb_confirm_no(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    await _do_cancel_order(update.effective_chat.id, context)


async def cmd_prices(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    chunks = ps_logic.format_customer_prices(
        prices_state.visible_flat_items(),
        prices_state.current_prices(),
        config.SHOP_NAME,
        _now_str(),
        category_of_brand=prices_state.CATEGORY_OF_BRAND,
    )
    for chunk in chunks:
        await context.bot.send_message(chat_id, chunk)


# ---------------------------------------------------------------------------
# /setprices — للتاجر بس: تحديث أسعار الأصناف من جوا تلغرام مباشرة، بدل ما يحتاج
# يرفع ملفات لگيت هب في كل مرة. بيبعتلها قائمة مرجعية مرقمة، وبعدين أي رسالة منها
# بصيغة "رقم_الصنف سعر_جديد" (سطر لكل صنف) بتتفهم وبتحدث السعر فوراً.
# ---------------------------------------------------------------------------

async def cmd_set_prices(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if not _is_admin_chat(chat_id):
        return  # ما منرد إطلاقاً لغير التاجر — منشان ما نلفت الانتباه لوجود الأمر

    await context.bot.send_message(chat_id, messages.SET_PRICES_INTRO)
    chunks = ps_logic.format_admin_reference(prices_state.visible_flat_items(), prices_state.current_prices())
    for chunk in chunks:
        await context.bot.send_message(chat_id, chunk)
    await context.bot.send_message(chat_id, messages.SET_PRICES_INSTRUCTIONS)


# ---------------------------------------------------------------------------
# /usdprices — للتاجرة بس: نشرة أسعار الدولار (مش للزبون ولا للبث اليومي)،
# قابلة للتعديل مباشرة من جوا تلغرام — تماماً متل /setprices بس بالدولار.
# بتورّي كل الأصناف — حتى يلي لسا بلا سعر دولار (بعلامة ⚠️) — منشان التاجرة
# تعرف وين وصلت بالتعبئة. التعديل (شوف on_admin_usd_price_update تحت) بيصير
# فوراً بالبوت، وبيتحفظ بشكل دائم على GitHub مباشرة (شوف github_sync.py) —
# منشان ما يضيع لو Render أعاد تشغيل السيرفر من الخمول.
# ---------------------------------------------------------------------------

async def cmd_usd_prices(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if not _is_admin_chat(chat_id):
        return  # ما منرد إطلاقاً لغير التاجرة

    chunks = ps_logic.format_usd_admin_reference(
        prices_state.visible_flat_items(), prices_state.USD_PRICES, prices_state.CATEGORY_OF_BRAND
    )
    for chunk in chunks:
        await context.bot.send_message(chat_id, chunk)
    await context.bot.send_message(chat_id, messages.USD_PRICES_INSTRUCTIONS)


async def _sync_usd_prices_to_github() -> None:
    """بتكتب USD_PRICES الحالية (بعد التعديل) كملف JSON وبتحفظو على GitHub
    مباشرة — نفس شكل data/usd_prices.json بالضبط. urllib متزامن (blocking)،
    فمنشغلها بـ run_in_executor منشان ما توقف باقي البوت وقت الطلب الشبكي."""
    content = json.dumps(
        {str(idx): price for idx, price in sorted(prices_state.USD_PRICES.items())},
        ensure_ascii=False,
        indent=1,
    )
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None,
        github_sync.update_file,
        config.GITHUB_REPO,
        config.USD_PRICES_GITHUB_PATH,
        config.GITHUB_TOKEN,
        content,
        "تحديث أسعار الدولار عبر /usdprices",
        config.GITHUB_BRANCH,
    )


async def on_admin_usd_price_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """أي رسالة نص من التاجرة (مش Reply) شكلها "رقم_الصنف $سعر_جديد" سطر لكل
    صنف — تحديث أسعار الدولار (متل on_admin_price_sheet_update فوق بالضبط، بس
    بالدولار وبعلامة $ إلزامية قبل السعر منشان ما يتلخبط مع تحديث سعر الليرة).
    (فلترة "هل شكلها تحديث سعر دولار أصلاً" صايرة بـ app_factory.USD_PRICE_UPDATE_FILTER
    قبل ما توصل لهون.)"""
    text = update.message.text or ""
    if not ps_logic.looks_like_usd_price_update(text):
        return

    chat_id = update.effective_chat.id
    visible = prices_state.visible_flat_items()
    updates, errors = ps_logic.parse_usd_price_update_lines(text, visible)

    by_index = {item["index"]: item for item in visible}
    confirmations = []
    for idx, price in updates.items():
        prices_state.USD_PRICES[idx] = price
        name = by_index[idx]["name"]
        line = f"✅ {idx}. {name} → ${price:,.2f}"
        rate = prices_state.USD_RATE["rate"]
        if rate:
            line += f" (= {ps_logic.apply_usd_rate({idx: 0}, {idx: price}, rate)[idx]:,} ل.س للزبون)"
        confirmations.append(line)

    reply_parts = []
    if confirmations:
        reply_parts.append("\n".join(confirmations))
    if errors:
        reply_parts.append("\n".join(errors))
    if not reply_parts:
        reply_parts.append("ما انحدث ولا صنف — تأكدي من الصيغة (مثال: 387 $11).")

    if updates:
        try:
            await _sync_usd_prices_to_github()
            reply_parts.append("☁️ تم الحفظ بشكل دائم على GitHub.")
        except github_sync.GitHubSyncError as exc:
            logger.warning("تعذر حفظ أسعار الدولار على GitHub: %s", exc)
            reply_parts.append(
                "⚠️ انحدث السعر هلق بالبوت، بس تعذر حفظو بشكل دائم على GitHub "
                f"({exc}). ممكن يضيع لو السيرفر أعاد التشغيل — تأكدي من "
                "GITHUB_TOKEN وGITHUB_REPO بمتغيرات البيئة، أو خبريني."
            )

    await context.bot.send_message(chat_id, "\n\n".join(reply_parts))


# ---------------------------------------------------------------------------
# /usdrate — للتاجرة بس: تحديد سعر تصريف اليوم (ليرة مقابل ١ دولار). طريقتين:
#   ١) /usdrate  ← البوت بيسألها عن الرقم، ورسالتها الجاية (رقم بس) بتنحفظ.
#   ٢) /usdrate 15000 ← مباشرة بنفس السطر.
# بيتحفظ فوراً بالبوت وبشكل دائم على GitHub (data/usd_rate.json).
# ---------------------------------------------------------------------------

USD_RATE_AWAIT_SECONDS = 10 * 60  # بعد ١٠ دقايق بتتلغى حالة "بانتظار الرقم" لحالها


def _format_rate(rate: float) -> str:
    return f"{rate:,.0f}" if float(rate).is_integer() else f"{rate:,.2f}"


async def _sync_usd_rate_to_github(rate: float) -> None:
    content = json.dumps({"rate": rate}, ensure_ascii=False, indent=1)
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None,
        github_sync.update_file,
        config.GITHUB_REPO,
        config.USD_RATE_GITHUB_PATH,
        config.GITHUB_TOKEN,
        content,
        "تحديث سعر تصريف الدولار عبر /usdrate",
        config.GITHUB_BRANCH,
    )


async def _apply_usd_rate(context: ContextTypes.DEFAULT_TYPE, chat_id: int, rate: float) -> None:
    prices_state.USD_RATE["rate"] = rate
    reply = messages.USD_RATE_SAVED.format(rate=_format_rate(rate))
    visible_indices = {item["index"] for item in prices_state.visible_flat_items()}
    converted = sum(1 for idx, usd in prices_state.USD_PRICES.items() if usd > 0 and idx in visible_indices)
    reply += f"\n🔄 انحدثت أسعار {converted} صنف بالليرة (دولار × {_format_rate(rate)}، مقرّب لأقرب ١٠)."
    try:
        await _sync_usd_rate_to_github(rate)
        reply += "\n☁️ تم الحفظ بشكل دائم على GitHub."
    except github_sync.GitHubSyncError as exc:
        logger.warning("تعذر حفظ سعر التصريف على GitHub: %s", exc)
        reply += (
            "\n⚠️ انحفظ هلق بالبوت، بس تعذر حفظو بشكل دائم على GitHub "
            f"({exc}). ممكن يضيع لو السيرفر أعاد التشغيل."
        )
    await context.bot.send_message(chat_id, reply)


async def cmd_usd_rate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if not _is_admin_chat(chat_id):
        return  # ما منرد إطلاقاً لغير التاجرة

    if context.args:
        rate = ps_logic.parse_usd_rate(" ".join(context.args))
        if rate is None:
            await context.bot.send_message(chat_id, messages.USD_RATE_INVALID)
            return
        context.user_data.pop("awaiting_usd_rate", None)
        await _apply_usd_rate(context, chat_id, rate)
        return

    current = prices_state.USD_RATE["rate"]
    current_text = f"{_format_rate(current)} ل.س" if current else messages.USD_RATE_NOT_SET
    context.user_data["awaiting_usd_rate"] = time.time()
    await context.bot.send_message(chat_id, messages.USD_RATE_PROMPT.format(current=current_text))


async def on_admin_usd_rate_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """بتشتغل بمجموعة أبكر (group=-1) من باقي المعالجات: إذا التاجرة كتبت /usdrate
    قبل شوي، رسالتها الجاية (رقم) بتنحفظ كسعر تصريف. إذا ما كانت بانتظار رقم، أو
    الرسالة شكلها تحديث أسعار، بترجع بصمت وبتكمل باقي المعالجات عادي."""
    started = context.user_data.get("awaiting_usd_rate")
    if not started:
        return
    if time.time() - started > USD_RATE_AWAIT_SECONDS:
        context.user_data.pop("awaiting_usd_rate", None)
        return

    text = update.message.text or ""
    if ps_logic.looks_like_price_update(text) or ps_logic.looks_like_usd_price_update(text):
        context.user_data.pop("awaiting_usd_rate", None)
        return  # كانت بدها تعدّل أسعار، مش سعر تصريف

    chat_id = update.effective_chat.id
    rate = ps_logic.parse_usd_rate(text)
    if rate is None:
        await context.bot.send_message(chat_id, messages.USD_RATE_INVALID)
    else:
        context.user_data.pop("awaiting_usd_rate", None)
        await _apply_usd_rate(context, chat_id, rate)
    raise ApplicationHandlerStop


async def on_admin_price_sheet_update(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """أي رسالة نص من التاجر (مش Reply) شكلها "رقم سعر" سطر لكل صنف — بتتفهم
    كتحديث أسعار تلقائياً، بلا ما تحتاج أمر /setprices قبلها كل مرة.
    (فلترة "هل شكلها تحديث أسعار أصلاً" صايرة بـ app_factory.PRICE_UPDATE_FILTER
    قبل ما توصل لهون — الفحص تحت مجرد حماية إضافية، مش المسار الأساسي.)"""
    text = update.message.text or ""
    if not ps_logic.looks_like_price_update(text):
        return

    chat_id = update.effective_chat.id
    updates, errors = ps_logic.parse_price_update_lines(text, prices_state.FLAT_ITEMS)

    by_index = {item["index"]: item for item in prices_state.FLAT_ITEMS}
    confirmations = []
    for idx, price in updates.items():
        prices_state.overrides[idx] = price
        name = by_index[idx]["name"]
        price_text = f"{price} ل.س" if price else "بلا سعر (مخفي عن الزبون)"
        confirmations.append(f"✅ {idx}. {name} → {price_text}")
        if prices_state.USD_PRICES.get(idx, 0) > 0:
            if prices_state.USD_RATE["rate"]:
                confirmations.append("   ⚠️ هاد الصنف سعرو بيتحسب من الدولار، فهالسعر ما رح يظهر للزبون.")
            else:
                confirmations.append("   ⚠️ هاد الصنف إلو سعر دولار، رح يتغلب على هالسعر أول ما تحطي /usdrate.")

    if updates:
        await _sync_state_best_effort(context)

    reply_parts = []
    if confirmations:
        reply_parts.append("\n".join(confirmations))
    if errors:
        reply_parts.append("\n".join(errors))
    if not reply_parts:
        reply_parts.append("ما انحدث ولا صنف — تأكدي من صيغة الأرقام.")

    await context.bot.send_message(chat_id, "\n\n".join(reply_parts))


async def cmd_my_cart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """🧾 استعلام عن سلتي — بيطلع للزبون آخر طلب مؤكد إلو (لو في)، وسلته الحالية
    لو كانت لسا بانتظار رد التاجر عَ استفسار سعر."""
    chat_id = update.effective_chat.id
    user_data = context.user_data

    cart = user_data.get("cart", [])
    cart_text = None
    cart_state = None
    if cart:
        cart_text = cl.format_cart_text(cart)
        if storage.is_customer_pending(config.PENDING_REPLIES_PATH, chat_id):
            # استفسرت عن السعر، لسا التاجر ما رد.
            cart_state = messages.CART_STATE_PENDING
        elif user_data.get("awaiting_price_confirmation"):
            # التاجر رد بالسعر، بس الزبون لسا ما دوس تأكيد ولا إلغاء.
            cart_state = messages.CART_STATE_QUOTED
        else:
            # لسا عم يضيف أصناف، ما طلب سعر بعد.
            cart_state = messages.CART_STATE_BUILDING

    orders = storage.get_orders_for_customer(config.ORDERS_LOG_PATH, chat_id)
    last_order = orders[-1] if orders else None

    await context.bot.send_message(
        chat_id, messages.my_cart_status(cart_text, cart_state, last_order)
    )


# ---------------------------------------------------------------------------
# اختيار طريقة الدفع
# ---------------------------------------------------------------------------

async def cb_pay_prepaid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    user_data["payment_method"] = "prepaid"
    user_data["cash_service"] = None  # لسا ما اختار شام كاش/سيريتل كاش
    user_data["state"] = "awaiting_payment_photo"
    await context.bot.send_message(
        chat_id, messages.CHOOSE_CASH_SERVICE_PROMPT, reply_markup=kb.build_cash_service_keyboard()
    )
    _schedule_idle_reminder(context, chat_id)


async def cb_pay_cod(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    user_data["payment_method"] = "cod"
    user_data["cash_service"] = None  # لسا ما اختار شام كاش/سيريتل كاش
    user_data["state"] = "awaiting_name"
    await context.bot.send_message(chat_id, messages.COD_INTRO)
    _schedule_idle_reminder(context, chat_id)


async def cb_pay_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data
    user_data["payment_method"] = "deposit"
    user_data["cash_service"] = None  # لسا ما اختار شام كاش/سيريتل كاش
    user_data["state"] = "awaiting_name"
    await context.bot.send_message(chat_id, messages.DEPOSIT_INTRO)
    _schedule_idle_reminder(context, chat_id)


_CASH_SERVICES = {
    "shamcash": ("شام كاش", lambda: config.PAYMENT_SHAMCASH_NUMBER, lambda: config.PAYMENT_SHAMCASH_NAME),
    "syriatelcash": ("سيريتل كاش", lambda: config.PAYMENT_SYRIATELCASH_NUMBER, lambda: config.PAYMENT_SYRIATELCASH_NAME),
}


async def cb_cash_service(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    بعد ما الزبون يختار "دفع مسبق" أو "دفع رعبون"، هون بيختار وسيلة التحويل
    (شام كاش أو سيريتل كاش)، ومنعرضله معلومات حساب وحدة بس (يلي اختارها).
    """
    await _answer(update)
    chat_id = update.effective_chat.id
    user_data = context.user_data

    service_key = update.callback_query.data.split(":")[1]
    service_label, get_number, get_name = _CASH_SERVICES[service_key]
    account_number, account_name = get_number(), get_name()

    payment_method = user_data.get("payment_method")
    last_quote_text = storage.get_last_quote(config.QUOTES_PATH, chat_id)
    user_data["cash_service"] = service_key  # منحتاجه لاحقاً لحساب/عرض ضريبة شام كاش
    is_shamcash = service_key == "shamcash"

    total_amount = cl.extract_amount(last_quote_text) if last_quote_text else None
    if total_amount is None:
        total_amount = user_data.get("quote_total")  # احتياط: لو الملف ما لقى السعر

    if payment_method == "deposit":
        if total_amount is not None:
            deposit_amount, remaining_amount = cl.split_deposit_amount(total_amount)
            text = messages.deposit_instructions_split(
                total_amount, deposit_amount, remaining_amount, service_label, account_number, account_name,
                fee=cl.shamcash_fee(deposit_amount) if is_shamcash else None,
            )
        else:
            amount_text = last_quote_text or "المبلغ يلي تأكدلك ياه قبل شوي"
            text = messages.deposit_instructions(
                amount_text, service_label, account_number, account_name, fee_note=is_shamcash
            )
    else:  # prepaid
        amount_text = last_quote_text or "المبلغ يلي تأكدلك ياه قبل شوي"
        if is_shamcash and total_amount is not None:
            text = messages.prepaid_instructions(
                amount_text, service_label, account_number, account_name,
                base_amount=total_amount, fee=cl.shamcash_fee(total_amount),
            )
        else:
            text = messages.prepaid_instructions(
                amount_text, service_label, account_number, account_name, fee_note=is_shamcash
            )

    # رقم الحساب بيطلع بخط "كود": الزبون بيضغط عليه وبينسخو بضغطة وحدة
    await context.bot.send_message(
        chat_id, messages.html_with_copyable(text, account_number), parse_mode=ParseMode.HTML
    )
    if is_shamcash:
        await _send_shamcash_qr(context, chat_id)
    _schedule_idle_reminder(context, chat_id)


async def _send_shamcash_qr(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    """بيبعت صورة باركود شام كاش بعد تعليمات الدفع. لو الصورة ناقصة/فشل الإرسال ما بنوقف الطلب."""
    try:
        with open(config.SHAMCASH_QR_PATH, "rb") as qr_file:
            await context.bot.send_photo(chat_id, qr_file, caption=messages.SHAMCASH_QR_CAPTION)
    except (OSError, BadRequest, Forbidden) as exc:
        logging.getLogger(__name__).warning("تعذر إرسال باركود شام كاش: %s", exc)


# ---------------------------------------------------------------------------
# استقبال صورة إشعار التحويل (الدفع المسبق)
# ---------------------------------------------------------------------------

async def on_payment_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_data = context.user_data
    if user_data.get("state") != "awaiting_payment_photo":
        return
    photo = update.message.photo[-1]
    user_data["payment_photo_file_id"] = photo.file_id
    await _finalize_order(update, context, payment_proof=True)


# ---------------------------------------------------------------------------
# معالج النصوص العام: العدد، اسم/عنوان/هاتف الدفع عند الاستلام
# ---------------------------------------------------------------------------

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_data = context.user_data
    state = user_data.get("state")
    text = update.message.text or ""
    chat_id = update.effective_chat.id

    if state == "awaiting_count":
        count = cl.parse_count(text)
        if count is None:
            await context.bot.send_message(chat_id, messages.INVALID_COUNT_MESSAGE)
            return
        unit_name = user_data["unit_name"]
        await _finalize_add_to_cart(update, context, unit_name, False, count)
        _schedule_idle_reminder(context, chat_id)

    elif state == "awaiting_name":
        user_data["customer_name"] = text.strip()
        user_data["state"] = "awaiting_address"
        await context.bot.send_message(chat_id, messages.COD_ASK_ADDRESS)
        _schedule_idle_reminder(context, chat_id)

    elif state == "awaiting_address":
        user_data["customer_address"] = text.strip()
        user_data["state"] = "awaiting_phone"
        await context.bot.send_message(chat_id, messages.COD_ASK_PHONE)
        _schedule_idle_reminder(context, chat_id)

    elif state == "awaiting_phone":
        user_data["customer_phone"] = text.strip()
        if user_data.get("payment_method") == "deposit":
            # دفع رعبون: بعد معلومات التوصيل، منحتاج منو يختار وسيلة التحويل (شام
            # كاش أو سيريتل كاش) — التفاصيل والمبلغ بالضبط بيصيرو بعد هالاختيار
            # (شوف cb_cash_service)، وبعدها صورة إثبات التحويل قبل ما نأكد الطلب.
            user_data["state"] = "awaiting_payment_photo"
            await context.bot.send_message(
                chat_id, messages.CHOOSE_CASH_SERVICE_PROMPT, reply_markup=kb.build_cash_service_keyboard()
            )
            _schedule_idle_reminder(context, chat_id)
        else:
            await _finalize_order(update, context, payment_proof=False)

    elif state == "awaiting_payment_photo":
        await context.bot.send_message(chat_id, messages.INVALID_PAYMENT_PROOF)

    # غير هيك، ما في حالة نشطة — البوت ما بيرد (الزبون شغّال بالأزرار عادةً)


# ---------------------------------------------------------------------------
# إتمام الطلب — إشعار التاجر + رسالة تثبيت للزبون + تسجيل الطلب
# ---------------------------------------------------------------------------

def _payment_split_for(user_data: dict, chat_id: int, payment_method: str) -> tuple:
    """
    بترجع (total_amount, paid_amount, remaining_amount) اعتماداً على آخر سعر أكدو
    التاجر (last_quote) وطريقة الدفع. أي قيمة بترجع None لو ما قدرنا نفهم رقم واضح
    من رد التاجر — هيك الرسائل بتتجاهل سطر المبلغ بهدوء بدل ما تطلع رقم غلط.
    """
    last_quote_text = storage.get_last_quote(config.QUOTES_PATH, chat_id)
    total_amount = cl.extract_amount(last_quote_text) if last_quote_text else None
    if total_amount is None:
        total_amount = user_data.get("quote_total")
    if total_amount is None:
        return None, None, None
    if payment_method == "prepaid":
        return total_amount, total_amount, 0
    if payment_method == "deposit":
        paid, remaining = cl.split_deposit_amount(total_amount)
        return total_amount, paid, remaining
    # cod
    return total_amount, 0, total_amount


def _shamcash_fee_for(user_data: dict, payment_method: str, paid_amount) -> Optional[int]:
    """ضريبة شام كاش (1٪) على المبلغ المحوّل (الكل بالدفع المسبق، الرعبون بدفع رعبون). None إذا مو شام كاش."""
    if user_data.get("cash_service") != "shamcash":
        return None
    if payment_method not in ("prepaid", "deposit") or not paid_amount:
        return None
    return cl.shamcash_fee(paid_amount)


async def _finalize_order(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_proof: bool) -> None:
    chat_id = update.effective_chat.id
    user_data = context.user_data
    cart_text = cl.format_cart_text(user_data.get("cart", []))
    payment_method = user_data.get("payment_method")
    _, paid_amount, remaining_amount = _payment_split_for(user_data, chat_id, payment_method)
    fee = _shamcash_fee_for(user_data, payment_method, paid_amount)

    await context.bot.send_message(
        chat_id,
        messages.order_confirmation(
            cart_text,
            payment_method=payment_method,
            paid_amount=paid_amount,
            remaining_amount=remaining_amount,
            fee=fee,
        ),
    )

    user = update.effective_user
    customer_label = _customer_label(user)

    if payment_method == "prepaid":
        phone = messages.NOT_APPLICABLE
        address = messages.NOT_APPLICABLE
        payment_label = messages.PAYMENT_LABEL_PREPAID
    elif payment_method == "deposit":
        phone = user_data.get("customer_phone") or messages.NOT_APPLICABLE
        address = user_data.get("customer_address") or messages.NOT_APPLICABLE
        payment_label = messages.PAYMENT_LABEL_DEPOSIT
    else:
        phone = user_data.get("customer_phone") or messages.NOT_APPLICABLE
        address = user_data.get("customer_address") or messages.NOT_APPLICABLE
        payment_label = messages.PAYMENT_LABEL_COD

    admin_text = messages.admin_final_order_notice(
        customer_label=customer_label,
        phone=phone,
        address=address,
        cart_text=cart_text,
        payment_method_label=payment_label,
        has_payment_proof=payment_proof,
        timestamp=_now_str(),
        payment_method=payment_method,
        paid_amount=paid_amount,
        remaining_amount=remaining_amount,
        fee=fee,
    )

    admin_chat_id = config.get_admin_chat_id()
    if payment_proof and user_data.get("payment_photo_file_id"):
        await context.bot.send_photo(admin_chat_id, photo=user_data["payment_photo_file_id"], caption=admin_text)
    else:
        await context.bot.send_message(admin_chat_id, admin_text)

    storage.append_order_log(
        config.ORDERS_LOG_PATH,
        {
            "timestamp": _now_str(),
            "customer_chat_id": chat_id,
            "customer_label": customer_label,
            "cart": user_data.get("cart", []),
            "payment_method": payment_method,
            "customer_name": user_data.get("customer_name"),
            "customer_address": user_data.get("customer_address"),
            "customer_phone": user_data.get("customer_phone"),
        },
    )

    _reset_cart_fields(user_data)
    _cancel_idle_reminder(context, chat_id)
