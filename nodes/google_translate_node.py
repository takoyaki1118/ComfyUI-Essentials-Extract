# Google Translate nodes, extracted from AlekPet/ComfyUI_Custom_Nodes_AlekPet
# (https://github.com/AlekPet/ComfyUI_Custom_Nodes_AlekPet), MIT License.
# Copyright (c) 2023 Aleksey Petrov (AlekPet). See ../THIRD_PARTY_NOTICES.md.
import os
import requests
import json
from server import PromptServer
from aiohttp import web
from googletrans import Translator, LANGUAGES

### =====  GoogleTranslate Nodes [googletrans module]  ===== ###
# NOTE (extraction pack): the Translator is created lazily on first use
# instead of at import time, so a client-initialisation failure (e.g. a
# malformed proxy environment variable) cannot prevent node registration.
# v1.2.1: translate() falls back to translate_a/single (client=
# dict-chrome-ex, then gtx) when googletrans fails -- e.g. the cryptic
# TypeError from json.loads(None) when Google rate-limits the free
# endpoint (HTTP 429 on shared IPs such as Colab) -- and raises a clear
# RuntimeError if every route fails.
translator = None


def _get_translator():
    global translator
    if translator is None:
        translator = Translator()
    return translator

google_translation_key = os.environ.get("GOOGLE_TRANSLATION_API_KEY")


# Manual tranlsate prompts
@PromptServer.instance.routes.post("/alekpet/translate_manual")
async def translate_manual(request):
    json_data = await request.json()
    prompt = json_data.get("prompt", "")

    if "prompt" in json_data and "srcTrans" in json_data and "toTrans" in json_data:
        prompt = json_data.get("prompt")
        srcTrans = json_data.get("srcTrans")
        toTrans = json_data.get("toTrans")

        try:
            translate_text_prompt = translate(prompt, srcTrans, toTrans)
        except Exception as e:
            # Keep the original text in the widget and report the error
            # instead of failing the request with a 500.  Older JS that
            # does not know the "error" field just re-sets the original
            # text, which is a no-op.
            return web.json_response(
                {"translate_prompt": prompt, "error": str(e)}
            )

        return web.json_response({"translate_prompt": translate_text_prompt})

    return web.json_response({"translate_prompt": prompt})


# Translate used Google API_KEY
class TranslationResult:
    def __init__(self, text=""):
        self.text = text

    def translate_by_key(text, src, dest):
        url = f"https://translation.googleapis.com/language/translate/v2?key={google_translation_key}"

        data = {"q": text, "target": dest}

        resp = requests.post(url, data=data)
        resp_data = json.loads(resp.text)

        if "translations" in resp_data.get("data", {}):
            translations = resp_data["data"]["translations"]
            if translations:
                translated_text = translations[0]["translatedText"]
                return TranslationResult(translated_text)

        return TranslationResult("")


### =====  Fallback via translate_a/single (extraction pack addition)  ===== ###
# googletrans-py parses the free web endpoint response assuming a fixed
# shape; when Google rate-limits/blocks the client IP (common on shared
# IPs such as Colab, HTTP 429), the payload comes back in a different
# shape and googletrans dies with a cryptic
# "TypeError: the JSON object must be str, bytes or bytearray, not NoneType"
# (json.loads(data[0][2]) where data[0][2] is None).
# As a fallback we call the translate_a/single endpoint directly with
# other client ids, which are rate-limited independently.

_FALLBACK_CLIENTS = ("dict-chrome-ex", "gtx")
_FALLBACK_URL = "https://translate.googleapis.com/translate_a/single"
_FALLBACK_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
# googletrans language codes that translate_a/single spells differently.
_LANG_CODE_MAP = {
    "zh-cn": "zh-CN",
    "zh-tw": "zh-TW",
    "iw": "he",  # Hebrew (legacy code)
    "jw": "jv",  # Javanese (legacy code)
}
_CHUNK_LIMIT = 1500  # keep the GET URL well within length limits


def _map_lang_code(code):
    return _LANG_CODE_MAP.get(code, code)


def _split_text(text, limit=_CHUNK_LIMIT):
    """Split text into chunks of at most ``limit`` chars, preferring
    newline / sentence boundaries.  Concatenating the chunks reproduces
    the original text exactly."""
    chunks = []
    rest = text
    while len(rest) > limit:
        window = rest[:limit]
        cut = -1
        for sep in ("\n", "。", "！", "？", ". ", "! ", "? "):
            idx = window.rfind(sep)
            if idx > cut:
                cut = idx + len(sep)
        if cut < limit // 2:
            idx = window.rfind(" ")
            cut = idx + 1 if idx >= limit // 2 else limit
        chunks.append(rest[:cut])
        rest = rest[cut:]
    if rest:
        chunks.append(rest)
    return chunks


