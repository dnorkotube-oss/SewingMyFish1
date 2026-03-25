import sqlite3
from flask import Flask, request, jsonify, abort

app = Flask(__name__)
DATABASE = 'smf.ktv'

def get_db():
    """Создаёт соединение с SQLite и настраивает возврат строк как словари."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Инициализирует таблицы, если их ещё нет."""
    db = get_db()
    cursor = db.cursor()
    # Таблица для списка сообщений (до 200 записей)
    # cursor.execute('''
    #     DROP TABLE IF EXISTS messages
    # ''')

    # cursor.execute('''
    #         DROP TABLE IF EXISTS senders
    #     ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            text TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS senders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT UNIQUE NOT NULL
        )
    ''')

    db.commit()
    db.close()

# Инициализация базы данных при старте приложения
with app.app_context():
    init_db()

@app.route('/dontsleep', methods=['GET'])
def dontsleep():
    """не спи"""
    return "ok"

@app.route('/writeme', methods=['POST'])
def writeme():
    """
    Принимает JSON с полем 'text'
    Добавляет запись в таблицу messages
    """
    data = request.get_json() if request.is_json else {}
    if not data or 'text' not in data:
        abort(400, description="Отсутствует параметр 'text'")

    if not data or 'id' not in data:
        abort(400, description="Отсутствует параметр 'id'")

    if not data or 'sender' not in data:
        abort(400, description="Отсутствует параметр 'sender'")

    text = data['text']
    _id = data['id']
    sender = data['sender']

    db = get_db()
    db.row_factory = sqlite3.Row
    cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM senders where sender = ?", (sender, ))
    count = cursor.fetchone()['cnt']
    if count < 1:
        abort(400, description=f"Нет такого пользователя {sender}")

    cursor.execute("SELECT id FROM senders WHERE sender = ?", (sender,))
    sender_id = cursor.fetchone()['id']

    cursor.execute("SELECT COUNT(*) as cnt FROM messages")
    count = cursor.fetchone()['cnt']

    if count > 200:
        cursor.execute("SELECT MAX(id) as mx FROM messages")
        mx = cursor.fetchone()['mx']
        cursor.execute("DELETE FROM messages WHERE id < ?", (mx-200,))

    cursor.execute("INSERT INTO messages (sender_id, text) VALUES (?, ?)", (sender_id, text,))
    db.commit()
    try:
        cursor.execute("""
            SELECT m.id, m.text, s.sender 
            FROM messages m 
            JOIN senders s ON m.sender_id = s.id 
            WHERE m.id > ? 
            ORDER BY m.id
        """, (_id,))
        rows = cursor.fetchall()
    finally:
        db.close()

    messages = [{"id": row["id"], "text": row["text"], "sender": row["sender"]} for row in rows]
    return jsonify(messages)

@app.route('/createsender', methods=['POST'])
def createsender():
    """
    Принимает JSON с полем 'text'
    Добавляет запись в таблицу senders
    """
    data = request.get_json() if request.is_json else {}
    if not data or 'text' not in data:
        abort(400, description="Отсутствует параметр 'text'")

    text = data['text']
    print(text)

    db = get_db()
    db.row_factory = sqlite3.Row  # чтобы можно было обращаться по имени колонки
    try:
        cursor = db.cursor()
        # Проверяем существование
        cursor.execute("SELECT COUNT(*) as cnt FROM senders WHERE sender = ?", (text,))
        count = cursor.fetchone()['cnt']
        if count > 0:
            abort(400, description=f"Пользователь '{text}' уже существует")

        cursor.execute("INSERT INTO senders (sender) VALUES (?)", (text,))
        db.commit()
    except sqlite3.IntegrityError:
        # Если UNIQUE constraint нарушен (гонка), обрабатываем
        abort(400, description=f"Пользователь '{text}' уже существует")
    finally:
        db.close()

    return jsonify({"result": "ok"})


@app.route('/getlist', methods=['POST'])
def getlist():
    data = request.get_json() if request.is_json else {}
    if not data or 'id' not in data:
        abort(400, description="Отсутствует параметр 'id'")

    try:
        _id = int(data['id'])
    except ValueError:
        abort(400, description="Параметр 'id' должен быть числом")

    db = get_db()
    db.row_factory = sqlite3.Row
    try:
        cursor = db.cursor()
        cursor.execute("""
            SELECT m.id, m.text, s.sender 
            FROM messages m 
            JOIN senders s ON m.sender_id = s.id 
            WHERE m.id > ? 
            ORDER BY m.id
        """, (_id,))
        rows = cursor.fetchall()
    finally:
        db.close()

    messages = [{"id": row["id"], "text": row["text"], "sender": row["sender"]} for row in rows]
    return jsonify(messages)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
