#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
This script finds Amazon listings with empty product_details in the database and re-crawls them.
"""

import sys
import os
import json
import logging
import time
import asyncio
from typing import Dict, List, Tuple, Optional, Any
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.common.exceptions import WebDriverException, SessionNotCreatedException, InvalidSessionIdException
from webdriver_manager.chrome import ChromeDriverManager
import pymysql
from utils.webdriver_utils import cleanup_webdriver

# Add the project root directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from service.amazon_asin_service import scrape_asin_async
from utils.db_utils import get_connection, get_tag_id, save_asin_info_to_database

# Load configuration
CONFIG_FILE = 'recrawl_config.json'

# Default configuration
DEFAULT_CONFIG = {
    # If you need to use a specific Chrome profile (e.g., for logged-in sessions), set this to your Chrome user profile path.
    # If you do NOT need a custom profile, set this to an empty string "" to avoid profile lock issues.
    'browser_profile_path': '',
    'max_items_to_recrawl': 2000,
    'sleep_between_requests': 2,
    'retry_attempts': 3,
    'retry_delay': 5,
    'log_level': 'INFO',
    'headless': False
}

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('recrawl_amazon_listings.log')
    ]
)
logger = logging.getLogger(__name__)


class ConfigManager:
    """Responsible for loading and managing configuration."""
    
    @staticmethod
    def load_config() -> Dict[str, Any]:
        """Load configuration from file or use defaults."""
        config = DEFAULT_CONFIG.copy()
        
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    file_config = json.load(f)
                    # Update default config with values from file
                    for key, value in file_config.items():
                        config[key] = value
            except json.JSONDecodeError:
                logger.error(f"Error parsing config file: {CONFIG_FILE}. Using defaults.")
        else:
            # Create config file with default values
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, sort_keys=True, ensure_ascii=False)
            logger.info(f"Created default configuration file: {CONFIG_FILE}")
        
        # Set log level from config
        logger.setLevel(getattr(logging, config['log_level']))
        return config


class DatabaseManager:
    """Responsible for database operations."""
    
    @staticmethod
    def find_empty_product_details(max_items: int) -> List[Dict[str, Any]]:
        """Find items in the database with empty product_details."""
        connection = get_connection()
        cursor = connection.cursor(pymysql.cursors.DictCursor)
        
        query = """
        SELECT asin, tag_id 
        FROM amazon_scraped_product_overview 
        WHERE product_details IS NULL OR product_details = ''
        LIMIT %s
        """
        
        cursor.execute(query, (max_items,))
        items = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        logger.info(f"Found {len(items)} items with empty product_details")
        return items
    
    @staticmethod
    def save_product_data(product_data: Dict[str, Any], tag_id: int) -> bool:
        """Save product data to database."""
        try:
            # Prepare data for database saving
            db_data = product_data.copy()
            db_data['tag_id'] = tag_id
            
            logger.info(f"Saving ASIN {db_data.get('asin')} to database (recrawl)")
            
            # Save to database (the save function now handles field mapping and validation)
            save_asin_info_to_database(db_data)
            return True
        except Exception as e:
            logger.error(f"Error saving product data: {e}", exc_info=True)
            return False


class WebDriverManager:
    """Responsible for managing the WebDriver instance with retry logic."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.driver = None
        self.initialize_driver()
    
    def initialize_driver(self) -> None:
        """Initialize the WebDriver with configured options. If user-data-dir is in use, fallback to default profile."""
        options = Options()
        user_data_dir = self.config.get('browser_profile_path', '')
        tried_profile = False
        tried_no_profile = False
        last_exception = None
        
        for _ in range(2):  # Try at most twice: with and without user-data-dir
            options = Options()
            if user_data_dir and not tried_profile:
                options.add_argument(f"user-data-dir={user_data_dir}")
                tried_profile = True
            else:
                # Don't set user-data-dir
                tried_no_profile = True
            
            # Add headless option if configured
            if self.config.get('headless', False):
                options.add_argument('--headless')
                options.add_argument('--disable-gpu')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
            
            # Add additional options for stability
            options.add_argument('--disable-extensions')
            options.add_argument('--disable-popup-blocking')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option('excludeSwitches', ['enable-automation'])
            options.add_experimental_option('useAutomationExtension', False)
            
            try:
                self.driver = webdriver.Chrome(
                    service=ChromeService(ChromeDriverManager().install()), 
                    options=options
                )
                self.driver.set_page_load_timeout(30)
                return
            except Exception as e:
                msg = str(e)
                last_exception = e
                if 'user data directory is already in use' in msg or 'session not created' in msg:
                    logger.warning("user-data-dir appears to be locked or in use. Retrying with default profile (no user-data-dir)...")
                    user_data_dir = ''  # Next iteration: try without user-data-dir
                    continue
                logger.error(f"Failed to initialize WebDriver: {e}")
                raise
        # If we reach here, both attempts failed
        logger.error(f"Failed to initialize WebDriver after trying with and without user-data-dir: {last_exception}")
        raise last_exception
    
    def is_driver_alive(self) -> bool:
        """Check if the WebDriver session is still valid."""
        if not self.driver:
            return False
        
        try:
            # Try to get the current URL as a simple check
            _ = self.driver.current_url
            return True
        except (WebDriverException, InvalidSessionIdException):
            return False
    
    def restart_driver(self) -> None:
        """Restart the WebDriver if it's not responding."""
        logger.info("Restarting WebDriver...")
        try:
            if self.driver:
                try:
                    cleanup_webdriver(self.driver)
                except Exception:
                    pass  # Ignore errors during quit
            
            self.initialize_driver()
            logger.info("WebDriver restarted successfully")
        except Exception as e:
            logger.error(f"Failed to restart WebDriver: {e}")
            raise
    
    async def scrape_with_retry(self, asin: str) -> Optional[Dict[str, Any]]:
        """Scrape an ASIN with retry logic using async method."""
        retry_attempts = self.config.get('retry_attempts', 3)
        retry_delay = self.config.get('retry_delay', 5)
        
        for attempt in range(1, retry_attempts + 1):
            try:
                # Use the async scrape_asin_async function to get product data
                product_data = await scrape_asin_async(asin, country='US')
                return product_data
                
            except Exception as e:
                logger.warning(f"Error on attempt {attempt}/{retry_attempts}: {e}")
                
                if attempt < retry_attempts:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    await asyncio.sleep(retry_delay)  # Use async sleep
                else:
                    logger.error(f"Failed to scrape ASIN {asin} after {retry_attempts} attempts")
                    return None
    
    def close(self) -> None:
        """Close the WebDriver."""
        if self.driver:
            try:
                cleanup_webdriver(self.driver)
            except Exception:
                pass  # Ignore errors during quit


