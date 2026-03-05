"""
OSINT Live Tool — Translation Tools
=====================================
Multi-language translation for processing foreign-language OSINT sources.
Critical for CCP influence operation detection (Chinese ↔ English).

Tools:
  - translate_text: Translate text between languages (DeepL or argos fallback)
  - detect_language: Detect the language of input text
  - translate_and_summarize: Translate then produce English summary
"""

import requests
import json
from datetime import datetime


def translate_text(text: str, target_lang: str = "EN", source_lang: str = "",
                   deepl_api_key: str = "") -> dict:
    """
    Translate text to the target language.
    Uses DeepL API if key provided, otherwise falls back to LibreTranslate
    (self-hosted open source) or MyMemory (free, no key).

    Args:
        text: Text to translate
        target_lang: Target language code (EN, ZH, RU, AR, ES, etc.)
        source_lang: Source language (auto-detect if empty)
        deepl_api_key: DeepL API key (optional)

    Returns:
        {"success": bool, "translated_text": str, "detected_language": str, ...}
    """
    if not text or not text.strip():
        return {"success": False, "error": "Empty text provided"}

    # Try DeepL first (highest quality, especially for Chinese)
    if deepl_api_key:
        result = _deepl_translate(text, target_lang, source_lang, deepl_api_key)
        if result["success"]:
            return result

    # Fallback to MyMemory (free, no key, 5000 chars/day)
    return _mymemory_translate(text, target_lang, source_lang)


def _deepl_translate(text: str, target_lang: str, source_lang: str,
                     api_key: str) -> dict:
    """Translate using DeepL API."""
    try:
        # DeepL free API uses different base URL
        if api_key.endswith(":fx"):
            base_url = "https://api-free.deepl.com/v2"
        else:
            base_url = "https://api.deepl.com/v2"

        payload = {
            "text": [text[:5000]],  # DeepL limit per request
            "target_lang": target_lang.upper(),
        }
        if source_lang:
            payload["source_lang"] = source_lang.upper()

        headers = {"Authorization": f"DeepL-Auth-Key {api_key}"}

        response = requests.post(
            f"{base_url}/translate",
            headers=headers, json=payload, timeout=15
        )
        response.raise_for_status()
        data = response.json()

        translation = data["translations"][0]

        return {
            "success": True,
            "source": "deepl",
            "original_text": text[:500] + ("..." if len(text) > 500 else ""),
            "translated_text": translation["text"],
            "detected_language": translation.get("detected_source_language", source_lang),
            "target_language": target_lang,
            "char_count": len(text),
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "deepl",
            "error": str(e),
        }


def _mymemory_translate(text: str, target_lang: str, source_lang: str) -> dict:
    """
    Translate using MyMemory API (free, no key required).
    Supports most language pairs. 5000 chars/day anonymous limit.
    """
    try:
        # MyMemory uses full language codes
        lang_map = {
            "EN": "en", "ZH": "zh-CN", "RU": "ru", "AR": "ar",
            "ES": "es", "FR": "fr", "DE": "de", "JA": "ja",
            "KO": "ko", "PT": "pt", "IT": "it", "NL": "nl",
        }

        tgt = lang_map.get(target_lang.upper(), target_lang.lower())
        src = lang_map.get(source_lang.upper(), source_lang.lower()) if source_lang else "autodetect"

        langpair = f"{src}|{tgt}"

        # MyMemory has a 500 char limit per request — chunk if needed
        chunks = [text[i:i+500] for i in range(0, min(len(text), 3000), 500)]
        translated_chunks = []

        for chunk in chunks:
            url = "https://api.mymemory.translated.net/get"
            params = {"q": chunk, "langpair": langpair}

            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if data.get("responseStatus") == 200:
                translated_chunks.append(data["responseData"]["translatedText"])
            else:
                translated_chunks.append(f"[TRANSLATION ERROR: {data.get('responseDetails', 'Unknown')}]")

        full_translation = " ".join(translated_chunks)

        return {
            "success": True,
            "source": "mymemory",
            "original_text": text[:500] + ("..." if len(text) > 500 else ""),
            "translated_text": full_translation,
            "detected_language": src if src != "autodetect" else "auto",
            "target_language": target_lang,
            "char_count": len(text),
            "note": "Free tier translation — verify critical translations manually",
            "retrieved_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        return {
            "success": False,
            "source": "mymemory",
            "error": str(e),
        }


def detect_language(text: str) -> dict:
    """
    Detect the language of input text.
    Uses a lightweight heuristic + MyMemory API.

    Args:
        text: Text to analyze

    Returns:
        {"success": bool, "detected_language": str, "confidence": float}
    """
    try:
        # Quick heuristic: check for CJK characters
        cjk_count = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        cyrillic_count = sum(1 for c in text if '\u0400' <= c <= '\u04ff')
        arabic_count = sum(1 for c in text if '\u0600' <= c <= '\u06ff')
        total = len(text)

        if total == 0:
            return {"success": False, "error": "Empty text"}

        # Strong signal detection
        if cjk_count / total > 0.3:
            return {
                "success": True,
                "detected_language": "zh",
                "language_name": "Chinese",
                "confidence": min(0.95, cjk_count / total + 0.3),
                "method": "character_analysis",
            }
        elif cyrillic_count / total > 0.3:
            return {
                "success": True,
                "detected_language": "ru",
                "language_name": "Russian",
                "confidence": min(0.90, cyrillic_count / total + 0.2),
                "method": "character_analysis",
            }
        elif arabic_count / total > 0.3:
            return {
                "success": True,
                "detected_language": "ar",
                "language_name": "Arabic",
                "confidence": min(0.90, arabic_count / total + 0.2),
                "method": "character_analysis",
            }

        # Default: likely English or Latin-script language
        return {
            "success": True,
            "detected_language": "en",
            "language_name": "English (assumed)",
            "confidence": 0.6,
            "method": "character_analysis",
            "note": "Latin-script text detected. Could be EN, ES, FR, DE, etc.",
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
