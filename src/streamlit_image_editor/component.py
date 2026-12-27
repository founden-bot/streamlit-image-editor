from __future__ import annotations

import base64
import hashlib
import io
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import streamlit.components.v1 as components

ALL_TOOLS: tuple[str, ...] = (
    "select",
    "arrow",
    "line",
    "box",
    "ellipse",
    "pen",
    "highlight",
    "text",
    "step",
    "redact",
    "spotlight",
    "crop",
)

_FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
_component_func = components.declare_component(
    "streamlit_image_editor",
    path=str(_FRONTEND_DIR),
)

_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".avif": "image/avif",
    ".svg": "image/svg+xml",
}

_FORMAT_TO_MIME = {
    "png": "image/png",
    "image/png": "image/png",
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "image/jpeg": "image/jpeg",
    "webp": "image/webp",
    "image/webp": "image/webp",
}


def _sniff_mime(raw: bytes, fallback: str = "image/png") -> str:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if raw.startswith(b"BM"):
        return "image/bmp"
    return fallback


def _bytes_to_data_url(raw: bytes, mime: str | None = None) -> str:
    resolved = mime or _sniff_mime(raw)
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{resolved};base64,{encoded}"


def _encode_image(image: Any) -> tuple[str | None, str]:
    """Convert any supported Python image source to a browser-safe URL or data URL plus a stable content key."""
    if image is None:
        return None, "none"

    # String: URL, data URL, or filesystem path
    if isinstance(image, str):
        stripped = image.strip()
        if stripped.startswith(("data:", "http://", "https://", "/")):
            if stripped.startswith("/") and Path(stripped).is_file():
                raw = Path(stripped).read_bytes()
                mime = _MIME_BY_EXT.get(Path(stripped).suffix.lower())
                url = _bytes_to_data_url(raw, mime)
                return url, hashlib.sha256(raw).hexdigest()[:16]
            return stripped, hashlib.sha256(stripped.encode("utf-8")).hexdigest()[:16]
        p = Path(stripped)
        if p.is_file():
            raw = p.read_bytes()
            mime = _MIME_BY_EXT.get(p.suffix.lower())
            url = _bytes_to_data_url(raw, mime)
            return url, hashlib.sha256(raw).hexdigest()[:16]
        raise FileNotFoundError(f"Image path does not exist and is not an HTTP/data URL: {image!r}")

    if isinstance(image, Path):
        if not image.is_file():
            raise FileNotFoundError(f"Image file not found: {image}")
        raw = image.read_bytes()
        mime = _MIME_BY_EXT.get(image.suffix.lower())
        return _bytes_to_data_url(raw, mime), hashlib.sha256(raw).hexdigest()[:16]

    if isinstance(image, (bytes, bytearray, memoryview)):
        raw = bytes(image)
        return _bytes_to_data_url(raw), hashlib.sha256(raw).hexdigest()[:16]

    # Streamlit UploadedFile, io.BytesIO, or file-like object
    if hasattr(image, "getvalue") and callable(image.getvalue):
        raw = bytes(image.getvalue())
        mime = getattr(image, "type", None) or None
        return _bytes_to_data_url(raw, mime), hashlib.sha256(raw).hexdigest()[:16]

    if hasattr(image, "read") and callable(image.read):
        pos = image.tell() if hasattr(image, "tell") and callable(image.tell) else None
        raw = image.read()
        if pos is not None and hasattr(image, "seek") and callable(image.seek):
            image.seek(pos)
        if not isinstance(raw, (bytes, bytearray)):
            raise TypeError("File-like image object must return bytes when read().")
        raw_bytes = bytes(raw)
        return _bytes_to_data_url(raw_bytes), hashlib.sha256(raw_bytes).hexdigest()[:16]

    # PIL.Image.Image (duck-typed to keep Pillow optional)
    if hasattr(image, "save") and callable(image.save) and hasattr(image, "size") and hasattr(image, "mode"):
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        raw = buf.getvalue()
        return _bytes_to_data_url(raw, "image/png"), hashlib.sha256(raw).hexdigest()[:16]

    # numpy.ndarray (duck-typed to keep NumPy optional)
    if hasattr(image, "__array_interface__") or type(image).__name__ == "ndarray":
        try:
            import numpy as np
            from PIL import Image
        except ImportError as exc:
            raise ImportError(
                "Passing a NumPy array requires 'pillow' and 'numpy'. "
                "Install them with: pip install \"streamlit-image-editor[numpy]\""
            ) from exc
        arr = np.asarray(image)
        if arr.ndim not in (2, 3):
            raise ValueError(f"Expected a 2D or 3D image array, got shape {arr.shape}.")
        if np.issubdtype(arr.dtype, np.floating):
            arr = np.clip(arr * (255.0 if arr.max(initial=0.0) <= 1.0 else 1.0), 0, 255).astype(np.uint8)
        elif arr.dtype != np.uint8:
            arr = np.clip(arr, 0, 255).astype(np.uint8)
        pil_img = Image.fromarray(arr)
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        raw = buf.getvalue()
        return _bytes_to_data_url(raw, "image/png"), hashlib.sha256(raw).hexdigest()[:16]

    raise TypeError(
        f"Unsupported image type {type(image).__name__!r}. "
        "Pass a PIL.Image, numpy.ndarray, bytes, UploadedFile, Path, or URL."
    )


