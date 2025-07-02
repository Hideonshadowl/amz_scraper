import json
import os # Added
import time
import random # For potential sleep variations if added later
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.chrome.options import Options # Explicitly import Options
from selenium.webdriver.chrome.service import Service as ChromeService # Added
from webdriver_manager.chrome import ChromeDriverManager # Added
from bs4 import BeautifulSoup
import logging

# Assuming utils and configs are accessible, adjust imports as needed
# from ..utils.webdriver_utils import get_driver # Example if you have a webdriver manager
# from ..config import COUNTRY_DOMAINS, MAX_SEARCH_PAGES # Example config imports
# from ..utils.logging_utils import get_logger # If using shared logger
# from ..utils.notification_utils import send_feishu_notification # If using shared notifications
from utils.html_backup_utils import save_search_html_backup

# Set up module logger (if adopting the pattern from scrape_reviews_service.py)
# logger = get_logger(__name__) # Example
# For now, using the basicConfig already in place.
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# Import WebDriver utilities
from utils.webdriver_utils import (
    create_chrome_driver,
    get_country_domains,
    validate_country,
    get_default_country,
    cleanup_webdriver
)

# Throttle utilities
from utils.throttle_utils import humanized_sleep

# --- Configuration from centralized utilities ---
COUNTRY_DOMAINS = get_country_domains()
SERVER_CONFIG_DEFAULT_COUNTRY = get_default_country()
# --- End Configuration ---
MAX_SEARCH_PAGES = 5 # Default max pages for a search

