# streamlit-image-editor

Interactive image annotation, cropping, numbered steps, and **irreversible Safe Redact** for **Streamlit** (`1.20` through `1.69+`, Python `3.9–3.13+`).

Built as a modern, zero-dependency replacement for abandoned canvas plugins like `streamlit-drawable-canvas` (which breaks on modern Streamlit because it imports private internal APIs). Everything runs **100% locally in the browser** with zero CDN requests and zero image uploads: suitable for healthcare, legal, QA, computer vision, and air-gapped enterprise Streamlit apps.

![SnapApp Image Editor running inside Streamlit with arrows, numbered steps, and Safe Redact](https://raw.githubusercontent.com/founden-bot/streamlit-image-editor/main/docs/screenshot.png)

- **Live interactive demo & docs:** [https://snapapp.im/annotate/streamlit](https://snapapp.im/annotate/streamlit)
- **Full editor API reference:** [https://snapapp.im/annotate/docs](https://snapapp.im/annotate/docs)
- **Commercial license ($199 once, offline key):** [https://snapapp.im/annotate/streamlit#license](https://snapapp.im/annotate/streamlit#license)

## Install

```bash
pip install streamlit-image-editor
```

Optional extras for `result.image` (`PIL.Image`) and `result.numpy` (`numpy.ndarray`):

```bash
pip install "streamlit-image-editor[pil]"
# or with NumPy
pip install "streamlit-image-editor[numpy]"
```

## Quick start

```python
import streamlit as st
from streamlit_image_editor import image_editor

uploaded = st.file_uploader("Upload a screenshot or photo", type=["png", "jpg", "jpeg", "webp"])

if uploaded is not None:
    result = image_editor(
        uploaded,
        tools=["arrow", "box", "step", "text", "redact", "crop"],
        redact_style="mosaic",
        height=600,
    )

    if result is not None:
        st.image(result.png_bytes, caption=f"Annotated ({result.width}x{result.height})")
        st.download_button(
            "Download PNG",
            data=result.png_bytes,
            file_name="annotated.png",
            mime=result.mime_type,
        )
        st.json(result.state)  # Structured shapes & bounding boxes
```

## What it accepts and returns

**Accepted `image` inputs:**
- `PIL.Image.Image`
- `numpy.ndarray` (RGB, RGBA, or grayscale, `uint8` or `float` in `[0, 1]`)
- `bytes` / `bytearray` / `io.BytesIO` / `st.file_uploader` `UploadedFile`
- `str` / `pathlib.Path` (local file path, `https://` URL, or `data:image/...` URL)

**Returned `EditorResult` (when the user presses Done, `None` before):**
- `result.bytes` / `result.png_bytes`: finished flattened image bytes (`PNG`, `JPEG`, or `WebP`)
- `result.image`: lazy `PIL.Image.Image` (requires `pillow`)
- `result.numpy`: lazy `numpy.ndarray` (requires `numpy` and `pillow`)
- `result.data_url`: `data:image/...;base64,...` string
- `result.width`, `result.height`: output pixel dimensions
- `result.state`: serializable `dict` (`AnnotationState`) you can pass back into `state=` to re-edit non-destructively
- `result.boxes`: list of rectangular shapes (`box`, `ellipse`, `redact`, `spotlight`) with pixel and normalized `[0, 1]` coordinates for ML / CV pipelines

## Pixel-destroying Safe Redact

Unlike CSS blurs or reversible overlay rectangles, the `redact` tool (`solid`, `mosaic`, or `blur`) permanently replaces the underlying pixels in the exported PNG/JPEG/WebP before the bytes are returned to Python. Nothing under the redaction can be recovered from the saved file.

## Re-editing annotations & bounding boxes

```python
# Pass result.state back in later to let reviewers move or delete shapes non-destructively
result = image_editor(
    original_image,
    state=st.session_state.get("saved_state"),
    tools=["select", "box", "arrow", "step", "text", "redact"],
)
if result is not None:
    st.session_state["saved_state"] = result.state
    for box in result.boxes:
        st.write(box["kind"], box["x"], box["y"], box["w"], box["h"])
```

## Tools & options

All 12 tools are included: `select`, `arrow`, `line`, `box`, `ellipse`, `pen`, `highlight`, `text`, `step` (numbered 1-2-3 badges), `redact` (`solid`, `mosaic`, `blur`), `spotlight`, and `crop` (with rotate, flip, and aspect ratios).

Automatic dark/light theme sync with Streamlit (`theme="auto"`), 24 interface languages (`language="de"`, `"ja"`, `"ar"`, etc.), keyboard shortcuts, and full Undo/Redo.

## Free use & commercial license

- **Free** in any private or commercial Streamlit app, with every tool unlocked. The editor corner shows a small **SnapApp** mark; exported images never carry a watermark.
- **Remove the mark** with a one-time offline license key (no per-seat fee, unlimited developers, instant Stripe invoice with company VAT/EIN):
  - **One product:** `$199` once
  - **All your products:** `$499` once
  - **Tools for developers:** `$1,490` once

Pass `license_key="..."` or set the `SNAPAPP_ANNOTATE_LICENSE_KEY` environment variable. Get a key at [snapapp.im/annotate/streamlit#license](https://snapapp.im/annotate/streamlit#license).

Made by [SnapApp](https://snapapp.im) (O-mega Enterprise, Inc.). Questions: hello@snapapp.im

## Agency & Creator Partner Program (30% Commission)

Building client apps, starter kits, or developer tutorials? Earn **30%** on every referred SnapApp Annotate license (**$59.70** One Product / **$149.70** Studio / **$447** Tools for Developers; 60-day cookie, instant self-serve link, monthly payout from $25) at [snapapp.im/creators](https://snapapp.im/creators?utm_source=github&utm_medium=readme&utm_campaign=framework-partner).
