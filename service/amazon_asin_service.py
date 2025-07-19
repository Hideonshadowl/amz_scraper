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

from utils.db_utils import save_asin_info_to_database, get_tag_id
from utils.logging_utils import get_logger
from utils.notification_utils import send_feishu_notification
from utils.html_backup_utils import save_asin_html_backup
from utils.task_monitor import record_task_screenshot_if_enabled

# Set up module logger
logger = get_logger(__name__)



# Import WebDriver utilities
from utils.webdriver_utils import (
    create_chrome_driver, 
    create_chrome_driver_async,
    get_country_domains,
    validate_country,
    get_default_country,
    cleanup_webdriver
)
from utils.throttle_utils import async_humanized_sleep
# For sync contexts
from utils.throttle_utils import humanized_sleep

# Use the centralized configuration
COUNTRY_DOMAINS = get_country_domains()
SERVER_CONFIG_DEFAULT_COUNTRY = get_default_country()


def check_login_captcha_issues(driver, country, asin=None):
    """Wrapper around utils.amazon_issue_utils.check_login_captcha_issues for backward compatibility."""
    from utils.amazon_issue_utils import check_login_captcha_issues as _common_check
    return _common_check(driver=driver, country=country, identifier=asin)


def extract_price_and_discount_info(driver, asin):
    """
    Extract comprehensive price and discount information from Amazon product page.
    
    Args:
        driver: Selenium WebDriver instance
        asin: ASIN being scraped
        
    Returns:
        dict: Dictionary containing price and discount information
    """
    price_info = {}
    
    try:
        # Get page source for BeautifulSoup parsing
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # 1. Extract current/deal price
        current_price = None
        try:
            # Try different price selectors
            price_selectors = [
                'span.a-price.priceToPay span.a-price-whole',
                'span.a-price-whole',
                '#priceblock_dealprice',
                '#priceblock_ourprice',
                '.a-price.a-text-price.a-size-medium.apexPriceToPay span.a-price-whole'
            ]
            
            for selector in price_selectors:
                try:
                    price_element = driver.find_element(By.CSS_SELECTOR, selector)
                    if price_element:
                        price_text = price_element.text.strip()
                        price_match = re.search(r'([\d,]+(?:\.\d{2})?)', price_text)
                        if price_match:
                            current_price = float(price_match.group(1).replace(',', ''))
                            logger.info(f"ASIN {asin}: Found current price ${current_price} using selector: {selector}")
                            break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting current price: {e}")
            
        price_info['current_price'] = current_price
        
        # 2. Extract list/typical price (original price)
        list_price = None
        try:
            # Look for typical price or list price with multiple strategies
            list_price_selectors = [
                'span.a-price.a-text-price[data-a-strike="true"] span.a-price-whole',
                '.basisPrice span.a-price.a-text-price span.a-price-whole',
                '.basisPrice span.a-price.a-text-price span.a-offscreen',
                '#listPriceValue',
                '.a-text-strike span.a-price-whole',
                '.a-text-strike .a-offscreen'
            ]
            
            for selector in list_price_selectors:
                try:
                    price_element = driver.find_element(By.CSS_SELECTOR, selector)
                    if price_element:
                        price_text = price_element.text.strip()
                        price_match = re.search(r'\$?([\d,]+(?:\.\d{2})?)', price_text)
                        if price_match:
                            list_price = float(price_match.group(1).replace(',', ''))
                            logger.info(f"ASIN {asin}: Found list price ${list_price} using selector: {selector}")
                            break
                except:
                    continue
            
            # Fallback: Look for "Typical price" text and extract nearby price
            if not list_price:
                try:
                    typical_price_elements = driver.find_elements(By.XPATH, "//*[contains(text(), 'Typical price') or contains(text(), 'List Price')]")
                    for element in typical_price_elements:
                        parent = element.find_element(By.XPATH, "./..")
                        price_spans = parent.find_elements(By.CSS_SELECTOR, "span.a-offscreen, span.a-price-whole")
                        for span in price_spans:
                            price_text = span.text.strip()
                            price_match = re.search(r'\$?([\d,]+(?:\.\d{2})?)', price_text)
                            if price_match:
                                list_price = float(price_match.group(1).replace(',', ''))
                                logger.info(f"ASIN {asin}: Found list price ${list_price} using 'Typical price' text search")
                                break
                        if list_price:
                            break
                except:
                    pass
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting list price: {e}")
            
        price_info['list_price'] = list_price
        
        # 3. Extract discount percentage
        discount_percentage = None
        if current_price and list_price and list_price > current_price:
            discount_percentage = round(((list_price - current_price) / list_price) * 100, 2)
        
        # Also try to extract discount percentage directly from page
        try:
            discount_selectors = [
                '.savingsPercentage',
                '.reinventPriceSavingsPercentageMargin',
                '.savingPriceOverride'
            ]
            
            for selector in discount_selectors:
                try:
                    discount_element = driver.find_element(By.CSS_SELECTOR, selector)
                    if discount_element:
                        discount_text = discount_element.text.strip()
                        discount_match = re.search(r'-?(\d+)%', discount_text)
                        if discount_match:
                            discount_percentage = float(discount_match.group(1))
                            logger.info(f"ASIN {asin}: Found discount percentage {discount_percentage}% using selector: {selector}")
                            break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting discount percentage: {e}")
            
        price_info['discount_percentage'] = discount_percentage
        
        # 4. Check for Limited Time Deal
        is_deal = False
        deal_type = None
        
        try:
            # Look for deal badges
            deal_selectors = [
                '#dealBadgeSupportingText span',
                '.dealBadge span',
                'span[class*="deal"]',
                '.a-badge-text'
            ]
            
            for selector in deal_selectors:
                try:
                    deal_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for deal_element in deal_elements:
                        deal_text = deal_element.text.strip().lower()
                        if any(keyword in deal_text for keyword in ['limited time deal', 'deal', 'lightning deal', 'today\'s deal']):
                            is_deal = True
                            deal_type = deal_element.text.strip()
                            logger.info(f"ASIN {asin}: Found deal type: {deal_type}")
                            break
                    if is_deal:
                        break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error checking for deals: {e}")
            
        price_info['is_deal'] = is_deal
        price_info['deal_type'] = deal_type
        
        # 5. Extract coupon information
        coupon_discount = None
        coupon_text = None
        
        try:
            # Look for coupon information
            coupon_selectors = [
                '.s-coupon-unclipped',
                '[class*="coupon"]',
                '[data-hook*="coupon"]'
            ]
            
            for selector in coupon_selectors:
                try:
                    coupon_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for coupon_element in coupon_elements:
                        coupon_full_text = coupon_element.text.strip().lower()
                        if 'coupon' in coupon_full_text:
                            coupon_text = coupon_element.text.strip()
                            
                            # Try to extract coupon discount percentage or amount
                            coupon_match = re.search(r'(\d+)%.*coupon', coupon_full_text)
                            if coupon_match:
                                coupon_discount = float(coupon_match.group(1))
                            else:
                                # Look for dollar amount coupon
                                coupon_match = re.search(r'\$(\d+(?:\.\d{2})?).*coupon', coupon_full_text)
                                if coupon_match:
                                    coupon_discount = float(coupon_match.group(1))
                                    
                            logger.info(f"ASIN {asin}: Found coupon: {coupon_text}")
                            break
                    if coupon_text:
                        break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting coupon information: {e}")
            
        price_info['coupon_discount'] = coupon_discount
        price_info['coupon_text'] = coupon_text
        
        # 6. Extract savings amount
        savings_amount = None
        if current_price and list_price and list_price > current_price:
            savings_amount = round(list_price - current_price, 2)
            
        price_info['savings_amount'] = savings_amount
        
        # 7. Check for Prime exclusive pricing
        is_prime_exclusive = False
        try:
            prime_elements = driver.find_elements(By.CSS_SELECTOR, '[class*="prime"], [data-hook*="prime"]')
            for prime_element in prime_elements:
                prime_text = prime_element.text.strip().lower()
                if any(keyword in prime_text for keyword in ['prime exclusive', 'prime only', 'prime member']):
                    is_prime_exclusive = True
                    logger.info(f"ASIN {asin}: Prime exclusive pricing detected")
                    break
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error checking Prime exclusive pricing: {e}")
            
        price_info['is_prime_exclusive'] = is_prime_exclusive
        
        # 8. Extract estimated monthly sales (if available)
        estimated_sales = None
        try:
            sales_selectors = [
                '[class*="bought"]',
                '[data-hook*="sales"]'
            ]
            
            for selector in sales_selectors:
                try:
                    sales_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for sales_element in sales_elements:
                        sales_text = sales_element.text.strip().lower()
                        if 'bought in past month' in sales_text:
                            # Extract number: "1K+" -> 1000, "500+" -> 500
                            sales_match = re.search(r'([\d,]+(?:\.\d+)?)([kKmM]?)\+?.*bought', sales_text)
                            if sales_match:
                                num_str = sales_match.group(1).replace(',', '')
                                multiplier_str = sales_match.group(2).lower()
                                num = float(num_str)
                                if multiplier_str == 'k':
                                    num *= 1000
                                elif multiplier_str == 'm':
                                    num *= 1000000
                                estimated_sales = int(num)
                                logger.info(f"ASIN {asin}: Found estimated monthly sales: {estimated_sales}")
                                break
                    if estimated_sales:
                        break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting estimated sales: {e}")
            
        price_info['estimated_monthly_sales'] = estimated_sales
        
    except Exception as e:
        logger.error(f"ASIN {asin}: Error in extract_price_and_discount_info: {e}", exc_info=True)
        
    return price_info


