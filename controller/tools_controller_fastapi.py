#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Tools Controller - FastAPI Router

Amazon爬取工具的API路由器，提供：
- 任务队列管理
- Amazon商品信息爬取
- Amazon登录页面管理
- 爬取任务的添加和管理
"""

import json
import re
import os
import time
import logging
import glob
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

# tools_service removed as part of non-scraping functionality cleanup
from service.review_analysis.scrape_reviews_service import scrape_asins, COUNTRY_DOMAINS
from utils.task_queue import TaskQueue
from workers.review_task_worker import tasks_queue, send_scraping_task_to_rabbitmq
from utils.logging_utils import get_logger

# Configure logging
logger = logging.getLogger(__name__)

# Create FastAPI router
tools_router = APIRouter(tags=["tools"])

# Pydantic models for request/response validation
class AddTaskRequest(BaseModel):
    Category: str = "electronics"
    Asins: List[str] = []
    Country: str = "US"
    complete_task_link: str

class AddRabbitMQTaskRequest(BaseModel):
    Category: str = "electronics"
    Asins: List[str] = []
    Country: str = "US"
    complete_task_link: str
    task_type: str = Field(default="LISTING_SCRAPE_SERVER", description="Task type: LISTING_SCRAPE_SERVER or SCRAPE_SERVER")
    high_priority: bool = Field(default=True, description="Whether to use high priority queue")

class ScrapeListingRequest(BaseModel):
    asins: List[str]

class TaskResponse(BaseModel):
    message: str
    category: str
    asins: List[str]
    complete_task_link: str

class ScrapeResponse(BaseModel):
    status: str
    data: Optional[dict] = None
    message: Optional[str] = None

class LoginResponse(BaseModel):
    status: str
    message: str
    results: dict

# Non-scraping functionality endpoints removed:
# - upload_blog_to_shopify: Blog content upload to Shopify  
# - check_prohibited_words: Prohibited words checking
# - tier_assess: Content tier assessment
# - combine_json_data: JSON data combination
# - format_html_to_markdown: HTML to Markdown conversion
# - format_json_to_markdown: JSON to Markdown conversion

@tools_router.post("/add_full_task", response_model=TaskResponse)
async def add_full_task(request: AddTaskRequest):
    """
    Add a full scraping task to the queue.
    
    Args:
        request: Task details including category, ASINs, country, and callback URL
        
    Returns:
        Task confirmation with details
    """
    try:
        category = request.Category
        asins = request.Asins
        country = request.Country
        complete_task_link = request.complete_task_link

        # Process ASINs if they're provided as a string
        if isinstance(asins, str):
            asins = [asin.strip() for asin in re.split(r'[^A-Za-z0-9]+', asins) if asin.strip()]
        elif not isinstance(asins, list):
            asins = []

        if not complete_task_link:
            raise HTTPException(status_code=400, detail="complete_task_link is required")

        if not asins:
            raise HTTPException(status_code=400, detail="asins is required")

        # 将任务加入队列
        tasks_queue.add_task(category, asins, complete_task_link, country)

        logger.info(f"Added task: category={category}, asins={len(asins)}, country={country}")

        return TaskResponse(
            message="Task added successfully",
            category=category,
            asins=asins,
            complete_task_link=complete_task_link
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@tools_router.post("/scrape_listing", response_model=ScrapeResponse)
async def scrape_listing(request: ScrapeListingRequest):
    """
    API endpoint to scrape Amazon listings for given ASINs.
    
    Args:
        request: Request containing list of ASINs to scrape
        
    Returns:
        Scraped product information in JSON format
    """
    try:
        asins = request.asins

        if not asins:
            raise HTTPException(status_code=400, detail="No ASINs provided")

        logger.info(f"Starting scraping for {len(asins)} ASINs: {asins}")

        # Call the scrape_asins function to get the product data
        scraped_data = scrape_asins(asins)
        
        return ScrapeResponse(
            status="success",
            data=json.loads(scraped_data)
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {e}")
        raise HTTPException(status_code=500, detail="Failed to parse scraped data")
    except Exception as e:
        logger.error(f"Error scraping listings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@tools_router.get("/open_amazon_login", response_model=LoginResponse)
async def open_amazon_login(account_id: Optional[str] = Query(None), country: Optional[str] = Query(None)):
    """
    Opens Amazon login pages for all configured account profiles using their respective Chrome profiles.
    This allows the user to manually log in to each Amazon site with the correct profile.
    
    Query parameters:
    - account_id: Optional. If provided, only opens profiles for the specified account.
                  Otherwise, opens profiles for all enabled accounts.
    - country: Optional. If provided along with account_id, only opens the profile for the specified account and country.
    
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
    
    # Get query parameters
    target_account_id = account_id
    target_country = country
    
    # Read configuration
    config = {}
    if os.path.exists('server_config.json'):
        with open('server_config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)
    
    # Get amazon_accounts configuration
    amazon_accounts = config.get('amazon_accounts', {})
    if not amazon_accounts:
        # Fallback to legacy configuration
        country_profiles = config.get('country_profiles', {})
        browser_profile_path = config.get('browser_profile_path', '')
        
        # Create a mock account structure for backward compatibility
        amazon_accounts = {
            'legacy_account': {
                'enabled': True,
                'name': 'Legacy Account',
                'country_profiles': country_profiles
            }
        }
    
    results = {}
    total_profiles_opened = 0
    
    # Process each account
    for account_id, account_config in amazon_accounts.items():
        # Skip if account is disabled
        if not account_config.get('enabled', False):
            results[account_id] = {
                "status": "skipped",
                "message": f"Account {account_id} is disabled"
            }
            continue
        
        # Skip if specific account requested and this is not it
        if target_account_id and account_id != target_account_id:
            continue
        
        account_name = account_config.get('name', account_id)
        country_profiles = account_config.get('country_profiles', {})
        
        # Initialize account results
        results[account_id] = {
            "account_name": account_name,
            "status": "processing",
            "countries": {}
        }
        
        # Process each country profile for this account
        for country_code, profile_path in country_profiles.items():
            # Skip if specific country requested and this is not it
            if target_country and country_code != target_country:
                continue
            
            try:
                # Skip if country is not supported
                if country_code not in COUNTRY_DOMAINS:
                    results[account_id]["countries"][country_code] = {
                        "status": "error",
                        "message": f"Unsupported country code: {country_code}"
                    }
                    continue
                
                # Validate profile path
                if not profile_path:
                    results[account_id]["countries"][country_code] = {
                        "status": "error",
                        "message": f"No profile path configured for country: {country_code}"
                    }
                    continue
                
                logger.info(f"Opening profile for account {account_id}, country {country_code}: {profile_path}")
                
                # Set up Chrome options with the account-specific profile
                options = Options()
                options.add_argument(f"user-data-dir={profile_path}")
                options.add_argument("--no-first-run")
                options.add_argument("--no-default-browser-check")
                
                # Launch Chrome with the profile
                try:
                    # Try to get the chromedriver path and fix potential path issues
                    chromedriver_path = ChromeDriverManager().install()
                    # Fix for macOS where it might point to wrong file
                    if chromedriver_path.endswith('THIRD_PARTY_NOTICES.chromedriver'):
                        chromedriver_path = chromedriver_path.replace('THIRD_PARTY_NOTICES.chromedriver', 'chromedriver')
                    elif not chromedriver_path.endswith('chromedriver'):
                        # Find the actual chromedriver executable in the same directory
                        driver_dir = os.path.dirname(chromedriver_path)
                        possible_drivers = glob.glob(os.path.join(driver_dir, '**/chromedriver'), recursive=True)
                        if possible_drivers:
                            chromedriver_path = possible_drivers[0]
                    
                    driver = webdriver.Chrome(service=ChromeService(chromedriver_path), options=options)
                except Exception as driver_error:
                    # Fallback: try without specifying service (use system chromedriver)
                    logger.warning(f"ChromeDriverManager failed, trying system chromedriver: {driver_error}")
                    driver = webdriver.Chrome(options=options)
                
                # Navigate to the Amazon login page for this country
                domain = COUNTRY_DOMAINS[country_code]
                login_url = f"https://{domain}"
                driver.get(login_url)
                
                # Record successful opening
                results[account_id]["countries"][country_code] = {
                    "status": "opened",
                    "message": f"Opened Amazon login page for {country_code} using profile: {profile_path}",
                    "url": login_url,
                    "wait_time": "60 seconds"
                }
                
                total_profiles_opened += 1
                
                # Wait for at least 1 minute (60 seconds) before proceeding to next profile
                logger.info(f"Waiting 60 seconds for profile {account_id}/{country_code}...")
                time.sleep(60)
                
                # Close the browser after wait time
                try:
                    driver.quit()
                    results[account_id]["countries"][country_code]["browser_closed"] = True
                    logger.info(f"Closed browser for profile {account_id}/{country_code}")
                except Exception as close_e:
                    logger.warning(f"Failed to close browser for {account_id}/{country_code}: {close_e}")
                    results[account_id]["countries"][country_code]["browser_closed"] = False
                
            except Exception as e:
                logger.error(f"Error opening profile for {account_id}/{country_code}: {e}")
                results[account_id]["countries"][country_code] = {
                    "status": "error",
                    "message": str(e)
                }
        
        # Update account status based on country results
        country_results = results[account_id]["countries"]
        if any(result.get("status") == "opened" for result in country_results.values()):
            results[account_id]["status"] = "completed"
        elif all(result.get("status") == "error" for result in country_results.values()):
            results[account_id]["status"] = "failed"
        else:
            results[account_id]["status"] = "partial"
    
    # Return overall results
    return {
        "status": "success",
        "message": f"Processed Amazon login profiles. Total profiles opened: {total_profiles_opened}",
        "total_profiles_opened": total_profiles_opened,
        "target_account": target_account_id,
        "target_country": target_country,
        "results": results
    }

@tools_router.post("/add_rabbitmq_task", response_model=TaskResponse)
async def add_rabbitmq_task(request: AddRabbitMQTaskRequest):
    """
    Add a scraping task directly to RabbitMQ queues.
    
    This endpoint bypasses the local task queue and sends tasks directly to RabbitMQ
    where they will be processed by the RabbitMQ worker.
    
    Args:
        request: Task details including category, ASINs, country, task type, and callback URL
        
    Returns:
        Task confirmation with details
    """
    try:
        category = request.Category
        asins = request.Asins
        country = request.Country
        complete_task_link = request.complete_task_link
        task_type = request.task_type
        high_priority = request.high_priority

        # Process ASINs if they're provided as a string
        if isinstance(asins, str):
            asins = [asin.strip() for asin in re.split(r'[^A-Za-z0-9]+', asins) if asin.strip()]
        elif not isinstance(asins, list):
            asins = []

        if not complete_task_link:
            raise HTTPException(status_code=400, detail="complete_task_link is required")

        if not asins:
            raise HTTPException(status_code=400, detail="asins is required")

        # Validate task type
        if task_type not in ['LISTING_SCRAPE_SERVER', 'SCRAPE_SERVER']:
            raise HTTPException(status_code=400, detail="task_type must be LISTING_SCRAPE_SERVER or SCRAPE_SERVER")

        # Generate unique task ID
        task_id = int(time.time() * 1000)  # Use timestamp as task ID

        # Send task directly to RabbitMQ
        success = send_scraping_task_to_rabbitmq(
            task_type=task_type,
            task_id=task_id,
            tag_id=category,
            asins=asins,
            country=country,
            high_priority=high_priority
        )

        if not success:
            raise HTTPException(status_code=500, detail="Failed to send task to RabbitMQ")

        logger.info(f"Added RabbitMQ task: task_id={task_id}, type={task_type}, category={category}, asins={len(asins)}, country={country}, high_priority={high_priority}")

        return TaskResponse(
            message=f"Task sent to RabbitMQ successfully (task_id: {task_id})",
            category=category,
            asins=asins,
            complete_task_link=complete_task_link
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding RabbitMQ task: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

# Additional utility endpoints
@tools_router.get("/health")
async def health_check():
    """Health check endpoint for the tools router."""
    return {"status": "healthy", "service": "tools-controller"}

@tools_router.post("/worker/heartbeat")
async def worker_heartbeat(request: dict):
    """Handle worker heartbeat requests."""
    try:
        worker_info = request.get('worker_info', {})
        status = request.get('status', 'unknown')
        is_registration = request.get('is_registration', False)
        timestamp = request.get('timestamp', time.time())
        queue_names = request.get('queue_names', [])
        
        worker_id = worker_info.get('worker_id', 'unknown')
        
        # Log the heartbeat
        if is_registration:
            logger.info(f"Worker {worker_id} registered: {status}, queues: {queue_names}")
        else:
            logger.debug(f"Heartbeat from worker {worker_id}: {status}")
        
        # TODO: Store worker status in database/cache if needed
        
        return {
            "status": "success",
            "message": "Heartbeat received",
            "timestamp": time.time(),
            "worker_id": worker_id
        }
        
    except Exception as e:
        logger.error(f"Error processing worker heartbeat: {e}")
        return {
            "status": "error",
            "message": str(e)
        }

@tools_router.get("/countries")
async def get_supported_countries():
    """Get list of supported countries for Amazon scraping."""
    return {
        "status": "success",
        "countries": list(COUNTRY_DOMAINS.keys()),
        "domains": COUNTRY_DOMAINS
    } 