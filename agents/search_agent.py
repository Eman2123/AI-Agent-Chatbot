
import os
import requests
from dotenv import load_dotenv

load_dotenv()

SERP_API_KEY = os.getenv("SERP_API_KEY", "")


def web_search(query: str, num_results: int = 5) -> str:
    """
    Web search karein aur results return karein.
    
    Returns:
        str: Formatted search results
    """

    if SERP_API_KEY and SERP_API_KEY != "your_serpapi_key_here":
        result = _serp_search(query, num_results)
        if result:
            return result

    # Fallback: DuckDuckGo (FREE, no key)
    return _ddg_search(query, num_results)


def _serp_search(query: str, num: int) -> str | None:
    """SerpAPI search."""
    try:
        resp = requests.get(
            "https://serpapi.com/search",
            params={"q": query, "api_key": SERP_API_KEY, "num": num},
            timeout=10
        )
        data    = resp.json()
        results = data.get("organic_results", [])
        if not results:
            return None
        
        formatted = f"Search results for: '{query}'\n\n"
        for i, r in enumerate(results[:num], 1):
            formatted += f"{i}. **{r.get('title', 'No title')}**\n"
            formatted += f"   {r.get('snippet', '')}\n"
            formatted += f"   Source: {r.get('link', '')}\n\n"
        return formatted
    except Exception:
        return None


def _ddg_search(query: str, num: int) -> str:
    """DuckDuckGo search — no API key needed."""
    try:
        # DuckDuckGo Instant Answer API
        resp = requests.get(
            "https://api.duckduckgo.com/",
            params={
                "q"      : query,
                "format" : "json",
                "no_html": 1,
                "skip_disambig": 1,
            },
            timeout=10,
            headers={"User-Agent": "Eagleon AI Agent 1.0"}
        )
        data = resp.json()

        formatted = f"Search results for: '{query}'\n\n"

        # Abstract (main answer)
        abstract = data.get("AbstractText", "")
        if abstract:
            formatted += f"**Summary:** {abstract}\n"
            formatted += f"Source: {data.get('AbstractURL', '')}\n\n"

        # Related topics
        topics = data.get("RelatedTopics", [])
        count  = 0
        for t in topics:
            if count >= num:
                break
            if isinstance(t, dict) and "Text" in t:
                formatted += f"• {t['Text']}\n"
                if t.get("FirstURL"):
                    formatted += f"  {t['FirstURL']}\n"
                count += 1

        if formatted == f"Search results for: '{query}'\n\n":
            formatted += "No direct results found. Try rephrasing your query."

        return formatted

    except Exception as e:
        return f"Search temporarily unavailable: {str(e)}"
