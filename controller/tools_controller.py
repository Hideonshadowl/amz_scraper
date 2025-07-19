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





