import os
import threading
import tkinter as tk
from tkinter import scrolledtext, ttk
from pathlib import Path
from io import BytesIO

import speech_recognition as sr
from dotenv import load_dotenv
from openai import OpenAI
import pyttsx3


load_dotenv()


class Jarvas:
    def __init__(self, on_status=None, on_message=None, api_key=None):
        self.on_status = on_status or (lambda _text: None)
        self.on_message = on_message or (lambda _sender, _text: None)
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is missing. Add it to your .env file.")

        self.client = OpenAI(api_key=api_key)
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.wake_word = os.getenv("JARVAS_WAKE_WORD", "jarvas").lower()
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.tts = pyttsx3.init()
        self.running = False
        self.history_lock = threading.Lock()
        self.history = [
            {
                "role": "system",
                "content": (
                    "You are Jarvas, a friendly desktop voice assistant. "
                    "Keep answers concise and natural for spoken delivery."
                ),
            }
        ]

    def set_status(self, text):
        self.on_status(text)

    def audio_to_text(self, audio):
        wav_bytes = audio.get_wav_data()
        response = self.client.audio.transcriptions.create(
            model="whisper-1",
            file=("voice.wav", BytesIO(wav_bytes), "audio/wav"),
        )
        return response.text.strip()

    def ask(self, prompt):
        with self.history_lock:
            self.history.append({"role": "user", "content": prompt})
            messages = list(self.history)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )
            answer = response.choices[0].message.content.strip()
        except Exception as error:
            answer = f"I could not complete that request. {error}"
            self.on_message("Jarvas", answer)
            self.set_status("Ready")
            return

        with self.history_lock:
            self.history.append({"role": "assistant", "content": answer})
        self.on_message("Jarvas", answer)
        try:
            self.set_status("Speaking...")
            self.tts.say(answer)
            self.tts.runAndWait()
        except Exception as error:
            self.set_status(f"Text-to-speech error: {error}")
        else:
            self.set_status("Listening..." if self.running else "Ready")

    def start(self):
        self.running = True

        def listen_loop():
            try:
                with self.microphone as source:
                    self.set_status("Calibrating microphone...")
                    self.recognizer.adjust_for_ambient_noise(source, duration=1)
            except Exception as error:
                self.running = False
                self.set_status(f"Microphone error: {error}")
                return

            self.set_status("Listening...")
            while self.running:
                try:
                    with self.microphone as source:
                        audio = self.recognizer.listen(
                            source,
                            timeout=3,
                            phrase_time_limit=12,
                        )
                    self.set_status("Transcribing...")
                    text = self.audio_to_text(audio)
                    if not text:
                        continue

                    self.on_message("You", text)
                    prompt = extract_prompt(text, self.wake_word)
                    if prompt:
                        self.set_status("Thinking...")
                        self.ask(prompt)
                except sr.WaitTimeoutError:
                    pass
                except Exception as error:
                    self.set_status(f"Error: {error}")

        threading.Thread(target=listen_loop, daemon=True).start()

    def stop(self):
        self.running = False
        self.set_status("Stopped")


def extract_prompt(text, wake_word):
    words = text.lower().split()
    if wake_word not in words:
        return ""

    original_words = text.split()
    wake_index = words.index(wake_word)
    return " ".join(original_words[wake_index + 1 :]).strip()


class JarvasApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Jarvas")
        self.root.geometry("620x480")
        self.root.minsize(500, 380)
        self.jarvas = None
        self.running = False
        self.env_path = Path(__file__).resolve().parent / ".env"

        title = ttk.Label(root, text="Jarvas", font=("Segoe UI", 20, "bold"))
        title.pack(pady=(14, 4))

        self.status = ttk.Label(root, text="Ready")
        self.status.pack(pady=(0, 10))

        self.chat = scrolledtext.ScrolledText(
            root,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
        )
        self.chat.pack(fill=tk.BOTH, expand=True, padx=16)
        self.chat.configure(state=tk.DISABLED)

        controls = ttk.Frame(root)
        controls.pack(fill=tk.X, padx=16, pady=12)

        self.toggle_button = ttk.Button(
            controls,
            text="Start Listening",
            command=self.toggle,
        )
        self.toggle_button.pack(side=tk.LEFT)
        ttk.Button(controls, text="Clear", command=self.clear_chat).pack(
            side=tk.RIGHT
        )

        key_entry = ttk.Frame(root)
        key_entry.pack(fill=tk.X, padx=16, pady=(0, 10))
        ttk.Label(key_entry, text="OpenAI API key").pack(side=tk.LEFT)
        self.api_key = ttk.Entry(key_entry, show="*", width=36)
        self.api_key.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        ttk.Button(key_entry, text="Save", command=self.save_api_key).pack(
            side=tk.RIGHT
        )

        saved_key = os.getenv("OPENAI_API_KEY", "")
        if saved_key:
            self.api_key.insert(0, saved_key)
            self.status.configure(text="API key loaded")
        else:
            self.status.configure(text="Enter an API key to begin")

        text_entry = ttk.Frame(root)
        text_entry.pack(fill=tk.X, padx=16, pady=(0, 12))
        self.prompt = ttk.Entry(text_entry)
        self.prompt.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.prompt.bind("<Return>", lambda _event: self.send_text())
        ttk.Button(text_entry, text="Send", command=self.send_text).pack(
            side=tk.RIGHT,
            padx=(8, 0),
        )

    def set_status(self, text):
        self.root.after(0, lambda: self.status.configure(text=text))

    def add_message(self, sender, text):
        def update():
            self.chat.configure(state=tk.NORMAL)
            self.chat.insert(tk.END, f"{sender}: {text}\n\n")
            self.chat.see(tk.END)
            self.chat.configure(state=tk.DISABLED)

        self.root.after(0, update)

    def ensure_jarvas(self):
        if self.jarvas is None:
            api_key = self.api_key.get().strip()
            if not api_key:
                raise RuntimeError("Enter and save your OpenAI API key first.")
            self.jarvas = Jarvas(
                on_status=self.set_status,
                on_message=self.add_message,
                api_key=api_key,
            )
        return self.jarvas

    def save_api_key(self):
        api_key = self.api_key.get().strip()
        if not api_key:
            self.set_status("OpenAI API key is empty")
            return

        lines = []
        if self.env_path.exists():
            lines = [
                line
                for line in self.env_path.read_text(encoding="utf-8").splitlines()
                if not line.startswith("OPENAI_API_KEY=")
            ]
        lines.append(f"OPENAI_API_KEY={api_key}")
        self.env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.environ["OPENAI_API_KEY"] = api_key
        self.jarvas = None
        self.set_status("API key saved")

    def clear_chat(self):
        self.chat.configure(state=tk.NORMAL)
        self.chat.delete("1.0", tk.END)
        self.chat.configure(state=tk.DISABLED)

    def toggle(self):
        try:
            jarvas = self.ensure_jarvas()
            if self.running:
                jarvas.stop()
                self.running = False
                self.toggle_button.configure(text="Start Listening")
            else:
                jarvas.start()
                self.running = True
                self.toggle_button.configure(text="Stop Listening")
        except Exception as error:
            self.set_status(f"Error: {error}")

    def send_text(self):
        prompt = self.prompt.get().strip()
        if not prompt:
            return
        self.prompt.delete(0, tk.END)
        self.add_message("You", prompt)
        try:
            jarvas = self.ensure_jarvas()
            threading.Thread(target=jarvas.ask, args=(prompt,), daemon=True).start()
        except Exception as error:
            self.set_status(f"Error: {error}")


def main():
    root = tk.Tk()
    JarvasApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
