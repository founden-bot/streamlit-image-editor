from __future__ import annotations

import base64
import io
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

from streamlit_image_editor import ALL_TOOLS, EditorResult, image_editor
from streamlit_image_editor.component import _encode_image


def _make_pil(w: int = 80, h: int = 60, color=(20, 120, 220)) -> Image.Image:
    return Image.new("RGB", (w, h), color=color)


def _make_png_bytes(w: int = 80, h: int = 60) -> bytes:
    buf = io.BytesIO()
    _make_pil(w, h).save(buf, format="PNG")
    return buf.getvalue()


def test_encode_all_input_types(tmp_path: Path):
    # PIL
    url, k1 = _encode_image(_make_pil())
    assert url and url.startswith("data:image/png;base64,")
    assert len(k1) == 16

    # NumPy uint8 and float32
    arr_u8 = np.zeros((40, 50, 3), dtype=np.uint8)
    arr_u8[:, :, 0] = 200
    url_u8, k2 = _encode_image(arr_u8)
    assert url_u8 and url_u8.startswith("data:image/png;base64,")
    assert k2 != k1

    arr_f = np.ones((20, 30, 3), dtype=np.float32) * 0.5
    url_f, _ = _encode_image(arr_f)
    assert url_f and url_f.startswith("data:image/png;base64,")

    # Raw bytes & BytesIO
    raw = _make_png_bytes()
    url_b, kb = _encode_image(raw)
    assert url_b and url_b.startswith("data:image/png;base64,")

    bio = io.BytesIO(raw)
    url_io, kio = _encode_image(bio)
    assert kb == kio
    assert url_io == url_b

    # Path & str path
    img_path = tmp_path / "sample.png"
    img_path.write_bytes(raw)
    url_p, kp = _encode_image(img_path)
    url_s, ks = _encode_image(str(img_path))
    assert kp == ks == kb
    assert url_p == url_s

    # HTTPS URL passthrough
    ext, _ = _encode_image("https://snapapp.im/images/example.png")
    assert ext == "https://snapapp.im/images/example.png"

    # None
    none_url, none_k = _encode_image(None)
    assert none_url is None and none_k == "none"


def test_editor_result_properties():
    raw = _make_png_bytes(100, 50)
    data_url = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    res = EditorResult(
        data_url=data_url,
        mime_type="image/png",
        width=100,
        height=50,
        state={
            "version": 1,
            "width": 100,
            "height": 50,
            "crop": None,
            "shapes": [
                {"id": "1", "kind": "box", "x": 10, "y": 5, "w": 40, "h": 20, "color": "#e5322d", "size": 3, "filled": False},
                {"id": "2", "kind": "redact", "x": 50, "y": 25, "w": 30, "h": 10, "color": "#111827", "size": 3, "style": "mosaic"},
                {"id": "3", "kind": "arrow", "x1": 0, "y1": 0, "x2": 10, "y2": 10, "color": "#0075de", "size": 3},
            ],
        },
        save_id="abc",
    )
    assert res.bytes == raw
    assert res.png_bytes == raw
    assert res.image.size == (100, 50)
    assert res.numpy.shape == (50, 100, 3)
    assert len(res.shapes) == 3
    assert len(res.boxes) == 2
    assert res.boxes[0]["kind"] == "box"
    assert res.boxes[0]["x_norm"] == 0.1
    assert res.boxes[1]["kind"] == "redact"
    assert res.boxes[1]["style"] == "mosaic"


def test_validation_and_env_license_key(monkeypatch):
    with pytest.raises(ValueError, match="Unknown tool"):
        image_editor(_make_pil(), tools=["arrow", "bogus"])

    with pytest.raises(ValueError, match="redact_style"):
        image_editor(_make_pil(), redact_style="invalid")

    with pytest.raises(ValueError, match="output_format"):
        image_editor(_make_pil(), output_format="tiff")

    monkeypatch.setenv("SNAPAPP_ANNOTATE_LICENSE_KEY", "test-key-123")
    with patch("streamlit_image_editor.component._component_func") as mock_fn:
        mock_fn.return_value = None
        out = image_editor(_make_pil(), tools=["arrow", "redact"], redact_style="mosaic", height=620)
        assert out is None
        kwargs = mock_fn.call_args.kwargs
        assert kwargs["options"]["licenseKey"] == "test-key-123"
        assert kwargs["options"]["tools"] == ["arrow", "redact"]
        assert kwargs["options"]["redactStyle"] == "mosaic"
        assert kwargs["height"] == 620
        assert len(ALL_TOOLS) == 12
