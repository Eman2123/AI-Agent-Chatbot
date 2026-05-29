# 🦅 Eagleon AI Agent Platform

Full-stack advanced AI chatbot with multiple agents, image generation, web search, code execution, and custom agent builder.

---

## 📦 Tech Stack

| Layer       | Technology                          |
|-------------|-------------------------------------|
| Backend     | Python Flask                        |
| LLM         | **Groq API** (Free - LLaMA 3 70B)  |
| Image Gen   | **Pollinations.ai** (Free, no key!) |
| Image Gen+  | Hugging Face FLUX.1 (Free)          |
| Web Search  | **DuckDuckGo** (Free, no key!)      |
| Web Search+ | SerpAPI (100 free/month)            |
| Database    | SQLite (no server needed)           |
| Frontend    | Pure HTML + CSS + JS                |

---

## 🚀 Setup (5 minutes)

### Step 1: Clone / Download project

```bash
cd eagleon_agent
```

### Step 2: Install Python packages

```bash
pip install -r requirements.txt
```

### Step 3: Setup API keys

```bash
# .env.example ko copy karo
cp .env.example .env
```

Ab `.env` file kholo aur keys daalo:

```env
GROQ_API_KEY=your_key_here        # https://console.groq.com/keys (FREE)
HF_API_KEY=your_key_here          # https://huggingface.co/settings/tokens (FREE)
SERP_API_KEY=your_key_here        # Optional - DuckDuckGo fallback works without it
```

### Step 4: Run!

```bash
python app.py
```

Browser mein kholo: **http://localhost:5000**

---

## 🆓 Free API Keys Kaise Milein

### 1. Groq (LLM - MUST HAVE)
1. Jao: https://console.groq.com/
2. Sign up (free)
3. "API Keys" > "Create API Key"
4. `.env` mein paste karo

### 2. Hugging Face (Image Generation - Optional)
1. Jao: https://huggingface.co/
2. Sign up (free)
3. Settings > Access Tokens > New Token
4. `.env` mein paste karo
5. **Note:** Pollinations.ai fallback bina key ke bhi kaam karta hai!

### 3. SerpAPI (Web Search - Optional)
1. Jao: https://serpapi.com/
2. Sign up (free - 100 searches/month)
3. `.env` mein paste karo
4. **Note:** DuckDuckGo fallback bina key ke bhi kaam karta hai!

---

## ✨ Features

- 🦅 **7 Built-in Agents**: General, Coder, Writer, Researcher, Analyst, Designer, Custom
- ⚙️ **Custom Agent Builder**: Apna agent banao with custom instructions
- 🖼️ **Image Generation**: "generate image of..." type karo
- 🔍 **Web Search**: "search latest news about..." type karo
- 💻 **Code Execution**: Python/JS code likhwa ke run bhi karo
- 📁 **File Upload**: Text, code, CSV files analyze karo
- 🎤 **Voice Input**: Microphone se bolke message bhejo
- 🔊 **Text-to-Speech**: Responses sunao
- 🌙 **Dark/Light Mode**: Theme toggle
- 💾 **Chat History**: SQLite mein save, session restore

---

## 📁 Project Structure

```
eagleon_agent/
├── app.py                  # Main Flask app
├── .env                    # Your API keys (NEVER push to GitHub!)
├── .env.example            # Template
├── requirements.txt        # Python packages
├── eagleon.db              # SQLite database (auto-created)
├── agents/
│   ├── llm_agent.py        # Groq LLM integration
│   ├── image_agent.py      # Image generation
│   ├── search_agent.py     # Web search
│   └── code_agent.py       # Code execution
├── utils/
│   └── db.py               # Database functions
├── templates/
│   └── index.html          # Frontend UI
└── static/
    └── uploads/            # Uploaded files
```

---

## 🔒 Security Notes

- `.env` file kabhi bhi GitHub pe push mat karo!
- `.gitignore` mein add karo:
  ```
  .env
  eagleon.db
  static/uploads/
  __pycache__/
  ```
- Code execution sandboxed hai - dangerous commands block hain

---

## 🛠️ Customization

### Naya agent banana:
`app.py` mein `/api/agents` route mein add karo, ya UI se "Create Custom Agent" button use karo.

### Model change karna:
`.env` mein:
```env
GROQ_MODEL=mixtral-8x7b-32768    # Faster
GROQ_MODEL=llama3-70b-8192       # Smarter (default)
GROQ_MODEL=llama3-8b-8192        # Fastest
```

### PostgreSQL use karna (production):
```env
DATABASE_URL=postgresql://user:password@localhost/eagleon
```
`utils/db.py` mein `sqlite3` ko `psycopg2` se replace karo.
