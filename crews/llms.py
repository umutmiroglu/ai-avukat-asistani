# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için hafif model.
             Bağlam kısadır, derin analiz gerekmez.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
             Avukatlar, hakimler ve inceleme ajanları bu modeli kullanır.

Together AI serverless erişim durumu (2026-05-25):
  ✅ Llama-3.3-70B-Instruct-Turbo  — free tier serverless
  ❌ Llama-4-Maverick               — paid tier / dedicated endpoint gerekiyor
  ❌ Qwen3-235B, DeepSeek-V3.1     — paid tier gerekiyor

Upgrade sonrası llm_analiz için önerilen sıralama:
  1. together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8  (GPT-4 class, $0.27/$0.85)
  2. together_ai/Qwen/Qwen3-235B-A22B-fp8-tput                      (ucuz alternatif, $0.20/$0.60)
  3. claude-sonnet-4-5                                               (en kaliteli, Anthropic kredi gerekli)
"""
from crewai import LLM

# Sınıflandırma / triage — 70B (Qwen-7B multiple tool call hatası veriyor)
llm_triage = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.1,
)

# Hukuki analiz — Together AI paid tier aktifleşince Maverick'e geç:
#   model="together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8"
# Şu an free tier'da sadece 70B serverless; analiz kalitesi yeterli.
llm_analiz = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.2,
)