def extract_product_details(product_html, country_code):
    """Extracts details for a single product from its HTML snippet."""
    soup = BeautifulSoup(product_html, 'html.parser')
    product_data = {}

    # ASIN (Usually in data-asin attribute of the main product container)
    product_data['asin'] = soup.find('div', {'data-asin': True}).get('data-asin') if soup.find('div', {'data-asin': True}) else None
    if not product_data['asin']:
        logging.warning(f"Could not find ASIN for a product.")
        return None # Essential data missing

    # is_sponsored
    # Example: <span class="puis-label-popover-default"><span aria-label="View Sponsored information or leave ad feedback" class="a-color-secondary">Sponsored</span></span>
    sponsored_span = soup.find('span', class_='puis-label-popover-default')
    product_data['is_sponsored'] = sponsored_span is not None and 'sponsored' in sponsored_span.text.lower()

    # Price extraction logic (this is complex and varies greatly)
    # Looking for price elements like <span class="a-price">...</span>
    # And list price like <span class="a-price a-text-price" data-a-strike="true">...</span>
    
    listing_price_span = soup.find('span', class_='a-text-price', attrs={'data-a-strike': 'true'})
    listing_price_val = None
    if listing_price_span and listing_price_span.find('span', class_='a-offscreen'):
        listing_price_text = listing_price_span.find('span', class_='a-offscreen').text
        listing_price_match = re.search(r'\$?([\d,]+\.?\d*)', listing_price_text)
        if listing_price_match:
            listing_price_val = float(listing_price_match.group(1).replace(',', ''))
    product_data['listing_price'] = listing_price_val

    new_price_span = soup.find('span', class_='a-price')
    new_price_val = None
    if new_price_span and new_price_span.find('span', class_='a-offscreen'):
        new_price_text = new_price_span.find('span', class_='a-offscreen').text
        new_price_match = re.search(r'\$?([\d,]+\.?\d*)', new_price_text)
        if new_price_match:
            new_price_val = float(new_price_match.group(1).replace(',', ''))
    product_data['new_price'] = new_price_val

    if not new_price_val:
        logging.warning(f"Could not find new_price for ASIN {product_data['asin']}")
        # Decide if this is critical. For now, let's allow it if other data is present.

    # Discount
    if new_price_val and listing_price_val and listing_price_val > 0:
        product_data['discount'] = round(1 - (new_price_val / listing_price_val), 4)
    else:
        product_data['discount'] = None

    # Coupon details
    coupon_details_val = None
    pay_price_from_coupon_text = None

    # Strategy 1: Look for the specific 's-coupon-unclipped' structure (covers user's example)
    # Example: <span class="s-coupon-unclipped"><span class="...aok-inline-block">You pay $33.83</span> <span class="a-color-base"> with coupon</span></span>
    coupon_unclipped_span = soup.find('span', class_='s-coupon-unclipped')
    if coupon_unclipped_span:
        # Get all text from children, as "You pay $X" and "with coupon" might be in different sub-spans
        text_content = coupon_unclipped_span.get_text(separator=' ', strip=True)
        # Ensure both "You pay" and "with coupon" are present in the context of this span
        if 'you pay' in text_content.lower() and 'with coupon' in text_content.lower():
            pay_price_match = re.search(r'You pay \$?([\d,]+\.?\d*)', text_content, re.IGNORECASE)
            if pay_price_match:
                pay_price_from_coupon_text = float(pay_price_match.group(1).replace(',', ''))
                logging.info(f"ASIN {product_data.get('asin', 'N/A')}: Found coupon price {pay_price_from_coupon_text} via s-coupon-unclipped.")

    # Strategy 2: Fallback to a more general search if Strategy 1 failed
    # This looks for any span that directly contains "You pay ... with coupon"
    if pay_price_from_coupon_text is None:
        generic_coupon_element = soup.find(
            lambda tag: tag.name == 'span' and \
                        'you pay' in tag.get_text(separator=' ', strip=True).lower() and \
                        'with coupon' in tag.get_text(separator=' ', strip=True).lower()
        )
        if generic_coupon_element:
            text_content = generic_coupon_element.get_text(separator=' ', strip=True)
            pay_price_match = re.search(r'You pay \$?([\d,]+\.?\d*)', text_content, re.IGNORECASE)
            if pay_price_match:
                pay_price_from_coupon_text = float(pay_price_match.group(1).replace(',', ''))
                logging.info(f"ASIN {product_data.get('asin', 'N/A')}: Found coupon price {pay_price_from_coupon_text} via generic text search.")

    # Calculate coupon percentage if a valid "you pay" price was found
    if pay_price_from_coupon_text is not None and new_price_val is not None:
        if new_price_val > pay_price_from_coupon_text:
            coupon_details_val = round((new_price_val - pay_price_from_coupon_text) / new_price_val, 4)
        elif new_price_val == pay_price_from_coupon_text:
            logging.info(f"ASIN {product_data.get('asin', 'N/A')}: 'You pay' price {pay_price_from_coupon_text} is same as new_price {new_price_val}. No discount from this coupon text.")
        else: # pay_price_from_coupon_text > new_price_val
            logging.warning(f"ASIN {product_data.get('asin', 'N/A')}: 'You pay' price {pay_price_from_coupon_text} is unexpectedly higher than new_price {new_price_val}.")
    elif pay_price_from_coupon_text is not None and new_price_val is None:
        logging.warning(f"ASIN {product_data.get('asin', 'N/A')}: Found coupon 'you pay' price {pay_price_from_coupon_text}, but new_price is missing. Cannot calculate coupon percentage.")
    
    product_data['coupon_details'] = coupon_details_val

    # is_deal & deal_type
    is_deal = False
    deal_type = None

    # Strategy 1: Look for the specific structure like id="DEAL_ASIN-label"
    # Example: <span id="DEAL_B07Q32KX3J-label" class="a-badge-label" ...><span class="a-badge-text" ...>Limited time deal</span></span>
    deal_specific_container = soup.find('span', class_='a-badge-label', id=re.compile(r'^DEAL_.*-label$'))
    if deal_specific_container:
        badge_text_span = deal_specific_container.find('span', class_='a-badge-text')
        if badge_text_span:
            deal_text = badge_text_span.text.strip()
            if deal_text: # Any text here from this specific structure implies a deal
                is_deal = True
                deal_type = deal_text
                logging.info(f"ASIN {product_data.get('asin', 'N/A')}: Found deal '{deal_type}' via specific ID/class structure (e.g., DEAL_...-label).")

    # Strategy 2: Fallback to finding any 'a-badge-text' if Strategy 1 didn't identify a deal.
    if not is_deal:
        candidate_badge_spans = soup.find_all('span', class_='a-badge-text')
        for candidate_span in candidate_badge_spans:
            deal_text = candidate_span.text.strip()
            # Check if the text explicitly indicates a deal, offer, or savings.
            if deal_text and ('deal' in deal_text.lower() or 'offer' in deal_text.lower() or 'save' in deal_text.lower()):
                is_deal = True
                deal_type = deal_text
                logging.info(f"ASIN {product_data.get('asin', 'N/A')}: Found deal '{deal_type}' via generic 'a-badge-text' and keywords.")
                break # Found a qualifying deal, no need to check further generic badges
            elif deal_text and not is_deal: # Log other badge texts only if a deal hasn't been confirmed by keywords yet
                logging.debug(f"ASIN {product_data.get('asin', 'N/A')}: Inspected non-keyword-matching 'a-badge-text': '{deal_text}'.")

    product_data['is_deal'] = is_deal
    product_data['deal_type'] = deal_type
    
    # If it's a deal, set deal_price = new_price and new_price = listing_price
    if is_deal and new_price_val is not None:
        product_data['deal_price'] = new_price_val
        if listing_price_val is not None:
            product_data['new_price'] = listing_price_val
        else:
            logging.warning(f"ASIN {product_data.get('asin', 'N/A')}: Deal found but listing_price is missing. Cannot adjust new_price.")

    # Rating and Review Count
    rating_val = None
    review_count_val = None

    # Example: <span class="a-icon-alt">4.5 out of 5 stars</span>
    rating_span = soup.find('span', class_='a-icon-alt')
    if rating_span and rating_span.text:
        rating_match = re.search(r'([\d\.]+)\s*out\s*of', rating_span.text.strip(), re.IGNORECASE)
        if rating_match:
            try:
                rating_val = float(rating_match.group(1))
            except ValueError:
                logging.warning(f"ASIN {product_data.get('asin', 'N/A')}: Could not parse rating value from '{rating_match.group(1)}'")

    # Example: <a ...><span aria-hidden="true" class="a-size-small puis-normal-weight-text s-underline-text">(9.9K)</span></a>
    # Or directly: <span class="a-size-base"> (1,234) </span>
    review_count_link = soup.find('a', {'href': lambda x: x and '#customerReviews' in x})
    review_count_text = None
    if review_count_link:
        # Try to find a more specific span within the link first
        specific_count_span = review_count_link.find('span', class_=lambda x: x and ('a-size-small' in x or 'a-size-base' in x))
        if specific_count_span and specific_count_span.text.strip():
            review_count_text = specific_count_span.text.strip()
        elif review_count_link.text.strip(): # Fallback to link's direct text if specific span is not revealing
            review_count_text = review_count_link.text.strip()
            
    if not review_count_text: # If link not found, try a more general span for review count
        general_review_span = soup.find('span', class_=['a-size-base', 'a-size-small'], string=re.compile(r'\(.*\)'))
        if general_review_span and general_review_span.text.strip():
             review_count_text = general_review_span.text.strip()

    if review_count_text:
        # Remove parentheses and commas, handle 'K' for thousands, 'M' for millions
        cleaned_text = review_count_text.replace('(', '').replace(')', '').replace(',', '').strip()
        num_part_match = re.match(r'([\d\.]+)([KkMm]?)', cleaned_text, re.IGNORECASE)
        if num_part_match:
            num_str = num_part_match.group(1)
            multiplier_char = num_part_match.group(2).lower()
            try:
                num = float(num_str)
                if multiplier_char == 'k':
                    num *= 1000
                elif multiplier_char == 'm':
                    num *= 1000000
                review_count_val = int(num)
            except ValueError:
                logging.warning(f"ASIN {product_data.get('asin', 'N/A')}: Could not parse review count from '{review_count_text}' (parsed as '{num_str}').")

    product_data['rating'] = rating_val
    product_data['review_count'] = review_count_val

    # is_fsa_eligible
    # Example: <span class="a-text-bold">FSA or HSA eligible</span>
    fsa_span = soup.find(string=re.compile(r'FSA or HSA eligible', re.IGNORECASE))
    product_data['is_fsa_eligible'] = fsa_span is not None

    # estimated_month_sale
    # Example: <span class="a-size-base a-color-secondary">1K+ bought in past month</span>
    bought_span = soup.find('span', string=re.compile(r'bought in past month', re.IGNORECASE))
    estimated_sales = None
    if bought_span:
        bought_text = bought_span.text.strip()
        # Extract number: "1K+" -> 1000, "500+" -> 500, "10+" -> 10
        match = re.search(r'([\d,]+(?:\.\d+)?)([KkMm]?)\+?', bought_text)
        if match:
            num_str = match.group(1).replace(',', '')
            multiplier_str = match.group(2).lower()
            num = float(num_str)
            if multiplier_str == 'k':
                num *= 1000
            elif multiplier_str == 'm':
                num *= 1000000
            estimated_sales = int(num)
    product_data['estimated_month_sale'] = estimated_sales

    return product_data

