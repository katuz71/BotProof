# -*- coding: utf-8 -*-
import os
import re
import json
import random
import gspread
import PIL.Image
from datetime import datetime
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials
from openai import OpenAI

# MoviePy imports
from moviepy.editor import (
    VideoFileClip, AudioFileClip, TextClip, CompositeVideoClip, 
    CompositeAudioClip, concatenate_videoclips, ColorClip
)
import moviepy.audio.fx.all as afx
import moviepy.video.fx.all as vfx
from moviepy.config import change_settings

# Pillow patch for MoviePy/Pillow compatibility
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

# Linux ImageMagick path
change_settings({"IMAGEMAGICK_BINARY": "/usr/bin/convert"})

# Load environment variables
load_dotenv(override=True)

raw_key = os.getenv("OPENAI_API_KEY")
OPENAI_API_KEY = raw_key.strip(" '\"\n\r") if raw_key else None

CREDENTIALS_FILE = "credentials.json"
SHEET_NAME = "Jobhakai"
WORKSHEET_NAME = "BotProof"
TEMP_VOICE_PATH = "temp/voice.mp3"
FONT_NAME = "Liberation-Sans-Bold"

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

def generate_tts(text, output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    print(f"🎙 Generating TTS for: {text[:50]}...")
    client = OpenAI(api_key=OPENAI_API_KEY)
    try:
        response = client.audio.speech.create(
            model="tts-1-hd",
            voice="onyx",
            input=text,
            speed=1.05
        )
        response.write_to_file(output_path)
        return True
    except Exception as e:
        print(f"❌ TTS Error: {e}")
        return False

def get_random_backgrounds(duration, bg_dir="assets/backgrounds/"):
    if not os.path.exists(bg_dir):
        print(f"❌ Background directory {bg_dir} not found.")
        return None
    
    files = [os.path.join(bg_dir, f) for f in os.listdir(bg_dir) if f.endswith(('.mp4', '.mov'))]
    if not files:
        print(f"❌ No video files found in {bg_dir}")
        return None
    
    print(f"🎬 Found {len(files)} background videos.")
    
    clips = []
    current_duration = 0
    while current_duration < duration:
        bg_path = random.choice(files)
        try:
            clip = VideoFileClip(bg_path).resize(height=1920)
            # Crop to 1080x1920
            w, h = clip.size
            if w > 1080:
                clip = clip.crop(x_center=w/2, width=1080)
            
            # Use a random 4-second segment if possible
            if clip.duration > 4:
                start_t = random.uniform(0, clip.duration - 4)
                clip = clip.subclip(start_t, start_t + 4)
            
            clips.append(clip)
            current_duration += clip.duration
        except Exception as e:
            print(f"⚠️ Error loading clip {bg_path}: {e}")
            continue
            
    final_bg = concatenate_videoclips(clips).subclip(0, duration)
    return final_bg

def create_subtitles(text, total_duration):
    words = text.split()
    chunks = [" ".join(words[i:i+2]) for i in range(0, len(words), 2)]
    
    # Calculate durations based on character length
    total_chars = sum(len(c) for c in chunks)
    subtitle_clips = []
    start_time = 0
    
    for chunk in chunks:
        duration = (len(chunk) / total_chars) * total_duration
        txt_clip = TextClip(
            chunk.upper(),
            fontsize=70,
            color='yellow',
            font=FONT_NAME,
            stroke_color='black',
            stroke_width=2,
            method='caption',
            size=(900, None),
            align='center'
        ).set_start(start_time).set_duration(duration).set_position(('center', 0.75), relative=True)
        
        subtitle_clips.append(txt_clip)
        start_time += duration
        
    return subtitle_clips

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
        if len(row) >= 5 and row[4] == "POSTED":
            target_row = row
            row_num = i + 1
            break

    if not target_row:
        print("✅ No rows with status 'POSTED' found.")
        return

    screen_title = target_row[0]
    script = target_row[1]
    yt_title = target_row[2]

    print(f"🎬 Processing row {row_num}: {yt_title}")

    # Step 1: TTS
    if not generate_tts(script, TEMP_VOICE_PATH):
        return

    audio = AudioFileClip(TEMP_VOICE_PATH)
    duration = audio.duration

    # Step 2: Backgrounds
    bg_video = get_random_backgrounds(duration)
    if not bg_video:
        audio.close()
        return

    # Step 3: Music
    music_dir = "assets/music/"
    music_clip = None
    if os.path.exists(music_dir):
        m_files = [os.path.join(music_dir, f) for f in os.listdir(music_dir) if f.endswith(('.mp3', '.wav'))]
        if m_files:
            m_path = random.choice(m_files)
            music_clip = AudioFileClip(m_path).volumex(0.1).set_duration(duration)
    
    final_audio = audio
    if music_clip:
        final_audio = CompositeAudioClip([audio, music_clip])

    bg_video = bg_video.set_audio(final_audio)

    # Step 4: Title Overlay (First 3 seconds)
    title_clip = TextClip(
        screen_title.upper(),
        fontsize=90,
        color='white',
        font=FONT_NAME,
        stroke_color='black',
        stroke_width=3,
        method='caption',
        size=(1000, None),
        align='center'
    ).set_start(0).set_duration(3).set_position(('center', 0.25), relative=True)

    # Step 5: Subtitles
    subs = create_subtitles(script, duration)

    # Step 6: Compose and Render
    final_video = CompositeVideoClip([bg_video, title_clip] + subs, size=(1080, 1920))
    
    output_filename = f"assets/ready_videos/video_{row_num}.mp4"
    try:
        final_video.write_videofile(
            output_filename,
            fps=24,
            threads=2,
            preset="ultrafast",
            codec="libx264",
            audio_codec="aac",
            bitrate="5000k"
        )
        print(f"✅ Video saved to {output_filename}")
        
        # Update Status to VIDEO_DONE
        worksheet.update_cell(row_num, 5, "VIDEO_DONE")
        print("📊 Status updated to VIDEO_DONE.")
        
    except Exception as e:
        print(f"❌ Render Error: {e}")
    finally:
        # Cleanup
        final_video.close()
        bg_video.close()
        audio.close()
        if music_clip: music_clip.close()
        if os.path.exists(TEMP_VOICE_PATH):
            os.remove(TEMP_VOICE_PATH)

if __name__ == "__main__":
    main()
