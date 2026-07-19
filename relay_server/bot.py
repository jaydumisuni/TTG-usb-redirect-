"""
relay_server/bot.py
─────────────────────────────────────────────────────────────────────
TechGuyTool Telegram Bot

Runs as a background thread inside server.py.
Started automatically when TELEGRAM_BOT_TOKEN env var is set.

Public commands:
  /start    — welcome + beta/pricing info
  /register — activate account (free during beta; payment required after)
  /status   — check own plan + hours remaining
  /pay      — get payment link (Binance Pay or PayPal)

Admin commands (@jaydumisuni only):
  /stats    — live sessions, registered users, active users
  /users    — full user list
  /activate <user_id> <hours> — manually grant hours to any user
"""
import datetime
import json
import os

USERS_FILE    = "users.json"
BETA_CUTOFF   = datetime.date(2025, 7, 30)
PAYMENT_HOURS = int(os.environ.get("PAYMENT_HOURS",        "5"))
PRICE_USDT    = os.environ.get("PAYMENT_AMOUNT_USDT",      "1")
PRICE_USD     = os.environ.get("PAYMENT_AMOUNT_USD",       "1")
PRODUCT_NAME  = os.environ.get("PRODUCT_NAME",             "TechGuyTool")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_beta() -> bool:
    return datetime.date.today() <= BETA_CUTOFF