def extract_product_details(driver):
    """
    Extract product details from the Amazon product page by extracting table data using BeautifulSoup
    and using GPT-4o to parse it into structured JSON.

    Args:
        driver: Selenium WebDriver instance with the product page loaded

    Returns:
        dict: Dictionary containing extracted product details in JSON format
    """
    from service.gpt_service import GptService
    import os
    import json
    from dotenv import load_dotenv
    from bs4 import BeautifulSoup
    
    # Load environment variables from .env file
    load_dotenv()
    
    # Initialize product_details dictionary
    product_details = {}
    
    try:
        # Find the product details section
        prod_details_element = driver.find_element(By.XPATH, "//*[@id='prodDetails']")
        
        # Get the HTML content
        html_content = prod_details_element.get_attribute('outerHTML')
        
        if html_content:
            logger.info("Successfully extracted product details HTML")
            
            # Use BeautifulSoup to extract only the relevant table data
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract tables with product details
            tables = soup.find_all("table", class_="prodDetTable")
            
            # If no tables found with that class, try other common selectors
            if not tables:
                tables = soup.find_all("table", class_="a-keyvalue")
            
            # Extract data from tables directly to save tokens
            extracted_data = {}
            
            for table in tables:
                rows = table.find_all("tr")
                for row in rows:
                    # Extract key (header) and value
                    try:
                        header = row.find("th")
                        if not header:
                            header = row.find("td", class_="a-color-secondary")
                        
                        if header and header.text.strip():
                            key = header.text.strip()
                            
                            # Extract value
                            value_cell = row.find("td", class_="prodDetAttrValue")
                            if not value_cell:
                                value_cell = row.find_all("td")[-1]  # Last td is usually the value
                                
                            if value_cell:
                                value = value_cell.text.strip()
                                extracted_data[key] = value
                    except Exception as e:
                        logger.debug(f"Error extracting row data: {e}")
                        continue
            
            # If we found data directly from the tables, use it
            if extracted_data:
                logger.info(f"Successfully extracted {len(extracted_data)} product details directly")
                return extracted_data
            
            # If direct extraction failed, fall back to GPT-4o
            # Get OpenAI API key from environment variable
            api_key = os.environ.get('OPENAI_API_KEY')
            if not api_key:
                logger.warning("OPENAI_API_KEY environment variable not set")
                return {}
            
            # Initialize GPT service
            gpt_service = GptService(api_key=api_key)
            
            # Create a simplified HTML string with just the tables to save tokens
            simplified_html = ""
            for table in tables:
                simplified_html += str(table)
            
            # If no tables found, use section headings and their content
            if not simplified_html:
                headings = soup.find_all(["h1", "h2", "h3", "h4", "h5"], class_=["a-size-base", "a-spacing-small", "a-text-bold"])
                for heading in headings:
                    heading_text = heading.text.strip()
                    if heading_text:
                        # Try to find the content after this heading
                        next_element = heading.find_next_sibling()
                        if next_element:
                            simplified_html += f"<h3>{heading_text}</h3>{str(next_element)}"
            
            # If still no content, use the original HTML but limit it
            if not simplified_html:
                simplified_html = html_content[:10000]  # Limit to first 10000 chars to save tokens
            
            # Create prompt for GPT-4o
            prompt = f"""
            You are a specialized AI for extracting structured product information from Amazon product detail pages.
            I will provide you with HTML content from the product details section of an Amazon product page.
            Please extract all relevant product information and return it as a structured JSON object.
            
            Focus on extracting the following types of information (if available):
            - Product specifications (dimensions, weight, materials, etc.)
            - Technical details
            - Warranty information
            - Product features
            - Best Seller Rank information
            - Any other relevant product details
            
            Format the response as a clean JSON object with appropriate nesting and structure.
            Only return the JSON object, no other text.
            
            Here is the HTML content:
            {simplified_html}
            """
            
            # Get response from GPT-4o
            try:
                # Use GPT-4o to extract structured data
                gpt_response = gpt_service.get_gpt_response(prompt, "gpt-4o", is_json=True)
                
                # Parse the response as JSON
                try:
                    # Clean the response if it contains markdown code blocks
                    if gpt_response.startswith("```json") and gpt_response.endswith("```"):
                        gpt_response = gpt_response[7:-3].strip()
                    elif gpt_response.startswith("```") and gpt_response.endswith("```"):
                        gpt_response = gpt_response[3:-3].strip()
                    
                    # Parse the JSON response
                    parsed_data = json.loads(gpt_response)
                    
                    # Merge with any data we extracted directly
                    parsed_data.update(extracted_data)
                    
                    logger.info("Successfully parsed product details using GPT-4o")
                    return parsed_data
                except json.JSONDecodeError as e:
                    logger.error(f"Error parsing GPT-4o response as JSON: {e}")
                    logger.debug(f"Raw GPT-4o response: {gpt_response}")
                    return {'raw_details': gpt_response}
            except Exception as e:
                logger.error(f"Error getting response from GPT-4o: {e}")
                return extracted_data or {'raw_html': simplified_html}
        else:
            logger.warning("Product details HTML content is empty")
    except Exception as e:
        logger.error(f"Error extracting product details: {e}")
    
    return product_details