@dataclass(frozen=True)
class EditorResult:
    """Flattened image and structured annotation state returned when the user clicks Done."""

    data_url: str
    mime_type: str
    width: int
    height: int
    state: dict[str, Any]
    save_id: str = ""

    @property
    def bytes(self) -> bytes:
        """Raw exported image bytes (PNG, JPEG, or WebP)."""
        if "," not in self.data_url:
            return b""
        _, b64 = self.data_url.split(",", 1)
        return base64.b64decode(b64)

    @property
    def png_bytes(self) -> bytes:
        """Alias for `.bytes` (PNG when output_format='png')."""
        return self.bytes

    @property
    def image(self) -> Any:
        """Exported image decoded as a PIL.Image.Image (requires Pillow)."""
        try:
            from PIL import Image
        except ImportError as exc:
            raise ImportError(
                "Accessing result.image requires Pillow. "
                "Install it with: pip install \"streamlit-image-editor[pil]\""
            ) from exc
        return Image.open(io.BytesIO(self.bytes))

    @property
    def numpy(self) -> Any:
        """Exported image decoded as a uint8 numpy.ndarray (requires NumPy and Pillow)."""
        try:
            import numpy as np
        except ImportError as exc:
            raise ImportError(
                "Accessing result.numpy requires NumPy and Pillow. "
                "Install them with: pip install \"streamlit-image-editor[numpy]\""
            ) from exc
        return np.asarray(self.image)

    @property
    def shapes(self) -> list[dict[str, Any]]:
        """All drawn annotation shapes in plain dictionary form."""
        raw = self.state.get("shapes") if isinstance(self.state, dict) else None
        return list(raw) if isinstance(raw, list) else []

    @property
    def boxes(self) -> list[dict[str, Any]]:
        """Rectangular shapes (box, ellipse, redact, spotlight) with pixel and normalized [0, 1] bounds."""
        w_img = float(self.state.get("width") or self.width or 1)
        h_img = float(self.state.get("height") or self.height or 1)
        out: list[dict[str, Any]] = []
        for s in self.shapes:
            if not isinstance(s, dict):
                continue
            kind = s.get("kind")
            if kind in ("box", "ellipse", "redact", "spotlight") and all(k in s for k in ("x", "y", "w", "h")):
                x, y, w, h = float(s["x"]), float(s["y"]), float(s["w"]), float(s["h"])
                out.append(
                    {
                        "id": s.get("id"),
                        "kind": kind,
                        "x": x,
                        "y": y,
                        "w": w,
                        "h": h,
                        "x_norm": round(x / w_img, 6),
                        "y_norm": round(y / h_img, 6),
                        "w_norm": round(w / w_img, 6),
                        "h_norm": round(h / h_img, 6),
                        "color": s.get("color"),
                        "style": s.get("style"),
                    }
                )
        return out


