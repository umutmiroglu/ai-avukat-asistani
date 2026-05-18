# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için hafif model.
             Bağlam kısadır, derin analiz gerekmez.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
             Avukatlar, hakimler ve inceleme ajanları bu modeli kullanır.
"""
from crewai import LLM

# Sınıflandırma / triage — 70B (Qwen-7B multiple tool call hatası veriyor)
llm_triage = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.1,
)

# Hukuki analiz — Llama 4 Maverick (GPT-4 class, %69 ucuz input vs 70B)
# Model ID: https://docs.together.ai/docs/serverless-models
llm_analiz = LLM(
    model="together_ai/meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8",
    temperature=0.2,
)
