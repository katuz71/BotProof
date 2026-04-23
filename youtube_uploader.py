# -*- coding: utf-8 -*-
import os
import time
import json
import gspread
from datetime import datetime, timedelta
from oauth2client.service_account import ServiceAccountCredentials
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

# Load config
CREDENTIALS_FILE = "credentials.json"
CLIENT_SECRETS_FILE = "client_secrets.json"
TOKEN_FILE = "token.json"
SHEET_NAME = "Jobhakai"
WORKSHEET_NAME = "BotProof"

# Scopes for YouTube Upload
YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def get_google_sheet():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ {CREDENTIALS_FILE} not found.")
        return None
    
    try:
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)
        sh = client.open(SHEET_NAME)
        return sh.worksheet(WORKSHEET_NAME)
    except Exception as e:
        print(f"❌ Google Sheets Error: {e}")
        return None

def get_youtube_client():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, YT_SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("🔄 Refreshing YouTube token...")
            creds.refresh(Request())
        else:
            if not os.path.exists(CLIENT_SECRETS_FILE):
                print(f"❌ {CLIENT_SECRETS_FILE} not found. Cannot authorize YouTube.")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, YT_SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
            
    return build("youtube", "v3", credentials=creds)

def parse_date_for_yt(date_str):
    # Expected: DD.MM.YYYY HH:MM:SS
    # Target: YYYY-MM-DDTHH:MM:SS.000Z
    try:
        dt = datetime.strptime(date_str, "%d.%m.%Y %H:%M:%S")
        # Ensure date is in the future
        if dt < datetime.now():
            dt = datetime.now() + timedelta(days=1)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    except Exception as e:
        print(f"⚠️ Date parse error ({date_str}): {e}. Scheduling for tomorrow.")
        tomorrow = datetime.now() + timedelta(days=1)
        return tomorrow.strftime("%Y-%m-%dT%H:%M:%S.000Z")

def upload_video(youtube, file_path, title, description, publish_at):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": ['AI', 'automation', 'business', 'chatbot', 'shorts'],
            "categoryId": "28"
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False
        }
    }

    media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    print(f"📤 Uploading: {file_path}...")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"📈 Progress: {int(status.progress() * 100)}%")

    print(f"✅ Video uploaded! ID: {response['id']}")
    return response

def main():
    worksheet = get_google_sheet()
    if not worksheet:
        return

    records = worksheet.get_all_values()
    if len(records) < 2:
        print("No data in sheet.")
        return

    target_row = None
    row_num = -1
    for i, row in enumerate(records):
        if i == 0: continue
        if len(row) >= 5 and row[4] == "VIDEO_DONE":
            target_row = row
            row_num = i + 1
            break

    if not target_row:
        print("✅ No rows with status 'VIDEO_DONE' found.")
        return

    yt_title = target_row[2]
    yt_description = target_row[3]
    raw_date = target_row[5]
    
    video_path = f"assets/ready_videos/video_{row_num}.mp4"
    if not os.path.exists(video_path):
        print(f"⚠️ Video file not found: {video_path}. Skipping.")
        return

    print(f"🎥 Preparing to upload row {row_num}: {yt_title}")

    # YouTube client
    youtube = get_youtube_client()
    if not youtube:
        return

    # Parse date
    publish_at = parse_date_for_yt(raw_date)

    try:
        upload_video(youtube, video_path, yt_title, yt_description, publish_at)
        
        # Update Status to SCHEDULED
        worksheet.update_cell(row_num, 5, "SCHEDULED")
        print("📊 Status updated to SCHEDULED.")
        
    except HttpError as e:
        print(f"❌ YouTube API Error: {e}")
    except Exception as e:
        print(f"❌ Error during upload: {e}")

if __name__ == "__main__":
    main()
