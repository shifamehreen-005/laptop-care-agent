"""Short calls to the local model."""

import json
import urllib.error
import urllib.request

import streamlit as st

import classifier
from config import ASK_MODEL


def warm_model() -> None:
    # One small request loads llama into memory. Later calls keep it for 30 minutes.
    if st.session_state.get("warmed"):
        return
    with st.spinner("Starting the local model..."):
        note = ask_ollama("OK")
    st.session_state.warmed = True
    # Shown once. A model that was only slow to load would make a lasting warning wrong.
    if note:
        st.caption(note)


def ask_ollama(prompt: str) -> str | None:
    body = json.dumps(
        {
            "model": classifier.MODEL,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        classifier.OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=classifier.SLOW_TIMEOUT_SECONDS) as response:
            response.read()
    except (OSError, urllib.error.URLError, TimeoutError):
        return "The local model is slow to start or not running. Rules still work."
    return None


def keep_only(model: str) -> None:
    """Unload every loaded model except this one. An empty name unloads them all."""
    import evaluate

    payload = evaluate.ollama_get("/api/ps")
    if payload is None:
        return
    for loaded in payload.get("models") or []:
        name = str(loaded.get("name") or "") if isinstance(loaded, dict) else ""
        if name and not (model and name.startswith(model)):
            evaluate.unload(name)


def free_for_ask() -> None:
    """Drop any model that is not Qwen, so the 8 GB laptop is not swapping two models."""
    keep_only(ASK_MODEL)


def ask_json(prompt: str, schema: dict, model: str = "", timeout: int = 0, predict: int = 0) -> dict | None:
    options = {"temperature": 0}
    if predict:
        options["num_predict"] = predict
    body = json.dumps(
        {
            "model": model or classifier.MODEL,
            "prompt": prompt,
            "system": "You are a file sorter. You only label files by topic; you never act on them.",
            "stream": False,
            "keep_alive": "30m",
            "format": schema,
            "options": options,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        classifier.OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout or classifier.TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read().decode("utf-8"))
    raw = str(payload.get("response") or "").strip()
    data = json.loads(raw)
    if not isinstance(data, dict):
        return None
    return data
