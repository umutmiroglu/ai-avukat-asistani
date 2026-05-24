# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için hafif model.
             Bağlam kısadır, derin analiz gerekmez.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
             Avukatlar, hakimler ve inceleme ajanları bu modeli kullanır.

Together AI serverless modeller (2026-05-25, paid tier):
  ✅ DeepSeek-V4-Pro                — en güçlü, extended thinking, Türkçe mükemmel
  ✅ Qwen3-235B-A22B-Instruct-2507  — hızlı alternatif
  ✅ Llama-3.3-70B-Instruct-Turbo   — fallback, her zaman çalışır
  ❌ Maverick / Scout / Qwen3-235B-fp8-tput — dedicated endpoint gerekiyor
"""
from crewai import LLM

# Sınıflandırma / triage — 70B (Qwen-7B multiple tool call hatası veriyor)
llm_triage = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.1,
)

# Hukuki analiz — Qwen3-235B-A22B (235B MoE, 22B aktif parametre)
# DeepSeek-V4-Pro extended thinking modeli: tüm token bütçesi reasoning'e gidiyor,
# çıktı üretemiyor → pipeline için uygunsuz.
# Qwen3-235B: direkt çıktı, üstün hukuki muhakeme, TMK/İK karışıklığını kendisi düzeltiyor.
llm_analiz = LLM(
    model="together_ai/Qwen/Qwen3-235B-A22B-Instruct-2507-tput",
    temperature=0.2,
)
