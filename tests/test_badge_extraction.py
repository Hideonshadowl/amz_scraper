#!/usr/bin/env python3
"""
Test script for badge extraction functionality.
This script demonstrates how to use the new badge extraction features.
"""

import json
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from service.amazon_asin_service import scrape_asin

def test_badge_extraction():
    """
    Test the badge extraction functionality with a sample ASIN.
    """
    # Test with a sample ASIN that might have badges
    test_asin = "B0BWDVQBW2"  # Example ASIN from the user's HTML
    country = "US"
    
    print(f"Testing badge extraction for ASIN: {test_asin}")
    print("=" * 50)
    
    # Scrape the ASIN
    result = scrape_asin(test_asin, country)
    
    if result:
        print("✅ Successfully scraped ASIN data")
        print("\n🏷️ Badge Information:")
        print("-" * 30)
        
        # Display badge information
        badge_info = result.get('badge_info', {})
        
        if badge_info:
            print(f"Total badges found: {len(badge_info.get('badges', []))}")
            print(f"Amazon's Choice: {'✅ Yes' if badge_info.get('amazon_choice', False) else '❌ No'}")
            print(f"Best Seller: {'✅ Yes' if badge_info.get('best_seller', False) else '❌ No'}")
            print(f"Amazon Recommended: {'✅ Yes' if badge_info.get('amazon_recommended', False) else '❌ No'}")
            
            print("\n📝 Badge Details:")
            for i, badge in enumerate(badge_info.get('badges', []), 1):
                print(f"  {i}. Type: {badge.get('type', 'unknown')}")
                print(f"     Text: {badge.get('text', 'N/A')}")
                print(f"     Category: {badge.get('category', 'N/A')}")
                print()
        else:
            print("❌ No badge information found")
        
        print("\n🔧 Complete Data Structure:")
        print("-" * 40)
        
        # Show the complete data structure (truncated for readability)
        display_data = {
            "asin": result.get('asin'),
            "title": result.get('title'),
            "brand": result.get('brand'),
            "badge_info": result.get('badge_info', {}),
            "badges": result.get('badge_info', {}).get('badges', []),
            "amazon_choice": result.get('badge_info', {}).get('amazon_choice', False),
            "best_seller": result.get('badge_info', {}).get('best_seller', False),
            "amazon_recommended": result.get('badge_info', {}).get('amazon_recommended', False),
            "scraped_at": result.get('scraped_at')
        }
        
        print(json.dumps(display_data, indent=2, ensure_ascii=False))
        
    else:
        print("❌ Failed to scrape ASIN data")
        return False
    
    return True

def show_badge_data_format():
    """
    Show the expected JSON format for badge data.
    """
    print("\n📋 Badge Data Format Documentation")
    print("=" * 50)
    
    example_badge_data = {
        "asin": "B0BWDVQBW2",
        "title": "Sample Product Title",
        "brand": "Sample Brand",
        
        # New badge-related fields
        "badge_info": {
            "badges": [
                {
                    "type": "amazon_choice",
                    "text": "Amazon's Choice",
                    "category": None
                },
                {
                    "type": "best_seller",
                    "text": "#1 Best Seller",
                    "category": "Electronics"
                },
                {
                    "type": "new_release",
                    "text": "New Release",
                    "category": None
                }
            ],
            "amazon_choice": True,
            "best_seller": True,
            "amazon_recommended": False
        },
        
        # Convenient direct access fields
        "badges": [
            {
                "type": "amazon_choice",
                "text": "Amazon's Choice",
                "category": None
            },
            {
                "type": "best_seller",
                "text": "#1 Best Seller",
                "category": "Electronics"
            }
        ],
        "amazon_choice": True,
        "best_seller": True,
        "amazon_recommended": False,
        
        # Existing fields...
        "current_price": 29.99,
        "list_price": 39.99,
        "star": 4.5,
        "ratings_count": 1234,
        "scraped_at": "2024-01-15T10:30:00"
    }
    
    print("📝 Complete Badge Data Structure:")
    print(json.dumps(example_badge_data, indent=2, ensure_ascii=False))
    
    print("\n📖 Field Descriptions:")
    print("-" * 30)
    print("badge_info: Complete badge information object")
    print("  ├── badges: Array of all badges found")
    print("  │   ├── type: Badge type (amazon_choice, best_seller, etc.)")
    print("  │   ├── text: Original badge text from the page")
    print("  │   └── category: Badge category (if available)")
    print("  ├── amazon_choice: Boolean flag for Amazon's Choice")
    print("  ├── best_seller: Boolean flag for Best Seller")
    print("  └── amazon_recommended: Boolean flag for Amazon Recommended")
    print("")
    print("badges: Direct access to badges array (for convenience)")
    print("amazon_choice: Direct boolean flag (for convenience)")
    print("best_seller: Direct boolean flag (for convenience)")
    print("amazon_recommended: Direct boolean flag (for convenience)")
    
    print("\n🎯 Badge Types Supported:")
    print("-" * 30)
    print("• amazon_choice: Amazon's Choice badge")
    print("• best_seller: Best Seller badge")
    print("• amazon_recommended: Amazon Recommended badge")
    print("• new_release: New Release badge")
    print("• limited_time: Limited Time badge")
    print("• deal: Deal badge")
    print("• other: Other unrecognized badges")

if __name__ == "__main__":
    print("🚀 Badge Extraction Test Script")
    print("=" * 40)
    
    # Show the data format first
    show_badge_data_format()
    
    # Ask user if they want to run the actual test
    print("\n" + "=" * 50)
    response = input("Do you want to run the live test? (y/n): ").lower().strip()
    
    if response == 'y':
        success = test_badge_extraction()
        if success:
            print("\n✅ Test completed successfully!")
        else:
            print("\n❌ Test failed!")
    else:
        print("\n📋 Data format documentation shown above.")
        print("Run with 'y' to test with actual ASIN scraping.") 