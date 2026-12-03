import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("NVIDIA_API_KEY")
base_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
model = os.getenv("NVIDIA_CHAT_MODEL", "nvidia/nemotron-3.5-bolt-e4b")

print("Checking NVIDIA configuration...", flush=True)

if not api_key:
    raise RuntimeError("NVIDIA_API_KEY is missing from .env")

print("API key found.")
print("Model:", model)
print("Sending request...", flush=True)

try:
    response = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": "Which number is larger, 9.11 or 9.8? Explain briefly."
                }
            ],
            "temperature": 0.6,
            "max_tokens": 512,
            "stream": False,
        },
        timeout=60,
    )

    print("HTTP Status:", response.status_code)
    response.raise_for_status()

    data = response.json()
    print("Answer:", data["choices"][0]["message"]["content"])

except requests.exceptions.RequestException as exc:
    print("API request failed:", type(exc).__name__, str(exc))
