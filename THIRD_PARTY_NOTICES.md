# Third-Party Notices / 出典とライセンス

This pack is an extraction of parts of three upstream ComfyUI custom-node
packs. Node IDs and display names are intentionally kept identical to the
originals for workflow compatibility.

| Part | Upstream repository | Commit extracted | Licence |
| --- | --- | --- | --- |
| Google Translate nodes (`nodes/google_translate_node.py`, `web/js/google_translate_node.js`) | https://github.com/AlekPet/ComfyUI_Custom_Nodes_AlekPet | e0d57b1c0b75e091cff5120eb036c0f5e8118cd9 | MIT |
| Image Feed + Show Text (`nodes/show_text.py`, `web/js/imageFeed.js`, `web/js/showText.js`, `web/js/common/*`) | https://github.com/pythongosssss/ComfyUI-Custom-Scripts | 609f3afaa74b2f88ef9ce8d939626065e3247469 | MIT |
| Load Video UI (`nodes/load_video_ui.py`, `web/js/load_video_ui.js`) | https://github.com/WhatDreamsCost/WhatDreamsCost-ComfyUI | a3c809c8b593a74c2ddcd6c1f83ad85ebebe3c64 | GPL-3.0 |

## Licence of this pack as a whole

The Load Video UI code is licensed under the GNU General Public License
version 3 (GPL-3.0). Because this pack contains that code, **the pack as a
whole is distributed under GPL-3.0**; the full licence text is in
[`LICENSE`](LICENSE). The MIT-licensed parts remain available under MIT as
noted below. If you redistribute this pack (modified or not), you must
comply with GPL-3.0, including providing the corresponding source code.

## Modifications made during extraction

- Google Translate: frontend import paths adjusted to this pack's
  `web/js/` layout; an unused `makeModal` import (and with it the original
  993-line `utils.js` dependency) was dropped. The `Translator` client is
  created lazily on first use instead of at import time, so a
  client-initialisation failure cannot prevent node registration.
  v1.2.1: `translate()` gained a fallback chain -- when googletrans
  fails (e.g. the `TypeError` from `json.loads(None)` when Google
  rate-limits the free endpoint with HTTP 429, common on shared IPs
  such as Colab), it retries via `translate_a/single` with
  `client=dict-chrome-ex`, then `client=gtx`, and raises a clear
  `RuntimeError` if every route fails; the manual-translate route
  returns the original text plus an `error` field instead of a 500.
  The original pack's auto-installer
  (pip-installing dependencies on startup) was NOT included; use
  `requirements.txt` instead.
- Image Feed / Show Text: files unchanged apart from attribution headers.
  The original pack's JS symlink/install helper (`pysssss.py`) was NOT
  included; ComfyUI serves `web/` via `WEB_DIRECTORY`.
- Load Video UI: frontend import paths adjusted; **single-frame mode and
  four single-frame outputs added** (`single_frame_mode` /
  `single_frame_index` / `single_frame_index_2..4` inputs appended after
  the original inputs, `single_image_1..4` outputs appended after the
  original outputs, DOM controls in the trim area, `nodes/single_frame.py`
  helper); preview route restricted to video file extensions and chunked
  upload filename sanitised with `basename`; main-extraction sampling
  given a 1e-4s tolerance so float drift in the accumulated target time
  no longer drops one frame per range (v1.1.1).

---

## MIT License — AlekPet/ComfyUI_Custom_Nodes_AlekPet

MIT License

Copyright (c) 2023 Aleksey Petrov (AlekPet)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

## MIT License — pythongosssss/ComfyUI-Custom-Scripts

MIT License

Copyright (c) 2023 pythongosssss

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
---

## GPL-3.0 — WhatDreamsCost/WhatDreamsCost-ComfyUI

The Load Video UI code is Copyright (C) the WhatDreamsCost-ComfyUI
contributors and is licensed under the GNU General Public License version
3. The full licence text shipped with the upstream repository is included
verbatim in this pack as [`LICENSE`](LICENSE).