def search_amazon_products(keywords: str, country_code: str = "US", num_pages: int = MAX_SEARCH_PAGES):
    """Synchronously search Amazon and return product list."""
    country_code = validate_country(country_code)
    base_url = f"https://{COUNTRY_DOMAINS[country_code.upper()]}"
    search_url = f"{base_url}/s?k={keywords.replace(' ', '+')}"

    # WebDriver setup
    try:
        driver = create_chrome_driver(country=country_code)
        if not driver:
            logging.error("Failed to initialise WebDriver for country %s", country_code)
            return []
        logging.info("WebDriver initialised for search in %s", country_code)
    except Exception as e:
        logging.error("WebDriver initialisation error: %s", e)
        return []

    all_products_data = []
    current_page = 1

    try:
        driver.get(search_url)
        logging.info("Opened search URL: %s (Page 1)", search_url)
        humanized_sleep(base=3)

        while current_page <= num_pages:
            try:
                WebDriverWait(driver, 20).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-component-type="s-search-result"]'))
                )
            except TimeoutException:
                logging.error("Timeout waiting for search results on page %d", current_page)
                break

            page_source = driver.page_source
            try:
                save_search_html_backup(page_source, keywords, country_code, current_page)
            except Exception as e:
                logging.warning("Failed to save HTML backup for page %d: %s", current_page, e)

            soup = BeautifulSoup(page_source, 'html.parser')
            product_elements = soup.find_all('div', {'data-component-type': 's-search-result'})
            logging.info("Found %d product elements on page %d", len(product_elements), current_page)

            for i, product_el_html in enumerate(product_elements):
                product_html_str = str(product_el_html)
                try:
                    product_data = extract_product_details(product_html_str, country_code)
                    if product_data:
                        product_data['search_page_number'] = current_page
                        product_data['search_rank_on_page'] = i + 1
                        all_products_data.append(product_data)
                except Exception as e:
                    asin_in_html = product_el_html.get('data-asin', 'N/A')
                    logging.error("Error parsing product ASIN %s on page %d: %s", asin_in_html, current_page, e)

            if current_page >= num_pages:
                break

            # Click next page
            try:
                next_selectors = [
                    'a.s-pagination-item.s-pagination-next',
                    'li.a-last a',
                    '//a[contains(text(), "Next")]',
                    '//span[contains(text(),"Next")]/parent::a'
                ]
                next_button = None
                for selector in next_selectors:
                    try:
                        if selector.startswith('//'):
                            next_button = driver.find_element(By.XPATH, selector)
                        else:
                            next_button = driver.find_element(By.CSS_SELECTOR, selector)
                        if next_button and next_button.is_displayed() and next_button.is_enabled():
                            break
                        next_button = None
                    except NoSuchElementException:
                        continue

                if next_button:
                    driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                    humanized_sleep(base=0.5)
                    driver.execute_script("arguments[0].click();", next_button)
                    current_page += 1
                    humanized_sleep(base=5)
                else:
                    logging.info("No active 'Next' button on page %d – finishing.", current_page)
                    break
            except Exception as e:
                logging.error("Pagination error on page %d: %s", current_page, e)
                break

    finally:
        try:
            cleanup_webdriver(driver)
        except Exception:
            pass

    logging.info("Finished scraping. Total products extracted: %d", len(all_products_data))
    return all_products_data

if __name__ == '__main__':
    # Example Usage:
    keywords_to_search = "tens unit muscle stimulator"
    target_country = "US" # Or any other supported country like UK, DE, etc.

    print(f"Starting Amazon search for '{keywords_to_search}' in {target_country}...")
    # Run the function
    results = search_amazon_products(keywords_to_search, country_code=target_country, num_pages=2) 

    if results:
        print(f"\nFound {len(results)} products:")
        for i, product in enumerate(results):
            #print(f"--- Product {i+1} ---")
            print(json.dumps(product, indent=2))
        
        # Save to a JSON file (optional)
        # output_filename = f"amazon_search_{keywords_to_search.replace(' ', '_')}_{target_country}.json"
        # with open(output_filename, 'w') as f:
        #     json.dump(results, f, indent=4)
        # print(f"\nResults saved to {output_filename}")
    else:
        print("No products found or an error occurred.")
