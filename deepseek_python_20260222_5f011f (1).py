#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Telegram Bot для поддержки клиентов
С возможностью добавления администраторов и управления обращениями
"""

import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
    ContextTypes
)
from config import BOT_TOKEN, MASTER_ADMIN_ID, SERVICE_NAME, WELCOME_MESSAGE, ADMIN_NOTIFICATION
from database import Database

# Настройка подробного логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler (диалогов)
TOPIC, MESSAGE, WAITING_FOR_ADMIN_ID = range(3)

class SupportBot:
    """
    Основной класс бота поддержки
    """
    
    def __init__(self):
        """Инициализация бота и подключение к БД"""
        self.db = Database()
        self.user_topics = {}  # Временное хранение выбранных тем пользователей
        self.temp_data = {}     # Временное хранение других данных
        logger.info("Бот поддержки инициализирован")
    
    # ==================== ОСНОВНЫЕ КОМАНДЫ ====================
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработчик команды /start
        Показывает разные меню для обычных пользователей и администраторов
        """
        user = update.effective_user
        logger.info(f"Пользователь {user.id} ({user.full_name}) запустил бота")
        
        # Проверяем, является ли пользователь администратором
        if self.db.is_admin(user.id):
            await self.show_admin_panel(update, context)
        else:
            # Показываем обычное меню для пользователей
            await self.show_user_menu(update, context)
    
    async def show_user_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает главное меню для обычных пользователей"""
        keyboard = [
            [InlineKeyboardButton("📝 Создать обращение", callback_data="new_ticket")],
            [InlineKeyboardButton("📋 Мои обращения", callback_data="my_tickets")],
            [InlineKeyboardButton("❓ Часто задаваемые вопросы", callback_data="faq")],
            [InlineKeyboardButton("📞 Связаться с оператором", callback_data="contact_operator")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        welcome_text = WELCOME_MESSAGE.format(service_name=SERVICE_NAME)
        
        if update.message:
            await update.message.reply_text(welcome_text, reply_markup=reply_markup)
        elif update.callback_query:
            await update.callback_query.message.edit_text(
                welcome_text, 
                reply_markup=reply_markup
            )
    
    async def show_admin_panel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает панель администратора"""
        keyboard = [
            [InlineKeyboardButton("📋 Открытые обращения", callback_data="admin_tickets")],
            [InlineKeyboardButton("👥 Управление админами", callback_data="admin_manage")],
            [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton("⚙️ Настройки", callback_data="admin_settings")],
            [InlineKeyboardButton("◀️ Выйти в пользовательское меню", callback_data="switch_to_user")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        admin_text = f"""
🔧 **Панель администратора**
Сервис: {SERVICE_NAME}

Ваш ID: {update.effective_user.id}
Статус: {'Главный администратор' if update.effective_user.id == MASTER_ADMIN_ID else 'Администратор'}

Выберите действие:
        """
        
        if update.message:
            await update.message.reply_text(
                admin_text, 
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        elif update.callback_query:
            await update.callback_query.message.edit_text(
                admin_text, 
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
    
    # ==================== ОБРАБОТКА КНОПОК ====================
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Главный обработчик всех нажатий на инлайн-кнопки
        """
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        data = query.data
        
        logger.info(f"Пользователь {user_id} нажал кнопку: {data}")
        
        # === ОБЫЧНЫЕ ПОЛЬЗОВАТЕЛЬСКИЕ КНОПКИ ===
        if data == "new_ticket":
            await self.show_topic_selection(query, context)
        
        elif data == "my_tickets":
            await self.show_user_tickets(query, context)
        
        elif data == "faq":
            await self.show_faq(query, context)
        
        elif data == "contact_operator":
            await self.contact_operator(query, context)
        
        elif data == "back_to_main":
            await self.show_user_menu(update, context)
        
        # === КНОПКИ ВЫБОРА ТЕМ ===
        elif data.startswith("topic_"):
            await self.process_topic_selection(query, context, data)
        
        # === АДМИНСКИЕ КНОПКИ ===
        elif data == "admin_tickets":
            await self.show_admin_tickets(query, context)
        
        elif data == "admin_manage":
            await self.show_admin_management(query, context)
        
        elif data == "admin_stats":
            await self.show_admin_stats(query, context)
        
        elif data == "admin_settings":
            await self.show_admin_settings(query, context)
        
        elif data == "switch_to_user":
            await self.show_user_menu(update, context)
        
        elif data.startswith("close_ticket_"):
            await self.close_ticket(query, context, data)
        
        elif data.startswith("assign_ticket_"):
            await self.assign_ticket(query, context, data)
        
        elif data == "add_admin":
            await self.start_add_admin(query, context)
        
        elif data == "confirm_add_admin":
            await self.confirm_add_admin(query, context)
        
        elif data == "cancel_add_admin":
            await self.cancel_add_admin(query, context)
    
    # ==================== ФУНКЦИИ ДЛЯ ПОЛЬЗОВАТЕЛЕЙ ====================
    
    async def show_topic_selection(self, query, context):
        """Показывает меню выбора темы обращения"""
        keyboard = [
            [InlineKeyboardButton("❓ Вопрос по сервису", callback_data="topic_question")],
            [InlineKeyboardButton("⚠️ Проблема/Ошибка", callback_data="topic_problem")],
            [InlineKeyboardButton("💡 Предложение/Идея", callback_data="topic_suggestion")],
            [InlineKeyboardButton("🤝 Сотрудничество", callback_data="topic_partnership")],
            [InlineKeyboardButton("💰 Оплата/Финансы", callback_data="topic_payment")],
            [InlineKeyboardButton("📝 Другое", callback_data="topic_other")],
            [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.message.edit_text(
            "📝 **Выберите тему обращения**\n\n"
            "Пожалуйста, выберите наиболее подходящую категорию, "
            "чтобы мы могли быстрее обработать ваш запрос:",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    async def process_topic_selection(self, query, context, data):
        """Обрабатывает выбор темы и запрашивает текст сообщения"""
        user_id = query.from_user.id
        
        # Соответствие callback_data и текстовых тем
        topics_map = {
            "topic_question": "❓ Вопрос по сервису",
            "topic_problem": "⚠️ Проблема/Ошибка",
            "topic_suggestion": "💡 Предложение/Идея",
            "topic_partnership": "🤝 Сотрудничество",
            "topic_payment": "💰 Оплата/Финансы",
            "topic_other": "📝 Другое"
        }
        
        selected_topic = topics_map.get(data, "📝 Другое")
        self.user_topics[user_id] = selected_topic
        
        await query.message.edit_text(
            f"Вы выбрали тему: **{selected_topic}**\n\n"
            "✍️ **Опишите вашу проблему или вопрос**\n\n"
            "Пожалуйста, напишите подробное сообщение. Чем больше деталей вы укажете, "
            "тем быстрее мы сможем вам помочь.\n\n"
            "_Для отмены отправьте /cancel_",
            parse_mode='Markdown'
        )
        
        # Переходим в состояние ожидания сообщения
        return MESSAGE
    
    async def show_user_tickets(self, query, context):
        """Показывает историю обращений пользователя"""
        user_id = query.from_user.id
        tickets = self.db.get_user_tickets(user_id)
        
        if not tickets:
            await query.message.edit_text(
                "📭 **У вас пока нет обращений**\n\n"
                "Создайте новое обращение, и оно появится здесь.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📝 Создать обращение", callback_data="new_ticket"),
                    InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")
                ]]),
                parse_mode='Markdown'
            )
            return
        
        text = "📋 **Ваши обращения:**\n\n"
        
        for ticket in tickets[:10]:  # Показываем последние 10
            ticket_id, topic, message, status, created_at = ticket
            status_emoji = "✅" if status == "closed" else "🟡"
            date_str = created_at.strftime("%d.%m.%Y %H:%M")
            
            text += f"{status_emoji} **#{ticket_id}** | {date_str}\n"
            text += f"📌 Тема: {topic}\n"
            text += f"💬 {message[:100]}{'...' if len(message) > 100 else ''}\n"
            text += "─────────────\n"
        
        text += "\n_Для просмотра деталей обратитесь к оператору_"
        
        keyboard = [
            [InlineKeyboardButton("📝 Новое обращение", callback_data="new_ticket")],
            [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
        ]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_faq(self, query, context):
        """Показывает часто задаваемые вопросы"""
        faq_text = f"""
❓ **Часто задаваемые вопросы о {SERVICE_NAME}**

**1. Как начать пользоваться сервисом?**
   Просто отправьте команду /start и следуйте инструкциям.

**2. Сколько стоит использование?**
   Базовая версия бесплатна. Премиум-функции оплачиваются отдельно.

**3. Как связаться с поддержкой?**
   Создайте обращение через меню или напишите напрямую.

**4. Как быстро отвечают?**
   Обычно в течение 1-2 часов в рабочее время.

**5. Где найти документацию?**
   Документация доступна на нашем сайте.
        """
        
        keyboard = [
            [InlineKeyboardButton("📝 Создать обращение", callback_data="new_ticket")],
            [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
        ]
        
        await query.message.edit_text(
            faq_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def contact_operator(self, query, context):
        """Связь с оператором"""
        text = """
📞 **Связь с оператором**

Вы можете:
1️⃣ Создать обращение - мы ответим в ближайшее время
2️⃣ Написать напрямую - @username_оператора (если онлайн)

Наши операторы работают:
Пн-Пт: 9:00 - 21:00
Сб-Вс: 10:00 - 18:00
        """
        
        keyboard = [
            [InlineKeyboardButton("📝 Создать обращение", callback_data="new_ticket")],
            [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
        ]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    # ==================== ФУНКЦИИ ДЛЯ АДМИНИСТРАТОРОВ ====================
    
    async def show_admin_tickets(self, query, context):
        """Показывает открытые обращения администраторам"""
        tickets = self.db.get_open_tickets()
        
        if not tickets:
            await query.message.edit_text(
                "✅ **Нет открытых обращений**\n\n"
                "Все запросы обработаны.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")
                ]]),
                parse_mode='Markdown'
            )
            return
        
        text = f"📋 **Открытые обращения ({len(tickets)})**\n\n"
        
        for ticket in tickets[:10]:
            ticket_id, user_id, username, full_name, topic, message, created_at = ticket
            user_display = full_name or username or str(user_id)
            date_str = created_at.strftime("%d.%m %H:%M")
            
            text += f"🆔 **#{ticket_id}** | {date_str}\n"
            text += f"👤 {user_display}\n"
            text += f"📌 {topic}\n"
            text += f"💬 {message[:100]}{'...' if len(message) > 100 else ''}\n"
            
            # Добавляем кнопки для каждого тикета
            keyboard = [
                [
                    InlineKeyboardButton("✅ Закрыть", callback_data=f"close_ticket_{ticket_id}"),
                    InlineKeyboardButton("📝 Ответить", callback_data=f"reply_ticket_{ticket_id}")
                ]
            ]
            text += "\n"
        
        keyboard = [[InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")]]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_admin_management(self, query, context):
        """Управление администраторами"""
        if query.from_user.id != MASTER_ADMIN_ID:
            await query.message.edit_text(
                "❌ **Доступ запрещен**\n\n"
                "Только главный администратор может управлять админами.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")
                ]]),
                parse_mode='Markdown'
            )
            return
        
        admins = self.db.get_all_admins()
        
        text = "👥 **Управление администраторами**\n\n"
        text += f"Главный администратор: `{MASTER_ADMIN_ID}`\n\n"
        
        if admins:
            text += "**Список администраторов:**\n"
            for admin_id, username, full_name in admins:
                if admin_id != MASTER_ADMIN_ID:
                    text += f"• {full_name or username} (`{admin_id}`)\n"
        else:
            text += "Нет других администраторов\n"
        
        text += "\n**Команды:**\n"
        text += "• `/add_admin USER_ID` - добавить админа\n"
        text += "• `/remove_admin USER_ID` - удалить админа\n"
        
        keyboard = [
            [InlineKeyboardButton("➕ Добавить админа", callback_data="add_admin")],
            [InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")]
        ]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_admin_stats(self, query, context):
        """Показывает статистику работы поддержки"""
        stats = self.db.get_statistics()
        
        text = f"""
📊 **Статистика поддержки {SERVICE_NAME}**

📝 **Обращения:**
• Всего: {stats.get('total_tickets', 0)}
• Открыто: {stats.get('open_tickets', 0)}
• Закрыто: {stats.get('closed_tickets', 0)}

👥 **Администраторы:**
• Всего: {stats.get('total_admins', 0)}

⏱ **Среднее время ответа:** 
• В разработке...

📈 **За последние 7 дней:**
• В разработке...
        """
        
        keyboard = [[InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")]]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def show_admin_settings(self, query, context):
        """Настройки для администраторов"""
        text = f"""
⚙️ **Настройки бота**

Сервис: {SERVICE_NAME}
Главный админ: {MASTER_ADMIN_ID}

**Доступные настройки:**
• Приветственное сообщение
• Время работы поддержки
• Автоответы на частые вопросы
• Уведомления
        """
        
        keyboard = [
            [InlineKeyboardButton("◀️ Назад в админку", callback_data="back_to_admin")]
        ]
        
        await query.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    
    async def close_ticket(self, query, context, data):
        """Закрытие обращения"""
        ticket_id = int(data.replace("close_ticket_", ""))
        admin_id = query.from_user.id
        
        if self.db.close_ticket(ticket_id, admin_id):
            await query.message.edit_text(
                f"✅ **Обращение #{ticket_id} закрыто**",
                parse_mode='Markdown'
            )
            # Обновляем список тикетов
            await self.show_admin_tickets(query, context)
        else:
            await query.message.edit_text(
                f"❌ **Ошибка при закрытии обращения #{ticket_id}**",
                parse_mode='Markdown'
            )
    
    async def assign_ticket(self, query, context, data):
        """Назначение обращения на администратора"""
        ticket_id = int(data.replace("assign_ticket_", ""))
        admin_id = query.from_user.id
        
        # Здесь логика назначения
        await query.message.edit_text(
            f"✅ **Обращение #{ticket_id} назначено на вас**",
            parse_mode='Markdown'
        )
    
    async def start_add_admin(self, query, context):
        """Начинает процесс добавления администратора"""
        await query.message.edit_text(
            "👤 **Добавление администратора**\n\n"
            "Введите Telegram ID пользователя, которого хотите сделать администратором:\n\n"
            "_Чтобы узнать ID, пользователь может написать боту @userinfobot_",
            parse_mode='Markdown'
        )
        return WAITING_FOR_ADMIN_ID
    
    async def confirm_add_admin(self, query, context):
        """Подтверждает добавление администратора"""
        # Здесь логика подтверждения
        pass
    
    async def cancel_add_admin(self, query, context):
        """Отменяет добавление администратора"""
        await query.message.edit_text(
            "❌ **Добавление администратора отменено**",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="admin_manage")
            ]]),
            parse_mode='Markdown'
        )
    
    # ==================== ОБРАБОТКА СООБЩЕНИЙ ====================
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработчик текстовых сообщений от пользователей
        """
        user = update.effective_user
        text = update.message.text
        
        logger.info(f"Получено сообщение от {user.id}: {text[:50]}...")
        
        # Проверяем, находится ли пользователь в процессе создания обращения
        if user.id in self.user_topics:
            await self.create_new_ticket(update, context, user, text)
        
        # Проверяем команды администраторов
        elif text.startswith('/answer'):
            await self.handle_admin_answer(update, context, user, text)
        
        elif text.startswith('/add_admin') and user.id == MASTER_ADMIN_ID:
            await self.handle_add_admin(update, context, user, text)
        
        elif text.startswith('/remove_admin') and user.id == MASTER_ADMIN_ID:
            await self.handle_remove_admin(update, context, user, text)
        
        elif text.startswith('/stats') and self.db.is_admin(user.id):
            await self.handle_stats_command(update, context)
        
        elif text == '/cancel':
            await self.handle_cancel(update, context)
        
        else:
            # Если сообщение не распознано
            await update.message.reply_text(
                "❓ Я не понимаю эту команду.\n"
                "Используйте /start для начала работы."
            )
    
    async def create_new_ticket(self, update, context, user, message_text):
        """Создает новое обращение в поддержку"""
        topic = self.user_topics.pop(user.id)
        
        ticket_id = self.db.create_ticket(
            user.id,
            user.username,
            user.full_name,
            topic,
            message_text
        )
        
        if ticket_id:
            await update.message.reply_text(
                f"✅ **Обращение #{ticket_id} создано!**\n\n"
                f"Тема: {topic}\n"
                f"Сообщение: {message_text[:100]}{'...' if len(message_text) > 100 else ''}\n\n"
                "Мы ответим вам в ближайшее время. "
                "Вы можете создать еще одно обращение через меню.",
                parse_mode='Markdown'
            )
            
            # Уведомляем всех администраторов
            await self.notify_admins(update, context, user, topic, message_text, ticket_id)
            
            logger.info(f"Создано обращение #{ticket_id} от пользователя {user.id}")
        else:
            await update.message.reply_text(
                "❌ Произошла ошибка при создании обращения.\n"
                "Пожалуйста, попробуйте позже или свяжитесь с поддержкой напрямую."
            )
    
    async def handle_admin_answer(self, update, context, admin, command_text):
        """Обрабатывает ответ администратора пользователю"""
        # Формат: /answer USER_ID Текст ответа
        parts = command_text.split(' ', 2)
        
        if len(parts) < 3:
            await update.message.reply_text(
                "❌ **Неверный формат команды**\n\n"
                "Используйте: `/answer USER_ID Текст ответа`\n"
                "Пример: `/answer 123456789 Здравствуйте, чем мы можем помочь?`",
                parse_mode='Markdown'
            )
            return
        
        try:
            user_id = int(parts[1])
            answer_text = parts[2]
            
            # Проверяем, существует ли пользователь
            try:
                # Отправляем ответ пользователю
                await context.bot.send_message(
                    chat_id=user_id,
                    text=f"✉️ **Ответ от поддержки**\n\n{answer_text}\n\n"
                         "_Если у вас остались вопросы, создайте новое обращение_",
                    parse_mode='Markdown'
                )
                
                # Сохраняем ответ в БД
                # Здесь нужно найти открытый тикет этого пользователя
                # и сохранить ответ
                
                await update.message.reply_text(
                    f"✅ **Ответ отправлен** пользователю {user_id}"
                )
                
                logger.info(f"Администратор {admin.id} ответил пользователю {user_id}")
                
            except Exception as e:
                await update.message.reply_text(
                    f"❌ **Ошибка отправки**\n\n"
                    f"Не удалось отправить сообщение пользователю {user_id}.\n"
                    f"Возможно, пользователь заблокировал бота или никогда не начинал диалог.\n\n"
                    f"Ошибка: {e}"
                )
                
        except ValueError:
            await update.message.reply_text(
                "❌ **Ошибка**\n\n"
                "ID пользователя должен быть числом.\n"
                "Пример: `/answer 123456789 Текст ответа`"
            )
    
    async def handle_add_admin(self, update, context, admin, command_text):
        """Добавляет нового администратора"""
        parts = command_text.split()
        
        if len(parts) != 2:
            await update.message.reply_text(
                "❌ **Неверный формат команды**\n\n"
                "Используйте: `/add_admin USER_ID`\n"
                "Пример: `/add_admin 123456789`"
            )
            return
        
        try:
            new_admin_id = int(parts[1])
            
            # Получаем информацию о пользователе
            try:
                chat = await context.bot.get_chat(new_admin_id)
                
                # Добавляем в БД
                if self.db.add_admin(
                    new_admin_id,
                    chat.username,
                    chat.full_name,
                    admin.id
                ):
                    await update.message.reply_text(
                        f"✅ **Администратор добавлен**\n\n"
                        f"ID: `{new_admin_id}`\n"
                        f"Имя: {chat.full_name}\n"
                        f"Username: @{chat.username if chat.username else 'не указан'}"
                    )
                    
                    # Отправляем уведомление новому администратору
                    try:
                        await context.bot.send_message(
                            chat_id=new_admin_id,
                            text=f"🎉 **Поздравляем!**\n\n"
                                 f"Вы были назначены администратором бота поддержки **{SERVICE_NAME}**.\n\n"
                                 f"Теперь вам доступна панель администратора. Отправьте /start для начала работы.",
                            parse_mode='Markdown'
                        )
                    except:
                        pass
                    
                else:
                    await update.message.reply_text(
                        f"❌ Ошибка при добавлении администратора {new_admin_id}"
                    )
                
            except Exception as e:
                await update.message.reply_text(
                    f"❌ **Ошибка**\n\n"
                    f"Не удалось найти пользователя с ID {new_admin_id}.\n"
                    f"Убедитесь, что пользователь запускал бота хотя бы раз.\n\n"
                    f"Ошибка: {e}"
                )
                
        except ValueError:
            await update.message.reply_text(
                "❌ **Ошибка**\n\n"
                "ID пользователя должен быть числом."
            )
    
    async def handle_remove_admin(self, update, context, admin, command_text):
        """Удаляет администратора"""
        parts = command_text.split()
        
        if len(parts) != 2:
            await update.message.reply_text(
                "❌ **Неверный формат команды**\n\n"
                "Используйте: `/remove_admin USER_ID`\n"
                "Пример: `/remove_admin 123456789`"
            )
            return
        
        try:
            admin_id = int(parts[1])
            
            if admin_id == MASTER_ADMIN_ID:
                await update.message.reply_text(
                    "❌ **Ошибка**\n\n"
                    "Нельзя удалить главного администратора."
                )
                return
            
            if self.db.remove_admin(admin_id):
                await update.message.reply_text(
                    f"✅ **Администратор {admin_id} удален**"
                )
                
                # Уведомляем удаленного администратора
                try:
                    await context.bot.send_message(
                        chat_id=admin_id,
                        text=f"ℹ️ Ваши права администратора в боте **{SERVICE_NAME}** были отозваны.",
                        parse_mode='Markdown'
                    )
                except:
                    pass
                
            else:
                await update.message.reply_text(
                    f"❌ Ошибка при удалении администратора {admin_id}"
                )
                
        except ValueError:
            await update.message.reply_text(
                "❌ **Ошибка**\n\n"
                "ID пользователя должен быть числом."
            )
    
    async def handle_stats_command(self, update, context):
        """Обрабатывает команду /stats"""
        stats = self.db.get_statistics()
        
        text = f"""
📊 **Статистика поддержки {SERVICE_NAME}**

📝 **Всего обращений:** {stats.get('total_tickets', 0)}
   • Открыто: {stats.get('open_tickets', 0)}
   • Закрыто: {stats.get('closed_tickets', 0)}

👥 **Администраторов:** {stats.get('total_admins', 0)}

📈 **Эффективность:**
   • Процент закрытых: {self.calculate_closed_percentage(stats)}%
        """
        
        await update.message.reply_text(text, parse_mode='Markdown')
    
    def calculate_closed_percentage(self, stats):
        """Вычисляет процент закрытых обращений"""
        total = stats.get('total_tickets', 0)
        closed = stats.get('closed_tickets', 0)
        
        if total == 0:
            return 0
        
        return round((closed / total) * 100, 1)
    
    async def handle_cancel(self, update, context):
        """Отменяет текущее действие"""
        user_id = update.effective_user.id
        
        if user_id in self.user_topics:
            del self.user_topics[user_id]
            await update.message.reply_text(
                "❌ **Создание обращения отменено**\n\n"
                "Вы можете начать заново через меню.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📝 Создать обращение", callback_data="new_ticket")
                ]]),
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                "Нет активных действий для отмены."
            )
    
    # ==================== УВЕДОМЛЕНИЯ ====================
    
    async def notify_admins(self, update, context, user, topic, message, ticket_id):
        """
        Уведомляет всех администраторов о новом обращении
        """
        admins = self.db.get_all_admins()
        
        notification = ADMIN_NOTIFICATION.format(
            user_name=user.full_name or user.username or str(user.id),
            user_id=user.id,
            topic=topic,
            message=message[:200] + "..." if len(message) > 200 else message
        )
        
        keyboard = [
            [
                InlineKeyboardButton(
                    "✉️ Ответить", 
                    url=f"https://t.me/{context.bot.username}?start=answer_{user.id}"
                ),
                InlineKeyboardButton(
                    "✅ Закрыть", 
                    callback_data=f"close_ticket_{ticket_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    "📋 Все обращения", 
                    callback_data="admin_tickets"
                )
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Уведомляем всех администраторов
        for admin_id, username, full_name in admins:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=notification,
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
                logger.info(f"Уведомление отправлено админу {admin_id}")
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление админу {admin_id}: {e}")
        
        # Отправляем webhook в ваш сервис (если настроено)
        await self.send_webhook_notification(user, topic, message, ticket_id)
    
    async def send_webhook_notification(self, user, topic, message, ticket_id):
        """
        Отправляет уведомление на внешний сервис через webhook
        (для интеграции с CRM или другими системами)
        """
        # Здесь можно добавить отправку HTTP-запроса на ваш сервер
        # Например, используя библиотеку requests
        pass
    
    # ==================== ЗАПУСК БОТА ====================
    
    def run(self):
        """Запускает бота"""
        try:
            # Создаем приложение
            application = Application.builder().token(BOT_TOKEN).build()
            
            # Добавляем обработчики команд
            application.add_handler(CommandHandler("start", self.start))
            application.add_handler(CommandHandler("help", self.start))
            application.add_handler(CommandHandler("cancel", self.handle_cancel))
            
            # Добавляем обработчик callback-кнопок
            application.add_handler(CallbackQueryHandler(self.button_callback))
            
            # Добавляем обработчик текстовых сообщений
            application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
            
            # Добавляем главного администратора при запуске (если его еще нет)
            if not self.db.is_admin(MASTER_ADMIN_ID):
                self.db.add_admin(
                    MASTER_ADMIN_ID,
                    "master_admin",
                    "Master Admin",
                    MASTER_ADMIN_ID
                )
                logger.info(f"Главный администратор {MASTER_ADMIN_ID} добавлен в БД")
            
            # Запускаем бота
            logger.info(f"🚀 Бот {SERVICE_NAME} запущен и готов к работе!")
            print(f"🚀 Бот {SERVICE_NAME} запущен! Нажмите Ctrl+C для остановки.")
            
            application.run_polling()
            
        except Exception as e:
            logger.error(f"Критическая ошибка при запуске бота: {e}")
            print(f"❌ Ошибка запуска: {e}")

# ==================== ТОЧКА ВХОДА ====================

if __name__ == '__main__':
    # Создаем и запускаем бота
    bot = SupportBot()
    bot.run()