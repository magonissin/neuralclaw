import os
import requests
import json

def test_api(name, url, head, payload):
    print(f"Testing {name}...")
    try:
        r = requests.post(url, headers=head, json=payload, timeout=10)
        print(f"  Status: {r.status_code}")
        if r.status_code == 200:
            print(f"  Result: [ALIVE]")
        elif r.status_code == 429:
            print(f"  Result: [RATE LIMITED]")
        else:
            print(f"  Result: [ERROR] {r.text[:100]}")
    except Exception as e:
        print(f"  Result: [CRASH] {str(e)}")

GROQ = os.getenv("GROQ_API_KEY", "REDACTED")
SAMBA = os.getenv("SAMBA_API_KEY", "REDACTED")
CEREBRAS = os.getenv("CEREBRAS_API_KEY", "REDACTED")
OR = os.getenv("OPENROUTER_API_KEY", "REDACTED")
GEMINI = os.getenv("GEMINI_API_KEY", "REDACTED")

p = {"model": "", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 5}

p_groq = p.copy(); p_groq["model"] = "llama-3.3-70b-versatile"
test_api("Groq", "https://api.groq.com/openai/v1/chat/completions", {"Authorization": f"Bearer {GROQ}"}, p_groq)

p_samba = p.copy(); p_samba["model"] = "Meta-Llama-3.1-8B-Instruct"
test_api("SambaNova", "https://api.sambanova.ai/v1/chat/completions", {"Authorization": f"Bearer {SAMBA}"}, p_samba)

p_cere = p.copy(); p_cere["model"] = "llama3.1-8b"
test_api("Cerebras", "https://api.cerebras.ai/v1/chat/completions", {"Authorization": f"Bearer {CEREBRAS}"}, p_cere)

p_or = p.copy(); p_or["model"] = "openrouter/free"
test_api("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", {"Authorization": f"Bearer {OR}"}, p_or)

url_gemini = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI}"
p_gem = {"contents": [{"parts": [{"text": "hi"}]}]}
test_api("Gemini", url_gemini, {"Content-Type": "application/json"}, p_gem)
