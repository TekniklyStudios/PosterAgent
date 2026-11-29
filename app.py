"""Run from this directory with: python -m streamlit run app.py"""
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
from PIL import Image, UnidentifiedImageError

from poster_files import PosterResult, load_output, uploaded_result
from cloud_storage import DriveImageStore
from generation_errors import generation_error_message

ROOT = Path(__file__).resolve().parent
cloud_images = DriveImageStore(ROOT / "assets/cloud_library.json")
st.set_page_config(page_title="Poster Studio", page_icon="✳", layout="wide")

st.markdown("""
<style>
html, body, .stApp {font-family:'Segoe UI',Arial,sans-serif;}
.stApp {background:#f7f8f5;}
.block-container {max-width:1480px;padding:2.5rem 3rem 3rem;}
header[data-testid="stHeader"] {background:transparent;}
h1,h2,h3 {font-family:'Segoe UI',Arial,sans-serif!important;letter-spacing:-.04em!important;}
h1 {font-size:2.5rem!important;font-weight:800!important;padding-bottom:.2rem!important;}
h3 {font-size:1.15rem!important;letter-spacing:-.02em!important;}
.brand {display:flex;gap:10px;align-items:center;font-size:16px;font-weight:700;letter-spacing:-.5px;}
.brand-icon {display:grid;place-items:center;width:34px;height:34px;background:#27634f;color:#fff;border-radius:10px;font-size:25px;}
.topnote {text-align:right;color:#738073;font-size:12px;padding-top:10px;letter-spacing:.03em;}
.intro {font-size:15px;color:#758074;margin:0 0 29px;line-height:1.7;}
.overline {color:#7a897d;font-size:10px;font-weight:700;letter-spacing:2px;margin:0 0 10px;}
.pill {display:inline-block;color:#31664e;background:#e8f0e8;border:1px solid #d8e4d8;padding:5px 10px;border-radius:50px;font-size:11px;font-weight:600;}
.helper {font-size:12px;color:#7c867d;line-height:1.65;}
.stage-label {font-size:10px;letter-spacing:2px;color:#7d897e;text-align:center;margin-bottom:15px;}
.stage-footer {font-size:11px;color:#889085;text-align:center;margin-top:15px;}
div[data-testid="stVerticalBlockBorderWrapper"]>div {border-color:#e0e5dc!important;border-radius:16px!important;}
div.st-key-controls {background:#fff;padding:23px;border:1px solid #e0e5dc;border-radius:16px;}
div.st-key-preview {background-color:#eaf0e8;background-image:radial-gradient(#cad4c8 .7px,transparent .7px);background-size:14px 14px;padding:24px;border:1px solid #dde4d9;border-radius:12px;}
div.st-key-preview [data-testid="stImage"] img {box-shadow:0 15px 32px #253d2728;border-radius:2px;}
div[data-testid="stTabs"] button {font-size:13px!important;}
button[kind="primary"] {border-radius:9px;min-height:44px;font-weight:600;}
[data-testid="stDownloadButton"] button {min-height:42px;border-radius:8px;}
[data-testid="stTextArea"] textarea {font-size:13px;line-height:1.7;}
[data-testid="stWidgetLabel"] p {font-size:12px!important;font-weight:600;}
div[data-testid="stExpander"] {border-color:#e1e7dc;border-radius:10px;}
@media(max-width:800px){.block-container{padding:1.5rem 1rem}.topnote{display:none}h1{font-size:2rem!important}div.st-key-controls{padding:16px}div.st-key-preview{padding:16px}}
</style>
""", unsafe_allow_html=True)


def secret(name):
    value = os.environ.get(name, "")
    if value:
        return value
    try:
        return str(st.secrets.get(name, ""))
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return ""


def example():
    return PosterResult("Hawaii escape", (ROOT / "assets/example_poster.png").read_bytes(), "Saved notebook example")


def remember(result):
    current = hashlib.sha256(result.png).hexdigest()
    history = [old for old in st.session_state.history if hashlib.sha256(old.png).hexdigest() != current]
    st.session_state.history = [result, *history][:5]
    st.session_state.result = result
    st.session_state.generation_error = None


def change_mode():
    st.session_state.pop("loaded_upload", None)
    st.session_state.generation_error = None
    if st.session_state.workspace_mode == "Example":
        remember(example())
    elif st.session_state.result is not None and st.session_state.result.origin == "Saved notebook example":
        st.session_state.result = None


