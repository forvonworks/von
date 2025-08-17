import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
import os
import sqlite3
from datetime import datetime

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# States for the signup conversation
FULLNAME, AGE, PHONE, ENGLISH_LEVEL, JOIN_CHANNEL, CONFIRM = range(6)

# Channel ID
CHANNEL_ID = "@youth_center_chartak"

# Get the directory where the script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command and show buttons for commands."""
    keyboard = [
        [InlineKeyboardButton("Sign Up", callback_data="signup")],
        [InlineKeyboardButton("Feedback", callback_data="feedback")],
        [InlineKeyboardButton("Weekly Schedule", callback_data="weeklyschedule")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Welcome to the Youth Center Bot! Please choose an option:", reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle button presses."""
    query = update.callback_query
    await query.answer()
    
    if query.data == "signup":
        await query.message.reply_text("Please enter your full name:")
        return FULLNAME
    elif query.data == "feedback":
        return await feedback(update, context)
    elif query.data == "weeklyschedule":
        return await weeklyschedule(update, context)
    elif query.data == "done":
        return await check_membership(update, context)
    elif query.data == "confirm":
        return await confirm_signup(update, context)
    elif query.data in ["A2", "B1", "B2", "C1"]:
        context.user_data["english_level"] = query.data
        keyboard = [[InlineKeyboardButton("Done", callback_data="done")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text(
            f"Please join our Telegram channel to complete the signup process: {CHANNEL_ID}\n"
            "Once joined, press the 'Done' button.",
            reply_markup=reply_markup
        )
        return JOIN_CHANNEL

async def fullname(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Store full name and ask for age."""
    context.user_data["fullname"] = update.message.text
    await update.message.reply_text("Please enter your age:")
    return AGE

async def age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Store age and ask for phone number."""
    try:
        context.user_data["age"] = int(update.message.text)
        await update.message.reply_text("Please enter your phone number:")
        return PHONE
    except ValueError:
        await update.message.reply_text("Please enter a valid age (numeric):")
        return AGE

async def phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Store phone number and ask for English level with buttons."""
    context.user_data["phone"] = update.message.text
    keyboard = [
        [InlineKeyboardButton("A2", callback_data="A2"), InlineKeyboardButton("B1", callback_data="B1")],
        [InlineKeyboardButton("B2", callback_data="B2"), InlineKeyboardButton("C1", callback_data="C1")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Please select your English level:", reply_markup=reply_markup)
    return ENGLISH_LEVEL

async def check_membership(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Check if user has joined the channel."""
    query = update.callback_query
    user_id = query.from_user.id
    try:
        chat_member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
        if chat_member.status in ["member", "administrator", "creator"]:
            # Show summary and confirm button
            summary = (
                f"Full Name: {context.user_data['fullname']}\n"
                f"Age: {context.user_data['age']}\n"
                f"Phone: {context.user_data['phone']}\n"
                f"English Level: {context.user_data['english_level']}"
            )
            keyboard = [[InlineKeyboardButton("Confirm", callback_data="confirm")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.message.reply_text(f"Please confirm your details:\n{summary}", reply_markup=reply_markup)
            return CONFIRM
        else:
            await query.message.reply_text(
                f"You haven't joined {CHANNEL_ID} yet. Please join the channel and press 'Done' again."
            )
            return JOIN_CHANNEL
    except Exception as e:
        logger.error(f"Error checking membership: {e}")
        await query.message.reply_text("An error occurred. Please try again later.")
        return JOIN_CHANNEL

async def confirm_signup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Confirm signup, save to database and text file, and provide next steps."""
    query = update.callback_query
    user_id = query.from_user.id
    try:
        logger.info(f"Attempting to save user data for user_id: {user_id}")
        # Connect to SQLite database in the script directory
        db_path = os.path.join(SCRIPT_DIR, "users.db")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Insert user data into the database
        cursor.execute("""
            INSERT OR REPLACE INTO users (user_id, fullname, age, phone, english_level, signup_date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            context.user_data["fullname"],
            context.user_data["age"],
            context.user_data["phone"],
            context.user_data["english_level"],
            datetime.now().isoformat()
        ))
        
        # Commit the database transaction
        conn.commit()
        logger.info(f"User data saved successfully to database for user_id: {user_id}")
        conn.close()
        
        # Save user data to text file
        users_txt_path = os.path.join(SCRIPT_DIR, "users.txt")
        user_data = (
            f"User ID: {user_id}\n"
            f"Full Name: {context.user_data['fullname']}\n"
            f"Age: {context.user_data['age']}\n"
            f"Phone: {context.user_data['phone']}\n"
            f"English Level: {context.user_data['english_level']}\n"
            f"Signup Date: {datetime.now().isoformat()}\n"
            f"{'-' * 30}\n"
        )
        with open(users_txt_path, "a") as f:
            f.write(user_data)
        logger.info(f"User data saved successfully to text file for user_id: {user_id}")
        
        await query.message.reply_text(
            "You have been signed up successfully. Press /weeklyschedule to find out about our upcoming sessions."
        )
        # Clear user data
        context.user_data.clear()
        return ConversationHandler.END
    except Exception as e:
        logger.error(f"Error saving user data: {e}")
        await query.message.reply_text("An error occurred while saving your data. Please try again later.")
        return ConversationHandler.END

async def feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle feedback prompt from callback query."""
    query = update.callback_query
    await query.message.reply_text("Enter your ideas and suggestions about our sessions:")
    context.user_data["awaiting_feedback"] = True

async def save_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Save feedback to a file in the script directory."""
    if context.user_data.get("awaiting_feedback"):
        feedback_text = update.message.text
        feedback_path = os.path.join(SCRIPT_DIR, "feedback.txt")
        with open(feedback_path, "a") as f:
            f.write(f"User {update.message.from_user.id}: {feedback_text}\n")
        await update.message.reply_text("Thank you for your feedback!")
        context.user_data["awaiting_feedback"] = False

async def weeklyschedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the weekly schedule image from the script directory."""
    query = update.callback_query
    schedule_image = os.path.join(SCRIPT_DIR, "schedule.jpg")
    if os.path.exists(schedule_image):
        with open(schedule_image, "rb") as photo:
            await query.message.reply_photo(photo=photo, caption="Here is this week's schedule!")
    else:
        await query.message.reply_text("Schedule image not found. Please try again later.")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel the signup process."""
    await update.message.reply_text("Signup cancelled. You can start again with /start.")
    context.user_data.clear()
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log errors."""
    logger.error(f"Update {update} caused error {context.error}")

def main() -> None:
    """Run the bot."""
    # Initialize SQLite database in the script directory
    db_path = os.path.join(SCRIPT_DIR, "users.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            fullname TEXT NOT NULL,
            age INTEGER NOT NULL,
            phone TEXT NOT NULL,
            english_level TEXT NOT NULL,
            signup_date TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    # Start the application
    application = Application.builder().token("7483755848:AAHh5NwlbOm83J2yy1b789GhGOaKVEmYQH4").build()  # Replace with your token

    print("Bot is running...")

    # Conversation handler for signup
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_callback, pattern="^signup$")],
        states={
            FULLNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, fullname)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, age)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, phone)],
            ENGLISH_LEVEL: [CallbackQueryHandler(button_callback, pattern="^(A2|B1|B2|C1)$")],
            JOIN_CHANNEL: [CallbackQueryHandler(button_callback, pattern="^done$")],
            CONFIRM: [CallbackQueryHandler(button_callback, pattern="^confirm$")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(button_callback, pattern="^(feedback|weeklyschedule)$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, save_feedback))
    application.add_error_handler(error_handler)

    # Start the bot
    application.run_polling()

if __name__ == "__main__":
    main()
