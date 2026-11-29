# PosterAgent — Poster Studio (Alpha)

A Streamlit interface adapted from the final V5 workflow in `PosterGenerator.ipynb`, with a large poster canvas, a green-and-cream design, and the original notebook's saved Hawaii poster. The app runs directly from this repository; the notebook and Colab are not required at runtime.

![Poster Studio interface](assets/interface-preview.png)

## Start

Python 3.11 or newer is recommended. Clone the repository and open its folder:

```powershell
git clone https://github.com/TekniklyStudios/PosterAgent.git
cd PosterAgent
```

On Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

After setup, `./launch.ps1` starts the app again. It also accepts `-Port 8502`.

On macOS or Linux:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

If `python` points at an unconfigured pyenv shim, use the full path to a working Python executable for the first command. Streamlit's startup message provides the local URL.

## Use

- **Generate (default):** enter a brief and choose a layout, then select **Generate poster**. The shared Drive image library is connected by default. The preview starts empty until an output is created; changing a brief or layout does not make API calls by itself.
- **Example:** explicitly open and download the PNG saved in the notebook. It is labeled as an example, and switching back to Generate clears it. No API keys are required. The example does not include SVG or JSON files, so its SVG download is disabled.
- **Upload:** preview PNG, JPEG or WebP posters. Alternatively, open a local output folder containing `poster_preview.png`; available `poster.svg` and JSON reports load alongside it.
- **API settings:** configure the OpenAI and Pinecone connections. Server-configured keys stay on the server; the password fields remain empty and can optionally supply session-specific overrides. An optional local reference-poster folder can guide the design.
- **Poster preview:** switch between Fit and Large; download PNG, SVG when available, or a ZIP containing the available output files.
- **Design & content / Quality review:** inspect the content plan, design analysis, retrieval evidence, and model review when those files accompany the poster.
- **Image library:** load and browse the 68 cloud images in a paginated gallery. Loading images does not require OpenAI or Pinecone keys.

The last five posters remain available for the current browser session. Generated files are retained in separate folders under `outputs/`.

Every successful run replaces the preview and downloads together and records the submitted brief in `generation_request.json`. The preview shows which brief produced it. A failed run keeps the previous poster with an explicit warning that no new poster was created; an example is never substituted for a failed generation. API failures, missing source text, and embedding configuration errors have actionable messages.

## Streamlit Community Cloud

Deploy `app.py` from the repository's `main` branch. `packages.txt` installs DejaVu fonts and fontconfig for the Linux renderer. Configure `OPENAI_API_KEY` and `PINECONE_API_KEY` in the app's Secrets using the TOML example below. Both services must be configured before generating; Drive access alone only provides images.

After deployment, open Generate, enter a brief, check the source settings, and select **Generate poster**. Opening Example or loading cloud images does not create a new poster.

## Shared cloud image storage

