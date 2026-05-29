import requests, base64, time, uuid
from dotenv import load_dotenv
import os

load_dotenv()

HORDE_API_KEY  = os.getenv("HORDE_API_KEY", "0000000000")  # anonymous key
HORDE_BASE     = "https://stablehorde.net/api/v2"


def generate_image(prompt: str, model: str = "turbo") -> dict:
    clean = _clean_prompt(prompt)
    print(f"[ImageAgent] Generating: '{clean}'")

    # Try Stable Horde first (fast, free)
    result = _horde_generate(clean)
    if result:
        return result

    # Fallback: Pollinations direct URL (at least give something)
    import urllib.parse
    encoded = urllib.parse.quote(clean.replace("'",""), safe='')
    seed = uuid.uuid4().int % 999999
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=512&height=512&model=turbo&nologo=true&enhance=false&seed={seed}"
    return {"type": "image", "url": url, "text": f"Generated: {clean}"}


def _horde_generate(prompt: str) -> dict | None:
    headers = {
        "apikey": HORDE_API_KEY,
        "Content-Type": "application/json",
        "Client-Agent": "eagleon:1.0:eagleon"
    }

    # Submit job
    payload = {
        "prompt": prompt,
        "params": {
            "width": 512,
            "height": 512,
            "steps": 20,
            "cfg_scale": 7,
            "sampler_name": "k_euler",
            "n": 1
        },
        "nsfw": False,
        "censor_nsfw": True,
        "models": ["stable_diffusion"],
        "r2": True
    }

    try:
        print("[Horde] Submitting job...")
        resp = requests.post(f"{HORDE_BASE}/generate/async",
                             json=payload, headers=headers, timeout=15)
        print(f"[Horde] Submit status: {resp.status_code}")

        if resp.status_code != 202:
            print(f"[Horde] Submit failed: {resp.text[:200]}")
            return None

        job_id = resp.json().get("id")
        if not job_id:
            return None
        print(f"[Horde] Job ID: {job_id}")

        # Poll for result (max 60s)
        for attempt in range(20):
            time.sleep(3)
            check = requests.get(f"{HORDE_BASE}/generate/check/{job_id}",
                                 headers=headers, timeout=10)
            data = check.json()
            done = data.get("done", False)
            wait = data.get("wait_time", "?")
            queue = data.get("queue_position", "?")
            print(f"[Horde] Attempt {attempt+1}: done={done} wait={wait}s queue={queue}")

            if done:
                # Get result
                result = requests.get(f"{HORDE_BASE}/generate/status/{job_id}",
                                      headers=headers, timeout=15)
                generations = result.json().get("generations", [])
                if generations:
                    img_url = generations[0].get("img", "")
                    if img_url:
                        # Download and return as base64
                        img_resp = requests.get(img_url, timeout=15)
                        if img_resp.status_code == 200:
                            b64 = base64.b64encode(img_resp.content).decode()
                            ct = img_resp.headers.get("content-type","image/webp").split(";")[0]
                            print(f"[Horde] ✅ Image ready! {len(img_resp.content)//1024}KB")
                            return {
                                "type": "image",
                                "url": f"data:{ct};base64,{b64}",
                                "text": f"Generated: {prompt}"
                            }
        print("[Horde] Timeout after 60s")
        return None

    except Exception as e:
        print(f"[Horde] Error: {e}")
        return None


def _clean_prompt(prompt: str) -> str:
    remove = [
        "generate image of", "generate an image of", "generate image",
        "create image of", "create an image of", "create image",
        "draw a", "draw an", "draw me a", "draw me an", "draw",
        "make an image of", "make a picture of", "make an image",
        "image of", "picture of", "photo of",
        "generate a picture of", "generate a", "generate an",
        "create a picture of", "create a", "illustrate",
        "show me a picture of", "show me",
    ]
    clean = prompt.lower().strip()
    for phrase in sorted(remove, key=len, reverse=True):
        if clean.startswith(phrase):
            clean = clean[len(phrase):].strip()
            break
    if clean:
        clean = clean[0].upper() + clean[1:]
    return clean if clean else prompt.strip()
