"""
yuwen_scraper.scraping.reviews - Review评论爬取模块

从service/review_analysis/scrape_reviews_service.py重构而来，专注于Amazon商品评论抓取。
"""

import os
import sys
import re
import time
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入项目模块
from utils.throttle_utils import humanized_sleep
from utils.amazon_issue_utils import check_login_captcha_issues
from utils.data_utils import extract_date
from utils.task_monitor import record_task_screenshot_if_enabled

# 导入包内模块
from ..browser import create_driver, cleanup_driver
from ..config import get_country_domain, validate_country
from ..exceptions import ScraperError, ParseError, BrowserError

logger = logging.getLogger(__name__)

# URL模板
URL_TEMPLATE = "https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_rvwer?ie=UTF8&pageNumber={page}&reviewerType=avp_only_reviews&sortBy=recent&mediaType=all_contents&filterByStar={star}#reviews-filter-bar"
URL_TEMPLATE_WITH_KEYWORD = "https://{domain}/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_kywd?filterByStar={star}&reviewerType=avp_only_reviews&sortBy=recent&pageNumber={page}&filterByKeyword={keyword}#reviews-filter-bar"


def safe_find_element(element, xpath: str, default: str = "") -> str:
    """
    安全地查找元素并返回文本
    
    Args:
        element: 父元素
        xpath: XPath表达式
        default: 找不到时的默认值
        
    Returns:
        str: 元素文本或默认值
    """
    try:
        return element.find_element(By.XPATH, xpath).text
    except Exception:
        return default


def extract_review_rating(review_element) -> int:
    """
    提取评论评分
    
    Args:
        review_element: review元素
        
    Returns:
        int: 评分（1-5星）
    """
    try:
        rating_element = review_element.find_element(By.XPATH, './/i[contains(@class, "a-icon-star")]')
        rating_text = rating_element.get_attribute('class')
        
        # 提取星级评分，例如 "a-icon a-icon-star a-star-5"
        rating_match = re.search(r'a-star-(\d+)', rating_text)
        if rating_match:
            return int(rating_match.group(1))
            
        # 备用方法：从data-hook属性提取
        rating_span = review_element.find_element(By.XPATH, './/span[contains(@class, "a-icon-alt")]')
        rating_text = rating_span.text
        rating_match = re.search(r'(\d+(?:\.\d+)?)', rating_text)
        if rating_match:
            return int(float(rating_match.group(1)))
            
    except Exception as e:
        logger.debug(f"提取评分时出错: {e}")
        
    return 0


def extract_helpful_count(review_element) -> int:
    """
    提取有用投票数
    
    Args:
        review_element: review元素
        
    Returns:
        int: 有用投票数
    """
    try:
        # 查找有用投票元素
        helpful_elements = review_element.find_elements(By.XPATH, './/span[@data-hook="helpful-vote-statement"]')
        for element in helpful_elements:
            text = element.text.strip()
            if text:
                # 提取数字，如 "5 people found this helpful"
                helpful_match = re.search(r'(\d+)', text)
                if helpful_match:
                    return int(helpful_match.group(1))
    except Exception as e:
        logger.debug(f"提取有用投票数时出错: {e}")
        
    return 0


def extract_media_links(review_element) -> List[str]:
    """
    提取评论中的媒体链接（图片、视频）
    
    Args:
        review_element: review元素
        
    Returns:
        List[str]: 媒体链接列表
    """
    media_links = []
    
    try:
        # 查找图片
        img_elements = review_element.find_elements(By.XPATH, './/img[contains(@src, "images-amazon.com")]')
        for img in img_elements:
            src = img.get_attribute('src')
            if src and src not in media_links:
                media_links.append(src)
        
        # 查找视频
        video_elements = review_element.find_elements(By.XPATH, './/video[@src]')
        for video in video_elements:
            src = video.get_attribute('src')
            if src and src not in media_links:
                media_links.append(src)
                
    except Exception as e:
        logger.debug(f"提取媒体链接时出错: {e}")
        
    return media_links