def extract_badge_info(driver, asin):
    """
    Extract badge information from Amazon product page (e.g., Amazon's Choice, Best Seller, etc.).
    
    Args:
        driver: Selenium WebDriver instance
        asin: ASIN being scraped
        
    Returns:
        dict: Dictionary containing badge information
    """
    badge_info = {
        'badges': [],
        'amazon_choice': False,
        'best_seller': False,
        'amazon_recommended': False
    }
    
    try:
        # Get page source for BeautifulSoup parsing
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # 1. Extract Amazon's Choice badge
        try:
            # Look for Amazon's Choice badge
            ac_badge_div = soup.find('div', {'id': 'acBadge_feature_div'})
            if ac_badge_div:
                # Find the badge text
                badge_text_element = ac_badge_div.find('span', class_='a-size-small')
                if badge_text_element:
                    badge_text = badge_text_element.get_text(strip=True)
                    if badge_text and 'choice' in badge_text.lower():
                        badge_info['badges'].append({
                            'type': 'amazon_choice',
                            'text': badge_text,
                            'category': None  # Could be extracted from surrounding text if needed
                        })
                        badge_info['amazon_choice'] = True
                        logger.info(f"ASIN {asin}: Found Amazon's Choice badge: {badge_text}")
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting Amazon's Choice badge: {e}")
        
        # 2. Extract Best Seller badge
        try:
            # Look for Best Seller badge - multiple possible selectors
            best_seller_selectors = [
                'span[id*="bestseller"]',
                'span.a-badge-label[data-a-badge-color="sx-orange"]',
                'span:contains("Best Seller")',
                'span:contains("Amazon Best Seller")',
                '.a-badge-label:contains("Best Seller")'
            ]
            
            for selector in best_seller_selectors:
                try:
                    if ':contains(' in selector:
                        # Handle pseudo-selector manually
                        elements = soup.find_all('span')
                        for elem in elements:
                            if elem.get_text(strip=True) and 'best seller' in elem.get_text(strip=True).lower():
                                badge_info['badges'].append({
                                    'type': 'best_seller',
                                    'text': elem.get_text(strip=True),
                                    'category': None
                                })
                                badge_info['best_seller'] = True
                                logger.info(f"ASIN {asin}: Found Best Seller badge: {elem.get_text(strip=True)}")
                                break
                    else:
                        badge_element = soup.select_one(selector)
                        if badge_element:
                            badge_text = badge_element.get_text(strip=True)
                            if badge_text and 'best seller' in badge_text.lower():
                                badge_info['badges'].append({
                                    'type': 'best_seller',
                                    'text': badge_text,
                                    'category': None
                                })
                                badge_info['best_seller'] = True
                                logger.info(f"ASIN {asin}: Found Best Seller badge: {badge_text}")
                                break
                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting Best Seller badge: {e}")
        
        # 3. Extract other common badges (Amazon Recommended, New Release, etc.)
        try:
            # Look for other badge types
            other_badge_selectors = [
                'span.a-badge-label',
                'div[data-feature-name*="badge"]',
                'div.a-badge-group span',
                'span[class*="badge"]'
            ]
            
            for selector in other_badge_selectors:
                try:
                    badge_elements = soup.select(selector)
                    for badge_element in badge_elements:
                        badge_text = badge_element.get_text(strip=True)
                        if badge_text and len(badge_text) > 0:
                            # Filter out already processed badges
                            if any(badge['text'] == badge_text for badge in badge_info['badges']):
                                continue
                            
                            # Categorize badge types
                            badge_type = 'other'
                            if 'recommended' in badge_text.lower():
                                badge_type = 'amazon_recommended'
                                badge_info['amazon_recommended'] = True
                            elif 'new' in badge_text.lower() and 'release' in badge_text.lower():
                                badge_type = 'new_release'
                            elif 'limited' in badge_text.lower():
                                badge_type = 'limited_time'
                            elif 'deal' in badge_text.lower():
                                badge_type = 'deal'
                            
                            badge_info['badges'].append({
                                'type': badge_type,
                                'text': badge_text,
                                'category': None
                            })
                            logger.info(f"ASIN {asin}: Found badge: {badge_text} (type: {badge_type})")
                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting other badges: {e}")
        
        # 4. Extract any scripted badge data
        try:
            # Look for script tags with badge data
            script_tags = soup.find_all('script', {'type': 'a-state'})
            for script_tag in script_tags:
                try:
                    if 'acState' in script_tag.get('data-a-state', ''):
                        script_content = script_tag.get_text(strip=True)
                        if script_content:
                            import json
                            script_data = json.loads(script_content)
                            if 'acAsin' in script_data:
                                logger.info(f"ASIN {asin}: Found Amazon's Choice script data for ASIN: {script_data['acAsin']}")
                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"ASIN {asin}: Error extracting scripted badge data: {e}")
        
        # Clean up duplicates
        seen_texts = set()
        unique_badges = []
        for badge in badge_info['badges']:
            if badge['text'] not in seen_texts:
                seen_texts.add(badge['text'])
                unique_badges.append(badge)
        badge_info['badges'] = unique_badges
        
        logger.info(f"ASIN {asin}: Extracted {len(badge_info['badges'])} badges")
        
    except Exception as e:
        logger.error(f"ASIN {asin}: Error extracting badge information: {e}")
    
    return badge_info


