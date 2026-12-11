"""ComfyUI-Essentials-Extract

Minimal extraction pack containing only:
  - Google Translate nodes      (from AlekPet/ComfyUI_Custom_Nodes_AlekPet, MIT)
  - Image Feed + Show Text      (from pythongosssss/ComfyUI-Custom-Scripts, MIT)
  - Load Video UI (+ single-frame mode)
                                (from WhatDreamsCost/WhatDreamsCost-ComfyUI, GPL-3.0)

Because the Load Video UI code is GPL-3.0, this pack as a whole is
distributed under GPL-3.0.  See README.md and THIRD_PARTY_NOTICES.md.

Node IDs and display names are kept identical to the original packs so
existing workflows keep working.  Do NOT install this pack alongside
the original packs: the duplicate node IDs / server routes / frontend
extensions will conflict.
"""

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}


def _register(mappings, display_names):
    NODE_CLASS_MAPPINGS.update(mappings)
    NODE_DISPLAY_NAME_MAPPINGS.update(display_names)


# --- Google Translate (AlekPet) -------------------------------------------
try:
    from .nodes.google_translate_node import (
        GoogleTranslateCLIPTextEncodeNode,
        GoogleTranslateTextNode,
    )

    _register(
        {
            "GoogleTranslateCLIPTextEncodeNode": GoogleTranslateCLIPTextEncodeNode,
            "GoogleTranslateTextNode": GoogleTranslateTextNode,
        },
        {
            "GoogleTranslateCLIPTextEncodeNode": "Google Translate CLIP Text Encode Node",
            "GoogleTranslateTextNode": "Google Translate Text Node",
        },
    )
except Exception as e:  # e.g. googletrans-py not installed yet
    print(f"[ComfyUI-Essentials-Extract] GoogleTranslate nodes not loaded: {e}")

# --- Show Text (pythongosssss) --------------------------------------------
# Image Feed is a frontend-only extension (web/js/imageFeed.js); it has
# no Python node.
try:
    from .nodes.show_text import ShowText

    _register(
        {"ShowText|pysssss": ShowText},
        {"ShowText|pysssss": "Show Text 🐍"},
    )
except Exception as e:
    print(f"[ComfyUI-Essentials-Extract] ShowText node not loaded: {e}")

# --- Load Video UI (WhatDreamsCost) ---------------------------------------
try:
    from .nodes.load_video_ui import LoadVideoUI

    _register(
        {"LoadVideoUI": LoadVideoUI},
        {"LoadVideoUI": "Load Video UI"},
    )
except Exception as e:  # e.g. PyAV (av) not installed yet
    print(f"[ComfyUI-Essentials-Extract] LoadVideoUI node not loaded: {e}")

WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
