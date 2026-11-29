import os
import sys
import json
import requests

def send_skinny_notify(message):
    api_url = "http://localhost:4000/v1/chat/completions"
    token = os.environ.get("LITELLM_SKINNY_TOKEN", "sk-litellm-fallback")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    payload = {
        "model": "gemini/gemini-1.5-flash",
        "messages": [
            {"role": "system", "content": "You are a tactical alert system. Send this alert to Telegram/Admin immediately. Be concise."},
            {"role": "user", "content": message}
        ],
        "temperature": 0.0
    }
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=10)
        return response.json()
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        msg = " ".join(sys.argv[1:])
        print(json.dumps(send_skinny_notify(msg), indent=2))
