"""
Eagleon AI Agent Platform — FIXED app.py
=========================================
Fixes:
  1. IMAGE_KEYWORDS — "generate a" removed (caused everything to be image)
  2. Smarter image detection — requires visual/image words
  3. search_agent context fix
  4. session_id properly passed
"""

from flask import (Flask, request, jsonify, render_template,
                   session, redirect, url_for, flash)
from flask_cors import CORS
import sqlite3, os, uuid, re, hashlib
from datetime import datetime, timedelta
from functools import wraps
from dotenv import load_dotenv

from agents.llm_agent    import chat_with_agent
from agents.image_agent  import generate_image
from agents.search_agent import web_search
from agents.code_agent   import execute_code
from agents.video_agent  import search_youtube
from utils.db import (
    init_db, save_message, get_history,
    save_session, get_sessions, delete_session,
    create_user, get_user_by_email, get_user_by_username
)

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "eagleon-secret-key-2025")
app.permanent_session_lifetime = timedelta(days=30)
CORS(app)

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
init_db()


# ══════════════════════════════════════════════════════════
# AUTH
# ══════════════════════════════════════════════════════════

def hash_pw(pw):
    return hashlib.sha256(f"{app.secret_key}{pw}".encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to continue.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ══════════════════════════════════════════════════════════
# PAGE ROUTES
# ══════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/landing")
def landing():
    return render_template("landing.html")

@app.route("/chat")
def chat():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw    = request.form.get("password", "")
        rem   = request.form.get("remember")
        if not email or not pw:
            flash("Please fill in all fields.", "error")
            return render_template("login_page.html")
        user = get_user_by_email(email)
        if not user or user["password"] != hash_pw(pw):
            flash("Invalid email or password.", "error")
            return render_template("login_page.html")
        session.permanent = bool(rem)
        session["user_id"]   = user["id"]
        session["username"]  = user["username"]
        session["full_name"] = f"{user['first_name']} {user['last_name']}"
        session["email"]     = user["email"]
        session["plan"]      = user.get("plan", "free")
        return redirect(url_for("index"))
    return render_template("login_page.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("index"))
    if request.method == "POST":
        first = request.form.get("first_name", "").strip()
        last  = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        uname = request.form.get("username", "").strip()
        pw    = request.form.get("password", "")
        cpw   = request.form.get("confirm_password", "")
        if not all([first, last, email, uname, pw]):
            flash("Please fill in all fields.", "error")
            return render_template("signup.html")
        if pw != cpw:
            flash("Passwords do not match.", "error")
            return render_template("signup.html")
        if len(pw) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("signup.html")
        if not re.match(r"^[a-zA-Z0-9_]+$", uname):
            flash("Username: letters, numbers, underscores only.", "error")
            return render_template("signup.html")
        if get_user_by_email(email):
            flash("Email already exists.", "error")
            return render_template("signup.html")
        if get_user_by_username(uname):
            flash("Username already taken.", "error")
            return render_template("signup.html")
        user_id = create_user(first, last, email, uname, hash_pw(pw))
        session.permanent = True
        session["user_id"]   = user_id
        session["username"]  = uname
        session["full_name"] = f"{first} {last}"
        session["email"]     = email
        session["plan"]      = "free"
        return redirect(url_for("index"))
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


# ══════════════════════════════════════════════════════════
# API — /api/me
# ══════════════════════════════════════════════════════════

@app.route("/api/me")
def me():
    if "user_id" not in session:
        # Guest mode — return default user instead of 401
        return jsonify({
            "user_id"  : "guest",
            "username" : "User",
            "full_name": "User",
            "email"    : "",
            "plan"     : "free",
        })
    return jsonify({
        "user_id"  : session["user_id"],
        "username" : session.get("username", "User"),
        "full_name": session.get("full_name", "User"),
        "email"    : session.get("email", ""),
        "plan"     : session.get("plan", "free"),
    })


# ══════════════════════════════════════════════════════════
# API — /api/chat   ← MAIN FIX IS HERE
# ══════════════════════════════════════════════════════════

# ── FIX #1: Precise image keywords ────────────────────────
# REMOVED "generate a", "create a", "create a photo" — too broad!
# These caused "generate a poem" or "create a report" to trigger image gen.
IMAGE_KEYWORDS = [
    # Very specific image phrases
    "generate image",
    "generate an image",
    "create image",
    "create an image",
    "generate a picture",
    "create a picture",
    "make an image",
    "make a picture",
    "show me a picture",
    "draw a ",          # note trailing space — avoids "draw attention"
    "draw an ",
    "draw me",
    # Noun-first patterns — must be followed by something
    "image of ",
    "picture of ",
    "photo of ",
    "illustration of",
    "illustrate ",
    "generate photo",
    "create photo",
    "ai image",
    "ai art",
]

# ── FIX #2: Precise search keywords ───────────────────────
SEARCH_KEYWORDS = [
    "search for",
    "search the web",
    "look up",
    "find information",
    "find out",
    "latest news",
    "current news",
    "what is happening",
    "current events",
    "news about",
    "recent news",
    "today's news",
    "web search",
]

# ── FIX #3: Code execution keywords ───────────────────────
CODE_EXEC_KEYWORDS = [
    "run code",
    "execute code",
    "run this code",
    "execute this",
    "python code",
    "javascript code",
    "run python",
    "run javascript",
]


def _is_image_request(msg_lower: str) -> bool:
    """
    Smart image detection — keyword must actually refer to image creation.
    Avoids false positives like 'generate a story', 'create a plan'.
    """
    for kw in IMAGE_KEYWORDS:
        if kw in msg_lower:
            return True
    return False


def _is_search_request(msg_lower: str) -> bool:
    for kw in SEARCH_KEYWORDS:
        if kw in msg_lower:
            return True
    return False


# ── FIX #4: Video keywords ────────────────────────────────
YOUTUBE_KEYWORDS = [
    "youtube", "find video", "search video",
    "watch video", "show video", "search youtube",
]

def _is_code_request(msg_lower: str) -> bool:
    for kw in CODE_EXEC_KEYWORDS:
        if kw in msg_lower:
            return True
    return False

def _is_youtube_request(msg_lower: str) -> bool:
    for kw in YOUTUBE_KEYWORDS:
        if kw in msg_lower:
            return True
    return False


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data       = request.json or {}
    message    = data.get("message", "").strip()
    agent_type = data.get("agent", "general")
    session_id = data.get("session_id") or str(uuid.uuid4())
    history    = data.get("history", [])
    img_model  = data.get("img_model", "flux")  # Pollinations model choice

    if not message:
        return jsonify({"error": "Message is empty"}), 400

    save_message(session_id, "user", message)
    msg_lower = message.lower().strip()
    result    = {}

    # ── IMAGE ─────────────────────────────────────────────
    # ── YOUTUBE ───────────────────────────────────────────
    if _is_youtube_request(msg_lower):
        try:
            from agents.video_agent import _clean_query
            query = _clean_query(message, ["youtube", "search youtube for", "search youtube",
                                           "find video", "search video", "watch video",
                                           "show video", "find", "search", "show me"])
            result = search_youtube(query)
        except Exception as e:
            result = {"type": "text", "text": f"YouTube search error: {str(e)}"}

    # ── IMAGE ─────────────────────────────────────────────
    elif _is_image_request(msg_lower):
        try:
            img_result = generate_image(message, model=img_model)

            if isinstance(img_result, dict):
                img_url  = img_result.get("url", "")
                img_text = img_result.get("text", "Here is your generated image!")
            else:
                img_url  = str(img_result)
                img_text = "Here is your generated image!"

            if img_url:
                result = {"type": "image", "url": img_url, "text": img_text}
            else:
                result = {
                    "type": "text",
                    "text": "❌ Image generation failed. Please try again with a different description."
                }

        except Exception as e:
            print(f"[api_chat] Image error: {e}")
            result = {"type": "text", "text": f"❌ Image error: {str(e)}"}

    # ── SEARCH ────────────────────────────────────────────
    elif _is_search_request(msg_lower):
        try:
            search_results = web_search(message)
            reply = chat_with_agent(
                message=message,
                agent=agent_type,
                history=history,
                context=f"Web search results:\n{search_results}"
            )
            result = {"type": "search", "text": reply, "sources": search_results}
        except Exception as e:
            print(f"[api_chat] Search error: {e}")
            result = {"type": "text", "text": f"Search failed: {str(e)}"}

    # ── CODE EXECUTION ────────────────────────────────────
    elif _is_code_request(msg_lower):
        try:
            reply    = chat_with_agent(message=message, agent=agent_type, history=history)
            code_blk = extract_code(reply)
            exec_out = execute_code(code_blk) if code_blk else None
            result   = {"type": "code", "text": reply, "execution": exec_out}
        except Exception as e:
            print(f"[api_chat] Code error: {e}")
            result = {"type": "text", "text": f"Code error: {str(e)}"}

    # ── GENERAL CHAT ──────────────────────────────────────
    else:
        try:
            reply  = chat_with_agent(message=message, agent=agent_type, history=history)
            result = {"type": "text", "text": reply}
        except Exception as e:
            print(f"[api_chat] Chat error: {e}")
            result = {"type": "text", "text": f"Error: {str(e)}"}

    # Save assistant reply
    save_message(session_id, "assistant", result.get("text", ""))

    return jsonify({
        "session_id": session_id,
        "response"  : result,
        "timestamp" : datetime.now().strftime("%H:%M"),
    })


# ══════════════════════════════════════════════════════════
# API — FILE UPLOAD
# ══════════════════════════════════════════════════════════

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    f = request.files["file"]
    if not f or f.filename == "":
        return jsonify({"error": "Empty file"}), 400

    original_name = f.filename
    fname = f"{uuid.uuid4()}_{original_name}"
    fpath = os.path.join(app.config["UPLOAD_FOLDER"], fname)
    f.save(fpath)

    content = ""
    TEXT_EXTS = (
        ".txt", ".py", ".js", ".ts", ".html", ".css",
        ".json", ".md", ".csv", ".xml", ".yaml", ".yml", ".env"
    )
    if original_name.lower().endswith(TEXT_EXTS):
        try:
            with open(fpath, "r", errors="ignore") as fp:
                content = fp.read()[:5000]
        except Exception as e:
            content = f"[Could not read file: {e}]"

    return jsonify({
        "filename": original_name,
        "saved_as": fname,
        "path"    : fpath,
        "content" : content,
        "size"    : os.path.getsize(fpath),
    })


# ══════════════════════════════════════════════════════════
# API — SESSIONS & HISTORY
# ══════════════════════════════════════════════════════════

@app.route("/api/sessions", methods=["GET"])
def sessions_list():
    return jsonify(get_sessions())

@app.route("/api/sessions", methods=["POST"])
def create_session_route():
    data  = request.json or {}
    sid   = data.get("session_id") or str(uuid.uuid4())
    title = data.get("title", "New Conversation")
    agent = data.get("agent", "general")
    save_session(sid, title, agent)
    return jsonify({"session_id": sid, "title": title, "agent": agent})

@app.route("/api/sessions/<session_id>", methods=["DELETE"])
def del_session(session_id):
    delete_session(session_id)
    return jsonify({"status": "deleted"})

@app.route("/api/history/<session_id>", methods=["GET"])
def history(session_id):
    return jsonify(get_history(session_id))


# ══════════════════════════════════════════════════════════
# API — AGENTS
# ══════════════════════════════════════════════════════════

@app.route("/api/agents", methods=["GET"])
def get_agents():
    return jsonify([
        {"id": "general",    "name": "General",      "desc": "All-purpose intelligent assistant"},
        {"id": "coder",      "name": "Coder",         "desc": "Expert in code, debugging, architecture"},
        {"id": "writer",     "name": "Writer",        "desc": "Content, copywriting, creative writing"},
        {"id": "researcher", "name": "Researcher",    "desc": "Deep research, analysis, web search"},
        {"id": "analyst",    "name": "Analyst",       "desc": "Data, metrics, forecasting"},
        {"id": "designer",   "name": "Designer",      "desc": "UI/UX, image generation, visual ideas"},
        {"id": "video",      "name": "Video",         "desc": "AI video gen, stock footage, YouTube search"},
        {"id": "custom",     "name": "Custom Agent",  "desc": "Build your own agent"},
    ])

@app.route("/api/custom-agent", methods=["POST"])
def create_custom_agent():
    data = request.json or {}
    conn = sqlite3.connect("eagleon.db")
    conn.execute("""
        INSERT OR REPLACE INTO custom_agents (id, name, instructions, tone, focus, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        str(uuid.uuid4()),
        data.get("name", "My Agent"),
        data.get("instructions", ""),
        data.get("tone", "professional"),
        data.get("focus", "general"),
        datetime.now().isoformat()
    ))
    conn.commit()
    conn.close()
    return jsonify({"status": "created"})


# ══════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════

def extract_code(text: str) -> str | None:
    """Extract first code block from markdown text."""
    match = re.search(r"```(?:\w+)?\n(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else None


if __name__ == "__main__":
    app.run(debug=True, port=5000)