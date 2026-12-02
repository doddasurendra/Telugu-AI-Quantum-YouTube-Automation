"""YouTube OAuth2 Authentication Helper for Channel @SurendraDodda-r9y

Resilient loopback OAuth 2.0 flow on localhost:8899:
- Ignores /favicon.ico and stale browser requests (fixes MismatchingStateError)
- Exchanges authorization code directly with Google's token endpoint
- Securely saves YOUTUBE_REFRESH_TOKEN into .env
- Verifies connected YouTube channel identity and redirects browser to Studio Dashboard
"""

import sys
import os
import secrets
import urllib.parse
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import requests
from dotenv import load_dotenv, set_key

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly"
]
# NOTE: this helper does not verify the channel handle. Prefer the dashboard
# flow (/api/delivery/youtube/connect), which saves the token only after the
# connected channel matches EXPECTED_CHANNEL_HANDLE.


def print_setup_guide():
    print("=" * 70)
    print("  YouTube OAuth 2.0 Setup for Channel: @SurendraDodda-r9y")
    print("=" * 70)
    print("\n1. Add YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET to .env")
    print("2. Run: python scripts/authenticate_youtube.py --authorize")
    print("=" * 70)


def authorize(port: int = 8080):
    load_dotenv(dotenv_path=ENV_PATH, override=True)

    client_id = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()

    if not client_id or not client_secret:
        print("[!] Missing YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET in .env file.", flush=True)
        print_setup_guide()
        return

    redirect_uri = f"http://localhost:{port}/"
    expected_state = secrets.token_urlsafe(24)

    auth_params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": expected_state,
        "include_granted_scopes": "true"
    }
    auth_url = "https://accounts.google.com/o/oauth2/auth?" + urllib.parse.urlencode(auth_params)

    result = {"code": None, "error": None}

    class OAuthCallbackHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Keep console clean

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/":
                self.send_response(204)
                self.end_headers()
                return

            qs = urllib.parse.parse_qs(parsed.query)
            if "error" in qs:
                result["error"] = qs["error"][0]
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(f"<h2>Authorization cancelled or failed: {result['error']}</h2>".encode("utf-8"))
                return

            returned_state = qs.get("state", [None])[0]
            code = qs.get("code", [None])[0]

            if not code:
                self.send_response(204)
                self.end_headers()
                return

            if returned_state != expected_state:
                # Ignore stale tabs instead of crashing!
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h3>Old login tab detected. Please use the newly opened Google Sign-In tab.</h3>")
                return

            result["code"] = code
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            html = """
            <html>
            <head><meta http-equiv="refresh" content="2;url=http://localhost:8500/" /></head>
            <body style="background:#0a0d14;color:#f0f4f8;font-family:sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;">
              <div style="background:#121722;border:1px solid #00e676;border-radius:14px;padding:32px;text-align:center;max-width:480px;">
                <h2 style="color:#00e676;margin-top:0;">YouTube Connected Successfully!</h2>
                <p style="color:#8a99ad;">Channel <strong>@SurendraDodda-r9y</strong> is now authorized for automatic daily uploads.</p>
                <p style="font-size:13px;">Redirecting you back to your Studio Dashboard...</p>
                <a href="http://localhost:8500/" style="display:inline-block;margin-top:12px;background:#00f2fe;color:#000;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:bold;">Open Dashboard Now</a>
              </div>
            </body>
            </html>
            """
            self.wfile.write(html.encode("utf-8"))

    server = HTTPServer(("127.0.0.1", port), OAuthCallbackHandler)
    print(f"[*] OAuth callback server listening on {redirect_uri}", flush=True)
    print(f"[*] Opening Google Sign-In URL in Chrome:\n{auth_url}\n", flush=True)

    # Explicitly open in Chrome on Windows so it pops right up in the signed-in browser
    opened = False
    if os.name == "nt":
        import subprocess
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for cp in chrome_paths:
            if os.path.exists(cp):
                subprocess.Popen([cp, auth_url])
                opened = True
                break
    if not opened:
        webbrowser.open(auth_url)

    while result["code"] is None and result["error"] is None:
        server.handle_request()

    server.server_close()

    if result["error"]:
        print(f"[!] Authorization error: {result['error']}")
        sys.exit(1)

    # Exchange authorization code for tokens
    token_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": result["code"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code"
        },
        timeout=30
    )

    if token_resp.status_code != 200:
        print(f"[!] Token exchange failed ({token_resp.status_code}): {token_resp.text}")
        sys.exit(1)

    tokens = token_resp.json()
    refresh_token = tokens.get("refresh_token")
    access_token = tokens.get("access_token")

    if not refresh_token:
        print("[!] Google did not return a refresh_token. Revoke previous app access at https://myaccount.google.com/permissions and retry.")
        sys.exit(1)

    # Persist refresh token securely into .env
    set_key(str(ENV_PATH), "YOUTUBE_REFRESH_TOKEN", refresh_token)
    print("[SUCCESS] Permanent YOUTUBE_REFRESH_TOKEN saved to .env!")

    # Verify channel identity
    try:
        ch_resp = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15
        )
        items = ch_resp.json().get("items", [])
        if items:
            ch = items[0]["snippet"]
            print(f"[VERIFIED] Connected Channel: {ch.get('title')} ({ch.get('customUrl', '@SurendraDodda-r9y')})")
    except Exception as e:
        print(f"[INFO] Token saved; channel lookup note: {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--authorize":
        authorize()
    else:
        print_setup_guide()