def extract_single_review(review_element) -> Dict[str, Any]:
    """
    从单个review元素中提取详细信息
    
    Args:
        review_element: review DOM元素
        
    Returns:
        dict: 单条review数据
    """
    review_data = {}
    
    try:
        # 评论者姓名
        reviewer = safe_find_element(review_element, './/span[@class="a-profile-name"]')
        review_data['author'] = reviewer
        
        # 评论标题
        title = safe_find_element(review_element, './/a[@data-hook="review-title"]//span')
        if not title:
            title = safe_find_element(review_element, './/a[@data-hook="review-title"]')
        review_data['title'] = title
        
        # 评分
        rating = extract_review_rating(review_element)
        review_data['rating'] = rating
        
        # 评论正文
        review_text = safe_find_element(review_element, './/span[@data-hook="review-body"]//span')
        if not review_text:
            review_text = safe_find_element(review_element, './/span[@data-hook="review-body"]')
        review_data['content'] = review_text.replace('\n', ' ').strip()
        
        # 评论日期
        date_text = safe_find_element(review_element, './/span[@data-hook="review-date"]')
        try:
            # 解析日期
            parsed_date = extract_date(date_text)
            review_data['date'] = parsed_date.strftime('%Y-%m-%d') if parsed_date else date_text
        except:
            review_data['date'] = date_text
        
        # 商品规格/变体
        style = safe_find_element(review_element, './/a[@data-hook="format-strip"]')
        if not style:
            style = safe_find_element(review_element, './/a[@data-hook="format-strip-linkless"]')
        review_data['variant'] = style
        
        # 是否验证购买
        try:
            verified_element = review_element.find_element(By.XPATH, './/span[contains(text, "Verified Purchase")]')
            review_data['verified_purchase'] = True
        except:
            review_data['verified_purchase'] = False
        
        # 有用投票数
        helpful_count = extract_helpful_count(review_element)
        review_data['helpful_votes'] = helpful_count
        
        # 媒体链接
        media_links = extract_media_links(review_element)
        review_data['media_links'] = media_links
        
        # 生成review ID（用于去重）
        review_id = f"{reviewer}_{title}_{date_text}".replace(' ', '_')[:100]
        review_data['review_id'] = review_id
        
    except Exception as e:
        logger.warning(f"提取单条review时出错: {e}")
        
    return review_data


