#!/usr/bin/env python3
"""
Chrome cleanup utility
Kills any hanging Chrome or ChromeDriver processes
"""

from utils.webdriver_utils import kill_existing_chrome_processes
import subprocess
import platform

def cleanup_chrome_processes():
    """Clean up any hanging Chrome or ChromeDriver processes"""
    print("Cleaning up Chrome and ChromeDriver processes...")
    
    try:
        kill_existing_chrome_processes()
        print("✅ Chrome processes cleanup completed")
    except Exception as e:
        print(f"❌ Error during cleanup: {e}")

def check_chrome_processes():
    """Check if there are any Chrome processes running"""
    system = platform.system().lower()
    
    try:
        if system == 'darwin':  # macOS
            result = subprocess.run(['pgrep', '-f', 'chrome'], capture_output=True, text=True)
            if result.stdout.strip():
                print(f"Found Chrome processes: {result.stdout.strip()}")
            else:
                print("No Chrome processes found")
                
            result = subprocess.run(['pgrep', '-f', 'chromedriver'], capture_output=True, text=True)
            if result.stdout.strip():
                print(f"Found ChromeDriver processes: {result.stdout.strip()}")
            else:
                print("No ChromeDriver processes found")
                
    except Exception as e:
        print(f"Error checking processes: {e}")

if __name__ == "__main__":
    print("=== Chrome Process Cleanup ===")
    
    print("\nBefore cleanup:")
    check_chrome_processes()
    
    print("\nRunning cleanup...")
    cleanup_chrome_processes()
    
    print("\nAfter cleanup:")
    check_chrome_processes()
    
    print("\n✅ Cleanup completed!") 