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
async def open_amazon_login(country: Optional[str] = Query(None, description="Country code (optional)")):
    """
    Opens Amazon login pages for all configured countries using their respective Chrome profiles.
    This allows the user to manually log in to each Amazon site with the correct profile.
    
    Args:
        country: Optional country code. If provided, only opens login page for specified country.
                Otherwise, opens login pages for all configured countries.
    
    Returns:
        JSON response with the status of each login page opening attempt.
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service as ChromeService
        from utils.webdriver_utils import get_correct_chromedriver_path
        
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
                
                # Get correct ChromeDriver path
                chromedriver_path = get_correct_chromedriver_path()
                
                # Launch Chrome with the profile
                driver = webdriver.Chrome(service=ChromeService(chromedriver_path), options=options)
                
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
                
                logger.info(f"Opened Amazon login for {country_code}: {login_url}")
                
                # Keep the browser open for the user to log in manually
                # The browser will stay open until the user closes it
                
            except Exception as e:
                logger.error(f"Error opening login for {country_code}: {e}")
                results[country_code] = {
                    "status": "error",
                    "message": str(e)
                }
        
        return LoginResponse(
            status="success",
            message="Amazon login pages opened",
            results=results
        )
        
    except Exception as e:
        logger.error(f"Error in open_amazon_login: {e}")
        raise HTTPException(status_code=500, detail=str(e))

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