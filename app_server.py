import hmac
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory, session
from openai import OpenAI


WEB_DIR = Path(__file__).resolve().parent / "web"
SYSTEM_MESSAGE = (
    "You are Jarvas, a friendly personal voice assistant. "
    "Keep answers concise and natural for spoken delivery."
)
MAX_HISTORY = 20
MAX_PROMPT_LENGTH = 4000


def create_app(openai_client=None):
    load_dotenv(Path(__file__).resolve().parent / ".env")
    access_code = os.getenv("JARVAS_ACCESS_CODE", "")
    session_secret = os.getenv("JARVAS_SESSION_SECRET", "")
    if not access_code or access_code == "change-this-to-a-long-private-code":
        raise RuntimeError("Set a private JARVAS_ACCESS_CODE in .env before starting.")
    if not session_secret or session_secret == "replace-this-with-a-random-secret":
        raise RuntimeError("Set a random JARVAS_SESSION_SECRET in .env before starting.")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key and openai_client is None:
        raise RuntimeError("Set OPENAI_API_KEY in .env before starting.")

    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=session_secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=os.getenv("JARVAS_HTTPS", "").lower() == "true",
        MAX_CONTENT_LENGTH=20 * 1024 * 1024,
    )
    client = openai_client or OpenAI(api_key=api_key)

    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/<path:asset>")
    def static_asset(asset):
        return send_from_directory(WEB_DIR, asset)

    @app.post("/api/login")
    def login():
        data = request.get_json(silent=True) or {}
        submitted = data.get("code", "")
        if not isinstance(submitted, str) or not hmac.compare_digest(
            submitted.encode("utf-8"), access_code.encode("utf-8")
        ):
            return jsonify(error="That access code is not correct."), 401
        session.clear()
        session["authenticated"] = True
        return jsonify(ok=True)

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/session")
    def check_session():
        return jsonify(authenticated=session.get("authenticated") is True)

    def require_login():
        if session.get("authenticated") is not True:
            return jsonify(error="Please enter your access code."), 401
        return None

    @app.post("/api/chat")
    def chat():
        denied = require_login()
        if denied:
            return denied
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error="Send a message to Jarvas."), 400
        prompt = data.get("message", "")
        history = data.get("history", [])
        if not isinstance(prompt, str) or not prompt.strip():
            return jsonify(error="Type or say a message first."), 400
        if len(prompt) > MAX_PROMPT_LENGTH:
            return jsonify(error="That message is too long."), 400
        if not isinstance(history, list):
            return jsonify(error="Chat history was not valid."), 400

        messages = [{"role": "system", "content": SYSTEM_MESSAGE}]
        for item in history[-MAX_HISTORY:]:
            if (
                isinstance(item, dict)
                and item.get("role") in ("user", "assistant")
                and isinstance(item.get("content"), str)
            ):
                messages.append(
                    {"role": item["role"], "content": item["content"][:MAX_PROMPT_LENGTH]}
                )
        messages.append({"role": "user", "content": prompt.strip()})
        try:
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                messages=messages,
            )
            answer = response.choices[0].message.content
            if not answer:
                return jsonify(error="Jarvas did not return a response. Try again."), 502
            return jsonify(reply=answer.strip())
        except Exception:
            app.logger.exception("OpenAI chat request failed")
            return jsonify(error="Jarvas could not reach the AI service. Try again."), 502

    @app.post("/api/transcribe")
    def transcribe():
        denied = require_login()
        if denied:
            return denied
        audio = request.files.get("audio")
        if audio is None or not audio.filename:
            return jsonify(error="No voice recording was received."), 400

        mime_type = audio.mimetype.lower()
        extensions = {
            "audio/mp4": "m4a",
            "audio/m4a": "m4a",
            "audio/mpeg": "mp3",
            "audio/mp3": "mp3",
            "audio/wav": "wav",
            "audio/x-wav": "wav",
            "audio/webm": "webm",
            "video/mp4": "mp4",
        }
        extension = extensions.get(mime_type)
        if extension is None:
            return jsonify(error="This browser's audio format is not supported."), 415
        try:
            result = client.audio.transcriptions.create(
                model="whisper-1",
                file=(f"recording.{extension}", audio.stream, mime_type),
            )
            text = result.text.strip()
            if not text:
                return jsonify(error="I couldn't hear any words. Please try again."), 422
            return jsonify(text=text)
        except Exception:
            app.logger.exception("OpenAI transcription request failed")
            return jsonify(error="Jarvas could not transcribe that recording."), 502

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify(error="That recording is too large. Please try a shorter one."), 413

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
