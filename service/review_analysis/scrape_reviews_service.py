import json
import os
import time
import random
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
from datetime import datetime
from utils.db_utils import save_reviews_into_db, load_existing_reviews, save_asin_info_to_database, get_tag_id
from utils.data_utils import extract_date
from utils.notification_utils import send_feishu_notification
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from utils.logging_utils import get_logger
from service.amazon_asin_service import scrape_asin, scrape_multiple_asins
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

# Set up module logger
logger = get_logger(__name__)



# Import WebDriver utilities
from utils.webdriver_utils import (
    create_chrome_driver,
    get_country_domains,
    validate_country,
    get_default_country,
    cleanup_webdriver,
    load_webdriver_config
)

# Throttle utilities
from utils.throttle_utils import humanized_sleep

# Task monitoring utilities
from utils.task_monitor import record_task_screenshot_if_enabled

# Use centralized configuration
COUNTRY_DOMAINS = get_country_domains()
default_country = get_default_country()

# NEW: load browser profile mapping for later use
_webdriver_cfg = load_webdriver_config()
browser_profile_path = _webdriver_cfg.get('browser_profile_path')
country_profiles = _webdriver_cfg.get('country_profiles', {})

# URL templates that will be formatted with the appropriate domain based on country
URL_TEMPLATE = "https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_rvwer?ie=UTF8&pageNumber={page}&reviewerType=avp_only_reviews&sortBy=recent&mediaType=all_contents&filterByStar={star}#reviews-filter-bar"
URL_TEMPLATE_WITH_KEYWORD = "https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_kywd?filterByStar={star}&reviewerType=avp_only_reviews&sortBy=recent&pageNumber={page}&filterByKeyword={keyword}#reviews-filter-bar"
START_DATE = "2010-10-10"

# Logger is already defined at the top of the file

def safe_find_element(review, xpath, default=""):
    try:
        return review.find_element(By.XPATH, xpath).text
    except Exception as e:
        logger.debug(f"Error finding element {xpath}: {e}")
        return default


def check_pagination_issue(driver, reviews, page, asin, star, country, last_page_first_review, pagination_issue_count):
    """
    Check if the first review on this page is the same as the first review on the previous page,
    which would indicate that pagination isn't working properly.
    
    Args:
        driver: Selenium WebDriver instance
        reviews: List of review elements found on the current page
        page: Current page number
        asin: ASIN being scraped (for notification)
        star: Star filter being used (for notification)
        country: Country code (for notification)
        last_page_first_review: Fingerprint of the first review from the previous page
        pagination_issue_count: Counter for consecutive pagination issues
        
    Returns:
        tuple: (end_pagination, updated_last_page_first_review, updated_pagination_issue_count)
            - end_pagination: Boolean indicating if pagination should stop due to issues
            - updated_last_page_first_review: Updated fingerprint of the first review
            - updated_pagination_issue_count: Updated counter for consecutive pagination issues
    """
    end_pagination = False
    current_first_review = None
    
    try:
        if reviews and page > 1:
            # Extract key identifiers from the first review
            first_review = reviews[0]
            reviewer = safe_find_element(first_review, './/span[@class="a-profile-name"]')
            title = safe_find_element(first_review, './/a[@data-hook="review-title"]')
            date = safe_find_element(first_review, './/span[@data-hook="review-date"]')
            
            # Create a fingerprint of the first review
            current_first_review = f"{reviewer}|{title}|{date}"
            
            # Compare with the previous page's first review
            if current_first_review == last_page_first_review:
                pagination_issue_count += 1
                issue_message = f"Pagination issue detected for ASIN {asin}, star {star}, page {page} in country {country}. Next page button clicked but same reviews appeared."
                logger.warning(issue_message)
                
                # Send notification after detecting the issue twice in a row to avoid false positives
                if pagination_issue_count >= 2:
                    send_feishu_notification(issue_message)
                    logger.warning(issue_message)
                    end_pagination = True
            else:
                # Reset counter if we successfully got different reviews
                pagination_issue_count = 0
        elif reviews and page == 1:
            # For the first page, just store the first review info
            first_review = reviews[0]
            reviewer = safe_find_element(first_review, './/span[@class="a-profile-name"]')
            title = safe_find_element(first_review, './/a[@data-hook="review-title"]')
            date = safe_find_element(first_review, './/span[@data-hook="review-date"]')
            current_first_review = f"{reviewer}|{title}|{date}"
    except Exception as e:
        logger.error(f"Error checking pagination issue: {e}", exc_info=True)
    
    # Update the fingerprint if we successfully created one
    if current_first_review:
        last_page_first_review = current_first_review
        
    return end_pagination, last_page_first_review, pagination_issue_count