def render_preview(result):
    if result is None:
        st.info("Your new poster will appear here. Enter a brief, check the API settings, and select Generate poster. You can also choose Example or Upload.")
        return
    with st.container(key="preview"):
        st.markdown('<div class="stage-label">THE CANVAS</div>', unsafe_allow_html=True)
        zoom = st.select_slider("Preview size", ["Fit", "Large"], value="Fit", label_visibility="collapsed")
        left, canvas, right = st.columns([1, 3.4 if zoom == "Fit" else 6, 1])
        with canvas:
            st.image(result.png, width="stretch", alt=f"Poster preview: {result.name}")
        width, height = result.dimensions
        st.markdown(f'<div class="stage-footer">{width:,} × {height:,} PX &nbsp; / &nbsp; POSTER PREVIEW</div>', unsafe_allow_html=True)
    st.caption(f"{result.origin} · {len(result.png) / 1024:.0f} KB PNG")
    request = result.reports.get("generation_request", {})
    if request:
        st.caption(f"Generated for: {request['query']}")
    download_png, download_svg, download_zip = st.columns(3)
    with download_png:
        st.download_button("Download PNG", result.png, "poster.png", "image/png", icon=":material/download:", type="primary", width="stretch", on_click="ignore")
    with download_svg:
        st.download_button("Download SVG", result.svg or b"", "poster.svg", "image/svg+xml", disabled=result.svg is None, help="Available for generated posters or imported output folders with poster.svg.", width="stretch", on_click="ignore")
    with download_zip:
        st.download_button("Download files", result.bundle(), "poster_files.zip", "application/zip", width="stretch", on_click="ignore")


if st.session_state.get("preview_schema") != 2:
    prior = st.session_state.get("result")
    st.session_state.result = prior if prior is not None and prior.origin != "Saved notebook example" else None
    st.session_state.history = st.session_state.get("history", [])
    st.session_state.generation_error = None
    st.session_state.preview_schema = 2

brand, detail = st.columns([3, 2])
with brand:
    st.markdown('<div class="brand"><span class="brand-icon">✳</span> Poster Studio</div>', unsafe_allow_html=True)
with detail:
    st.markdown('<div class="topnote">A LITTLE INSPIRATION. A BEAUTIFUL IMPRESSION.</div>', unsafe_allow_html=True)
st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
st.markdown('<div class="overline">YOUR IDEAS, BEAUTIFULLY PRESENTED</div>', unsafe_allow_html=True)
st.title("Make something worth a second look.")
st.markdown('<p class="intro">Turn your brief into a thoughtfully designed poster. Preview it here, then make it yours.</p>', unsafe_allow_html=True)

