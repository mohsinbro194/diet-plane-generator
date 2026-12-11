# YouTube Video Summarizer

Paste a YouTube link or a transcript and get a clean summary (Overview, Key Points, Conclusion). Then ask follow-up questions about the video.

Built with Streamlit and a free model on OpenRouter (`nvidia/nemotron-3.5-lightning:free`).

## Run it on your computer

1. Install Python 3.10 or newer.
2. In this folder, run:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
3. Open the link Streamlit shows, then paste your OpenRouter API key in the sidebar under **Configuration**.

Get a free key at https://openrouter.ai/keys

## Put it online (Streamlit Community Cloud)

1. Upload these files to a GitHub repository, with `app.py` in the top folder.
2. Go to https://share.streamlit.io, click **New app**, pick your repository and choose `app.py` as the main file.
3. Optional: in the app's **Settings > Secrets**, add this line so you don't have to paste the key each time:
   ```
   OPENROUTER_API_KEY = "your-key-here"
   ```

Never put your API key in `app.py` or in any file on GitHub.

## Good to know

- YouTube often blocks transcript requests from cloud servers. If a link fails, copy the transcript from YouTube and use **Pasted transcript**.
- Free models can be slow or busy. If one fails, change the model in the sidebar to `openrouter/free`.
- The free model's provider may log what you send, so don't use private or confidential content.
