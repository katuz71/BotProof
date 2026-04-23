# -*- coding: utf-8 -*-
import os
import gspread
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials

# Load environment variables
load_dotenv(override=True)

CREDENTIALS_FILE = "credentials.json"
SHEET_NAME = "Jobhakai"
WORKSHEET_NAME = "BotProof"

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

def main():
    worksheet = get_google_sheet()
    if not worksheet:
        return

    # Get all rows
    records = worksheet.get_all_values()
    if len(records) < 2:
        print("No data in sheet.")
        return

    # Find first row with Status == "NEW"
    # Column 5 is index 4 (1-indexed for gspread update is 5)
    target_row_index = -1
    for i, row in enumerate(records):
        if i == 0: continue # Skip header
        if len(row) >= 5 and row[4] == "NEW":
            target_row_index = i + 1
            break

    if target_row_index == -1:
        print("✅ No new posts to process.")
        return

    print(f"🚀 Processing row {target_row_index}...")

    # Update Status (Col 5) to "POSTED"
    # Update TG Status (Col 8) to "SKIPPED"
    try:
        worksheet.update_cell(target_row_index, 5, "POSTED")
        worksheet.update_cell(target_row_index, 8, "SKIPPED")
        print(f"✅ Row {target_row_index} updated: POSTED / SKIPPED.")
    except Exception as e:
        print(f"❌ Failed to update sheet: {e}")

if __name__ == "__main__":
    main()
