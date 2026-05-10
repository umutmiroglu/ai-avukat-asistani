# tests/conftest.py
import os
from dotenv import load_dotenv

# CrewAI LiteLLM başlangıç validasyonunu geçmek için
os.environ.setdefault("OPENAI_API_KEY", "NA")

# .env dosyasından GROQ_API_KEY yükle
load_dotenv()
