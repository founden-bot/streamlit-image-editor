import streamlit as st
from PIL import Image, ImageDraw
from streamlit_image_editor import image_editor

st.set_page_config(page_title="SnapApp Image Editor for Streamlit", layout="wide")
st.title("SnapApp Image Editor for Streamlit")
st.caption("Annotate screenshots with arrows, 1-2-3 steps, and pixel-destroying Safe Redact. 100% local in the browser.")

uploaded = st.file_uploader("Upload a screenshot or photo", type=["png", "jpg", "jpeg", "webp"])

if uploaded is not None:
    source = uploaded
else:
    img = Image.new("RGB", (960, 540), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    draw.rectangle([32, 32, 928, 104], fill=(15, 23, 42))
    draw.text((56, 58), "Billing Settings - Account #48219", fill=(255, 255, 255))
    draw.rectangle([32, 132, 928, 496], outline=(203, 213, 225), width=2)
    draw.text((56, 164), "Email: billing@example.com", fill=(30, 41, 59))
    draw.text((56, 208), "API Key: sk_live_example_redact_me", fill=(30, 41, 59))
    draw.text((56, 252), "Card ending in 4242", fill=(30, 41, 59))
    source = img

result = image_editor(
    source,
    tools=["select", "arrow", "box", "step", "text", "redact", "spotlight", "crop"],
    redact_style="mosaic",
    height=560,
    key="demo_editor",
)

if result is not None:
    st.success(f"Received annotated image: {result.width}x{result.height} ({len(result.png_bytes):,} bytes)")
    st.image(result.png_bytes, use_container_width=True)
    st.download_button(
        "Download annotated PNG",
        data=result.png_bytes,
        file_name="annotated.png",
        mime=result.mime_type,
    )
    if result.boxes:
        st.subheader("Extracted bounding boxes")
        st.json(result.boxes)
    with st.expander("Full AnnotationState JSON"):
        st.json(result.state)