def click_next_page_button(driver: webdriver.Chrome, asin: str, star: str, page: int) -> tuple[bool, int]:
    """
    点击下一页按钮（完全对齐scrape_reviews_service.py）
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        star: 星级筛选条件
        page: 当前页码
        
    Returns:
        tuple: (成功标志, 新页码)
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
            humanized_sleep(base=2)
            return True, page + 1
        else:
            logger.info(f"No 'Next page' button found for ASIN {asin}, star {star}, page {page}. Ending pagination.")
            return False, page
    except Exception as e:
        logger.error(f"Error clicking 'Next page' button: {e}", exc_info=True)
        return False, page


def extract_review_summary(driver: webdriver.Chrome, asin: str) -> Dict[str, Any]:
    """
    提取评论概要信息（总评分、总评论数等）
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        
    Returns:
        dict: 评论概要信息
    """
    summary = {
        'total_reviews': 0,
        'average_rating': 0.0,
        'rating_distribution': {}
    }
    
    try:
        # 总评论数
        try:
            total_reviews_element = driver.find_element(By.XPATH, "//div[@data-hook='cr-filter-info-review-rating-count']")
            total_text = total_reviews_element.text
            total_match = re.search(r'([\d,]+)', total_text.replace(',', ''))
            if total_match:
                summary['total_reviews'] = int(total_match.group(1))
        except:
            pass
        
        # 平均评分
        try:
            avg_rating_element = driver.find_element(By.XPATH, "//span[@data-hook='rating-out-of-text']")
            rating_text = avg_rating_element.text
            rating_match = re.search(r'(\d+(?:\.\d+)?)', rating_text)
            if rating_match:
                summary['average_rating'] = float(rating_match.group(1))
        except:
            pass
        
        # 评分分布
        try:
            rating_bars = driver.find_elements(By.XPATH, "//table[@id='histogramTable']//tr")
            for bar in rating_bars:
                try:
                    star_element = bar.find_element(By.XPATH, ".//a[contains(@title, 'star')]")
                    star_text = star_element.get_attribute('title') or star_element.text
                    star_match = re.search(r'(\d+)', star_text)
                    
                    percent_element = bar.find_element(By.XPATH, ".//a[@class='a-link-normal']")
                    percent_text = percent_element.text
                    percent_match = re.search(r'(\d+)%', percent_text)
                    
                    if star_match and percent_match:
                        star_level = int(star_match.group(1))
                        percentage = int(percent_match.group(1))
                        summary['rating_distribution'][f'{star_level}_star'] = percentage
                        
                except Exception as e:
                    logger.debug(f"提取评分分布时出错: {e}")
                    continue
                    
        except Exception as e:
            logger.debug(f"提取评分分布失败: {e}")
            
    except Exception as e:
        logger.warning(f"ASIN {asin}: 提取评论概要信息时出错: {e}")
        
    return summary


def scrape_reviews(
    asin: str,
    country: str = "US",
    max_pages: int = 10,
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    keywords: Optional[List[str]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    爬取单个ASIN的评论数据
    
    Args:
        asin: Amazon商品ASIN码
        country: 国家代码
        max_pages: 最大爬取页数
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        keywords: 可选的关键词列表
        **kwargs: 其他可选参数
        
    Returns:
        dict: 评论数据
        
    Raises:
        ScraperError: 爬取过程中的错误
        ParseError: 数据解析错误
        BrowserError: 浏览器错误
    """
    if not asin:
        raise ValueError("ASIN不能为空")
    
    # 验证国家代码
    country = validate_country(country)
    
    # 创建浏览器驱动
    try:
        driver = create_driver(
            country=country,
            account_id=account_id,
            proxy_config=proxy_config,
            headless=headless
        )
    except Exception as e:
        raise BrowserError(f"创建浏览器驱动失败: {e}", error_code="DRIVER_CREATION_FAILED")
    
    review_data = {
        'asin': asin,
        'country': country,
        'scraped_at': datetime.now().isoformat(),
        'reviews': [],
        'pagination': {
            'max_pages': max_pages,
            'pages_scraped': 0,
            'total_reviews_found': 0
        }
    }
    
    try:
        # 获取域名
        domain = get_country_domain(country)
        
        # 初始化统计
        review_count = 0
        reviews_collected = []
        seen_review_ids = set()
        
        # Store the first review info from each page to detect pagination issues
        last_page_first_review = None
        pagination_issue_count = 0
        prev_first_review_id = None  # Track first review id for load-wait logic

        # 关键词列表处理（完全对齐scrape_reviews_service.py）
        keywords_to_scrape = keywords if keywords else [""]
        
        for keyword in keywords_to_scrape:
            # 星级列表（完全对齐scrape_reviews_service.py）
            star_set = ['five_star', 'four_star', 'three_star', 'two_star', 'one_star']

            for star in star_set:
                page = 1
                end = False
                last_page_first_review = None  # Reset for each star rating
                prev_first_review_id = None  # Reset for each star rating

                while not end and page <= max_pages:
                    try:
                        # Only load the URL directly for the first page（对齐逻辑）
                        if page == 1:
                            # Construct URL based on presence of keyword（完全对齐）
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

                            logger.info(f"导航到评论页面：{url}")
                            driver.get(url)
                            humanized_sleep(base=3)
                        
                        # Check for login/CAPTCHA issues（完全对齐）
                        try:
                            has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
                            if has_issue:
                                logger.warning(f"检测到问题: {issue_message}")
                                raise ScraperError(f"页面存在问题: {issue_message}", error_code=issue_type)
                        except Exception as e:
                            logger.warning(f"检查页面问题时出错: {e}")
                        
                        # After the first page, ensure DOM has refreshed before reading reviews（对齐逻辑）
                        if page > 1:
                            wait_for_reviews_loaded(driver, prev_first_review_id, timeout=10)

                        # 使用正确的选择器（完全对齐scrape_reviews_service.py）
                        review_elements = driver.find_elements(By.XPATH, './/li[@data-hook="review"]')
                        if not review_elements:
                            logger.info(f"ASIN {asin}, star {star}, page {page}: 未找到评论")
                            break

                        # Record the identifier of the first review for the next iteration（对齐逻辑）
                        try:
                            prev_first_review_id = review_elements[0].get_attribute("id") or review_elements[0].text[:100]
                        except Exception:
                            prev_first_review_id = None
                            
                        # Check for pagination issues using the dedicated function（完全对齐）
                        should_end, last_page_first_review, pagination_issue_count = check_pagination_issue(
                            driver, review_elements, page, asin, star, country, last_page_first_review, pagination_issue_count
                        )
                        
                        if should_end:
                            end = True
                            break

                        page_reviews = []
                        for review_element in review_elements:
                            try:
                                # 使用scrape_reviews_service.py的字段提取方式
                                try:
                                    reviewer = review_element.find_element(By.XPATH, './/span[@class="a-profile-name"]').text
                                except Exception:
                                    reviewer = ""

                                try:
                                    title = review_element.find_element(By.XPATH, './/a[@data-hook="review-title"]').text
                                except Exception:
                                    title = ""

                                try:
                                    style = review_element.find_element(By.XPATH, './/a[@data-hook="format-strip"]').text
                                except Exception:
                                    try:
                                        style = review_element.find_element(By.XPATH, './/a[@data-hook="format-strip-linkless"]').text
                                    except Exception:
                                        style = ""

                                try:
                                    review_text = review_element.find_element(By.XPATH, './/span[@data-hook="review-body"]').text.replace('\n', ' ')
                                except Exception:
                                    review_text = ""

                                try:
                                    date = review_element.find_element(By.XPATH, './/span[@data-hook="review-date"]').text
                                except Exception:
                                    date = ""

                                try:
                                    rating = review_element.find_element(By.XPATH, './/i[@data-hook="review-star-rating"]').get_attribute('innerText')[0]
                                except Exception:
                                    try:
                                        rating = review_element.find_element(By.XPATH, './/i[@data-hook="cmps-review-star-rating"]').get_attribute('innerText')[0]
                                    except Exception:
                                        rating = ""

                                # Extract helpful count and media links（对齐新功能）
                                helpful_count = extract_helpful_count(review_element)
                                media_links = extract_media_links(review_element)

                                # Parse and validate date（完全对齐）
                                try:
                                    from utils.data_utils import extract_date
                                    parsed_date = extract_date(date)
                                    start_date = datetime.strptime("2010-10-10", '%Y-%m-%d')
                                    if datetime.strptime(parsed_date, '%Y-%m-%d') < start_date:
                                        logger.info(f"到达2010-10-10之前的评论，停止ASIN {asin}的爬取")
                                        end = True
                                        break
                                except Exception as e:
                                    logger.warning(f"解析日期错误: {date}. 跳过评论. 错误: {e}")
                                    continue

                                # Check for duplicate reviews（对齐去重逻辑）
                                review_key = (asin, reviewer, title)
                                if review_key in seen_review_ids:
                                    continue
                                seen_review_ids.add(review_key)

                                # 构建评论数据（保持兼容格式）
                                review_info = {
                                    'review_id': f"{reviewer}_{title}_{date}".replace(' ', '_')[:100],
                                    'author': reviewer,
                                    'rating': int(rating) if rating.isdigit() else 0,
                                    'title': title,
                                    'content': review_text,
                                    'date': parsed_date,
                                    'verified_purchase': False,  # 可以后续增强
                                    'helpful_votes': helpful_count,
                                    'variant': style,
                                    'media_links': media_links
                                }

                                page_reviews.append(review_info)
                                review_count += 1
                                
                                if review_count >= kwargs.get('max_count', 1000):
                                    logger.info(f"ASIN {asin}达到最大数量限制，停止爬取")
                                    end = True
                                    break

                            except Exception as e:
                                logger.warning(f"提取单条评论时出错: {e}")
                                continue

                        reviews_collected.extend(page_reviews)
                        logger.info(f"ASIN {asin}, star {star}, 第{page}页成功爬取{len(page_reviews)}条评论")
                        
                        # 更新分页信息
                        review_data['pagination']['pages_scraped'] = page
                        review_data['pagination']['total_reviews_found'] = len(reviews_collected)

                        # 如果已达到最大页数或最大数量，停止
                        if page >= max_pages or end:
                            break

                        # Use the refactored function to click the "Next page" button（完全对齐）
                        success, page = click_next_page_button(driver, asin, star, page)
                        if not success:
                            end = True

                    except Exception as e:
                        logger.error(f"ASIN {asin}, star {star}, 第{page}页爬取时出错: {e}", exc_info=True)
                        break

        # 最终整理数据
        review_data['reviews'] = reviews_collected
        review_data['pagination']['total_reviews_scraped'] = len(reviews_collected)
        
        # 提取评论概要信息（如果还没有）
        if not review_data.get('total_reviews'):
            summary = extract_review_summary(driver, asin)
            review_data.update(summary)
        
        logger.info(f"完成ASIN {asin}评论爬取，共爬取{len(reviews_collected)}条评论")
        
        return review_data
        
    except ScraperError:
        # 重新抛出ScraperError
        raise
    except Exception as e:
        error_msg = f"爬取ASIN {asin}评论时发生错误: {str(e)}"
        logger.error(error_msg, exc_info=True)
        raise ScraperError(error_msg, error_code="SCRAPING_ERROR", details={'asin': asin, 'country': country})
        
    finally:
        # 清理浏览器驱动
        try:
            cleanup_driver(driver)
        except Exception as e:
            logger.warning(f"清理浏览器驱动时出错: {e}")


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
                    try:
                        from utils.notification_utils import send_feishu_notification
                        send_feishu_notification(issue_message)
                    except:
                        pass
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