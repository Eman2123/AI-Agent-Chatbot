import os, requests, uuid, base64, json
from dotenv import load_dotenv

load_dotenv()

PEXELS_KEY   = os.getenv("PEXELS_API_KEY", "").strip()
PIXABAY_KEY  = os.getenv("PIXABAY_API_KEY", "").strip()
YOUTUBE_KEY  = os.getenv("YOUTUBE_API_KEY", "").strip()
HF_API_KEY   = os.getenv("HF_API_KEY", "").strip()

# Debug — remove after testing
print(f"[VideoAgent] Keys loaded: YT={'YES('+str(len(YOUTUBE_KEY))+')' if YOUTUBE_KEY else 'NO'} | Pexels={'YES' if PEXELS_KEY else 'NO'}")

HF_VIDEO_MODEL = "anhnct/Zeroscope_v2_576w"
HF_VIDEO_URL   = f"https://api-inference.huggingface.co/models/{HF_VIDEO_MODEL}"


# ══════════════════════════════════════════════════════════
# MAIN ROUTER
# ══════════════════════════════════════════════════════════

def handle_video(message: str) -> dict:
    """
    Auto-detects what user wants and routes accordingly.
    Returns dict with type + data.
    """
    msg = message.lower().strip()

    # YouTube search
    if any(k in msg for k in ["youtube", "watch", "tutorial", "yt ", "find video", "search video"]):
        query = _clean_query(message, ["youtube", "watch", "find video", "search video",
                                        "find", "search", "show me", "yt"])
        return search_youtube(query)

    # Stock video search
    if any(k in msg for k in ["stock video", "stock footage", "footage of",
                               "pexels", "pixabay", "royalty free", "free video"]):
        query = _clean_query(message, ["stock video", "stock footage", "footage of",
                                        "pexels", "pixabay", "royalty free", "free video",
                                        "find", "search", "show me"])
        return search_stock(query)

    # AI video generation
    if any(k in msg for k in ["generate video", "create video", "make video",
                               "ai video", "animate", "video of"]):
        query = _clean_query(message, ["generate video of", "generate video",
                                        "create video of", "create video",
                                        "make video of", "make video",
                                        "ai video of", "ai video",
                                        "animate", "video of"])
        return generate_ai_video(query)

    # Default — stock search
    query = _clean_query(message, ["video", "find", "show", "search"])
    return search_stock(query)


# ══════════════════════════════════════════════════════════
# 1. AI VIDEO GENERATION (Hugging Face - Zeroscope)
# ══════════════════════════════════════════════════════════

def generate_ai_video(prompt: str) -> dict:
    """Generate short AI video clip via Hugging Face Zeroscope."""
    print(f"[VideoAgent] AI generate: '{prompt}'")

    if not HF_API_KEY or HF_API_KEY in ("", "your_huggingface_api_key_here"):
        # No HF key — directly search YouTube with clean query
        clean_for_yt = _clean_query(prompt, ["make a video of", "generate video of",
                                              "create video of", "make video of",
                                              "video of", "make a", "generate", "create"])
        return search_youtube(clean_for_yt)

    headers = {"Authorization": f"Bearer {HF_API_KEY}"}
    payload = {
        "inputs": prompt,
        "parameters": {
            "num_frames": 24,
            "num_inference_steps": 20,
            "height": 320,
            "width": 576,
        }
    }

    try:
        print("[VideoAgent] Sending to HF Zeroscope...")
        resp = requests.post(HF_VIDEO_URL, headers=headers, json=payload, timeout=120)
        print(f"[VideoAgent] HF status={resp.status_code}")

        if resp.status_code == 503:
            import time; time.sleep(20)
            resp = requests.post(HF_VIDEO_URL, headers=headers, json=payload, timeout=120)

        ct = resp.headers.get("content-type", "")
        if resp.status_code == 200 and "video" in ct:
            b64 = base64.b64encode(resp.content).decode()
            return {
                "type": "ai_video",
                "url": f"data:video/mp4;base64,{b64}",
                "text": f"Generated: {prompt}",
                "size_kb": len(resp.content) // 1024
            }

        err = ""
        try: err = resp.json().get("error", "")
        except: pass
        print(f"[VideoAgent] HF error: {err}")
        return {
            "type": "video_error",
            "subtype": "ai_video",
            "text": f"AI video generation failed: {err or 'Unknown error'}\n\nShowing stock videos instead:",
            "fallback_query": prompt
        }

    except Exception as e:
        print(f"[VideoAgent] Exception: {e}")
        return {
            "type": "video_error",
            "subtype": "ai_video",
            "text": f"AI video error: {str(e)}\n\nShowing stock videos instead:",
            "fallback_query": prompt
        }


# ══════════════════════════════════════════════════════════
# 2. STOCK VIDEO SEARCH (Pexels + Pixabay)
# ══════════════════════════════════════════════════════════

def search_stock(query: str) -> dict:
    """Search Pexels first, fallback to Pixabay."""
    print(f"[VideoAgent] Stock search: '{query}'")

    videos = []

    # Try Pexels
    if PEXELS_KEY:
        videos = _pexels_search(query)
        if videos:
            return {"type": "stock_videos", "source": "Pexels", "query": query, "videos": videos}

    # Try Pixabay
    if PIXABAY_KEY:
        videos = _pixabay_search(query)
        if videos:
            return {"type": "stock_videos", "source": "Pixabay", "query": query, "videos": videos}

    # No keys — return helpful message
    return {
        "type": "video_error",
        "subtype": "stock",
        "text": (
            f"Stock video search needs API keys.\n\n"
            f"Add these to your `.env` file (both are FREE):\n"
            f"- `PEXELS_API_KEY` → https://www.pexels.com/api/\n"
            f"- `PIXABAY_API_KEY` → https://pixabay.com/api/docs/\n\n"
            f"Meanwhile, searching YouTube for: **{query}**"
        ),
        "fallback_query": query
    }


