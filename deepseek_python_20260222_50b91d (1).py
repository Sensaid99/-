import sqlite3
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_name='support_bot.db'):
        """
        Инициализация подключения к базе данных
        :param db_name: имя файла базы данных
        """
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self.connect()
        self.create_tables()
    
    def connect(self):
        """Установка соединения с базой данных"""
        try:
            self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
            self.cursor = self.conn.cursor()
            logger.info(f"Подключение к БД {self.db_name} установлено")
        except Exception as e:
            logger.error(f"Ошибка подключения к БД: {e}")
            raise
    
    def create_tables(self):
        """Создание всех необходимых таблиц"""
        try:
            # Таблица администраторов
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS admins (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    added_by INTEGER,
                    added_date TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')
            
            # Таблица обращений (тикетов)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    full_name TEXT,
                    topic TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT DEFAULT 'open',
                    created_at TIMESTAMP,
                    assigned_to INTEGER,
                    closed_at TIMESTAMP,
                    closed_by INTEGER,
                    FOREIGN KEY (assigned_to) REFERENCES admins (user_id),
                    FOREIGN KEY (closed_by) REFERENCES admins (user_id)
                )
            ''')
            
            # Таблица ответов на обращения
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS replies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL,
                    admin_id INTEGER NOT NULL,
                    admin_name TEXT,
                    message TEXT NOT NULL,
                    created_at TIMESTAMP,
                    FOREIGN KEY (ticket_id) REFERENCES tickets (id),
                    FOREIGN KEY (admin_id) REFERENCES admins (user_id)
                )
            ''')
            
            self.conn.commit()
            logger.info("Таблицы успешно созданы или уже существуют")
            
        except Exception as e:
            logger.error(f"Ошибка создания таблиц: {e}")
            raise
    
    # === Методы для работы с администраторами ===
    
    def add_admin(self, user_id, username, full_name, added_by):
        """
        Добавление нового администратора
        :param user_id: Telegram ID пользователя
        :param username: Telegram username
        :param full_name: Полное имя
        :param added_by: ID администратора, который добавил
        """
        try:
            self.cursor.execute('''
                INSERT OR REPLACE INTO admins 
                (user_id, username, full_name, added_by, added_date, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, username, full_name, added_by, datetime.now(), True))
            self.conn.commit()
            logger.info(f"Администратор {user_id} успешно добавлен")
            return True
        except Exception as e:
            logger.error(f"Ошибка добавления администратора: {e}")
            return False
    
    def remove_admin(self, user_id):
        """
        Удаление администратора (деактивация)
        :param user_id: Telegram ID администратора
        """
        try:
            self.cursor.execute('''
                UPDATE admins SET is_active = 0 WHERE user_id = ?
            ''', (user_id,))
            self.conn.commit()
            logger.info(f"Администратор {user_id} деактивирован")
            return True
        except Exception as e:
            logger.error(f"Ошибка удаления администратора: {e}")
            return False
    
    def is_admin(self, user_id):
        """
        Проверка, является ли пользователь активным администратором
        :param user_id: Telegram ID пользователя
        :return: True если администратор, иначе False
        """
        try:
            self.cursor.execute('''
                SELECT is_active FROM admins WHERE user_id = ?
            ''', (user_id,))
            result = self.cursor.fetchone()
            return result and result[0] == 1
        except Exception as e:
            logger.error(f"Ошибка проверки администратора: {e}")
            return False
    
    def get_all_admins(self):
        """
        Получение списка всех активных администраторов
        :return: Список кортежей (user_id, username, full_name)
        """
        try:
            self.cursor.execute('''
                SELECT user_id, username, full_name 
                FROM admins 
                WHERE is_active = 1
            ''')
            return self.cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка получения списка администраторов: {e}")
            return []
    
    # === Методы для работы с обращениями ===
    
    def create_ticket(self, user_id, username, full_name, topic, message):
        """
        Создание нового обращения
        :param user_id: ID пользователя
        :param username: Username пользователя
        :param full_name: Полное имя
        :param topic: Тема обращения
        :param message: Текст обращения
        :return: ID созданного тикета
        """
        try:
            self.cursor.execute('''
                INSERT INTO tickets 
                (user_id, username, full_name, topic, message, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, full_name, topic, message, 'open', datetime.now()))
            self.conn.commit()
            ticket_id = self.cursor.lastrowid
            logger.info(f"Создан новый тикет #{ticket_id} от пользователя {user_id}")
            return ticket_id
        except Exception as e:
            logger.error(f"Ошибка создания тикета: {e}")
            return None
    
    def close_ticket(self, ticket_id, closed_by):
        """
        Закрытие обращения
        :param ticket_id: ID тикета
        :param closed_by: ID администратора, закрывшего тикет
        """
        try:
            self.cursor.execute('''
                UPDATE tickets 
                SET status = 'closed', closed_at = ?, closed_by = ?
                WHERE id = ?
            ''', (datetime.now(), closed_by, ticket_id))
            self.conn.commit()
            logger.info(f"Тикет #{ticket_id} закрыт администратором {closed_by}")
            return True
        except Exception as e:
            logger.error(f"Ошибка закрытия тикета: {e}")
            return False
    
    def get_open_tickets(self):
        """
        Получение всех открытых обращений
        :return: Список открытых тикетов
        """
        try:
            self.cursor.execute('''
                SELECT id, user_id, username, full_name, topic, message, created_at 
                FROM tickets 
                WHERE status = 'open'
                ORDER BY created_at DESC
            ''')
            return self.cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка получения открытых тикетов: {e}")
            return []
    
    def get_user_tickets(self, user_id):
        """
        Получение всех обращений пользователя
        :param user_id: ID пользователя
        :return: Список тикетов пользователя
        """
        try:
            self.cursor.execute('''
                SELECT id, topic, message, status, created_at 
                FROM tickets 
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (user_id,))
            return self.cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка получения тикетов пользователя: {e}")
            return []
    
    # === Методы для работы с ответами ===
    
    def add_reply(self, ticket_id, admin_id, admin_name, message):
        """
        Добавление ответа на обращение
        :param ticket_id: ID тикета
        :param admin_id: ID администратора
        :param admin_name: Имя администратора
        :param message: Текст ответа
        """
        try:
            self.cursor.execute('''
                INSERT INTO replies (ticket_id, admin_id, admin_name, message, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (ticket_id, admin_id, admin_name, message, datetime.now()))
            self.conn.commit()
            logger.info(f"Добавлен ответ на тикет #{ticket_id} от администратора {admin_id}")
            return True
        except Exception as e:
            logger.error(f"Ошибка добавления ответа: {e}")
            return False
    
    def get_ticket_replies(self, ticket_id):
        """
        Получение всех ответов на обращение
        :param ticket_id: ID тикета
        :return: Список ответов
        """
        try:
            self.cursor.execute('''
                SELECT admin_name, message, created_at 
                FROM replies 
                WHERE ticket_id = ?
                ORDER BY created_at ASC
            ''', (ticket_id,))
            return self.cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка получения ответов: {e}")
            return []
    
    # === Статистика ===
    
    def get_statistics(self):
        """
        Получение общей статистики
        :return: Словарь со статистикой
        """
        try:
            stats = {}
            
            # Общее количество тикетов
            self.cursor.execute('SELECT COUNT(*) FROM tickets')
            stats['total_tickets'] = self.cursor.fetchone()[0]
            
            # Открытые тикеты
            self.cursor.execute('SELECT COUNT(*) FROM tickets WHERE status = "open"')
            stats['open_tickets'] = self.cursor.fetchone()[0]
            
            # Закрытые тикеты
            self.cursor.execute('SELECT COUNT(*) FROM tickets WHERE status = "closed"')
            stats['closed_tickets'] = self.cursor.fetchone()[0]
            
            # Количество администраторов
            self.cursor.execute('SELECT COUNT(*) FROM admins WHERE is_active = 1')
            stats['total_admins'] = self.cursor.fetchone()[0]
            
            return stats
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def __del__(self):
        """Закрытие соединения при удалении объекта"""
        if self.conn:
            self.conn.close()
            logger.info("Соединение с БД закрыто")