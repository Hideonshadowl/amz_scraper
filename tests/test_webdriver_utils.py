#!/usr/bin/env python3
"""
Test script for webdriver utilities
"""

from utils.webdriver_utils import (
    detect_environment, 
    load_webdriver_config, 
    create_chrome_driver,
    get_country_domains,
    validate_country
)

def test_webdriver_utils():
    print("=== Testing WebDriver Utils ===")
    
    # Test environment detection
    env = detect_environment()
    print(f"Environment: {env}")
    
    # Test config loading
    config = load_webdriver_config()
    print(f"Config loaded: {bool(config)}")
    print(f"Browser profile path: {config.get('browser_profile_path', 'Not set')}")
    print(f"Default country: {config.get('default_country', 'Not set')}")
    
    # Test country domains
    domains = get_country_domains()
    print(f"Available domains: {list(domains.keys())}")
    
    # Test country validation
    test_country = validate_country('US')
    print(f"Validated country US: {test_country}")
    
    # Test WebDriver creation (without actually creating it to avoid dependencies)
    print("\nWebDriver utilities initialized successfully!")
    print("To test actual WebDriver creation, run:")
    print("driver = create_chrome_driver(country='US')")

if __name__ == "__main__":
    test_webdriver_utils() 