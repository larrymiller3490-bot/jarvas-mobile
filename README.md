# Jarvas

Jarvas is a voice assistant powered by OpenAI. It includes a Windows desktop
app and an installable iPhone web app.

## Setup

## iPhone app

The mobile app is a Progressive Web App (PWA): open its HTTPS website in iPhone
Safari, then tap **Share → Add to Home Screen**. It supports text chat,
microphone recording, OpenAI transcription, and spoken replies.

### Deploy with Render

1. Open the [Render Blueprint setup](https://dashboard.render.com/blueprint/new?repo=https://github.com/larrymiller3490-bot/jarvas-mobile)
   and connect your GitHub account if asked.
2. Enter your OpenAI API key and choose a private `JARVAS_ACCESS_CODE` when
   prompted. Render generates `JARVAS_SESSION_SECRET` automatically.
3. Deploy the service and wait until Render reports it is live.
4. Open its HTTPS URL on your iPhone in Safari, sign in with your access code,
   then use **Share → Add to Home Screen**.

The Render service uses its free plan. Free services may sleep while idle and
take a short time to wake. Never put API keys in the public repository.

For another host, run `serve_mobile.py` with the environment variables in
`.env.example` and HTTPS enabled (`JARVAS_HTTPS=true`).

Microphone access on iPhone requires HTTPS. The server must stay running and
reachable from the phone; this project does not publish itself to a hosting
provider or App Store. Keep the access code private and use HTTPS for any
internet-accessible deployment.

For a Windows setup with the fewest steps, unzip the package, right-click
`setup_windows.ps1`, choose **Run with PowerShell**, then double-click
`run_jarvas.bat` for the desktop app or `run_mobile.bat` to serve the mobile app.

1. Install Python 3.11 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env` and set your OpenAI API key.

## Run

```powershell
python jarvas.py
```

On desktop, say "Jarvas" followed by a request. Jarvas transcribes the
recording with OpenAI Whisper, sends the request to ChatGPT, and reads the
response aloud.