def _load_users() -> dict:
    try:
        with open(USERS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_users(users: dict):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def _is_admin(update, admin_username: str) -> bool:
    return (update.effective_user.username or "").lower() == admin_username.lower()


def _beta_footer() -> str:
    if _is_beta():
        days = (BETA_CUTOFF - datetime.date.today()).days
        return f"\n\n🟢 Beta FREE until July 30, 2025 ({days} days left)"
    return f"\n\n⚡ {PRICE_USDT} USDT or ${PRICE_USD} = {PAYMENT_HOURS} hours  |  use /pay"


# ── Public handlers ───────────────────────────────────────────────────────────

async def cmd_start(update, ctx):
    name = update.effective_user.first_name or "Technician"
    await update.message.reply_text(
        f"👋 Welcome to {PRODUCT_NAME}, {name}!\n\n"
        f"Commands:\n"
        f"  /register — activate your account\n"
        f"  /status   — check your plan\n"
        f"  /pay      — buy access (post-beta)"
        f"{_beta_footer()}"
    )


async def cmd_register(update, ctx):
    uid   = str(update.effective_user.id)
    name  = update.effective_user.first_name or "Technician"
    uname = update.effective_user.username or ""
    users = _load_users()

    if uid in users and users[uid].get("active"):
        u = users[uid]
        await update.message.reply_text(
            f"Already active!\n\n"
            f"Plan:  {u.get('plan', 'beta')}\n"
            f"Hours: {u.get('hours_remaining', '∞ (beta)')}"
            f"{_beta_footer()}"
        )
        return

    if _is_beta():
        users[uid] = {
            "name":       name,
            "username":   uname,
            "active":     True,
            "plan":       "beta",
            "registered": str(datetime.date.today()),
        }
        _save_users(users)
        await update.message.reply_text(
            f"✅ Activated! Welcome, {name}.\n\n"
            f"You have full access until July 30, 2025.\n\n"
            f"After beta:\n"
            f"  {PRICE_USDT} USDT or ${PRICE_USD} → {PAYMENT_HOURS} hours\n"
            f"  Use /pay when ready."
            f"{_beta_footer()}"
        )
    else:
        # Register but inactive — direct to /pay
        if uid not in users:
            users[uid] = {
                "name":       name,
                "username":   uname,
                "active":     False,
                "plan":       "none",
                "registered": str(datetime.date.today()),
            }
            _save_users(users)
        await update.message.reply_text(
            f"Registered, {name}. Beta has ended.\n\n"
            f"Use /pay to activate:\n"
            f"  {PRICE_USDT} USDT or ${PRICE_USD} → {PAYMENT_HOURS} hours\n\n"
            f"Activated instantly on payment."
        )


async def cmd_status(update, ctx):
    uid   = str(update.effective_user.id)
    users = _load_users()

    if uid not in users:
        await update.message.reply_text(
            "Not registered.\nUse /register to activate."
        )
        return

    u      = users[uid]
    active = u.get("active", False)
    plan   = u.get("plan", "none")
    hours  = u.get("hours_remaining", "∞ (beta)" if plan == "beta" else 0)
    reg    = u.get("registered", "?")

    await update.message.reply_text(
        f"👤 {u.get('name', 'Technician')}\n"
        f"Plan:   {plan}\n"
        f"Active: {'Yes ✅' if active else 'No ❌'}\n"
        f"Hours:  {hours}\n"
        f"Joined: {reg}"
        f"{_beta_footer()}"
    )


async def cmd_pay(update, ctx):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    beta_note = " (not needed yet — beta is still active)" if _is_beta() else ""
    keyboard  = [
        [InlineKeyboardButton(
            f"USDT — Binance Pay (link)    {PRICE_USDT} USDT",
            callback_data="pay_binance_link"
        )],
        [InlineKeyboardButton(
            f"USDT — Binance Pay (QR code) {PRICE_USDT} USDT",
            callback_data="pay_binance_qr"
        )],
        [InlineKeyboardButton(
            f"Card / PayPal                ${PRICE_USD}",
            callback_data="pay_paypal"
        )],
    ]
    await update.message.reply_text(
        f"💳 Buy {PRODUCT_NAME} access{beta_note}\n\n"
        f"{PRICE_USDT} USDT  or  ${PRICE_USD}  →  {PAYMENT_HOURS} hours\n\n"
        f"Payment is detected automatically.\n"
        f"You'll be activated the moment it confirms.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def pay_callback(update, ctx):
    query  = update.callback_query
    await query.answer()
    uid    = str(query.from_user.id)
    choice = query.data

    try:
        from payments import binance_create_order, paypal_create_order
    except ImportError as exc:
        await query.edit_message_text(f"Payment module error: {exc}")
        return

    if choice in ("pay_binance_link", "pay_binance_qr"):
        try:
            order = binance_create_order(uid)
            if choice == "pay_binance_link":
                await query.edit_message_text(
                    f"Pay {PRICE_USDT} USDT via Binance:\n\n"
                    f"{order['checkout_url']}\n\n"
                    f"✅ Activated automatically on payment."
                )
            else:
                await query.edit_message_text(
                    f"Scan to pay {PRICE_USDT} USDT:\n\n"
                    f"{order['qr_code_url']}\n\n"
                    f"✅ Activated automatically on payment."
                )
        except Exception as exc:
            await query.edit_message_text(
                f"Binance error: {exc}\n\nTry PayPal instead."
            )

    elif choice == "pay_paypal":
        try:
            order = paypal_create_order(uid)
            await query.edit_message_text(
                f"Pay ${PRICE_USD} via PayPal / card:\n\n"
                f"{order['checkout_url']}\n\n"
                f"✅ Activated automatically on payment."
            )
        except Exception as exc:
            await query.edit_message_text(
                f"PayPal error: {exc}\n\nTry Binance instead."
            )


# ── Admin handlers ────────────────────────────────────────────────────────────

async def cmd_stats(update, ctx):
    admin_username = ctx.bot_data.get("admin_username", "jaydumisuni")
    if not _is_admin(update, admin_username):
        await update.message.reply_text("⛔ Admin only.")
        return

    get_stats_fn = ctx.bot_data.get("get_stats_fn")
    s            = get_stats_fn() if get_stats_fn else {}

    live    = s.get("active_codes", 0)
    sessions= s.get("sessions", [])
    total   = s.get("total_users", 0)
    active  = s.get("active_users", 0)
    beta    = "🟢 ACTIVE" if s.get("beta_active", True) else "🔴 ENDED"

    sess_lines = "\n".join(
        f"  • {sess.get('label','—')}  [{sess.get('code','')}]"
        for sess in sessions
    ) or "  (none)"

    await update.message.reply_text(
        f"📊 {PRODUCT_NAME} STATS\n"
        f"{'─' * 30}\n"
        f"Beta:          {beta}\n"
        f"Cutoff:        July 30, 2025\n\n"
        f"Registered:    {total} technicians\n"
        f"Active:        {active} technicians\n\n"
        f"Live sessions: {live}\n"
        f"{sess_lines}"
    )


async def cmd_users(update, ctx):
    admin_username = ctx.bot_data.get("admin_username", "jaydumisuni")
    if not _is_admin(update, admin_username):
        await update.message.reply_text("⛔ Admin only.")
        return

    users = _load_users()
    if not users:
        await update.message.reply_text("No users registered yet.")
        return

    lines = []
    for uid, u in users.items():
        tag    = f"@{u['username']}" if u.get("username") else u.get("name", uid)
        plan   = u.get("plan", "?")
        hours  = u.get("hours_remaining", "∞" if plan == "beta" else 0)
        active = "✅" if u.get("active") else "❌"
        reg    = u.get("registered", "?")
        lines.append(f"{active} {tag} — {plan} — {hours}h — {reg}")

    text = f"👥 USERS ({len(users)}):\n\n" + "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n…(truncated)"
    await update.message.reply_text(text)


async def cmd_activate(update, ctx):
    """Admin: /activate <user_id> <hours>  — manually grant hours."""
    admin_username = ctx.bot_data.get("admin_username", "jaydumisuni")
    if not _is_admin(update, admin_username):
        await update.message.reply_text("⛔ Admin only.")
        return

    args = ctx.args
    if not args or len(args) < 2:
        await update.message.reply_text("Usage: /activate <user_id> <hours>")
        return

    uid   = args[0].strip()
    try:
        hours = int(args[1])
    except ValueError:
        await update.message.reply_text("Hours must be a number.")
        return

    users = _load_users()
    if uid not in users:
        users[uid] = {"name": uid, "username": "", "registered": str(datetime.date.today())}
    users[uid]["active"]          = True
    users[uid]["plan"]            = "paid"
    users[uid]["hours_remaining"] = users[uid].get("hours_remaining", 0) + hours
    _save_users(users)

    await update.message.reply_text(
        f"✅ Granted {hours}h to user {uid}.\n"
        f"Total hours: {users[uid]['hours_remaining']}"
    )


# ── Entry point ───────────────────────────────────────────────────────────────

def start_bot(token: str, admin_username: str = "jaydumisuni", get_stats_fn=None):
    """
    Start the bot — blocking. Run in a daemon thread.
    get_stats_fn: callable → dict (provided by server.py)
    """
    import asyncio
    from telegram.ext import (
        Application, CommandHandler, CallbackQueryHandler
    )

    async def _run():
        tg_app = Application.builder().token(token).build()
        tg_app.bot_data["admin_username"] = admin_username
        tg_app.bot_data["get_stats_fn"]   = get_stats_fn

        tg_app.add_handler(CommandHandler("start",    cmd_start))
        tg_app.add_handler(CommandHandler("register", cmd_register))
        tg_app.add_handler(CommandHandler("status",   cmd_status))
        tg_app.add_handler(CommandHandler("pay",      cmd_pay))
        tg_app.add_handler(CommandHandler("stats",    cmd_stats))
        tg_app.add_handler(CommandHandler("users",    cmd_users))
        tg_app.add_handler(CommandHandler("activate", cmd_activate))
        tg_app.add_handler(CallbackQueryHandler(pay_callback, pattern="^pay_"))

        print(f"[bot] Running — admin: @{admin_username}")
        await tg_app.run_polling(drop_pending_updates=True)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        print(f"[bot] Stopped: {exc}")
    finally:
        loop.close()
