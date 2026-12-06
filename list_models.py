"""Provider ke available models dekho (Gemini ya OpenRouter). Chalao: py list_models.py
.env se BASE_URL aur API_KEY padhta hai."""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    base_url=os.getenv("BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("API_KEY") or os.getenv("OPENROUTER_API_KEY"),
)
ids = sorted(m.id.replace("models/", "") for m in client.models.list())
print(f"{len(ids)} models. Gemini/flash wale:\n")
for i in ids:
    if "gemini" in i.lower() and "flash" in i.lower():
        print(" ", i)
print("\nSab models dekhne ho to is file mein filter hata do.")
