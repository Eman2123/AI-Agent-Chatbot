import sqlite3, uuid
from datetime import datetime

DB_PATH = "eagleon.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         TEXT PRIMARY KEY,
            first_name TEXT NOT NULL,
            last_name  TEXT NOT NULL,
            email      TEXT UNIQUE NOT NULL,
            username   TEXT UNIQUE NOT NULL,
            password   TEXT NOT NULL,
            plan       TEXT DEFAULT 'free',
            avatar     TEXT,
            created_at TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id         TEXT PRIMARY KEY,
            title      TEXT NOT NULL,
            agent      TEXT DEFAULT 'general',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role       TEXT NOT NULL,
            content    TEXT NOT NULL,
            timestamp  TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS custom_agents (
            id           TEXT PRIMARY KEY,
            name         TEXT NOT NULL,
            instructions TEXT,
            tone         TEXT DEFAULT 'professional',
            focus        TEXT DEFAULT 'general',
            created_at   TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()
    print("✅ Database initialized: eagleon.db")

# ── USERS ──────────────────────────────────────────

def create_user(first_name, last_name, email, username, password):
    user_id = str(uuid.uuid4())
    conn = get_conn()
    conn.execute("""
        INSERT INTO users (id, first_name, last_name, email, username, password, plan, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'free', ?)
    """, (user_id, first_name, last_name, email, username, password, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return user_id

def get_user_by_email(email):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_user_by_username(username):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_user_by_id(user_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

# ── SESSIONS ───────────────────────────────────────

def save_session(session_id, title, agent="general"):
    conn = get_conn()
    now = datetime.now().isoformat()
    conn.execute("""
        INSERT OR IGNORE INTO sessions (id, title, agent, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, title, agent, now, now))
    conn.commit()
    conn.close()

def get_sessions():
    conn = get_conn()
    rows = conn.execute("""
        SELECT s.id, s.title, s.agent, s.created_at,
               COUNT(m.id) as msg_count
        FROM sessions s
        LEFT JOIN messages m ON m.session_id = s.id
        GROUP BY s.id
        ORDER BY s.updated_at DESC
        LIMIT 50
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_session(session_id):
    conn = get_conn()
    conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()

# ── MESSAGES ───────────────────────────────────────

def save_message(session_id, role, content):
    conn = get_conn()
    now = datetime.now().isoformat()
    # Auto-create session if missing
    conn.execute("""
        INSERT OR IGNORE INTO sessions (id, title, agent, created_at, updated_at)
        VALUES (?, 'Conversation', 'general', ?, ?)
    """, (session_id, now, now))
    conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
    conn.execute("""
        INSERT INTO messages (session_id, role, content, timestamp)
        VALUES (?, ?, ?, ?)
    """, (session_id, role, content, now))
    conn.commit()
    conn.close()

def get_history(session_id):
    conn = get_conn()
    rows = conn.execute("""
        SELECT role, content, timestamp FROM messages
        WHERE session_id = ? ORDER BY id ASC LIMIT 100
    """, (session_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]