controls, workspace = st.columns([1, 1.85], gap="large")
with controls:
    with st.container(key="controls"):
        st.markdown('<div class="overline">01 / THE CREATIVE BRIEF</div>', unsafe_allow_html=True)
        st.subheader("What are we making?")
        mode = st.segmented_control("Workspace mode", ["Generate", "Example", "Upload"], default="Generate", key="workspace_mode", label_visibility="collapsed", width="stretch", on_change=change_mode)
        if mode == "Example":
            st.markdown("A Hawaii getaway, brought to life.")
            st.caption("Explore the finished poster saved in your notebook. No setup needed.")
            st.text_area("Original brief", "Create a premium promotional poster for a Hawaii vacation using the retrieved facts and relevant photographs.", height=145, disabled=True)
            st.markdown('<span class="pill">✦ &nbsp; Original notebook output</span>', unsafe_allow_html=True)
            st.divider()
            st.button("Show example poster", icon=":material/visibility:", width="stretch", on_click=lambda: remember(example()))
        elif mode == "Upload":
            st.caption("Bring in an output poster from Colab or your computer.")
            upload = st.file_uploader("Poster image", type=["png", "jpg", "jpeg", "webp"], help="PNG, JPEG or WebP · up to 25 MB")
            if upload is not None:
                signature = hashlib.sha256(upload.getvalue()).hexdigest()
                if signature != st.session_state.get("loaded_upload"):
                    try:
                        result = uploaded_result(upload.getvalue(), upload.name)
                        remember(result)
                        st.session_state.loaded_upload = signature
                        st.success("Your poster is ready to preview.")
                    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
                        st.error("This image could not be opened. Choose a valid PNG, JPEG or WebP under 25 MB and 25 million pixels.")
            else:
                st.session_state.pop("loaded_upload", None)
            st.divider()
            with st.expander("Open a local output folder"):
                output_folder = st.text_input("Folder containing poster_preview.png", placeholder="C:/posters/OUTPUT_ALL")
                if st.button("Load output", width="stretch"):
                    try:
                        remember(load_output(output_folder, "Imported poster"))
                        st.success("Poster and available reports loaded.")
                    except (OSError, ValueError):
                        st.error("Check the folder path, poster_preview.png, and any JSON reports.")
        else:
            st.caption("Create a new poster with your connected source library.")
            server_openai_key = secret("OPENAI_API_KEY")
            server_pinecone_key = secret("PINECONE_API_KEY") or secret("PINECONE")
            with st.container():
                brief = st.text_area("Describe your poster", "Create a premium promotional poster for a Hawaii vacation using the retrieved facts and relevant photographs.", height=145, key="poster_brief")
                layout = st.selectbox("Layout direction", ["Automatic", "Magazine", "Split", "Editorial"], help="Automatic follows the selected reference poster.")
                use_cloud = st.checkbox("Use shared cloud images", value=True, help="Load the connected Google Drive images automatically, preserving their filenames for Pinecone matching.")
                if use_cloud:
                    st.caption(f"{len(cloud_images.files)} photos connected from the shared Drive folder. No Google API key needed.")
                photos_dir = st.text_input("Photo folder", placeholder="C:/posters/OUTPUT_ALL/images", disabled=use_cloud, help="Turn off shared cloud images to use an existing local photo folder.")
                refs_dir = st.text_input("Reference poster folder (optional)", placeholder="C:/posters/Images_Sample_Poster")
                with st.expander("Source library & API settings"):
                    st.caption("Generation sends the brief, retrieved text, photos and reference images to OpenAI, and the query embedding to Pinecone. Keys are held in this session only.")
                    st.caption(f"OpenAI: {'configured on server' if server_openai_key else 'key needed'} · Pinecone: {'configured on server' if server_pinecone_key else 'key needed'}")
                    entered_openai_key = st.text_input("OpenAI API key", type="password", placeholder="Configured on server" if server_openai_key else "Enter your OpenAI key", help="Leave blank to use a server-configured key.", key="openai_key_override")
                    entered_pinecone_key = st.text_input("Pinecone API key", type="password", placeholder="Configured on server" if server_pinecone_key else "Enter your Pinecone key", help="Leave blank to use a server-configured key.", key="pinecone_key_override")
                    openai_key = entered_openai_key.strip() or server_openai_key
                    pinecone_key = entered_pinecone_key.strip() or server_pinecone_key
                    index = st.text_input("Pinecone index", "pmdatest1")
                    text_ns = st.text_input("Text namespace", "markdown-pages")
                    image_ns = st.text_input("Image namespace", "image-descriptions")
                    model = st.text_input("OpenAI model", "gpt-4.1-mini")
                    embedding = st.text_input("Embedding model", "text-embedding-3-small", help="Must match the model used to index your library.")
                    variations = st.slider("Layouts to review in Automatic mode", 1, 3, 3, help="A selected layout is rendered on its own. Automatic mode can compare up to three layouts; more variations make more API calls.")
                st.caption("Portrait · 1200 × 1800 px · PNG + SVG")
                generate = st.button("Generate poster", icon=":material/auto_awesome:", type="primary", width="stretch")
            if generate:
                missing = []
                if not brief.strip(): missing.append("a poster brief")
                if not openai_key or not pinecone_key: missing.append("both API keys in the settings above")
                if not use_cloud and (not photos_dir.strip() or not Path(photos_dir).is_dir()): missing.append("an existing photo folder")
                if refs_dir.strip() and not Path(refs_dir).is_dir(): missing.append("an existing reference folder, or leave it blank")
                if missing:
                    st.session_state.generation_error = "Please provide " + "; ".join(missing) + "."
                else:
                    st.session_state.generation_error = None
                    with st.status("Creating your poster…", expanded=True) as status:
                        try:
                            from notebook_v5 import generate as generate_poster
                            if use_cloud:
                                st.write("Loading images from the shared cloud library…")
                                cloud_progress = st.progress(0)
                                photos_dir = str(cloud_images.ensure_available(lambda done, total: cloud_progress.progress(done / max(total, 1), text=f"{done} of {total} images checked")))
                                cloud_progress.empty()
                            output_root = ROOT / "outputs"
                            output_root.mkdir(exist_ok=True)
                            output = Path(tempfile.mkdtemp(prefix="poster-", dir=output_root))
                            config = dict(query=brief, layout=layout, photos_dir=photos_dir, references_dir=refs_dir,
                                          index=index, text_namespace=text_ns, image_namespace=image_ns,
                                          model=model, embedding_model=embedding, variations=variations, output_dir=str(output))
                            generate_poster(config, openai_key, pinecone_key, progress=st.write)
                            (output / "generation_request.json").write_text(json.dumps({"query": brief, "layout": layout, "created_at": datetime.now(timezone.utc).isoformat(), "run_id": output.name}), encoding="utf-8")
                            new_result = load_output(output, brief[:55])
                            new_result.name = new_result.reports.get("poster_plan", {}).get("headline") or brief[:55]
                            remember(new_result)
                            status.update(label="Your poster is ready", state="complete", expanded=False)
                        except Exception as exc:
                            status.update(label="Generation could not finish", state="error", expanded=False)
                            st.session_state.generation_error = generation_error_message(exc)
            if st.session_state.generation_error:
                st.error(st.session_state.generation_error)
        st.caption(f"☁ Shared cloud library · {len(cloud_images.files)} images")
        st.markdown('<p class="helper" style="margin-top:20px">A good poster starts with a clear idea.<br>Keep your brief focused on one message.</p>', unsafe_allow_html=True)

    if len(st.session_state.history) > 1:
        with st.expander("Recent posters · this session"):
            for i, item in enumerate(st.session_state.history):
                if st.button(item.name[:48], key=f"history_{i}", width="stretch"):
                    st.session_state.result = item