def _init_chrome_driver_for_country(country: str, account_id: str = None):
    """Initialise a Selenium Chrome WebDriver for the given country profile.

    This helper encapsulates the logic that was previously repeated in
    ``scrape_asin_async`` so that we can reuse the same driver instance when
    scraping multiple ASINs for the same country.
    
    Args:
        country: Country code
        account_id: Account ID for multi-account support
    """
    # Validate and normalize country
    country = validate_country(country)
    
    # Use centralized WebDriver creation with account support
    driver = create_chrome_driver(country=country, account_id=account_id)
    if driver:
        logger.info(f"WebDriver initialised successfully for country {country} (shared instance)")
    else:
        logger.error(f"Failed to initialise shared WebDriver for country {country}")
    
    return driver


def _scrape_single_asin_with_driver(driver, asin: str, country: str = 'US', category: str = None, task_id: str = None):
    """Scrape a single ASIN using an already-initialised WebDriver instance.

    The implementation is adapted from ``scrape_asin_async`` but simplified
    to run synchronously and reuse the provided driver.
    """
    product_data = {'asin': asin, 'country': country}

    try:
        domain = COUNTRY_DOMAINS.get(country.upper(), COUNTRY_DOMAINS[SERVER_CONFIG_DEFAULT_COUNTRY])
        url = f"https://{domain}/dp/{asin}"
        driver.get(url)
        humanized_sleep(base=3)

        # Take initial screenshot for monitoring
        if task_id:
            record_task_screenshot_if_enabled(task_id, driver, url, f"asin_{asin}_initial")

        # CAPTCHA / login checks
        has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
        if has_issue:
            logger.warning(issue_message)
            # Take screenshot of the issue for monitoring
            if task_id:
                record_task_screenshot_if_enabled(task_id, driver, url, f"asin_{asin}_issue_{issue_type}")
            return None

        # Save HTML backup (best-effort)
        try:
            page_source = driver.page_source
            save_asin_html_backup(page_source, asin, country)
        except Exception as e:
            logger.debug(f"Failed to save HTML backup for {asin}: {e}")

        # Take screenshot after page loads successfully
        if task_id:
            record_task_screenshot_if_enabled(task_id, driver, url, f"asin_{asin}_loaded")

        # Extract basic info (title, brand, etc.)
        try:
            title_element = driver.find_element(By.ID, "productTitle")
            product_data['title'] = title_element.text.strip()
        except Exception:
            product_data['title'] = None

        try:
            brand_element = driver.find_element(By.ID, "bylineInfo")
            brand_text = brand_element.text.strip()
            brand_text = brand_text.replace('Brand:', '').strip()
            brand_text = re.sub(r'Visit the (.+?) Store', r'\1', brand_text)
            product_data['brand'] = brand_text
        except Exception:
            product_data['brand'] = None

        try:
            main_image_element = driver.find_element(By.ID, "landingImage")
            product_data['main_image_url'] = main_image_element.get_attribute("src")
        except Exception:
            product_data['main_image_url'] = None

        try:
            bullet_elements = driver.find_elements(By.XPATH, "//div[@id='feature-bullets']/ul/li/span")
            product_data['bullet_points'] = ' | '.join([bp.text.strip() for bp in bullet_elements if bp.text.strip()])
        except Exception:
            product_data['bullet_points'] = None

        try:
            ratings_element = driver.find_element(By.ID, "acrCustomerReviewText")
            ratings_text = ratings_element.text.split()[0].replace(',', '')
            product_data['ratings_count'] = int(ratings_text)
        except Exception:
            product_data['ratings_count'] = None

        try:
            rating_element = driver.find_element(By.XPATH, "//*[contains(@data-hook, 'rating-out-of-text')]")
            rating_text = rating_element.text.replace(",", ".")
            star_match = re.search(r'\d+(\.\d+)?', rating_text)
            if star_match:
                product_data['star'] = float(star_match.group())
        except Exception:
            product_data['star'] = None

        # Price & discount info (uses helper)
        price_info = extract_price_and_discount_info(driver, asin)
        product_data.update(price_info)

        # Product details (may call GPT)
        try:
            product_details_data = extract_product_details(driver)
            product_data['product_details'] = product_details_data if product_details_data else {}
        except Exception as e:
            logger.debug(f"ASIN {asin}: Could not extract product details: {e}")
            product_data['product_details'] = {}

        # Badge info (uses helper)
        try:
            badge_info = extract_badge_info(driver, asin)
            product_data['badge_info'] = badge_info if badge_info else {}
        except Exception as e:
            logger.debug(f"ASIN {asin}: Could not extract badge information: {e}")
            product_data['badge_info'] = {}

        # Timestamp
        product_data['scraped_at'] = datetime.now().isoformat()

        logger.info(f"Successfully scraped ASIN {asin} (shared driver)")
        return product_data

    except Exception as e:
        logger.error(f"Error scraping ASIN {asin} with shared driver: {e}", exc_info=True)
        return None


