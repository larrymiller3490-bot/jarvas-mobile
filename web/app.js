const loginScreen = document.querySelector("#login-screen");
const assistantScreen = document.querySelector("#assistant-screen");
const loginForm = document.querySelector("#login-form");
const accessCode = document.querySelector("#access-code");
const loginError = document.querySelector("#login-error");
const logoutButton = document.querySelector("#logout");
const messageInput = document.querySelector("#message");
const messages = document.querySelector("#messages");
const welcome = document.querySelector("#welcome");
const statusLabel = document.querySelector("#status");
const micButton = document.querySelector("#mic-button");
const conversation = [];
let mediaRecorder;
let recordingStream;
let recordingChunks = [];
let busy = false;

async function api(url, options = {}) {
  const response = await fetch(url, {
    credentials: "same-origin",
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

function showAssistant() {
  loginScreen.classList.add("hidden");
  assistantScreen.classList.remove("hidden");
  logoutButton.classList.remove("hidden");
  messageInput.focus();
}

function showLogin() {
  assistantScreen.classList.add("hidden");
  loginScreen.classList.remove("hidden");
  logoutButton.classList.add("hidden");
  accessCode.focus();
}

function addMessage(role, text) {
  welcome.classList.add("hidden");
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;
  bubble.textContent = text;
  messages.appendChild(bubble);
  messages.scrollTop = messages.scrollHeight;
}

function speak(text) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1;
  window.speechSynthesis.speak(utterance);
}

async function sendMessage(text) {
  if (busy || !text.trim()) return;
  busy = true;
  messageInput.value = "";
  addMessage("user", text);
  statusLabel.textContent = "Jarvas is thinking…";
  try {
    const data = await api("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: conversation }),
    });
    addMessage("jarvas", data.reply);
    conversation.push({ role: "user", content: text });
    conversation.push({ role: "assistant", content: data.reply });
    speak(data.reply);
    statusLabel.textContent = "";
  } catch (error) {
    statusLabel.textContent = error.message;
  } finally {
    busy = false;
  }
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  try {
    await api("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: accessCode.value }),
    });
    accessCode.value = "";
    showAssistant();
  } catch (error) {
    loginError.textContent = error.message;
  }
});

logoutButton.addEventListener("click", async () => {
  window.speechSynthesis?.cancel();
  await api("/api/logout", { method: "POST" });
  conversation.length = 0;
  messages.replaceChildren();
  welcome.classList.remove("hidden");
  showLogin();
});

document.querySelector("#composer").addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(messageInput.value);
});

function preferredAudioType() {
  if (!window.MediaRecorder) return "";
  return [
    "audio/mp4;codecs=mp4a.40.2",
    "audio/mp4",
    "audio/webm;codecs=opus",
    "audio/webm",
  ].find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

async function transcribe(blob) {
  statusLabel.textContent = "Transcribing your voice…";
  const form = new FormData();
  const extension = blob.type.includes("mp4") ? "m4a" : "webm";
  form.append("audio", blob, `voice.${extension}`);
  const data = await api("/api/transcribe", { method: "POST", body: form });
  statusLabel.textContent = "";
  await sendMessage(data.text);
}

micButton.addEventListener("click", async () => {
  if (busy) return;
  if (mediaRecorder?.state === "recording") {
    mediaRecorder.stop();
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    statusLabel.textContent = "Voice recording is not supported in this browser.";
    return;
  }

  try {
    recordingStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = preferredAudioType();
    mediaRecorder = new MediaRecorder(
      recordingStream,
      mimeType ? { mimeType } : undefined,
    );
    recordingChunks = [];
    mediaRecorder.ondataavailable = (event) => {
      if (event.data.size) recordingChunks.push(event.data);
    };
    mediaRecorder.onstop = async () => {
      micButton.classList.remove("recording");
      recordingStream.getTracks().forEach((track) => track.stop());
      const blob = new Blob(recordingChunks, { type: mediaRecorder.mimeType });
      if (!blob.size) {
        statusLabel.textContent = "No audio was recorded. Try again.";
        return;
      }
      try {
        await transcribe(blob);
      } catch (error) {
        statusLabel.textContent = error.message;
      }
    };
    mediaRecorder.start();
    micButton.classList.add("recording");
    statusLabel.textContent = "Recording… tap the microphone to finish";
  } catch (error) {
    statusLabel.textContent =
      error.name === "NotAllowedError"
        ? "Allow microphone access in Safari settings to use voice."
        : "Could not start the microphone. Please try again.";
  }
});

api("/api/session")
  .then((data) => (data.authenticated ? showAssistant() : showLogin()))
  .catch(() => showLogin());

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js"));
}
