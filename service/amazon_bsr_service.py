import json
import os
import time
import random
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import logging
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional

from utils.logging_utils import get_logger
from utils.notification_utils import send_feishu_notification
from utils.html_backup_utils import save_bsr_html_backup

# Set up module logger
logger = get_logger(__name__)



# Import WebDriver utilities
from utils.webdriver_utils import (
    create_chrome_driver,
    get_country_domains,
    validate_country,
    get_default_country,
    cleanup_webdriver
)

# Use centralized configuration
COUNTRY_DOMAINS = get_country_domains()
SERVER_CONFIG_DEFAULT_COUNTRY = get_default_country()

# Throttle utility for human-like delays
from utils.throttle_utils import humanized_sleep

def check_login_captcha_issues(driver, country, category_id=None):
    """Wrapper around utils.amazon_issue_utils.check_login_captcha_issues for backward compatibility."""
    from utils.amazon_issue_utils import check_login_captcha_issues as _common_check
    return _common_check(driver=driver, country=country, identifier=category_id)


def extract_bsr_product_info(product_element, page_number, country):
    """
    Extract product information from a BSR product element.
    
    Args:
        product_element: BeautifulSoup element representing a single product
        page_number: Current page number (1-based)
        country: Country code
        
    Returns:
        dict: Product information including rank, ASIN, title, price, rating, etc.
    """
    product_data = {}
    
    try:
        # Extract rank from text content (e.g., "#1", "#25")
        rank_text = None
        rank_elements = product_element.find_all(text=re.compile(r'^#\d+'))
        if rank_elements:
            rank_text = rank_elements[0].strip()
        
        if rank_text:
            rank_match = re.search(r'#(\d+)', rank_text)
            if rank_match:
                product_data['bsr_rank'] = int(rank_match.group(1))
        
        # If rank not found in text, try to infer from position
        if 'bsr_rank' not in product_data:
            # Look for the product's position in the list
            parent_container = product_element.find_parent()
            if parent_container:
                siblings = parent_container.find_all('div', recursive=False)
                for idx, sibling in enumerate(siblings):
                    if sibling == product_element or product_element in sibling.find_all():
                        # Calculate rank based on page and position
                        product_data['bsr_rank'] = (page_number - 1) * 50 + idx + 1
                        break
        
        # Extract ASIN from data-asin attribute or href
        asin = None
        
        # Strategy 1: Look for data-asin attribute
        asin_element = product_element.find(attrs={'data-asin': True})
        if asin_element:
            asin = asin_element.get('data-asin')
        
        # Strategy 2: Extract from product link href
        if not asin:
            link_elements = product_element.find_all('a', href=True)
            for link in link_elements:
                href = link.get('href', '')
                asin_match = re.search(r'/dp/([A-Z0-9]{10})', href)
                if asin_match:
                    asin = asin_match.group(1)
                    break
        
        product_data['asin'] = asin
        
        # Extract product title
        title = None
        title_selectors = [
            'a[href*="/dp/"]',
            'span[id*="productTitle"]',
            '.p13n-sc-truncate',
            '.p13n-sc-truncate-desktop',
            'h3 a',
            'h4 a', 
            'h3',
            'h4',
            '.a-size-mini .a-link-normal',
            '.a-size-base-plus',
            '.s-size-mini',
            'a.a-link-normal[href*="/dp/"]'
        ]
        
        for selector in title_selectors:
            title_elements = product_element.select(selector)
            for title_element in title_elements:
                title_text = title_element.get_text(strip=True)
                if title_text and len(title_text) > 10:  # Ensure it's a meaningful title
                    title = title_text
                    break
            if title:
                break
        
        product_data['title'] = title
        
        # Extract price information
        price = None
        price_selectors = [
            '.p13n-sc-price',
            '.a-price .a-offscreen',
            '.a-price-whole',
            'span[class*="price"]'
        ]
        
        for selector in price_selectors:
            price_element = product_element.select_one(selector)
            if price_element:
                price_text = price_element.get_text(strip=True)
                price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                if price_match:
                    try:
                        price = float(price_match.group(1).replace(',', ''))
                        break
                    except ValueError:
                        continue
        
        product_data['price'] = price
        
        # Extract rating information
        rating = None
        rating_count = None
        
        # Look for star rating
        rating_elements = product_element.find_all(attrs={'class': re.compile(r'a-icon-star')})
        for rating_element in rating_elements:
            rating_text = rating_element.get_text(strip=True)
            rating_match = re.search(r'([\d\.]+)\s*out\s*of', rating_text, re.IGNORECASE)
            if rating_match:
                try:
                    rating = float(rating_match.group(1))
                    break
                except ValueError:
                    continue
        
        # Look for review count using multiple strategies
        # Strategy 1: Direct text search
        review_elements = product_element.find_all(text=re.compile(r'[\d,]+\s*(reviews?|ratings?)', re.IGNORECASE))
        for review_text in review_elements:
            count_match = re.search(r'([\d,]+)', review_text)
            if count_match:
                try:
                    rating_count = int(count_match.group(1).replace(',', ''))
                    break
                except ValueError:
                    continue
        
        # Strategy 2: Look in specific elements if not found
        if rating_count is None:
            review_selectors = [
                'a[href*="#customerReviews"]',
                'span[aria-label*="reviews"]',
                '.a-size-base',
                '.a-size-small'
            ]
            
            for selector in review_selectors:
                review_elements = product_element.select(selector)
                for review_element in review_elements:
                    text = review_element.get_text(strip=True)
                    count_match = re.search(r'([\d,]+)\s*(reviews?|ratings?)', text, re.IGNORECASE)
                    if count_match:
                        try:
                            rating_count = int(count_match.group(1).replace(',', ''))
                            break
                        except ValueError:
                            continue
                if rating_count:
                    break
        
        product_data['rating'] = rating
        product_data['rating_count'] = rating_count
        
        # Extract product URL
        product_url = None
        link_element = product_element.find('a', href=True)
        if link_element:
            href = link_element.get('href')
            if href:
                if href.startswith('/'):
                    domain = COUNTRY_DOMAINS.get(country.upper(), COUNTRY_DOMAINS['US'])
                    product_url = f"https://{domain}{href}"
                else:
                    product_url = href
        
        product_data['product_url'] = product_url
        
        # Add metadata
        product_data['page_number'] = page_number
        product_data['country'] = country
        product_data['scraped_at'] = datetime.now().isoformat()
        
        return product_data
        
    except Exception as e:
        logger.error(f"Error extracting product info: {e}", exc_info=True)
        return None


