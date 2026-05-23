"""
services/model_router.py — Görev tipine göre doğru LLM'e yönlendirme.

Routing tablosu:
    dilekce    → Claude Sonnet (doğrudan)
    sohbet     → Llama 3.3 70B (doğrudan)
    ceviri     → Llama 3.3 70B (doğrudan)
    ozet       → Llama 3.3 70B (doğrudan)
    analiz     → DeepSeek R1 → Claude Sonnet Pipeline
    risk       → DeepSeek R1 → Claude Sonnet Pipeline
    simulasyon → DeepSeek R1 → Claude Sonnet Pipeline

Model adlarını değiştirmek için sadece .env düzenle:
    MODEL_SONNET, MODEL_70B, MODEL_R1
"""

import logging
import os
import time
from typing import Literal

import litellm
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# --- Model sabitleri ---
MODEL_SONNET = os.getenv("MODEL_SONNET", "claude-sonnet-4-6")
MODEL_70B = os.getenv(
    "MODEL_70B",
    "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
)
# Reasoning modeli — Together AI'da DeepSeek R1 serverless değil (dedicated endpoint gerektirir).
# Şimdilik Claude Haiku kullanılıyor. DeepSeek R1 için .env'e MODEL_R1 override ekle.
MODEL_R1 = os.getenv("MODEL_R1", "claude-haiku-4-5")

# LiteLLM için sessiz mod (crewai'nin verbose loglarıyla çakışmasın)
litellm.suppress_debug_info = True

TaskType = Literal["dilekce", "sohbet", "ceviri", "ozet", "analiz", "risk", "simulasyon"]

_PIPELINE_GOREVLER = {"analiz", "risk", "simulasyon"}
_SONNET_GOREVLER = {"dilekce"}
_LLM70B_GOREVLER = {"sohbet", "ceviri", "ozet"}


async def route(
    task_type: TaskType,
    prompt: str,
    context: str = "",
    system: str = "",
    temperature: float = 0.2,
) -> dict:
    """
    Göreve uygun modele yönlendirip sonucu döndür.

    Args:
        task_type: Görev tipi (routing kararını belirler)
        prompt:    Kullanıcı / görev girdisi
        context:   Ek bağlam (dava bilgileri, belgeler vb.)
        system:    Sistem prompt'u (boşsa model varsayılanı kullanılır)
        temperature: Yaratıcılık seviyesi

    Returns:
        {
            "output":           str,   # Nihai Türkçe çıktı
            "model":            str,   # Kullanılan model(ler)
            "reasoning":        str,   # R1 ham analizi (yalnızca pipeline'da)
            "duration_r1":      float, # R1 süresi — sn (pipeline'da)
            "duration_sonnet":  float, # Sonnet süresi — sn
            "duration_total":   float, # Toplam süre — sn
        }
    """
    t0 = time.perf_counter()

    if task_type in _PIPELINE_GOREVLER:
        result = await _pipeline(prompt, context, system, temperature)
    elif task_type in _SONNET_GOREVLER:
        output = await _call_sonnet(prompt, context, system, temperature)
        result = {
            "output": output,
            "model": MODEL_SONNET,
            "reasoning": "",
            "duration_r1": 0.0,
            "duration_sonnet": time.perf_counter() - t0,
        }
    else:
        output = await _call_70b(prompt, context, system, temperature)
        result = {
            "output": output,
            "model": MODEL_70B,
            "reasoning": "",
            "duration_r1": 0.0,
            "duration_sonnet": time.perf_counter() - t0,
        }

    result["duration_total"] = time.perf_counter() - t0
    logger.info(
        "route(%s) tamamlandı — model=%s, süre=%.1fs",
        task_type,
        result["model"],
        result["duration_total"],
    )
    return result


async def _call_70b(
    prompt: str,
    context: str = "",
    system: str = "",
    temperature: float = 0.2,
) -> str:
    """Llama 3.3 70B — sohbet, çeviri, özetleme."""
    messages = _mesajlari_hazirla(prompt, context, system)
    response = await _acompletion_with_retry(
        model=MODEL_70B,
        messages=messages,
        temperature=temperature,
        max_tokens=4096,
        timeout=60,
    )
    return response.choices[0].message.content


async def _call_sonnet(
    prompt: str,
    context: str = "",
    system: str = "",
    temperature: float = 0.2,
) -> str:
    """Claude Sonnet — dilekçe yazımı, nihai Türkçe çıktı."""
    messages = _mesajlari_hazirla(prompt, context, system)
    response = await _acompletion_with_retry(
        model=MODEL_SONNET,
        messages=messages,
        temperature=temperature,
        max_tokens=8192,
        timeout=90,
    )
    return response.choices[0].message.content


