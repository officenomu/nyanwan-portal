#!/usr/bin/env python3
"""
初回のみ手元のPCで実行し、GitHub Secrets に登録する YOUTUBE_REFRESH_TOKEN を取得するスクリプト。
事前準備:
  1. pip install google-auth-oauthlib
  2. Google Cloud Console で OAuth クライアントID（デスクトップアプリ）を作成し、
     client_secret.json をこのスクリプトと同じフォルダに置く。
"""

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

print("\n=== GitHub Secrets に以下3つを登録してください ===")
print("YOUTUBE_CLIENT_ID     :", creds.client_id)
print("YOUTUBE_CLIENT_SECRET :", creds.client_secret)
print("YOUTUBE_REFRESH_TOKEN :", creds.refresh_token)