def click_next_page_button(driver, asin, star, page):
    """
    Find and click the "Next page" button on Amazon review pages.
    
    Args:
        driver: Selenium WebDriver instance
        asin: ASIN being scraped (for logging)
        star: Star filter being used (for logging)
        page: Current page number (for logging)
        
    Returns:
        tuple: (success, next_page_number)
            - success: Boolean indicating if the next page button was found and clicked
            - next_page_number: The next page number if successful, otherwise the current page number
    """
    try:
        # Look for the pagination element with the "Next page" button
        next_button = None
        
        # Try different possible selectors for the "Next page" button
        selectors = [
            "//li[@class='a-last']/a",  # Common Amazon pagination
            "//a[contains(@class, 'pagination-next')]",
            "//a[contains(text(), 'Next page')]",
            "//a[contains(text(), 'Next')]",
            "//span[contains(text(), 'Next page')]/parent::a",
            "//span[contains(@class, 'a-last')]/a"
        ]
        
        for selector in selectors:
            try:
                next_button = driver.find_element(By.XPATH, selector)
                if next_button:
                    break
            except NoSuchElementException:
                continue
        
        if next_button and next_button.is_displayed() and next_button.is_enabled():
            logger.info(f"Clicking 'Next page' button for ASIN {asin}, star {star}, moving to page {page + 1}")
            # Scroll to the button to ensure it's clickable
            driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
            humanized_sleep(base=0.5)
            next_button.click()
            humanized_sleep(base=random.uniform(2, 4))
            return True, page + 1
        else:
            logger.info(f"No 'Next page' button found for ASIN {asin}, star {star}, page {page}. Ending pagination.")
            return False, page
    except Exception as e:
        logger.error(f"Error clicking 'Next page' button: {e}", exc_info=True)
        return False, page


def check_login_captcha_issues(driver, country, asin=None):
    """Wrapper around utils.amazon_issue_utils.check_login_captcha_issues for backward compatibility."""
    from utils.amazon_issue_utils import check_login_captcha_issues as _common_check
    return _common_check(driver=driver, country=country, identifier=asin)


def scrape(asins: list, keywords: list, product_category: str, max_count: int, country: str = None):
    # Validate and normalize country
    country = validate_country(country or default_country)
    
    # Use centralized WebDriver creation
    driver = create_chrome_driver(country=country)
    if not driver:
        logger.error(f"Failed to initialize WebDriver for country {country}")
        return
    
    try:
        scrape_asin_info(driver, asins, product_category, country)
        scrape_reviews(driver, asins, keywords, product_category, max_count, country, task_id=None)
    finally:
        cleanup_webdriver(driver)

def scrape_reviews_only(asins: list, keywords: list, product_category: str, max_count: int, country: str = None, task_id: str = None):
    # Validate and normalize country
    country = validate_country(country or default_country)
    
    # Use centralized WebDriver creation
    driver = create_chrome_driver(country=country)
    if not driver:
        logger.error(f"Failed to initialize WebDriver for country {country}")
        return

    try:
        scrape_reviews(driver, asins, keywords, product_category, max_count, country, task_id)
    except Exception as e:
        logger.error(f"Error occurred during review scraping: {e}", exc_info=True)
        raise
    finally:
        cleanup_webdriver(driver)

    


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