async def scrape_asin_async(asin, country='US', category=None):
    """
    Asynchronously scrape comprehensive information for a single ASIN.
    
    Args:
        asin: Amazon ASIN to scrape
        country: Country code (default: 'US')
        category: Product category (optional)
        
    Returns:
        dict: Comprehensive product data including pricing, deals, coupons, etc.
    """
    # Validate and normalize country
    country = validate_country(country)
    
    domain = COUNTRY_DOMAINS.get(country.upper())
    url = f"https://{domain}/dp/{asin}"
    
    # Initialize WebDriver using centralized utility
    try:
        driver = await create_chrome_driver_async(country=country)
        if not driver:
            logger.error(f"Failed to initialize WebDriver for country {country}")
            return None
    except Exception as e:
        logger.error(f"Failed to initialize WebDriver: {e}")
        return None
    
    product_data = {'asin': asin, 'country': country}
    
    try:
        # Navigate to product page
        await asyncio.to_thread(driver.get, url)
        await async_humanized_sleep(base=3)
        
        # Check for login/CAPTCHA issues
        has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
        if has_issue:
            logger.warning(issue_message)
            return None
        
        # Save HTML backup if enabled
        try:
            page_source = driver.page_source
            save_asin_html_backup(page_source, asin, country)
        except Exception as e:
            logger.warning(f"Failed to save HTML backup for ASIN {asin}: {e}")
            # Continue with scraping even if backup fails
        
        # Extract basic product information
        try:
            # Title
            title_element = driver.find_element(By.ID, "productTitle")
            product_data['title'] = title_element.text.strip()
        except:
            logger.warning(f"ASIN {asin}: Could not extract title")
            product_data['title'] = None
        
        try:
            # Brand
            brand_element = driver.find_element(By.ID, "bylineInfo")
            brand_text = brand_element.text.strip()
            brand_text = brand_text.replace('Brand:', '').strip()
            brand_text = re.sub(r'Visit the (.+?) Store', r'\1', brand_text)
            product_data['brand'] = brand_text
        except:
            logger.warning(f"ASIN {asin}: Could not extract brand")
            product_data['brand'] = None
        
        try:
            # Main Image URL
            main_image_element = driver.find_element(By.ID, "landingImage")
            product_data['main_image_url'] = main_image_element.get_attribute("src")
        except:
            logger.warning(f"ASIN {asin}: Could not extract main image URL")
            product_data['main_image_url'] = None
        
        try:
            # Bullet Points
            bullet_elements = driver.find_elements(By.XPATH, "//div[@id='feature-bullets']/ul/li/span")
            product_data['bullet_points'] = ' | '.join([bp.text.strip() for bp in bullet_elements if bp.text.strip()])
        except:
            logger.warning(f"ASIN {asin}: Could not extract bullet points")
            product_data['bullet_points'] = None
        
        try:
            # Ratings Count
            ratings_element = driver.find_element(By.ID, "acrCustomerReviewText")
            ratings_text = ratings_element.text.split()[0].replace(',', '')
            product_data['ratings_count'] = int(ratings_text)
        except:
            logger.warning(f"ASIN {asin}: Could not extract ratings count")
            product_data['ratings_count'] = None
        
        try:
            # Star Rating
            rating_element = driver.find_element(By.XPATH, "//*[contains(@data-hook, 'rating-out-of-text')]")
            rating_text = rating_element.text.replace(",", ".")
            star_match = re.search(r'\d+(\.\d+)?', rating_text)
            if star_match:
                product_data['star'] = float(star_match.group())
        except:
            logger.warning(f"ASIN {asin}: Could not extract star rating")
            product_data['star'] = None
        
        # Extract comprehensive price and discount information
        price_info = extract_price_and_discount_info(driver, asin)
        product_data.update(price_info)
        
        # Extract product details
        try:
            product_details_data = extract_product_details(driver)
            product_data['product_details'] = product_details_data if product_details_data else {}
        except Exception as e:
            logger.warning(f"ASIN {asin}: Could not extract product details: {e}")
            product_data['product_details'] = {}
        
        # Extract badge info
        try:
            badge_info = extract_badge_info(driver, asin)
            product_data['badge_info'] = badge_info if badge_info else {}
        except Exception as e:
            logger.warning(f"ASIN {asin}: Could not extract badge information: {e}")
            product_data['badge_info'] = {}
        
        # Add timestamp
        product_data['scraped_at'] = datetime.now().isoformat()
        
        logger.info(f"Successfully scraped comprehensive data for ASIN {asin}")
        
    except Exception as e:
        logger.error(f"Error scraping ASIN {asin}: {e}", exc_info=True)
        return None
    finally:
        if driver:
            await asyncio.to_thread(cleanup_webdriver, driver)
    
    return product_data


