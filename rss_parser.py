# -*- coding: utf-8 -*-
import os
import time
import json
import re
import random
import feedparser
import requests
import gspread
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
from oauth2client.service_account import ServiceAccountCredentials

# Load environment variables
load_dotenv(override=True)

raw_key = os.getenv("OPENAI_API_KEY")
OPENAI_API_KEY = raw_key.strip(" '\"\n\r") if raw_key else None
HISTORY_FILE = "parsed_history.txt"
CREDENTIALS_FILE = "credentials.json"
SHEET_NAME = "Jobhakai"
WORKSHEET_NAME = "BotProof"

# RSS Feeds
RSS_FEEDS = [
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://venturebeat.com/category/ai/feed/",
    "https://feeds.arstechnica.com/arstechnica/technology-lab"
]

def diag_openai_key():
    if not OPENAI_API_KEY:
        print("❌ OPENAI_API_KEY is not set in .env")
        return
    prefix = OPENAI_API_KEY[:10]
    suffix = OPENAI_API_KEY[-4:]
    print(f"🔑 OpenAI Key Diag: {prefix}...{suffix}")

def get_parsed_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_to_history(title):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(title + "\n")

def strip_html_tags(text):
    """Remove HTML tags from RSS summary."""
    if not text:
        return ""
    clean = re.sub(r'<[^>]+>', ' ', text)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean[:2000]  # Ограничиваем длину чтобы не перегружать OpenAI

def get_google_sheet():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ {CREDENTIALS_FILE} not found. Google Sheets integration will fail.")
        return None
    
    try:
        creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)
        
        sh = client.open(SHEET_NAME)
    except gspread.SpreadsheetNotFound:
        print(f"❌ Spreadsheet '{SHEET_NAME}' not found.")
        return None
    except Exception as e:
        print(f"❌ Google Sheets Error: {e}")
        return None
    
    try:
        worksheet = sh.worksheet(WORKSHEET_NAME)
    except gspread.WorksheetNotFound:
        print(f"📝 Creating worksheet '{WORKSHEET_NAME}'...")
        worksheet = sh.add_worksheet(title=WORKSHEET_NAME, rows="100", cols="20")
        # Initialize headers if needed? User didn't specify, but good practice.
    
    return worksheet

def process_with_openai(title, summary):
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    prompt = (
        "You are an AGGRESSIVE AI BUSINESS PRODUCER. Your goal is to turn boring tech news into viral YouTube Shorts content. "
        "Style: bold, expert, but simple. Target audience: business owners who waste money on human support staff. "
        "Focus on ROI, cost savings, and 'the future is already here' angle. "
        "Return the response in JSON format.\n\n"
        f"ARTICLE TITLE: {title}\n"
        f"ARTICLE SUMMARY: {summary}\n\n"
        "Generate the following fields:\n"
        "1. screen_title: A clickbait hook, 3-6 words, ALL CAPS, in English.\n"
        "2. script: Full narrator script in English. Conversational style, use dashes (-) and ellipses (...) for pauses. "
        "Duration should be 30-50 seconds when read. MUST end with: 'Want to automate your business? Link to our AI solution — in the profile description. Check it out!'\n"
        "3. col3: Clickable YouTube title in English + 1 emoji.\n"
        "4. col4: YouTube description in English (1 sentence + hashtags #AI #automation #business #shorts).\n"
        "5. tg_post: Leave as an empty string \"\"."
    )
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an AGGRESSIVE AI BUSINESS PRODUCER. Bold, expert, no fluff. You answer only in valid JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.7
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except Exception as e:
        print(f"❌ OpenAI Error: {e}")
        exit(1)

def main():
    diag_openai_key()
    
    history = get_parsed_history()
    print(f"📚 Articles in history: {len(history)}")
    
    all_entries = []
    feeds_shuffled = RSS_FEEDS.copy()
    random.shuffle(feeds_shuffled)
    for url in feeds_shuffled:
        print(f"🌐 Fetching RSS: {url}")
        try:
            feed = feedparser.parse(url)
            if feed.bozo:
                print(f"⚠️ Warning: Bozo error on feed {url}")
            all_entries.extend(feed.entries)
        except Exception as e:
            print(f"⚠️ Failed to parse {url}: {e}")
            continue

    print(f"🔎 Found {len(all_entries)} articles in RSS feeds.")
    
    new_article = None
    for entry in all_entries:
        title = entry.title
        if title not in history:
            new_article = entry
            break
            
    if not new_article:
        print("✅ No new articles to process.")
        return

    print(f"🚀 Processing new article: {new_article.title}")
    
    # Extract summary/description
    summary = new_article.get("summary", "")
    if not summary and "description" in new_article:
        summary = new_article.description
    
    summary = strip_html_tags(summary)
        
    # Process with OpenAI
    ai_data = process_with_openai(new_article.title, summary)
    
    # Prepare row for Google Sheets
    # Format: [screen_title, script, col3, col4, "NEW", DD.MM.YYYY HH:MM:SS, tg_post, ""]
    now = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    row = [
        ai_data.get("screen_title", ""),
        ai_data.get("script", ""),
        ai_data.get("col3", ""),
        ai_data.get("col4", ""),
        "NEW",
        now,
        ai_data.get("tg_post", ""),
        ""
    ]
    
    # Write to Google Sheets
    worksheet = get_google_sheet()
    if worksheet:
        worksheet.append_row(row)
        print("📊 Data appended to Google Sheets.")
    else:
        print("⚠️ Skipped Google Sheets update due to missing credentials or spreadsheet.")

    # Save to history
    save_to_history(new_article.title)
    print("✅ Finished.")

if __name__ == "__main__":
    main()