def _translate_via_single_endpoint(prompt, srcTrans, toTrans, client):
    """Translate via translate_a/single with the given client id.

    Raises on HTTP errors, malformed payloads and empty results so the
    caller can move on to the next route."""
    translated_parts = []
    for chunk in _split_text(prompt):
        if chunk.strip() == "":
            translated_parts.append(chunk)
            continue
        resp = requests.get(
            _FALLBACK_URL,
            params={
                "client": client,
                "sl": _map_lang_code(srcTrans),
                "tl": _map_lang_code(toTrans),
                "dt": "t",
                "q": chunk,
            },
            headers=_FALLBACK_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        segments = data[0] if isinstance(data, list) and data else None
        if not segments:
            raise ValueError(
                f"unexpected translate_a/single response (client={client}): "
                f"{str(data)[:200]}"
            )
        text = "".join(
            seg[0] for seg in segments if isinstance(seg, list) and seg and seg[0]
        )
        if not text:
            raise ValueError(
                f"empty translation from translate_a/single (client={client})"
            )
        translated_parts.append(text)
    return "".join(translated_parts)


def _translation_failed_error(errors):
    detail = "; ".join(errors)
    return RuntimeError(
        "Google Translate に失敗しました（全ての経路でエラー）。"
        "無料エンドポイントがレート制限/ブロック（HTTP 429等）されている"
        "可能性があります（Colab等の共有IPで起きやすい）。"
        "時間をおいて再実行するか、環境変数 GOOGLE_TRANSLATION_API_KEY に"
        "公式 Cloud Translation API キーを設定してください。"
        f" 詳細: {detail}"
    )


def translate(prompt, srcTrans=None, toTrans=None):
    if not srcTrans:
        srcTrans = "auto"

    if not toTrans:
        toTrans = "en"

    if not prompt or prompt.strip() == "":
        return ""

    if google_translation_key:
        # Official API only; surface failures clearly instead of
        # silently returning an empty/untranslated prompt.
        try:
            result = TranslationResult.translate_by_key(
                prompt, src=srcTrans, dest=toTrans
            )
        except Exception as e:
            raise _translation_failed_error(
                [f"official API: {type(e).__name__}: {e}"]
            ) from e
        if not result.text:
            raise _translation_failed_error(
                ["official API: empty translation (check API key / quota)"]
            )
        return result.text

    errors = []

    # 1) googletrans (original route)
    try:
        result = _get_translator().translate(prompt, src=srcTrans, dest=toTrans)
        if result is not None and getattr(result, "text", ""):
            return result.text
        errors.append("googletrans: empty translation")
    except Exception as e:
        errors.append(f"googletrans: {type(e).__name__}: {e}")

    # 2) translate_a/single with independently rate-limited client ids
    for client in _FALLBACK_CLIENTS:
        try:
            text = _translate_via_single_endpoint(
                prompt, srcTrans, toTrans, client
            )
        except Exception as e:
            errors.append(
                f"translate_a/single client={client}: {type(e).__name__}: {e}"
            )
            continue
        print(
            "[ComfyUI-Essentials-Extract] googletrans route failed "
            f"({errors[0]}); fell back to translate_a/single "
            f"client={client}."
        )
        return text

    raise _translation_failed_error(errors)


class GoogleTranslateCLIPTextEncodeNode:

    @classmethod
    def INPUT_TYPES(self):
        return {
            "required": {
                "from_translate": (
                    ["auto"] + list(LANGUAGES.keys()),
                    {"default": "auto"},
                ),
                "to_translate": (list(LANGUAGES.keys()), {"default": "en"}),
                "manual_translate": ("BOOLEAN", {"default": False}),
                "text": ("STRING", {"multiline": True, "placeholder": "Input prompt"}),
                "clip": ("CLIP",),
            }
        }

    RETURN_TYPES = (
        "CONDITIONING",
        "STRING",
    )
    FUNCTION = "translate_text"
    DESCRIPTION = "This is a node that translates the prompt into another language using Google Translate."
    CATEGORY = "AlekPet Nodes/conditioning"

    def translate_text(self, **kwargs):
        from_translate = kwargs.get("from_translate")
        to_translate = kwargs.get("to_translate")
        manual_translate = kwargs.get("manual_translate", False)
        text = kwargs.get("text")
        clip = kwargs.get("clip")

        text_tranlsated = (
            translate(text, from_translate, to_translate)
            if not manual_translate
            else text
        )
        tokens = clip.tokenize(text_tranlsated)
        cond, pooled = clip.encode_from_tokens(tokens, return_pooled=True)
        return ([[cond, {"pooled_output": pooled}]], text_tranlsated)


class GoogleTranslateTextNode(GoogleTranslateCLIPTextEncodeNode):

    @classmethod
    def INPUT_TYPES(self):
        return_types = super().INPUT_TYPES()
        del return_types["required"]["clip"]
        return return_types

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "translate_text"

    CATEGORY = "AlekPet Nodes/text"

    def translate_text(self, **kwargs):
        from_translate = kwargs.get("from_translate")
        to_translate = kwargs.get("to_translate")
        manual_translate = kwargs.get("manual_translate", False)
        text = kwargs.get("text")

        text_tranlsated = (
            translate(text, from_translate, to_translate)
            if not manual_translate
            else text
        )
        return (text_tranlsated,)


### =====  GoogleTranslate Nodes [googletrans module] -> end ===== ###