def image_editor(
    image: Any = None,
    *,
    tools: Sequence[str] | None = None,
    tool: str | None = None,
    colors: Sequence[str] | None = None,
    color: str | None = None,
    size: int | None = None,
    redact_style: str = "solid",
    crop_ratio: str | None = None,
    crop_ratios: Sequence[str] | None = None,
    state: Mapping[str, Any] | None = None,
    output_format: str = "png",
    output_quality: float = 0.92,
    max_width: int | None = None,
    max_height: int | None = None,
    theme: str = "auto",
    language: str | None = None,
    strings: Mapping[str, str] | None = None,
    cancel_button: bool = False,
    height: int = 560,
    license_key: str | None = None,
    key: str | None = None,
) -> EditorResult | None:
    """Render the interactive SnapApp image annotation and Safe Redact editor in Streamlit.

    Returns an `EditorResult` once the user presses **Done**, or `None` before they save.
    """
    if tools is not None:
        invalid = [t for t in tools if t not in ALL_TOOLS]
        if invalid:
            raise ValueError(f"Unknown tool(s): {invalid}. Valid tools: {list(ALL_TOOLS)}")
    if redact_style not in ("solid", "mosaic", "blur"):
        raise ValueError(f"redact_style must be 'solid', 'mosaic', or 'blur', got {redact_style!r}")
    if theme not in ("auto", "light", "dark"):
        raise ValueError(f"theme must be 'auto', 'light', or 'dark', got {theme!r}")

    fmt_key = output_format.lower().strip()
    if fmt_key not in _FORMAT_TO_MIME:
        raise ValueError(f"Unsupported output_format {output_format!r}. Use 'png', 'jpeg', or 'webp'.")
    mime_type = _FORMAT_TO_MIME[fmt_key]

    image_src, image_key = _encode_image(image)
    resolved_license = license_key if license_key is not None else os.environ.get("SNAPAPP_ANNOTATE_LICENSE_KEY")

    output_opts: dict[str, Any] = {"type": mime_type}
    if mime_type in ("image/jpeg", "image/webp"):
        output_opts["quality"] = max(0.05, min(1.0, float(output_quality)))
    if max_width is not None:
        output_opts["maxWidth"] = int(max_width)
    if max_height is not None:
        output_opts["maxHeight"] = int(max_height)

    options: dict[str, Any] = {
        "redactStyle": redact_style,
        "cancelButton": bool(cancel_button),
        "doneButton": True,
        "output": output_opts,
    }
    if tools is not None:
        options["tools"] = list(tools)
    if tool is not None:
        options["tool"] = tool
    if colors is not None:
        options["colors"] = list(colors)
    if color is not None:
        options["color"] = color
    if size is not None:
        options["size"] = max(1, min(4, int(size)))
    if crop_ratio is not None:
        options["cropRatio"] = crop_ratio
    if crop_ratios is not None:
        options["cropRatios"] = list(crop_ratios)
    if state is not None:
        options["state"] = dict(state)
    if language is not None:
        options["language"] = language
    if strings is not None:
        options["strings"] = dict(strings)
    if resolved_license:
        options["licenseKey"] = resolved_license

    raw = _component_func(
        image=image_src,
        imageKey=image_key,
        options=options,
        theme=theme,
        height=max(320, int(height)),
        key=key,
        default=None,
    )

    if not isinstance(raw, dict) or raw.get("action") != "save" or not raw.get("dataUrl"):
        return None

    return EditorResult(
        data_url=str(raw["dataUrl"]),
        mime_type=str(raw.get("mimeType") or mime_type),
        width=int(raw.get("width") or 0),
        height=int(raw.get("height") or 0),
        state=dict(raw.get("state") or {}),
        save_id=str(raw.get("saveId") or ""),
    )