def scrape_reviews(driver, asins: list, keywords: list, product_category: str, max_count: int, country: str = 'US', task_id: str = None):
    existing_reviews = load_existing_reviews(product_category)
    review_stat = {}

    for asin in asins:
        logger.info(f"Starting scraping for ASIN: {asin}")
        review_count = 0
        dup_checker = set()
        asin_reviews = []  # 用于存储该ASIN下所有的reviews，最后统一写入数据库
        
        # Store the first review info from each page to detect pagination issues
        last_page_first_review = None
        pagination_issue_count = 0
        prev_first_review_id = None  # Track first review id for load-wait logic

        keywords_to_scrape = keywords if keywords else [""]
        for keyword in keywords_to_scrape:
            star_set = ['five_star', 'four_star', 'three_star', 'two_star', 'one_star']

            for star in star_set:
                page = 1
                end = False
                last_page_first_review = None  # Reset for each star rating
                prev_first_review_id = None  # Reset for each star rating

                while not end:
                    try:
                        # Only load the URL directly for the first page
                        if page == 1:
                            # Get the domain for the specified country
                            domain = COUNTRY_DOMAINS.get(country, COUNTRY_DOMAINS['US'])
                            
                            # Construct URL based on presence of keyword
                            if keyword:
                                url = URL_TEMPLATE_WITH_KEYWORD.format(
                                    domain=domain,
                                    asin=asin,
                                    star=star,
                                    page=page,
                                    keyword=keyword
                                )
                            else:
                                url = URL_TEMPLATE.format(
                                    domain=domain,
                                    asin=asin,
                                    page=page,
                                    star=star
                                )

                            driver.get(url)
                            
                            # Take initial screenshot for monitoring (only on first page)
                            if task_id:
                                record_task_screenshot_if_enabled(task_id, driver, url, f"reviews_{asin}_{star}_initial")
                        
                        # Check for login/CAPTCHA issues
                        has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
                        if has_issue:
                            # If there's a login or CAPTCHA issue, stop scraping this ASIN
                            logger.warning(issue_message)
                            # Take screenshot of the issue for monitoring
                            if task_id:
                                record_task_screenshot_if_enabled(task_id, driver, url, f"reviews_{asin}_issue_{issue_type}")
                            end = True
                            break
                        
                        # After the first page, ensure DOM has refreshed before reading reviews
                        if page > 1:
                            wait_for_reviews_loaded(driver, prev_first_review_id, timeout=10)

                        reviews = driver.find_elements(By.XPATH, './/li[@data-hook="review"]')
                        if not reviews:
                            logger.info(f"No reviews found for ASIN {asin}, star {star}, page {page}.")
                            break

                        # Record the identifier of the first review for the next iteration
                        try:
                            prev_first_review_id = reviews[0].get_attribute("id") or reviews[0].text[:100]
                        except Exception:
                            prev_first_review_id = None
                        
                        # Take screenshot after finding reviews (only on first page and first star rating)
                        if task_id and page == 1 and star == 'five_star':
                            record_task_screenshot_if_enabled(task_id, driver, url, f"reviews_{asin}_loaded")
                            
                        # Check for pagination issues using the dedicated function
                        should_end, last_page_first_review, pagination_issue_count = check_pagination_issue(
                            driver, reviews, page, asin, star, country, last_page_first_review, pagination_issue_count
                        )
                        
                        if should_end:
                            end = True
                            break

                        for review in reviews:
                            try:
                                reviewer = review.find_element(By.XPATH, './/span[@class="a-profile-name"]').text
                            except Exception:
                                reviewer = ""

                            try:
                                title = review.find_element(By.XPATH, './/a[@data-hook="review-title"]').text
                            except Exception:
                                title = ""

                            try:
                                style = review.find_element(By.XPATH, './/a[@data-hook="format-strip"]').text
                            except Exception:
                                try:
                                    style = review.find_element(By.XPATH,
                                                                './/a[@data-hook="format-strip-linkless"]').text
                                except Exception:
                                    style = ""

                            try:
                                review_text = review.find_element(By.XPATH,
                                                                  './/span[@data-hook="review-body"]').text.replace(
                                    '\n', ' ')
                            except Exception:
                                review_text = ""

                            try:
                                date = review.find_element(By.XPATH, './/span[@data-hook="review-date"]').text
                            except Exception:
                                date = ""

                            try:
                                rating = \
                                    review.find_element(By.XPATH,
                                                        './/i[@data-hook="review-star-rating"]').get_attribute(
                                        'innerText')[0]
                            except Exception:
                                try:
                                    rating = \
                                        review.find_element(By.XPATH,
                                                            './/i[@data-hook="cmps-review-star-rating"]').get_attribute(
                                            'innerText')[0]
                                except Exception:
                                    rating = ""

                            # NEW: extract helpful count and media links
                            helpful_count = extract_helpful_count(review)
                            media_links = extract_media_links(review)

                            # Parse and validate date
                            try:
                                parsed_date = extract_date(date)
                                start_date = datetime.strptime(START_DATE, '%Y-%m-%d')
                                if datetime.strptime(parsed_date, '%Y-%m-%d') < start_date:
                                    logger.info(f"Reached reviews older than {START_DATE}, stopping for ASIN {asin}.")
                                    end = True
                                    break
                            except Exception as e:
                                logger.warning(f"Error parsing date: {date}. Skipping review. Error: {e}")
                                continue

                            # Check for duplicate reviews
                            review_key = (asin, reviewer, title)
                            if review_key in existing_reviews or review_key in dup_checker:
                                continue
                            dup_checker.add(review_key)

                            # 将review数据暂存到asin_reviews列表中，不立即入库
                            asin_reviews.append({
                                'asin': asin,
                                'reviewer': reviewer,
                                'rating': rating,
                                'title': title,
                                'review_text': review_text,
                                'style': style,
                                'date': parsed_date,
                                'product_category': product_category,
                                'helpful_count': helpful_count,
                                'media_links': json.dumps(media_links)
                            })

                            review_count += 1
                            if review_count >= max_count:
                                logger.info(f"Max count reached for ASIN {asin}. Stopping.")
                                end = True
                                break

                        # Use the refactored function to click the "Next page" button
                        success, page = click_next_page_button(driver, asin, star, page)
                        if not success:
                            end = True

                    except Exception as e:
                        logger.error(f"Error occurred on ASIN {asin}, star {star}, page {page}: {e}", exc_info=True)
                        break

        # 在该ASIN所有关键词与星级的reviews爬取结束后，一次性入库
        if asin_reviews:
            save_reviews_into_db(asin_reviews, product_category)

        review_stat[asin] = review_count
        logger.info(f"Finished scraping for ASIN {asin}. Total reviews scraped: {review_count}")

    return review_stat