def scrape_asin(asin, country='US', category=None):
    """
    Fully synchronous scrape for a single ASIN.
    This replaces the previous wrapper that relied on ``asyncio.run``.
    """
    country = validate_country(country)

    driver = _init_chrome_driver_for_country(country)
    if driver is None:
        logger.error("Failed to initialise WebDriver for country %s", country)
        return None

    try:
        return _scrape_single_asin_with_driver(driver, asin, country, category)
    finally:
        try:
            cleanup_webdriver(driver)
        except Exception:
            pass


def scrape_multiple_asins(asins, country='US', category=None, save_to_db=True, task_id=None, account_id=None):
    """Synchronously scrape multiple ASINs using a shared driver (single thread).
    
    Args:
        asins: List of ASINs to scrape
        country: Country code
        category: Product category
        save_to_db: Whether to save to database
        task_id: Task identifier
        account_id: Account ID for multi-account support
    """
    results = {}
    country = validate_country(country)

    driver = _init_chrome_driver_for_country(country, account_id=account_id)
    if driver is None:
        logger.error("Failed to initialise WebDriver for country %s", country)
        return {asin: None for asin in asins}

    try:
        for i, asin in enumerate(asins):
            logger.info("[sync] Scraping ASIN %s (%d/%d)", asin, i+1, len(asins))
            data = _scrape_single_asin_with_driver(driver, asin, country, category, task_id)
            results[asin] = data

            # Optional DB save
            if data and save_to_db and category:
                try:
                    tag_id = get_tag_id(category)
                    db_data = data.copy()
                    db_data['tag_id'] = tag_id
                    db_data['country'] = country
                    save_asin_info_to_database(db_data)
                except Exception as db_err:
                    logger.error("Error saving ASIN %s to DB: %s", asin, db_err)

            # Humanised delay between ASINs
            humanized_sleep()

    finally:
        try:
            cleanup_webdriver(driver)
        except Exception:
            logger.error("Failed to cleanup driver for country %s", country)
            pass

    return results


def scrape_asins_by_country(asin_country_map, category=None, save_to_db=True):
    """Synchronously scrape ASINs grouped by country with single-thread drivers."""
    combined_results = {}

    # Group by country
    country_groups = {}
    for asin, country in asin_country_map.items():
        country_groups.setdefault(country, []).append(asin)

    for country, asins in country_groups.items():
        logger.info("[sync] Scraping %d ASINs for country %s", len(asins), country)
        group_results = scrape_multiple_asins(asins, country, category, save_to_db)
        combined_results.update(group_results)

    return combined_results


if __name__ == '__main__':
    # Example usage
    test_asin = "B0CY2RCSCB"  # Example ASIN from the user's HTML
    country = "US"
    
    print(f"Starting comprehensive scrape for ASIN: {test_asin}")
    result = scrape_asin(test_asin, country)
    
    if result:
        print("\n=== SCRAPING RESULTS ===")
        print(json.dumps(result, indent=2, default=str))
    else:
        print("Failed to scrape ASIN")