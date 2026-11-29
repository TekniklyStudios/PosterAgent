# PosterAgent — Poster Studio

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

- **Example:** immediately view and download the actual PNG saved in the notebook. No API keys are required. The example does not include SVG or JSON files, so its SVG download is disabled.
- **Upload:** preview PNG, JPEG or WebP posters. Alternatively, open a local output folder containing `poster_preview.png`; available `poster.svg` and JSON reports load alongside it.
- **Generate:** enter a brief, choose a layout, and supply local photo and optional reference folders. Expand the settings to configure the OpenAI and Pinecone connections. Clicking **Generate poster** starts the adapted V5 workflow.
- **Poster preview:** switch between Fit and Large; download PNG, SVG when available, or a ZIP containing the available output files.
- **Design & content / Quality review:** inspect the content plan, design analysis, retrieval evidence, and model review when those files accompany the poster.

The last five posters remain available for the current browser session. Generated files are retained in separate folders under `outputs/`.

## Connect the notebook's source library

Generation uses the notebook's defaults: index `pmdatest1`, text namespace `markdown-pages`, image namespace `image-descriptions`, embedding model `text-embedding-3-small`, and generation model `gpt-4.1-mini`. All can be changed in the interface. The embedding model and dimensions must match your Pinecone index.

The photo folder must contain the image filenames stored in Pinecone's metadata. A Colab `/content/drive/...` path is not accessible from a local Windows app; use a local or synced copy of the assets. Reference posters influence the design; the retrieved documents supply factual content.

Set `OPENAI_API_KEY` and `PINECONE_API_KEY` environment variables, enter keys in the password fields, or create `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "your-openai-key"
PINECONE_API_KEY = "your-pinecone-key"
```

The legacy `PINECONE` environment variable or secret is also supported. Keys are never included in output files or exports. Do not commit `secrets.toml`.

Generation makes billable API calls. It sends the brief, retrieved text, candidate photos, reference images, and generated previews to OpenAI, and the query embedding to Pinecone. API access is only needed in Generate mode. The app binds to localhost when launched with `launch.ps1`; local folder paths are intended for a trusted local installation.

## V5 adaptation

`notebook_v5.py` is an importable adaptation of the notebook's final V5 cell. Importing it does not run the pipeline. It retains retrieval, reference analysis, photo selection, structured copy, measured SVG layouts, model review, and candidate selection. Local configuration replaces Colab mounts and secrets; portable font discovery replaces the Linux-only font lookup. PNG conversion uses [resvg-py](https://resvg-py.readthedocs.io/en/latest/usage.html), avoiding a system Cairo installation on Windows. Outputs are rendered at 1200 × 1800 pixels; the notebook's saved example remains at its original 900 × 1350 pixels.

On Windows the renderer uses Arial and Georgia. On Linux, install DejaVu Sans and DejaVu Serif if missing. The same font files are supplied to measurement and rendering. Automatic mode reviews up to three layouts; a specific selected layout renders only that layout. Review scores are model judgments and do not verify source facts.

## Checks

```powershell
python -m unittest discover -s tests -v
```

The checks exercise upload conversion, ZIP exports, error handling, all three V5 renderers with mocked services, report loading, and Streamlit mode changes. No credentials or paid requests are used.

For browser checks, install `playwright` and Google Chrome, start the app, then run:

```powershell
python tools/check_browser.py --url http://127.0.0.1:8501
```

The browser check covers the poster preview, PNG download, upload, missing-settings messages, and mobile overflow. `assets/interface-preview.png` shows the interface. Live OpenAI and Pinecone calls have not been tested with user credentials.

Streamlit API references: [images](https://docs.streamlit.io/develop/api-reference/media/st.image) and [downloads](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button).

## License

This repository retains its Apache 2.0 [license](LICENSE).
