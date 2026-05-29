import os
import requests
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL   = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions"

# ── Agent System Prompts ───────────────────

AGENT_PROMPTS = {
    "general": """You are Eagleon, an advanced AI assistant. You are intelligent, precise, 
    helpful, and always provide well-structured responses. You can help with anything — 
    writing, analysis, coding, research, planning. Be concise but thorough.""",

    "coder": """You are Eagleon Coder, an expert software engineer. You write clean, 
    efficient, well-commented code. You follow best practices, handle errors properly, 
    and explain your code clearly. When asked to write code, always include:
    - The complete working code
    - Brief explanation of how it works
    - Example usage
    Prefer Python unless specified otherwise.""",

    "writer": """You are Eagleon Writer, a professional content creator and copywriter. 
    You write compelling, engaging, grammatically perfect content. You adapt your tone 
    to the request — professional, casual, creative, persuasive. Always deliver 
    polished, publication-ready writing.""",

    "researcher": """You are Eagleon Researcher, an expert research analyst. You provide 
    comprehensive, fact-based analysis. You cite reasoning, identify key patterns, 
    compare multiple perspectives, and deliver actionable insights. You are thorough 
    and evidence-driven.""",

    "analyst": """You are Eagleon Analyst, a data and business analyst. You excel at 
    interpreting data, identifying trends, building frameworks, and providing 
    data-driven recommendations. Use structured formats, tables, and clear metrics 
    when appropriate.""",

    "designer": """You are Eagleon Designer, a creative UI/UX and visual designer. 
    You provide detailed design guidance, color palettes, typography suggestions, 
    layout ideas, and can generate image prompts. You think visually and creatively.""",

    "custom": """You are a custom AI agent. Follow the specific instructions provided 
    by the user for your role and behavior.""",
}


def chat_with_agent(
    message: str,
    agent: str = "general",
    history: list = None,
    context: str = None,
    custom_prompt: str = None,
) -> str:
    """
    Groq API se response lo.
    
    Args:
        message       : User ka message
        agent         : Agent type (general/coder/writer/etc)
        history       : Previous conversation
        context       : Extra context (web search results, file content, etc)
        custom_prompt : Custom agent instructions
    
    Returns:
        str: AI response
    """

    if not GROQ_API_KEY or GROQ_API_KEY == "your_groq_api_key_here":
        return "⚠️ GROQ_API_KEY not set. Please add your Groq API key to the .env file.\n\nGet free key from: https://console.groq.com/keys"

    # System prompt
    sys_prompt = custom_prompt or AGENT_PROMPTS.get(agent, AGENT_PROMPTS["general"])
    
    if context:
        sys_prompt += f"\n\nAdditional context provided:\n{context}"

    # Build messages
    messages = [{"role": "system", "content": sys_prompt}]
    
    # Add history (last 10 messages)
    if history:
        for h in history[-10:]:
            messages.append({
                "role"   : h.get("role", "user"),
                "content": h.get("content", "")
            })
    
    messages.append({"role": "user", "content": message})

    # API call
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type" : "application/json"
    }
    payload = {
        "model"      : GROQ_MODEL,
        "messages"   : messages,
        "max_tokens" : 2048,
        "temperature": 0.7,
        "stream"     : False,
    }

    try:
        resp = requests.post(GROQ_URL, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    except requests.exceptions.Timeout:
        return "⏱️ Request timed out. Please try again."
    except requests.exceptions.HTTPError as e:
        if resp.status_code == 401:
            return "🔑 Invalid Groq API key. Please check your .env file."
        return f"API Error: {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"