def scrape_asin_info(driver, asins, category, country: str = 'US'):
    """
    Scrape ASIN information using the new amazon_asin_service.
    Note: driver parameter is kept for compatibility but not used by the new service.
    """
    tag_id = get_tag_id(category)
    
    # Use the new comprehensive ASIN scraping service
    results = scrape_multiple_asins(asins, country, category, save_to_db=True)
    
    # Log results
    successful_scrapes = sum(1 for result in results.values() if result is not None)
    logger.info(f"Scraped {successful_scrapes}/{len(asins)} ASINs successfully using amazon_asin_service")


# 这个方法供controller直接调用
def scrape_asins(asins, country: str = None):
    """
    Controller method to scrape multiple ASINs using the new amazon_asin_service.
    """
    # Use the specified country or default
    country = country or default_country
    if country not in COUNTRY_DOMAINS:
        logger.warning(f"Unsupported country: {country}. Using default country: {default_country}")
        country = default_country
    
    # Use the new comprehensive ASIN scraping service
    results = scrape_multiple_asins(asins, country)
    
    # Convert results to list format for compatibility
    results_list = []
    for asin, product_data in results.items():
        if product_data:
            results_list.append(product_data)
    
    return json.dumps(results_list, indent=4, default=str)  # Convert list of product data to JSON


# Note: scrape_asin, scrape_price, and extract_price methods have been moved to
# service/amazon_asin_service.py for better organization and enhanced functionality
# including comprehensive price, deal, and coupon information extraction.