async def _call_r1(
    prompt: str,
    context: str = "",
    system: str = "",
) -> str:
    """DeepSeek R1 — akıl yürütme (30-90 sn sürebilir)."""
    messages = _mesajlari_hazirla(prompt, context, system)
    response = await _acompletion_with_retry(
        model=MODEL_R1,
        messages=messages,
        temperature=0.1,
        max_tokens=4096,
        timeout=120,
    )
    return response.choices[0].message.content


async def _pipeline(
    prompt: str,
    context: str = "",
    system: str = "",
    temperature: float = 0.2,
) -> dict:
    """
    DeepSeek R1 → Claude Sonnet iki aşamalı pipeline.

    Adım 1: R1 hukuki bağlamı analiz eder, yapılandırılmış JSON üretir.
    Adım 2: Sonnet JSON'ı Türk avukatlara yönelik profesyonel Türkçeye çevirir.
    """
    r1_system = "\n\n".join(filter(None, [
        system,
        (
            "Sen bir Türk hukuku analiz motorusun. "
            "Verilen hukuki bağlamı adım adım analiz et. "
            "Mantık zincirini açık biçimde kur. "
            "Çıktını yapılandırılmış JSON formatında ver. "
            "JSON dışında açıklama metni ekleme."
        ),
    ]))

    t_r1 = time.perf_counter()
    r1_output = await _call_r1(
        prompt=f"{context}\n\n{prompt}" if context else prompt,
        system=r1_system,
    )
    dur_r1 = time.perf_counter() - t_r1
    logger.info("R1 tamamlandı: %.1fs", dur_r1)

    sonnet_system = (
        "Sen Jussi hukuk asistanısın. "
        "Sana verilen ham analizi Türk avukatlara yönelik, "
        "net ve profesyonel Türkçeye dönüştür. "
        "Hukuki terminolojiyi doğru kullan. "
        "JSON yapısını koruma — doğal Türkçe metin yaz."
    )

    t_sonnet = time.perf_counter()
    final_output = await _call_sonnet(
        prompt=(
            f"Ham analiz (DeepSeek R1 çıktısı):\n{r1_output}"
            "\n\nBu analizi Türkçe olarak formatla."
        ),
        system=sonnet_system,
        temperature=temperature,
    )
    dur_sonnet = time.perf_counter() - t_sonnet

    return {
        "output": final_output,
        "model": f"{MODEL_R1} → {MODEL_SONNET}",
        "reasoning": r1_output,
        "duration_r1": dur_r1,
        "duration_sonnet": dur_sonnet,
    }


def _api_key_for(model: str) -> str | None:
    """Model adına göre doğru API key'i döndür."""
    if model.startswith("together_ai/"):
        return os.getenv("TOGETHERAI_API_KEY") or os.getenv("TOGETHER_API_KEY")
    return None  # Diğerleri (Anthropic vb.) LiteLLM'in kendi env okumayı kullanır


async def _acompletion_with_retry(
    model: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    timeout: int,
    max_deneme: int = 3,
) -> object:
    """
    LiteLLM acompletion — 3 deneme, üstel geri çekilme.
    Token sayısını loga yazar (maliyet takibi için).
    """
    import asyncio

    api_key = _api_key_for(model)

    for deneme in range(1, max_deneme + 1):
        try:
            kwargs = dict(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
            )
            if api_key:
                kwargs["api_key"] = api_key
            response = await litellm.acompletion(**kwargs)
            # Token sayısını logla
            if hasattr(response, "usage") and response.usage:
                logger.debug(
                    "token kullanımı — model=%s, giriş=%d, çıkış=%d",
                    model,
                    response.usage.prompt_tokens,
                    response.usage.completion_tokens,
                )
            return response
        except Exception as exc:
            # BadRequestError (kredi yetersizliği, geçersiz istek) → yeniden deneme anlamsız
            try:
                from litellm.exceptions import BadRequestError as _LiteBadReq
                if isinstance(exc, _LiteBadReq):
                    logger.error("LLM fatal hata, yeniden deneme yapılmıyor (model=%s): %s", model, exc)
                    raise
            except ImportError:
                pass
            if deneme == max_deneme:
                logger.error("LLM çağrısı başarısız (model=%s): %s", model, exc)
                raise
            bekle = 2 ** deneme
            logger.warning(
                "LLM çağrısı başarısız (model=%s, deneme=%d/%d), %ds sonra tekrar: %s",
                model, deneme, max_deneme, bekle, exc,
            )
            await asyncio.sleep(bekle)


def _mesajlari_hazirla(
    prompt: str,
    context: str = "",
    system: str = "",
) -> list[dict]:
    """LiteLLM messages formatı oluştur."""
    messages: list[dict] = []
    if system:
        messages.append({"role": "system", "content": system})
    if context:
        messages.append({"role": "user", "content": context})
        messages.append({"role": "assistant", "content": "Anladım, bağlamı inceledim."})
    messages.append({"role": "user", "content": prompt})
    return messages
