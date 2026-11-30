"""YouTube OAuth2 Authentication Helper for Channel @SurendraDodda-r9y

Run this script to obtain an authorized OAuth 2.0 refresh token for
uploading daily videos to @SurendraDodda-r9y via YouTube Data API v3.
"""

import sys
import os
import json

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.readonly"
]


def print_setup_guide():
    print("=" * 70)
    print("  YouTube OAuth 2.0 Setup for Channel: @SurendraDodda-r9y")
    print("=" * 70)
    print("\n1. Go to Google Cloud Console: https://console.cloud.google.com")
    print("2. Create a project named 'Telugu AI & Quantum Automation'")
    print("3. Enable 'YouTube Data API v3' under APIs & Services")
    print("4. Go to 'OAuth consent screen' -> Select External -> Add Test User: sdodda073@gmail.com")
    print("5. Go to 'Credentials' -> Create Credentials -> 'OAuth Client ID'")
    print("   Application type: Desktop App (or Web Application)")
    print("6. Copy your Client ID and Client Secret.")
    print("7. Add them to your .env file:")
    print("   YOUTUBE_CLIENT_ID=your_client_id_here")
    print("   YOUTUBE_CLIENT_SECRET=your_client_secret_here")
    print("\n8. Run this command to authenticate in browser:")
    print("   python scripts/authenticate_youtube.py --authorize")
    print("=" * 70)


def authorize():
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("[!] google-auth-oauthlib is not installed. Run: pip install google-auth-oauthlib")
        return

    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")

    if not client_id or not client_secret:
        print("[!] Missing YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET in environment / .env file.")
        print_setup_guide()
        return

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost:8080/"]
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=8080, prompt="consent")

    print("\n[SUCCESS] Authentication successful for channel @SurendraDodda-r9y!")
    print(f"Refresh Token: {creds.refresh_token}")
    print("\nAdd this to your .env file:")
    print(f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--authorize":
        authorize()
    else:
        print_setup_guide()
