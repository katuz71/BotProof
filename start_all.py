# -*- coding: utf-8 -*-
import subprocess
import sys
import time

def run_script(script_name):
    print("\n" + "="*50)
    print(f"🚀 STAGE: {script_name}")
    print("="*50)
    
    try:
        # Run script using the current python executable
        result = subprocess.run([sys.executable, script_name])
        
        if result.returncode != 0:
            print(f"\n⚠️ WARNING: {script_name} finished with exit code {result.returncode}")
        else:
            print(f"\n✅ {script_name} completed successfully.")
            
    except Exception as e:
        print(f"\n❌ ERROR: Failed to run {script_name}: {e}")
    
    print("="*50 + "\n")

def main():
    scripts = [
    "content_generator.py",
    "rss_parser.py",
    "tg_autoposter.py",
    "shorts_maker.py",
    "youtube_uploader.py"
 ]
    
    start_time = time.time()
    
    for script in scripts:
        run_script(script)
        # Small pause between stages
        time.sleep(1)
        
    end_time = time.time()
    total_duration = end_time - start_time
    
    print("\n" + "#"*50)
    print("✨ ALL STAGES FINISHED")
    print(f"⏱ Total duration: {total_duration:.2f} seconds")
    print("#"*50)

if __name__ == "__main__":
    main()