class AsyncScrapingManager:
    """Manage async scraping with retry logic."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    async def scrape_with_retry(self, asin: str) -> Optional[Dict[str, Any]]:
        """Scrape an ASIN with retry logic using async method."""
        retry_attempts = self.config.get('retry_attempts', 3)
        retry_delay = self.config.get('retry_delay', 5)
        
        for attempt in range(1, retry_attempts + 1):
            try:
                # Use the async scrape_asin_async function to get product data
                product_data = await scrape_asin_async(asin, country='US')
                return product_data
                
            except Exception as e:
                logger.warning(f"Error on attempt {attempt}/{retry_attempts}: {e}")
                
                if attempt < retry_attempts:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    await asyncio.sleep(retry_delay)  # Use async sleep
                else:
                    logger.error(f"Failed to scrape ASIN {asin} after {retry_attempts} attempts")
                    return None


class AmazonRecrawler:
    """Main class responsible for re-crawling Amazon listings."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.db_manager = DatabaseManager()
        self.scraping_manager = None
    
    async def recrawl_items(self, items: List[Dict[str, Any]]) -> Tuple[int, int]:
        """
        Re-crawl items with empty product_details using async method.
        
        This function takes a list of items with empty product_details,
        re-crawls each item using the async scraping method, and updates the
        product_details in the database if successful.
        
        Returns a tuple of (success_count, failure_count) indicating the
        number of items that were successfully re-crawled and updated,
        and the number of items that failed to be re-crawled or updated.
        """
        self.scraping_manager = AsyncScrapingManager(self.config)
        
        success_count = 0
        failure_count = 0
        
        for item in items:
            asin = item['asin']
            tag_id = item['tag_id']
            
            logger.info(f"Re-crawling ASIN: {asin}")
            
            try:
                # Use the async scraping method with retry logic
                product_data = await self.scraping_manager.scrape_with_retry(asin)
                
                if product_data and product_data.get('product_details'):
                    # Save to database
                    if self.db_manager.save_product_data(product_data, tag_id):
                        logger.info(f"Successfully updated product_details for ASIN: {asin}")
                        success_count += 1
                    else:
                        logger.warning(f"Failed to save product_details for ASIN: {asin}")
                        failure_count += 1
                else:
                    logger.warning(f"Failed to get product_details for ASIN: {asin}")
                    failure_count += 1
                
                # Sleep between requests to avoid being blocked
                await asyncio.sleep(self.config['sleep_between_requests'])
                
            except Exception as e:
                logger.error(f"Error re-crawling ASIN {asin}: {e}")
                failure_count += 1
        
        return success_count, failure_count
    
    async def run(self) -> None:
        """Run the re-crawl process."""
        logger.info("Starting Amazon listing re-crawl process")
        
        # Find items with empty product_details
        items = self.db_manager.find_empty_product_details(self.config['max_items_to_recrawl'])
        
        if not items:
            logger.info("No items found with empty product_details")
            return
        
        # Re-crawl items
        success_count, failure_count = await self.recrawl_items(items)
        
        logger.info(f"Re-crawl process completed. Success: {success_count}, Failure: {failure_count}")


async def main():
    """Main function to find and re-crawl items with empty product_details."""
    # Load configuration
    config = ConfigManager.load_config()
    
    # Create and run the recrawler
    recrawler = AmazonRecrawler(config)
    await recrawler.run()


if __name__ == "__main__":
    asyncio.run(main())
