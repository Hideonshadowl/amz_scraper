# controller/upload_blog.py
import json
import re
from flask import Blueprint, request, jsonify
import markdown2
from datetime import datetime
import logging

# tools_service removed as part of non-scraping functionality cleanup
from service.review_analysis.scrape_reviews_service import scrape_asins
from utils.task_queue import TaskQueue
from workers.review_task_worker import tasks_queue


tools_controller = Blueprint('tools_controller', __name__)

# 配置日志记录
logger = logging.getLogger(__name__)


# Non-scraping functionality endpoints removed:
# - upload_blog_to_shopify: Blog content upload to Shopify  
# - check_prohibited_words: Prohibited words checking
# - tier_assess: Content tier assessment
# - combine_json_data: JSON data combination
# - format_html_to_markdown: HTML to Markdown conversion
# - format_json_to_markdown: JSON to Markdown conversion


@tools_controller.route('/add_full_task', methods=['POST'])
def add_full_task():
    data = request.get_json()
    category = data.get('Category', 'electronics')
    asins = data.get('Asins', [])
    country = data.get('Country', 'US')
    if isinstance(asins, str):  # Check if it's a string
        asins = [asin.strip() for asin in re.split(r'[^A-Za-z0-9]+', asins) if asin.strip()]
    else:
        asins = []  # Fallback in case it's not a string
    complete_task_link = data.get('complete_task_link', '')

    if not complete_task_link:
        return jsonify({"error": "complete_task_link is required"}), 400

    if not asins:
        return jsonify({"error": "asins is required"}), 400

    # 将任务加入队列
    tasks_queue.add_task(category, asins, complete_task_link, country)

    return jsonify({"message": "Task added successfully", "category": category, "asins": asins,
                    "complete_task_link": complete_task_link})

@tools_controller.route('/scrape_listing', methods=['POST'])
def scrape_listing():
    """
    API endpoint to scrape Amazon listings for given ASINs.
    Expects a JSON payload with an 'asins' key containing a list of ASINs.
    Returns the scraped product information in JSON format.
    """
    data = request.get_json()
    asins = data.get('asins', [])

    if not asins:
        return jsonify({"error": "No ASINs provided"}), 400

    # Call the scrape_asins function to get the product data
    try:
        scraped_data = scrape_asins(asins)
        return jsonify({"status": "success", "data": json.loads(scraped_data)})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@tools_controller.route('/open_amazon_login', methods=['GET'])
def open_amazon_login():
    """
    Opens Amazon login pages for all configured countries using their respective Chrome profiles.
    This allows the user to manually log in to each Amazon site with the correct profile.
    
    Query parameters:
    - country: Optional. If provided, only opens the login page for the specified country.
                Otherwise, opens login pages for all configured countries.
    
    Returns a JSON response with the status of each login page opening attempt.
    """
    from service.review_analysis.scrape_reviews_service import COUNTRY_DOMAINS
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service as ChromeService
    from webdriver_manager.chrome import ChromeDriverManager
    import json
    import os
    import time
    
    # Get country from query parameters if provided
    country = request.args.get('country', None)
    
    # Read configuration
    config = {}
    if os.path.exists('server_config.json'):
        with open('server_config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)
    
    country_profiles = config.get('country_profiles', {})
    default_country = config.get('default_country', 'US')
    browser_profile_path = config.get('browser_profile_path', '')
    
    # If country is specified, only open that one
    countries_to_open = [country] if country else list(country_profiles.keys())
    
    results = {}
    
    for country_code in countries_to_open:
        try:
            # Skip if country is not supported
            if country_code not in COUNTRY_DOMAINS:
                results[country_code] = {
                    "status": "error",
                    "message": f"Unsupported country code: {country_code}"
                }
                continue
            
            # Get profile path for this country
            profile_path = country_profiles.get(country_code, browser_profile_path)
            if not profile_path:
                results[country_code] = {
                    "status": "error",
                    "message": f"No profile path configured for country: {country_code}"
                }
                continue
            
            # Set up Chrome options with the country-specific profile
            options = Options()
            options.add_argument(f"user-data-dir={profile_path}")
            
            # Launch Chrome with the profile
            driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
            
            # Navigate to the Amazon login page for this country
            domain = COUNTRY_DOMAINS[country_code]
            login_url = f"https://{domain}"
            driver.get(login_url)
            
            # Add result
            results[country_code] = {
                "status": "success",
                "message": f"Opened Amazon login page for {country_code} using profile: {profile_path}",
                "url": login_url
            }
            
            # Keep the browser open for the user to log in manually
            # The browser will stay open until the user closes it
            
        except Exception as e:
            results[country_code] = {
                "status": "error",
                "message": str(e)
            }
    
    return jsonify({
        "status": "success",
        "message": "Amazon login pages opened",
        "results": results
    })


