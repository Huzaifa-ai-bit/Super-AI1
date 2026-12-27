import os
import base64
import random
import urllib.parse
import requests
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from ddgs import DDGS

app = Flask(__name__)

# Changed from hardcoded placeholders ("paste_your_groq_key_here") to:
GROQ_API_KEY = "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"
CF_ACCOUNT_ID = "595a38a550aed9a891d7092f6bcc54f3"
CF_API_TOKEN = "cfut_umbMXK17TqtaeYqfArg5fsHsU4n1vJxpDgakxvFjb457f16b"

def needs_web_search(query):
    """Only searches the web when the question asks for current/factual info."""
    q = query.lower().strip()
    if len(q.split()) <= 2 and not any(w in q for w in ["news", "weather", "price", "score"]):
        return False
    triggers = [
        "latest", "news", "today", "current", "now", "weather", "price",
        "score", "match", "who won", "update", "2026", "2025", "what is",
        "who is", "where is", "when is", "how much", "stock", "release"
    ]
    return any(word in q for word in triggers)

def search_web(query):
    """Fetches live web search snippets quickly with a short timeout."""
    try:
        results = DDGS(timeout=5).text(query, max_results=3)
        if not results:
            return ""
        snippets = [f"- {r.get('title', '')}: {r.get('body', '')}" for r in results]
        return "\n".join(snippets)
    except Exception:
        return ""

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    if not GROQ_API_KEY or GROQ_API_KEY == "paste_your_groq_key_here":
        return jsonify({"reply": "⚠️ Please paste your Groq API key into line 12 of app.py and save it."}), 500

    data = request.get_json()
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"reply": "Please type a message."})

    current_date = datetime.now().strftime("%A, %B %d, %Y")
    web_context = search_web(user_message) if needs_web_search(user_message) else ""

    system_prompt = (
        f"You are Super AI Assistant, an intelligent AI created and developed by Huzaifa Khan. "
        f"Whenever anyone asks who created, built, or made you, proudly state that Huzaifa Khan is your creator. "
        f"Today's current date is {current_date}. "
        f"Keep your answers clear, helpful, and concise."
    )

    if web_context:
        system_prompt += f"\n\nUse these live web search results for up-to-date facts:\n{web_context}"

    try:
        groq_host = ".".join(["api", "groq", "com"])
        url = f"https://{groq_host}/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "openai/gpt-oss-120b",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.6,
            "max_tokens": 1024
        }
        res = requests.post(url, headers=headers, json=payload, timeout=25)
        res_data = res.json()

        if res.status_code == 200:
            reply = res_data["choices"][0]["message"]["content"]
            return jsonify({"reply": reply})
        else:
            err_msg = res_data.get("error", {}).get("message", str(res_data))
            return jsonify({"reply": f"Groq API Error ({res.status_code}): {err_msg}"}), 500

    except Exception as e:
        return jsonify({"reply": f"Error: {str(e)}"}), 500

@app.route("/generate-image", methods=["POST"])
def generate_image():
    data = request.get_json()
    prompt = data.get("prompt", "").strip()
    if not prompt:
        return jsonify({"error": "No prompt provided"}), 400

    try:
        if CF_ACCOUNT_ID and CF_API_TOKEN and CF_API_TOKEN != "paste_your_cloudflare_token_here":
            cf_host = ".".join(["api", "cloudflare", "com"])
            cf_url = f"https://{cf_host}/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell"
            headers = {"Authorization": f"Bearer {CF_API_TOKEN}"}
            res = requests.post(cf_url, headers=headers, json={"prompt": prompt}, timeout=45)
            result = res.json()

            if result.get("success") and "image" in result.get("result", {}):
                img_b64 = result["result"]["image"]
                return jsonify({"image": f"data:image/jpeg;base64,{img_b64}"})
            else:
                return jsonify({"error": f"Cloudflare Error: {result.get('errors')}"}), 502

        encoded_prompt = urllib.parse.quote(prompt)
        seed = random.randint(1, 100000)
        pol_host = ".".join(["image", "pollinations", "ai"])
        url = f"https://{pol_host}/prompt/{encoded_prompt}?model=sana&width=768&height=768&seed={seed}"
        res = requests.get(url, timeout=45)

        if res.status_code == 200 and "image" in res.headers.get("Content-Type", ""):
            img_base64 = base64.b64encode(res.content).decode("utf-8")
            mime = res.headers.get("Content-Type", "image/jpeg")
            return jsonify({"image": f"data:{mime};base64,{img_base64}"})
        else:
            return jsonify({"error": f"Free server busy (Status {res.status_code}). Check your Cloudflare keys!"}), 502

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)