def _pexels_search(query: str, per_page: int = 6) -> list:
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": PEXELS_KEY},
            params={"query": query, "per_page": per_page, "size": "medium"},
            timeout=10
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for v in data.get("videos", []):
            # Get smallest video file
            files = sorted(v.get("video_files", []),
                           key=lambda f: f.get("width", 9999))
            file_url = files[0]["link"] if files else ""
            results.append({
                "id"       : str(v.get("id", "")),
                "title"    : v.get("url", "").split("/")[-2].replace("-", " ").title(),
                "thumb"    : v.get("image", ""),
                "url"      : file_url,
                "web_url"  : v.get("url", ""),
                "duration" : v.get("duration", 0),
                "author"   : v.get("user", {}).get("name", ""),
                "source"   : "Pexels"
            })
        return results
    except Exception as e:
        print(f"[Pexels] Error: {e}")
        return []


def _pixabay_search(query: str, per_page: int = 6) -> list:
    try:
        resp = requests.get(
            "https://pixabay.com/api/videos/",
            params={
                "key": PIXABAY_KEY,
                "q": query,
                "per_page": per_page,
                "video_type": "film"
            },
            timeout=10
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for v in data.get("hits", []):
            videos_dict = v.get("videos", {})
            # Pick medium or small size
            file_info = videos_dict.get("medium") or videos_dict.get("small") or {}
            results.append({
                "id"      : str(v.get("id", "")),
                "title"   : " ".join(v.get("tags", "").split(",")[:3]).title(),
                "thumb"   : v.get("userImageURL", ""),
                "url"     : file_info.get("url", ""),
                "web_url" : f"https://pixabay.com/videos/id-{v.get('id','')}/",
                "duration": v.get("duration", 0),
                "author"  : v.get("user", ""),
                "source"  : "Pixabay"
            })
        return results
    except Exception as e:
        print(f"[Pixabay] Error: {e}")
        return []


# ══════════════════════════════════════════════════════════
# 3. YOUTUBE SEARCH
# ══════════════════════════════════════════════════════════

def search_youtube(query: str) -> dict:
    """Search YouTube via Data API v3."""
    # Clean query — remove any debug prefixes
    query = query.strip("'\"").strip()
    if '[' in query:
        # Extract actual query from debug string if accidentally passed
        import re
        match = re.search(r"'([^']+)'$", query)
        if match:
            query = match.group(1)

    print(f"[VideoAgent] YouTube search: '{query}'")
    print(f"[VideoAgent] YouTube key present: {'YES' if YOUTUBE_KEY else 'NO'} | len={len(YOUTUBE_KEY)}")

    if not YOUTUBE_KEY:
        # Fallback: generate YouTube search URL (no API needed)
        import urllib.parse
        search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        return {
            "type": "youtube_link",
            "query": query,
            "url": search_url,
            "text": f"YouTube API key nahi hai. Direct search link de raha hoon.\n\nAdd `YOUTUBE_API_KEY` to `.env` for embedded results.\nGet free key: https://console.cloud.google.com"
        }

    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "key": YOUTUBE_KEY,
                "q": query,
                "part": "snippet",
                "type": "video",
                "maxResults": 6,
                "videoEmbeddable": "true",
                "safeSearch": "moderate"
            },
            timeout=10
        )
        if resp.status_code != 200:
            print(f"[YouTube] API error: {resp.status_code} {resp.text[:100]}")
            import urllib.parse
            return {
                "type": "youtube_link",
                "query": query,
                "url": f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}",
                "text": "YouTube API error. Direct search link:"
            }

        data = resp.json()
        videos = []
        for item in data.get("items", []):
            vid_id  = item["id"]["videoId"]
            snippet = item["snippet"]
            videos.append({
                "id"      : vid_id,
                "title"   : snippet.get("title", ""),
                "thumb"   : snippet.get("thumbnails", {}).get("medium", {}).get("url", ""),
                "channel" : snippet.get("channelTitle", ""),
                "date"    : snippet.get("publishedAt", "")[:10],
                "desc"    : snippet.get("description", "")[:100],
                "url"     : f"https://www.youtube.com/watch?v={vid_id}",
                "embed"   : f"https://www.youtube.com/embed/{vid_id}"
            })

        return {"type": "youtube_results", "query": query, "videos": videos}

    except Exception as e:
        print(f"[YouTube] Exception: {e}")
        import urllib.parse
        return {
            "type": "youtube_link",
            "query": query,
            "url": f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}",
            "text": f"YouTube search error: {e}"
        }



def _clean_query(message: str, remove_words: list) -> str:
    q = message.lower().strip()
    # Remove longest phrases first
    for phrase in sorted(remove_words, key=len, reverse=True):
        if q.startswith(phrase + " ") or q == phrase:
            q = q[len(phrase):].strip()
            break
    # Clean up extra spaces
    q = " ".join(q.split()).strip(" ,.")
    # Capitalize only first letter
    return (q[0].upper() + q[1:]) if q else message.strip()