with workspace:
    result = st.session_state.result
    reports = result.reports if result is not None else {}
    heading, badge = st.columns([3, 1.3])
    with heading:
        st.markdown('<div class="overline">02 / YOUR POSTER</div>', unsafe_allow_html=True)
        st.subheader("Your poster, in focus")
    with badge:
        preview_label = "Awaiting generation" if result is None else ("Previous poster" if st.session_state.generation_error else ("Example poster" if result.origin == "Saved notebook example" else "Ready to preview"))
        st.markdown(f'<span class="pill">● &nbsp; {preview_label}</span>', unsafe_allow_html=True)

    if st.session_state.generation_error and result is not None:
        st.warning("No new poster was created. The preview below is the previous poster.")
    elif result is not None and result.origin == "Saved notebook example":
        st.info("This is the saved notebook example. Choose Generate to create a poster from your own brief.")
    elif mode == "Generate" and reports.get("generation_request"):
        rendered_request = reports["generation_request"]
        if rendered_request.get("query") != brief or rendered_request.get("layout") != layout:
            st.info("The preview uses your previous brief or layout. Select Generate poster to apply your changes.")

    poster_tab, notes_tab, review_tab, library_tab = st.tabs(["Poster preview", "Design & content", "Quality review", "Image library"])
    with poster_tab:
        render_preview(result)
    with notes_tab:
        st.markdown("### A look behind the design")
        if not reports:
            st.info("This image has no attached design report. Generate a poster or load a notebook output folder to explore its content plan and design choices.")
        for key, label in (("poster_plan", "Content plan"), ("design_analysis", "Design direction"), ("retrieval_debug", "Retrieved sources & selected images")):
            if key in reports:
                with st.expander(label, expanded=key == "poster_plan"):
                    st.json(reports[key])
    with review_tab:
        st.markdown("### The finishing checks")
        if "poster_qa" in reports:
            st.caption("Model assessment of layout and visual quality. Review the poster and source facts before sharing.")
            st.json(reports["poster_qa"])
        else:
            st.info("No quality review file accompanies this preview. Generated posters include the notebook’s visual assessment and candidate scores.")
    with library_tab:
        st.markdown("### Your shared cloud images")
        st.caption("Images live in Google Drive. Load them to browse the library or use them in a new poster. Your Drive files stay unchanged.")
        st.link_button("Open shared Drive folder", cloud_images.folder_url, icon=":material/folder_open:")
        if st.button("Load cloud images", key="sync_cloud_images", icon=":material/cloud_download:", width="stretch"):
            with st.status("Loading the shared image library…", expanded=True) as library_status:
                cloud_progress = st.progress(0)
                summary = cloud_images.sync(lambda done, total: cloud_progress.progress(done / max(total, 1), text=f"{done} of {total} images checked"))
                cloud_progress.empty()
                if summary.failures:
                    library_status.update(label=f"{summary.ready} of {summary.total} images ready — some need attention", state="error", expanded=True)
                    st.error("Some images could not be loaded. Check their Drive sharing settings or retry. A changed file requires a refreshed library inventory.")
                    st.write(list(summary.failures))
                else:
                    library_status.update(label=f"All {summary.total} cloud images are ready", state="complete", expanded=False)
        ready_files = cloud_images.ready_files()
        st.caption(f"{len(cloud_images.files)} images in the connected library · {len(ready_files)} loaded for this app")
        if ready_files:
            page_count = (len(ready_files) + 11) // 12
            page = st.selectbox("Library page", range(1, page_count + 1), format_func=lambda value: f"Page {value} of {page_count}")
            columns = st.columns(3)
            for i, image_path in enumerate(ready_files[(page - 1) * 12:page * 12]):
                with columns[i % 3]:
                    st.image(str(image_path), caption=image_path.name, width="stretch", alt=f"Cloud library image: {image_path.name}")
        else:
            st.info("The cloud library is connected. Select Load cloud images to browse it; Generate mode also loads it automatically.")
st.markdown('<p class="helper" style="text-align:center;margin-top:32px">POSTER STUDIO &nbsp; ✳ &nbsp; FROM A CLEAR IDEA TO A LASTING IMPRESSION</p>', unsafe_allow_html=True)
st.markdown('<span hidden data-preview-version="2"></span>', unsafe_allow_html=True)
