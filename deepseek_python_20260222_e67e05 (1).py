import os
from dotenv import load_dotenv

load_dotenv()

# Токен бота (получить у @BotFather)
BOT_TOKEN = os.getenv('BOT_TOKEN')

# ID главного администратора (кто может добавлять других админов)
# Узнать свой ID можно у бота @userinfobot
MASTER_ADMIN_ID = int(os.getenv('MASTER_ADMIN_ID', '0'))

# Название вашего сервиса
SERVICE_NAME = os.getenv('SERVICE_NAME', 'Мой Сервис')

# Приветственное сообщение для пользователей
WELCOME_MESSAGE = """
Добро пожаловать в поддержку {service_name}! 🎯

Здесь вы можете:
✅ Задать вопрос о работе сервиса
✅ Сообщить о проблеме
✅ Предложить сотрудничество
✅ Оставить отзыв

Выберите нужный пункт в меню ниже:
"""

# Шаблон уведомления для администраторов
ADMIN_NOTIFICATION = """
🔔 Новое обращение в поддержку!

👤 Пользователь: {user_name}
🆔 ID: {user_id}
📌 Тема: {topic}
💬 Сообщение: {message}

Для ответа используйте команду:
/answer {user_id} Ваш ответ
"""