def scrape_review_page_summary(asins: list, country: str = None, task_id: str = None):
    """
    Scrape review page summary information: rating counts, star ratings, and first page reviews.
    
    Args:
        asins: List of ASINs to scrape
        country: Country code (e.g., 'US', 'UK', 'DE')
        task_id: Optional task ID for monitoring
    
    Returns:
        dict: Summary information for each ASIN
    """
    # Use the specified country or default to 'US'
    country = country or default_country
    
    # Map country to domain
    domain = COUNTRY_DOMAINS.get(country.upper(), 'www.amazon.com')
    
    results = {}
    
    chrome_options = Options()
    # chrome_options.add_argument("--headless")
    # chrome_options.add_argument("--no-sandbox")
    # chrome_options.add_argument("--disable-dev-shm-usage")
    # chrome_options.add_argument("--disable-gpu")
    # chrome_options.add_argument("--window-size=1920,1080")
    # chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    # Always use country_profiles from server_config.json for chrome profile (chrome-profile-rule)
    profile_path = country_profiles.get(country.upper())
    if profile_path:
        chrome_options.add_argument(f"--user-data-dir={profile_path}")
        logger.info(f"Using browser profile: {profile_path} for country: {country}")
    else:
        logger.warning(f"No browser profile configured for country {country} in server_config.json country_profiles")
        # Still try to use a fallback profile if available
        if browser_profile_path:
            chrome_options.add_argument(f"--user-data-dir={browser_profile_path}")
            logger.info(f"Using fallback browser profile: {browser_profile_path} for country: {country}")
    
    # Initialize WebDriver once profile options have been configured
    driver = create_chrome_driver(country=country)

    try:
        for asin in asins:
            logger.info(f"Scraping review page summary for ASIN: {asin} in country: {country}")
            
            # Construct the review page URL (first page, all stars)
            review_url = f"https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_rvwer?ie=UTF8&filterByStar=all_stars&reviewerType=all_reviews&pageNumber=1&sortBy=recent#reviews-filter-bar"
            
            try:
                driver.get(review_url)
                humanized_sleep(base=random.uniform(2, 4))
                
                # Take initial screenshot for monitoring
                if task_id:
                    record_task_screenshot_if_enabled(task_id, driver, review_url, f"review_{asin}_initial")
                
                # Check for login/captcha issues
                has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
                if has_issue:
                    logger.error(f"Issue detected for ASIN {asin}: {issue_message}")
                    # Take screenshot of the issue
                    if task_id:
                        record_task_screenshot_if_enabled(task_id, driver, review_url, f"review_{asin}_issue_{issue_type}")
                    results[asin] = {
                        "status": "error",
                        "error_type": issue_type,
                        "error_message": issue_message
                    }
                    continue
                
                # Initialize result structure
                asin_result = {
                    "asin": asin,
                    "country": country,
                    "status": "success",
                    "scraped_at": datetime.now().isoformat(),
                    "rating_summary": {},
                    "first_page_reviews": []
                }
                
                # 1. Extract overall rating information
                try:
                    # Overall rating - try multiple selectors
                    overall_rating = None
                    overall_rating_text = ""
                    
                    # Try different selectors for overall rating
                    rating_selectors = [
                        "//span[@data-hook='rating-out-of-text']",
                        "//i[@data-hook='average-star-rating']//span[@class='a-icon-alt']",
                        "//span[@class='a-icon-alt' and contains(text(), 'out of 5 stars')]"
                    ]
                    
                    for selector in rating_selectors:
                        try:
                            overall_rating_element = driver.find_element(By.XPATH, selector)
                            overall_rating_text = overall_rating_element.text
                            # Extract rating number (e.g., "4.5 out of 5 stars" -> "4.5")
                            rating_match = re.search(r'(\d+\.?\d*)', overall_rating_text)
                            overall_rating = float(rating_match.group(1)) if rating_match else None
                            if overall_rating:
                                break
                        except:
                            continue
                    
                    # Total rating count - try multiple selectors
                    total_ratings = 0
                    total_ratings_text = ""
                    
                    rating_count_selectors = [
                        "//span[@data-hook='total-review-count']",
                        "//div[@data-hook='total-review-count']",
                        "//span[contains(text(), 'global ratings')]",
                        "//span[contains(text(), 'ratings')]"
                    ]
                    
                    for selector in rating_count_selectors:
                        try:
                            total_ratings_element = driver.find_element(By.XPATH, selector)
                            total_ratings_text = total_ratings_element.text
                            # Extract number from text like "486 global ratings" or "1,234 ratings"
                            ratings_match = re.search(r'([\d,]+)', total_ratings_text)
                            if ratings_match:
                                total_ratings = int(ratings_match.group(1).replace(',', ''))
                                break
                        except:
                            continue
                    
                    asin_result["rating_summary"] = {
                        "overall_rating": overall_rating,
                        "total_ratings": total_ratings,
                        "rating_text": overall_rating_text,
                        "total_ratings_text": total_ratings_text
                    }

                    asin_result["ratingSummary"] = {
                        "overall_rating": overall_rating,
                        "total_ratings": total_ratings,
                        "rating_text": overall_rating_text,
                        "total_ratings_text": total_ratings_text
                    }
                    
                except Exception as e:
                    logger.warning(f"Could not extract overall rating for ASIN {asin}: {e}")
                    asin_result["rating_summary"] = {
                        "overall_rating": None,
                        "total_ratings": 0,
                        "rating_text": "",
                        "total_ratings_text": ""
                    }
                

                
                # 3. Extract first page reviews (using proven working method)
                try:
                    # Use the proven working selector from existing scrape_reviews method
                    review_elements = driver.find_elements(By.XPATH, '//li[@data-hook="review"]')
                    
                    # If no li elements found, try the foreign review approach
                    if not review_elements:
                        review_elements = driver.find_elements(By.XPATH, "//div[contains(@id, 'customer_review_foreign')]")
                        logger.info(f"No li reviews found, trying foreign reviews for ASIN {asin}")
                    
                    logger.info(f"Found {len(review_elements)} reviews on first page for ASIN {asin}")
                    
                    # Take screenshot after finding reviews
                    if task_id and review_elements:
                        record_task_screenshot_if_enabled(task_id, driver, review_url, f"review_{asin}_loaded")
                    
                    for review_element in review_elements:
                        try:
                            # Extract review details using proven working selectors from existing method
                            
                            # Reviewer name (from existing working method)
                            reviewer_name = safe_find_element(review_element, './/span[@class="a-profile-name"]')
                            
                            # Review title (from existing working method)
                            review_title = safe_find_element(review_element, './/a[@data-hook="review-title"]')
                            
                            # Review rating (from existing working method - try both selectors)
                            review_rating = ""
                            try:
                                rating_element = review_element.find_element(By.XPATH, './/i[@data-hook="review-star-rating"]')
                                review_rating = rating_element.get_attribute('innerText')
                            except:
                                try:
                                    rating_element = review_element.find_element(By.XPATH, './/i[@data-hook="cmps-review-star-rating"]')
                                    review_rating = rating_element.get_attribute('innerText')
                                except:
                                    # Fallback to span approach
                                    review_rating = safe_find_element(review_element, './/i[contains(@class, "a-icon-star")]//span[@class="a-offscreen"]')
                            
                            # Review date (from existing working method)
                            review_date = safe_find_element(review_element, './/span[@data-hook="review-date"]')
                            review_date = extract_date(review_date)
                            
                            # Review text (from existing working method)
                            review_text = safe_find_element(review_element, './/span[@data-hook="review-body"]')
                            
                            # For foreign reviews, try alternative selectors
                            if not reviewer_name and 'customer_review_foreign' in str(review_element.get_attribute('id') or ''):
                                reviewer_name = safe_find_element(review_element, './/div[@class="a-profile-content"]//span[@class="a-profile-name"]')
                            
                            if not review_title and 'customer_review_foreign' in str(review_element.get_attribute('id') or ''):
                                review_title = safe_find_element(review_element, './/span[@class="a-size-base review-title a-color-base review-title-content a-text-bold"]//span')
                            
                            if not review_text and 'customer_review_foreign' in str(review_element.get_attribute('id') or ''):
                                review_text = safe_find_element(review_element, './/span[@class="a-size-base review-text review-text-content"]//span')
                            
                            # Extract rating number from text like "5.0 out of 5 stars"
                            rating_match = re.search(r'(\d+\.?\d*)', review_rating) if review_rating else None
                            rating_number = float(rating_match.group(1)) if rating_match else None
                            
                            # Clean up review date (remove "Reviewed in" prefix)
                            clean_date = review_date.replace('Reviewed in', '').strip() if review_date else ""
                            
                            # Determine if this is a foreign review
                            is_foreign_review = 'customer_review_foreign' in review_element.get_attribute('id') if review_element.get_attribute('id') else False

                            # Helpful count and media links (reuse helpers)
                            helpful_count = extract_helpful_count(review_element)
                            media_links = extract_media_links(review_element)

                            review_data = {
                                "reviewer_name": reviewer_name or "Anonymous",
                                "review_title": review_title or "No title",
                                "rating": rating_number,
                                "rating_text": review_rating or "",
                                "review_date": clean_date,
                                "review_text": review_text[:500] if review_text else "",  # Limit text length
                                "review_text_full_length": len(review_text) if review_text else 0,
                                "is_foreign_review": is_foreign_review,
                                "helpful_count": helpful_count,
                                "media_links": media_links
                            }
                            
                            asin_result["first_page_reviews"].append(review_data)
                            
                        except Exception as e:
                            logger.debug(f"Error extracting individual review: {e}")
                            continue
                    
                    logger.info(f"Successfully extracted {len(asin_result['first_page_reviews'])} reviews for ASIN {asin}")
                    
                except Exception as e:
                    logger.warning(f"Could not extract reviews for ASIN {asin}: {e}")
                    asin_result["first_page_reviews"] = []
                
                # Add simple count of reviews
                asin_result["first_page_review_count"] = len(asin_result["first_page_reviews"])
                
                results[asin] = asin_result
                logger.info(f"Successfully scraped review summary for ASIN {asin}")
                
            except Exception as e:
                logger.error(f"Error scraping ASIN {asin}: {e}", exc_info=True)
                results[asin] = {
                    "asin": asin,
                    "country": country,
                    "status": "error",
                    "error_message": str(e),
                    "scraped_at": datetime.now().isoformat()
                }
            
            # Random delay between ASINs
            humanized_sleep(base=random.uniform(2, 5))
        
    finally:
        cleanup_webdriver(driver)
    
    return results

