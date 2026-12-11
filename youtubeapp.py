"""YouTube Video Summarizer.

Paste a YouTube link or a transcript, get a summary (Overview, Key Points,
Conclusion), then ask follow-up questions about the video.
Uses a free model on OpenRouter. The API key is never stored in this file.
"""

import os
import re

import requests
import streamlit as st
from youtube_transcript_api import (
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning:free"
MAX_CHARS = 400_000  # keeps very long videos inside the model's context window

SUMMARY_PROMPT = """You summarize videos using only their transcript.
Reply in Markdown with exactly these three sections:

## Overview
2-3 sentences on what the video is about.

## Key Points
5-8 short bullet points with the most important ideas.

## Conclusion
2-3 sentences on the main takeaway.

Do not invent details that are not in the transcript."""

CHAT_PROMPT = """You answer questions about a video using only its transcript below.
If the answer is not in the transcript, say so. Keep answers short and clear.

TRANSCRIPT:
{transcript}"""


# ---------- Helpers ----------

def get_saved_key():
    """Look for a key saved in Streamlit Secrets or the environment (never in code)."""
    try:
        if "OPENROUTER_API_KEY" in st.secrets:
            return st.secrets["OPENROUTER_API_KEY"]
    except Exception:
        pass
    return os.environ.get("OPENROUTER_API_KEY", "")


def get_video_id(text):
    """Return the 11-character video ID from a YouTube link, or None."""
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", text)
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text.strip()):
        return text.strip()
    return None


def fetch_transcript(link):
    """Download the captions of a YouTube video as plain text."""
    video_id = get_video_id(link)
    if not video_id:
        raise ValueError("That doesn't look like a YouTube link. Paste the full video URL.")

    api = YouTubeTranscriptApi()
    try:
        try:
            fetched = api.fetch(video_id, languages=["en"])
        except NoTranscriptFound:
            # No English captions: use whichever language is available.
            fetched = next(iter(api.list(video_id))).fetch()
    except RequestBlocked:
        raise ValueError(
            "YouTube is blocking requests from this server. Copy the video's "
            "transcript and use the 'Pasted transcript' option instead."
        )
    except TranscriptsDisabled:
        raise ValueError("This video has no captions. Paste a transcript instead.")
    except VideoUnavailable:
        raise ValueError("This video is unavailable. Check the link and try again.")
    except (NoTranscriptFound, StopIteration):
        raise ValueError("No captions were found for this video. Paste a transcript instead.")
    except YouTubeTranscriptApiException:
        raise ValueError("Could not get the transcript. Paste a transcript instead.")

    return " ".join(snippet.text.replace("\n", " ") for snippet in fetched)


def ask_model(api_key, model, messages):
    """Send a chat to OpenRouter and return the model's reply as text."""
    try:
        response = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": messages, "temperature": 0.3},
            timeout=180,
        )
    except requests.RequestException:
        raise RuntimeError("Could not reach OpenRouter. Check your connection and try again.")

    if response.status_code == 401:
        raise RuntimeError("OpenRouter rejected the API key. Check it in the sidebar.")
    if response.status_code == 429:
        raise RuntimeError(
            "The free model is busy or you hit its rate limit. Wait a minute and try "
            "again, or set the model to openrouter/free in the sidebar."
        )
    if not response.ok:
        raise RuntimeError(f"OpenRouter error {response.status_code}: {response.text[:200]}")

    data = response.json()
    if "error" in data:
        raise RuntimeError(f"OpenRouter error: {data['error'].get('message', 'unknown error')}")

    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        text = None
    if not text:
        raise RuntimeError(
            "The model sent an empty reply. Try again, or set the model to "
            "openrouter/free in the sidebar."
        )
    return text.strip()


# ---------- Page ----------

st.set_page_config(page_title="YouTube Video Summarizer", page_icon="🎬")
st.title("YouTube Video Summarizer")

st.session_state.setdefault("transcript", "")
st.session_state.setdefault("summary", "")
st.session_state.setdefault("chat", [])

with st.sidebar:
    st.header("Configuration")
    typed_key = st.text_input(
        "OpenRouter API key",
        type="password",
        help="Get a free key at openrouter.ai/keys",
    )
    saved_key = get_saved_key()
    api_key = typed_key or saved_key
    if saved_key and not typed_key:
        st.caption("Using the key saved in Secrets.")
    model = st.text_input("Model", value=DEFAULT_MODEL)
    st.caption("Free models can be slow or busy. Don't paste private or confidential content.")

source = st.radio("Video source", ["YouTube link", "Pasted transcript"], horizontal=True)
link = ""
pasted = ""
if source == "YouTube link":
    link = st.text_input("YouTube link", placeholder="https://www.youtube.com/watch?v=...")
else:
    pasted = st.text_area("Transcript", height=200, placeholder="Paste the transcript here")

if st.button("Summarize", type="primary"):
    if not api_key:
        st.error("Enter your OpenRouter API key in the sidebar first.")
        st.stop()
    if source == "YouTube link" and not link.strip():
        st.error("Paste a YouTube link first.")
        st.stop()
    if source == "Pasted transcript" and not pasted.strip():
        st.error("Paste a transcript first.")
        st.stop()

    try:
        with st.spinner("Getting the transcript..."):
            transcript = fetch_transcript(link) if source == "YouTube link" else pasted
            transcript = transcript.strip()[:MAX_CHARS]
        with st.spinner("Writing the summary..."):
            summary = ask_model(
                api_key,
                model,
                [
                    {"role": "system", "content": SUMMARY_PROMPT},
                    {"role": "user", "content": f"TRANSCRIPT:\n{transcript}"},
                ],
            )
    except (ValueError, RuntimeError) as error:
        st.error(str(error))
        st.stop()

    st.session_state.transcript = transcript
    st.session_state.summary = summary
    st.session_state.chat = []

if st.session_state.summary:
    st.markdown(st.session_state.summary)
    st.divider()
    st.subheader("Ask about the video")

    for message in st.session_state.chat:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask a follow-up question")
    if question:
        if not api_key:
            st.error("Enter your OpenRouter API key in the sidebar first.")
            st.stop()
        with st.chat_message("user"):
            st.markdown(question)
        history = st.session_state.chat + [{"role": "user", "content": question}]
        messages = [
            {"role": "system", "content": CHAT_PROMPT.format(transcript=st.session_state.transcript)}
        ] + history
        try:
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    answer = ask_model(api_key, model, messages)
                st.markdown(answer)
        except RuntimeError as error:
            st.error(str(error))
            st.stop()
        st.session_state.chat = history + [{"role": "assistant", "content": answer}]
