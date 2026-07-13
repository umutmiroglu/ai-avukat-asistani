# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için hafif model.
             Bağlam kısadır, derin analiz gerekmez.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
             Avukatlar, hakimler ve inceleme ajanları bu modeli kullanır.

Together AI serverless modeller (2026-07-14 canlı tarama, paid tier):
  ✅ DeepSeek-V4-Pro                — en güçlü, Türkçe mükemmel; litellm reasoning'i
                                      ayrı alanda döndürüyor (content boş gelmiyor)
  ✅ Llama-3.3-70B-Instruct-Turbo   — fallback, her zaman çalışır
  ❌ Qwen3-235B (-tput ve -FP8), Qwen3-Next-80B, Qwen2.5-72B, Maverick, Scout,
     DeepSeek-R1/V3.1 — tümü "non-serverless" hatası veriyor (dedicated gerekir)
"""
import os
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()
# litellm sürümleri arasında env adı değişti (TOGETHERAI_ ↔ TOGETHER_AI_);
# hangisi tanımlıysa diğerine de kopyala ki her iki nesil de çalışsın.
_together_key = os.getenv("TOGETHERAI_API_KEY") or os.getenv("TOGETHER_AI_API_KEY")
if _together_key:
    os.environ.setdefault("TOGETHER_AI_API_KEY", _together_key)
    os.environ.setdefault("TOGETHERAI_API_KEY", _together_key)

# Sınıflandırma / triage — 70B (Qwen-7B multiple tool call hatası veriyor)
llm_triage = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.1,
)

# Hukuki analiz — Llama-3.3-70B-Instruct-Turbo.
# 2026-07-14: Qwen3-235B-tput Together'da serverless olmaktan çıktı
# ("Unable to access non-serverless model"). DeepSeek-V4-Pro serverless
# çalışıyor AMA Together'da `tools` parametresi desteklenmiyor
# (UnsupportedParamsError) → ajanlar tool çağrısını düz JSON metin olarak
# basıyor, CrewAI bunu nihai cevap sanıyor (canlı E2E'de doğrulandı).
# Yargılama/nihai/dilekçe ajanları ChromaDB + yargi-mcp araçları kullandığı
# için function-calling destekli tek serverless model 70B.
llm_analiz = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.2,
)

# Denetim / devil's advocate — FARKLI model ailesi (heterojen jüri).
# Qwen'in kör noktalarını Qwen göremez; Anti-Hakim'in bağımsız itiraz
# üretebilmesi için llm_analiz'den farklı bir aileden gelmesi gerekir.
#
# 2026-07-06 canlı doğrulama:
#   ❌ together_ai/deepseek-ai/DeepSeek-V3     — Together kataloğunda YOK
#      (ServiceUnavailableError; /v1/models listesinde bu id hiç mevcut değil)
#   ❌ together_ai/deepseek-ai/DeepSeek-V3.1   — serverless DEĞİL
#      (BadRequestError: "Unable to access non-serverless model
#      deepseek-ai/DeepSeek-V3.1" — dedicated endpoint gerekiyor)
#   ✅ together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo — canlı call() BAŞARILI
#      Meta/Llama ailesi — llm_analiz'in Qwen ailesinden bağımsız; fallback olarak kullanılıyor.
llm_denetim = LLM(
    model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
    temperature=0.3,
)