# NEW: helper to extract helpful vote count

def extract_helpful_count(review):
    """Extract the number of people who found the review helpful.

    Args:
        review (selenium.webdriver.remote.webelement.WebElement): The review element.

    Returns:
        int: Helpful vote count. Returns 0 if not found / not present.
    """
    try:
        # This span is present when helpful votes exist.
        helpful_span = review.find_element(By.XPATH, './/span[@data-hook="helpful-vote-statement"]')
        text = helpful_span.text.strip()
        if not text:
            return 0
        # Common patterns: "One person found this helpful", "2 people found this helpful"
        if text.lower().startswith('one'):
            return 1
        match = re.search(r'(\d+)', text)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return 0


# NEW: helper to extract media (image/video) links appearing inside a review

def extract_media_links(review):
    """Return list of image/video URLs found in the review element.

    Images usually have data-hook="review-image-tile".  Videos often keep the mp4/hls URL in a hidden
    input tag with class `video-url`. We collect both types.
    """
    links = set()
    try:
        # Image thumbnails
        img_elems = review.find_elements(By.XPATH, './/img[@data-hook="review-image-tile"]')
        for img in img_elems:
            src = img.get_attribute('src')
            if src:
                links.add(src)
        # Video hidden inputs (mp4 / m3u8 etc.)
        video_inputs = review.find_elements(By.XPATH, './/input[contains(@class, "video-url")]')
        for inp in video_inputs:
            val = inp.get_attribute('value')
            if val:
                links.add(val)
    except Exception:
        pass
    # Return as list to preserve JSON serialisable structure
    return list(links)


