#!/usr/bin/env python3
"""
Test Chrome WebDriver functionality
"""

from utils.webdriver_utils import (
    detect_environment, 
    create_chrome_driver,
    cleanup_webdriver,
    kill_existing_chrome_processes
)
import time

def test_webdriver():
    """Test WebDriver creation and basic functionality"""
    print("=== Testing Chrome WebDriver ===")
    
    # Clean up any existing ChromeDriver processes first
    print("\n1. Cleaning up existing ChromeDriver processes...")
    kill_existing_chrome_processes()
    
    # Test environment detection
    env = detect_environment()
    print(f"\n2. Environment detected: {env}")
    
    # Test WebDriver creation
    print("\n3. Creating WebDriver...")
    driver = None
    
    try:
        # Create WebDriver with visible browser (not headless) for local testing
        driver = create_chrome_driver(country='US', headless=False)
        
        if driver:
            print("✅ WebDriver created successfully!")
            print(f"   Browser should be visible on your screen")
            
            # Test basic functionality
            print("\n4. Testing basic functionality...")
            driver.get("https://www.google.com")
            print(f"   Page title: {driver.title}")
            print("✅ Basic functionality test passed!")
            
            # Test Amazon page (relevant to our scraping)
            print("\n5. Testing Amazon page...")
            driver.get("https://www.amazon.com")
            time.sleep(2)
            print(f"   Amazon page title: {driver.title}")
            print("✅ Amazon page test passed!")
            
            # Wait a bit to see the browser
            print("\n6. Waiting 5 seconds (you should see the browser)...")
            time.sleep(5)
            
        else:
            print("❌ Failed to create WebDriver")
            
    except Exception as e:
        print(f"❌ Error during WebDriver test: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        if driver:
            print("\n7. Cleaning up WebDriver...")
            cleanup_webdriver(driver)
            print("✅ WebDriver cleanup completed")

if __name__ == "__main__":
    test_webdriver() 