async def _scrape_bsr_category_internal(category_id, country='US', max_pages=2):
    """
    Asynchronously scrape Amazon BSR (Best Sellers Rank) for a specific category.
    
    Args:
        category_id: Amazon category ID (e.g., '8627079011')
        country: Country code (default: 'US')
        max_pages: Maximum number of pages to scrape (default: 2)
        
    Returns:
        dict: Comprehensive BSR data including products and metadata
    """
    # Validate and normalize country
    country = validate_country(country)
    
    domain = COUNTRY_DOMAINS.get(country.upper())
    
    # Build BSR URL - using the pattern from user's example
    base_url = f"https://{domain}/gp/bestsellers"
    
    # Try to determine the department from common patterns
    # This might need adjustment based on specific category structures
    category_url = f"{base_url}/hpc/{category_id}"
    
    # Initialize WebDriver using centralized utility
    try:
        driver = create_chrome_driver(country=country)
        if not driver:
            logger.error(f"Failed to initialize WebDriver for country {country}")
            return None
        logger.info(f"WebDriver initialized successfully for BSR scraping in {country}")
    except Exception as e:
        logger.error(f"Failed to initialize WebDriver: {e}")
        return None
    
    bsr_data = {
        'category_id': category_id,
        'country': country,
        'scraped_at': datetime.now().isoformat(),
        'total_pages_scraped': 0,
        'products': []
    }
    
    try:
        # Navigate to BSR page
        driver.get(category_url)
        humanized_sleep(base=3)
        
        logger.info(f"Navigated to BSR category: {category_id}")
        
        # Check for login/CAPTCHA issues
        has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, category_id)
        if has_issue:
            logger.warning(issue_message)
            return None
        
        current_page = 1
        
        while current_page <= max_pages:
            logger.info(f"Scraping BSR page {current_page} for category {category_id}")
            
            # Wait for initial products to load
            try:
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'div[id*="gridItemRoot"], .zg-item-immersion, .p13n-sc-uncoverable-faceout'))
                )
            except TimeoutException:
                logger.warning(f"Timeout waiting for products on page {current_page}")
                break
            
            # Scroll down to load all products (Amazon uses lazy loading)
            # Enhanced scrolling to load all BSR products - aim for 50 products per page
            logger.info(f"Scrolling page {current_page} to load all BSR products...")
            
            # First, scroll through the page slowly to trigger all dynamic loading
            page_height = driver.execute_script("return document.body.scrollHeight")
            scroll_positions = [i * page_height // 4 for i in range(1, 6)]  # 5 positions
            
            for position in scroll_positions:
                driver.execute_script(f"window.scrollTo(0, {position});")
                humanized_sleep(base=1.5)
            
            # Scroll to bottom and wait for final loading
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            humanized_sleep(base=4)
            
            # Additional scroll attempts to ensure we get full 50 products
            max_scroll_attempts = 6
            for attempt in range(max_scroll_attempts):
                # Check current height
                current_height = driver.execute_script("return document.body.scrollHeight")
                
                # Scroll to trigger loading
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                humanized_sleep(base=2.5)
                
                # Check if new content loaded
                new_height = driver.execute_script("return document.body.scrollHeight")
                
                if new_height == current_height:
                    # No new content, try scroll variations to trigger loading
                    driver.execute_script("window.scrollBy(0, -200);")
                    humanized_sleep(base=1)
                    driver.execute_script("window.scrollBy(0, 400);")
                    humanized_sleep(base=2)
                else:
                    logger.info(f"Page height increased from {current_height} to {new_height}")
                
                # Check if we have enough products loaded (quick check)
                try:
                    temp_soup = BeautifulSoup(driver.page_source, 'html.parser')
                    temp_products = temp_soup.select('.p13n-sc-uncoverable-faceout')
                    if len(temp_products) >= 48:  # Close to 50, good enough
                        logger.info(f"Found {len(temp_products)} products, sufficient for page {current_page}")
                        break
                except:
                    pass
                
                logger.debug(f"Enhanced scroll attempt {attempt + 1}/{max_scroll_attempts}")
            
           
            
            # Final scroll through page to ensure all products are rendered
            final_height = driver.execute_script("return document.body.scrollHeight")
            for i in range(3):
                position = i * final_height // 3
                driver.execute_script(f"window.scrollTo(0, {position});")
                humanized_sleep(base=1.5)
            
            # Back to top for final scraping
            driver.execute_script("window.scrollTo(0, 0);")
            humanized_sleep(base=2)
            
            # Get page source and parse with BeautifulSoup
            page_source = driver.page_source
            
            # Save HTML backup if enabled
            try:
                save_bsr_html_backup(page_source, f"category_{category_id}_page_{current_page}", country)
            except Exception as e:
                logger.warning(f"Failed to save HTML backup for BSR category {category_id} page {current_page}: {e}")
                # Continue with scraping even if backup fails
            
            soup = BeautifulSoup(page_source, 'html.parser')
            
            # Find BSR product elements using the correct BSR-specific selector
            # Only use the p13n-sc-uncoverable-faceout class which is the actual BSR product container
            bsr_selector = '.p13n-sc-uncoverable-faceout'
            
            products_found = soup.select(bsr_selector)
            
            if products_found:
                logger.info(f"Found {len(products_found)} BSR products using selector: {bsr_selector}")
                
                # Extract ASIN from the id attribute for each BSR product
                for element in products_found:
                    # The id attribute should contain the ASIN (e.g., id="B07D58V8LD")
                    asin = element.get('id')
                    if asin and re.match(r'^[A-Z0-9]{10}$', asin):
                        # Valid ASIN found in id attribute
                        element['data-asin'] = asin
                    else:
                        # Fallback: look for ASIN in links within this BSR element
                        links = element.find_all('a', href=True)
                        for link in links:
                            href = link.get('href', '')
                            asin_match = re.search(r'/dp/([A-Z0-9]{10})', href)
                            if asin_match:
                                asin = asin_match.group(1)
                                element['data-asin'] = asin
                                break
            else:
                logger.warning(f"No BSR products found on page {current_page} using selector: {bsr_selector}")
                # No fallback to other selectors - we only want true BSR products
            
            if not products_found:
                logger.warning(f"No products found on page {current_page}")
                break
            
            # Extract product information - limit to 50 products per page for BSR accuracy
            page_products = []
            valid_product_count = 0
            max_products_per_page = 50  # BSR standard: 50 products per page
            
            for idx, product_element in enumerate(products_found):
                # Stop if we've already extracted 50 valid products for this page
                if valid_product_count >= max_products_per_page:
                    logger.info(f"Reached maximum of {max_products_per_page} products for page {current_page}")
                    break
                    
                try:
                    product_info = extract_bsr_product_info(product_element, current_page, country)
                    if product_info and product_info.get('asin'):
                        valid_product_count += 1
                        
                        # Always calculate rank from position to ensure accuracy
                        # BSR pages show products in order, so position = rank
                        calculated_rank = (current_page - 1) * 50 + valid_product_count
                        product_info['bsr_rank'] = calculated_rank
                        
                        page_products.append(product_info)
                        logger.debug(f"Extracted product: ASIN={product_info.get('asin')}, Rank={calculated_rank}")
                except Exception as e:
                    logger.error(f"Error extracting product {idx} on page {current_page}: {e}")
                    continue
            
            bsr_data['products'].extend(page_products)
            bsr_data['total_pages_scraped'] = current_page
            
            logger.info(f"Page {current_page}: Extracted {len(page_products)} products")
            
            # Check if we need to navigate to next page
            if current_page < max_pages:
                # Look for next page button
                try:
                    next_selectors = [
                        'li.a-last a',
                        '.a-pagination .a-last a',
                        'a[aria-label="Next page"]',
                        'a.pagnNext'
                    ]
                    
                    next_button = None
                    for selector in next_selectors:
                        try:
                            next_button = driver.find_element(By.CSS_SELECTOR, selector)
                            if next_button and next_button.is_displayed() and next_button.is_enabled():
                                logger.info(f"Found next page button with selector: {selector}")
                                break
                            else:
                                next_button = None
                        except NoSuchElementException:
                            continue
                    
                    if next_button:
                        # Click next page
                        driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                        humanized_sleep(base=1)
                        next_button.click()
                        current_page += 1
                        logger.info(f"Navigated to page {current_page}")
                        humanized_sleep(base=3)  # Wait for page load
                    else:
                        logger.info(f"No next page button found. Ending at page {current_page}")
                        break
                        
                except Exception as e:
                    logger.error(f"Error navigating to next page: {e}")
                    break
            else:
                current_page += 1  # Exit loop
        
        # Sort products by rank
        bsr_data['products'].sort(key=lambda x: x.get('bsr_rank', 999999))
        
        # Add summary statistics
        bsr_data['total_products'] = len(bsr_data['products'])
        bsr_data['products_with_price'] = len([p for p in bsr_data['products'] if p.get('price')])
        bsr_data['products_with_rating'] = len([p for p in bsr_data['products'] if p.get('rating')])
        
        logger.info(f"BSR scraping completed for category {category_id}: {bsr_data['total_products']} products from {bsr_data['total_pages_scraped']} pages")
        
    except Exception as e:
        logger.error(f"Error scraping BSR category {category_id}: {e}", exc_info=True)
        return None
    finally:
        if driver:
            cleanup_webdriver(driver)
    
    return bsr_data


def scrape_bsr_category(category_id, country='US', max_pages=2):
    """Synchronously scrape Amazon BSR category (single-thread, single driver)."""
    import asyncio as _aio  # local import to avoid confusion at module top

    return _aio.run(_scrape_bsr_category_internal(category_id, country, max_pages))


if __name__ == '__main__':
    # Example usage
    test_category_id = "8627079011"  # Muscle Stimulators & Accessories
    country = "US"
    
    print(f"Starting BSR scrape for category: {test_category_id}")
    result = scrape_bsr_category(test_category_id, country, max_pages=2)
    
    if result:
        print(f"\n=== BSR SCRAPING RESULTS ===")
        print(f"Category ID: {result['category_id']}")
        print(f"Country: {result['country']}")
        print(f"Total products: {result['total_products']}")
        print(f"Pages scraped: {result['total_pages_scraped']}")
        print(f"Products with price: {result['products_with_price']}")
        print(f"Products with rating: {result['products_with_rating']}")
        
        print(f"\n=== TOP 10 PRODUCTS ===")
        for i, product in enumerate(result['products'][:10]):
            print(f"#{product.get('bsr_rank', i+1)}: {product.get('asin', 'N/A')} - {product.get('title', 'N/A')[:60]}...")
    else:
        print("Failed to scrape BSR data")