The application reads the existing [shared Google Drive folder](https://drive.google.com/drive/folders/1a5Tg__mXCweJHLc8BXCaugDqTZ2K8PUd). It contains 68 JPEG images, totaling about 15 MB. The folder remains the durable cloud source; no new bucket, account, or permission change is required. App access is read-only through the existing shared links.

`assets/cloud_library.json` records the image inventory and original filenames, so the Pinecone image metadata continues to match. This file contains file IDs and metadata, not passwords or temporary signed URLs. The image bytes are not added to GitHub.

The **Image library** tab's **Load cloud images** action checks cloud access and prepares images for rendering. **Generate** does the same automatically when **Use shared cloud images** is selected. A disposable cache avoids repeated downloads; each file is checked against the inventory, decoded as an image, and tracked with a SHA-256 checksum. Partial downloads and HTML login pages are rejected; transient network errors are retried. Cache corruption causes a fresh download.

By default the cache lives under the operating system's temporary directory in `posteragent-image-cache/<folder-id>/`. To place the disposable cache elsewhere, set `POSTER_IMAGE_CACHE_DIR`. A newly deployed app rebuilds its cache from Drive; shared storage does not depend on one computer's disk.

The inventory is a snapshot of the linked folder. Additions, renamed files, changed sizes, or modified images require updating `assets/cloud_library.json`; the app does not silently change your library membership. Removing shared-link download access in Drive prevents new downloads. Already cached copies remain until the host cache is cleared.

To verify the real cloud connection without using paid APIs:

```powershell
python tools/check_cloud_library.py
```

## Connect the notebook's source library

Generation uses the notebook's defaults: index `pmdatest1`, text namespace `markdown-pages`, image namespace `image-descriptions`, embedding model `text-embedding-3-small`, and generation model `gpt-4.1-mini`. All can be changed in the interface. The embedding model and dimensions must match your Pinecone index.

The shared cloud library preserves the image filenames stored in Pinecone's metadata. To use different local assets, turn off **Use shared cloud images** and supply a photo folder. A Colab `/content/drive/...` path is not accessible from a local Windows app. Reference posters influence the design; the retrieved documents supply factual content. The connected folder supplies candidate photographs, not factual evidence or complete poster templates.

Set `OPENAI_API_KEY` and `PINECONE_API_KEY` environment variables, enter keys in the password fields, or create `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "your-openai-key"
PINECONE_API_KEY = "your-pinecone-key"
```

The legacy `PINECONE` environment variable or secret is also supported. Keys are never included in output files or exports. Do not commit `secrets.toml`.

Generation makes billable API calls. It sends the brief, retrieved text, candidate photos, reference images, and generated previews to OpenAI, and the query embedding to Pinecone. OpenAI and Pinecone access is only needed in Generate mode. Loading the shared image library uses the existing Google Drive download links and needs no Google credentials. The app binds to localhost when launched with `launch.ps1`; local folder paths are intended for a trusted local installation.

## V5 adaptation

`notebook_v5.py` is an importable adaptation of the notebook's final V5 cell. Importing it does not run the pipeline. It retains retrieval, reference analysis, photo selection, structured copy, measured SVG layouts, model review, and candidate selection. Local configuration replaces Colab mounts and secrets; portable font discovery replaces the Linux-only font lookup. PNG conversion uses [resvg-py](https://resvg-py.readthedocs.io/en/latest/usage.html), avoiding a system Cairo installation on Windows. Outputs are rendered at 1200 × 1800 pixels; the notebook's saved example remains at its original 900 × 1350 pixels.

On Windows the renderer uses Arial and Georgia. On Linux, install DejaVu Sans and DejaVu Serif if missing. The same font files are supplied to measurement and rendering. Automatic mode reviews up to three layouts; a specific selected layout renders only that layout. Review scores are model judgments and do not verify source facts.

## Checks

```powershell
python -m unittest discover -s tests -v
```

The checks exercise upload conversion, ZIP exports, all three V5 renderers with mocked services, cloud downloads and integrity, retry behavior, rejection of unsafe filenames and invalid images, report loading, and generation with the cloud library selected. Preview regression tests submit two briefs and verify that both displayed image and download payload change, that the latest result survives reruns, and that failures label the previous output. They also check that server keys are not copied into password fields. No credentials or paid requests are used.

For browser checks, install `playwright` and Google Chrome, start the app, then run:

```powershell
python tools/check_browser.py --url http://127.0.0.1:8501
```

The browser check covers the poster preview, cloud gallery, PNG download, upload, missing-settings messages, and mobile overflow. `assets/interface-preview.png` shows the interface; `assets/cloud-library-preview.png` shows the image library. Live OpenAI and Pinecone calls have not been tested with user credentials.

Streamlit API references: [images](https://docs.streamlit.io/develop/api-reference/media/st.image) and [downloads](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button).

## License

This repository retains its Apache 2.0 [license](LICENSE).