def wait_for_reviews_loaded(driver, prev_first_review_id: str = None, timeout: int = 10):
    """Wait until the reviews list has refreshed after clicking the next-page button.

    The function polls until the first review element's id/text is different from
    *prev_first_review_id* (the id/text captured from the previous page) or the
    given *timeout* (in seconds) elapses.

    Args:
        driver: Selenium WebDriver instance.
        prev_first_review_id: Identifier from the previous page's first review. If
            ``None`` the function returns immediately (nothing to wait for).
        timeout: Maximum seconds to wait.

    Returns:
        bool: ``True`` if a change was detected before timeout, ``False`` otherwise.
    """
    if not prev_first_review_id:
        # Nothing to compare against – treat as already "loaded".
        return True

    def _first_review_changed(drv):
        reviews = drv.find_elements(By.XPATH, './/li[@data-hook="review"]')
        if not reviews:
            return False
        first_review = reviews[0]
        # Prefer element id; fallback to element text snippet.
        current_id = first_review.get_attribute("id") or first_review.text[:100]
        return current_id and current_id != prev_first_review_id

    try:
        WebDriverWait(driver, timeout).until(_first_review_changed)
        return True
    except TimeoutException:
        logger.debug("wait_for_reviews_loaded timed out after %s s (prev id %s)", timeout, prev_first_review_id)
        return False
