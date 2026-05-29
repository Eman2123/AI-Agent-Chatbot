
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
from utils.db            import (init_db, save_message, get_history,
                                  save_session, get_sessions, delete_session,
                                  create_user, get_user_by_email,
                                  get_user_by_username)

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "eagleon-secret-key-2025")
app.permanent_session_lifetime = timedelta(days=30)
CORS(app)

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
init_db()

# ── AUTH HELPERS ──────────────────────────────────
def hash_pw(password):
    return hashlib.sha256(f"{app.secret_key}{password}".encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to continue.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ── PAGE ROUTES ───────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("chat"))
    return redirect(url_for("landing"))

@app.route("/landing")
def landing():
    if "user_id" in session:
        return redirect(url_for("chat"))
    return render_template("landing.html")

@app.route("/chat")
@login_required
def chat():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("chat"))
    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = request.form.get("remember")
        if not email or not password:
            flash("Please fill in all fields.", "error")
            return render_template("login.html")
        user = get_user_by_email(email)
        if not user or user["password"] != hash_pw(password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")
        session.permanent = bool(remember)
        session["user_id"]   = user["id"]
        session["username"]  = user["username"]
        session["full_name"] = f"{user['first_name']} {user['last_name']}"
        session["email"]     = user["email"]
        session["plan"]      = user.get("plan", "free")
        return redirect(url_for("chat"))
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("chat"))
    if request.method == "POST":
        first = request.form.get("first_name","").strip()
        last  = request.form.get("last_name","").strip()
        email = request.form.get("email","").strip().lower()
        uname = request.form.get("username","").strip()
        pw    = request.form.get("password","")
        cpw   = request.form.get("confirm_password","")
        if not all([first,last,email,uname,pw]):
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
            flash("An account with this email already exists.", "error")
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
        return redirect(url_for("chat"))
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))

# ── API ROUTES ────────────────────────────────────
@app.route("/api/me")
def me():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401
    return jsonify({
        "user_id"  : session["user_id"],
        "username" : session.get("username","User"),
        "full_name": session.get("full_name","User"),
        "email"    : session.get("email",""),
        "plan"     : session.get("plan","free"),
    })

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data       = request.json
    message    = data.get("message","").strip()
    agent_type = data.get("agent","general")
    session_id = data.get("session_id") or str(uuid.uuid4())
    history    = data.get("history",[])
    if not message:
        return jsonify({"error":"Message is empty"}), 400
    save_message(session_id, "user", message)
    msg_lower = message.lower()
    result    = {}
    if any(k in msg_lower for k in ["generate image","create image","draw","image of","picture of"]):
        img_url = generate_image(message)
        result  = {"type":"image","url":img_url,"text":"I've generated your image!"}
    elif any(k in msg_lower for k in ["search","latest","news","what is happening","find information"]):
        sr    = web_search(message)
        reply = chat_with_agent(message=message,agent=agent_type,history=history,context=f"Web search results:\n{sr}")
        result = {"type":"search","text":reply,"sources":sr}
    elif any(k in msg_lower for k in ["run code","execute","```","write code","python code","javascript code"]):
        reply     = chat_with_agent(message=message,agent=agent_type,history=history)
        code_blk  = extract_code(reply)
        exec_out  = execute_code(code_blk) if code_blk else None
        result    = {"type":"code","text":reply,"execution":exec_out}
    else:
        reply  = chat_with_agent(message=message,agent=agent_type,history=history)
        result = {"type":"text","text":reply}
    save_message(session_id,"assistant",result.get("text",""))
    return jsonify({"session_id":session_id,"response":result,"timestamp":datetime.now().strftime("%H:%M")})

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error":"No file"}), 400
    f     = request.files["file"]
    fname = f"{uuid.uuid4()}_{f.filename}"
    fpath = os.path.join(app.config["UPLOAD_FOLDER"], fname)
    f.save(fpath)
    content = ""
    if f.filename.endswith((".txt",".py",".js",".html",".css",".json",".md",".csv")):
        with open(fpath,"r",errors="ignore") as fp:
            content = fp.read()[:4000]
    return jsonify({"filename":fname,"path":fpath,"content":content})

@app.route("/api/sessions", methods=["GET"])
def sessions_list():
    return jsonify(get_sessions())

@app.route("/api/sessions", methods=["POST"])
def create_session_route():
    data  = request.json or {}
    sid   = data.get("session_id") or str(uuid.uuid4())
    title = data.get("title","New Conversation")
    agent = data.get("agent","general")
    save_session(sid, title, agent)
    return jsonify({"session_id":sid,"title":title,"agent":agent})

@app.route("/api/sessions/<session_id>", methods=["DELETE"])
def del_session(session_id):
    delete_session(session_id)
    return jsonify({"status":"deleted"})

@app.route("/api/history/<session_id>", methods=["GET"])
def history(session_id):
    return jsonify(get_history(session_id))

@app.route("/api/agents", methods=["GET"])
def get_agents():
    return jsonify([
        {"id":"general",    "name":"General",     "desc":"All-purpose intelligent assistant"},
        {"id":"coder",      "name":"Coder",        "desc":"Expert in code, debugging, architecture"},
        {"id":"writer",     "name":"Writer",       "desc":"Content, copywriting, creative writing"},
        {"id":"researcher", "name":"Researcher",   "desc":"Deep research, analysis, web search"},
        {"id":"analyst",    "name":"Analyst",      "desc":"Data, metrics, forecasting"},
        {"id":"designer",   "name":"Designer",     "desc":"UI/UX, image generation, visual ideas"},
        {"id":"custom",     "name":"Custom Agent", "desc":"Build your own agent"},
    ])

@app.route("/api/custom-agent", methods=["POST"])
def create_custom_agent():
    data = request.json
    conn = sqlite3.connect("eagleon.db")
    conn.execute("INSERT OR REPLACE INTO custom_agents (id,name,instructions,tone,focus,created_at) VALUES (?,?,?,?,?,?)",
        (str(uuid.uuid4()),data.get("name","My Agent"),data.get("instructions",""),
         data.get("tone","professional"),data.get("focus","general"),datetime.now().isoformat()))
    conn.commit(); conn.close()
    return jsonify({"status":"created"})

def extract_code(text):
    match = re.search(r"```(?:\w+)?\n(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else None

if __name__ == "__main__":
    app.run(debug=True, port=5000)
