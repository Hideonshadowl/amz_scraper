import json
import asyncio
from typing import Dict, Any, List, Tuple, Callable, Optional
from utils.logging_utils import get_logger

# Import all available scraping functions
from service.review_analysis.scrape_reviews_service import scrape_reviews_only, scrape_review_page_summary
from service.amazon_search_service import search_amazon_products
from service.amazon_bsr_service import scrape_bsr_category

# Set up module logger
logger = get_logger(__name__)

class TaskRegistry:
    """Registry for mapping task types to their corresponding execution functions."""
    
    def __init__(self):
        self._registry: Dict[str, Callable] = {}
        self._register_default_functions()
    
    def _register_default_functions(self):
        """Register all default scraping functions."""
        
        # Register ASIN-based scraping functions
        self.register_function('scrape_asin_reviews', self._handle_scrape_asin_reviews)
        self.register_function('scrape_asin_info', self._handle_scrape_asin_info)
        self.register_function('scrape_asin_details', self._handle_scrape_asins)
        
        # Register review page summary scraping function
        self.register_function('scrape_review_page_summary', self._handle_scrape_review_page_summary)
        
        # Register keyword-based search functions
        self.register_function('initiate_amazon_keyword_search', self._handle_amazon_keyword_search)
        self.register_function('search_amazon_products', self._handle_search_amazon_products)
        
        # Register batch processing functions
        self.register_function('batch_scrape_asins', self._handle_batch_scrape_asins)
        
        # Register BSR (Best Sellers Rank) scraping functions
        self.register_function('scrape_bsr_category', self._handle_scrape_bsr_category)
        
        logger.info(f"Registered {len(self._registry)} default functions")
    
    def register_function(self, task_type: str, func: Callable):
        """Register a new function for a specific task type."""
        self._registry[task_type] = func
        logger.debug(f"Registered function for task type: {task_type}")
    
    def get_function(self, task_type: str) -> Optional[Callable]:
        """Get the function for a specific task type."""
        return self._registry.get(task_type)
    
    def get_available_task_types(self) -> List[str]:
        """Get all available task types."""
        return list(self._registry.keys())
    
    def execute_task(self, task_type: str, data: Any, **kwargs) -> Any:
        """Execute a task with the given type and data."""
        func = self.get_function(task_type)
        if not func:
            raise ValueError(f"Unknown task type: {task_type}")
        
        try:
            logger.info(f"Executing task type: {task_type}")
            result = func(data, **kwargs)
            logger.info(f"Task {task_type} completed successfully")
            return result
        except Exception as e:
            logger.error(f"Error executing task {task_type}: {e}", exc_info=True)
            raise
    
    # Handler functions for different task types
    
    def _handle_scrape_asin_reviews(self, data: Any, **kwargs) -> Any:
        """Handle ASIN review scraping tasks."""
        try:
            from datetime import datetime
            
            # Parse data - expecting dict with ASINs and countries
            asins, countries = self._parse_asin_country_data(data)
            
            # Default parameters
            keywords = kwargs.get('keywords', [])
            product_category = kwargs.get('product_category', 'general')
            max_count = kwargs.get('max_count', 1000)
            
            successes = []
            errors = []
            start_time = datetime.now()
            
            # Group ASINs by country for batch processing
            country_groups = {}
            for asin, country in zip(asins, countries):
                if country not in country_groups:
                    country_groups[country] = []
                country_groups[country].append(asin)
            
            # Process each country group separately
            for country, country_asins in country_groups.items():
                logger.info(f"Scraping reviews for {len(country_asins)} ASINs in country: {country}")
                try:
                    # Call scrape_reviews_only with batch of ASINs for this country
                    task_id = kwargs.get('task_id')
                    result = scrape_reviews_only(
                        asins=country_asins,
                        keywords=keywords,
                        product_category=product_category,
                        max_count=max_count,
                        country=country,
                        task_id=task_id
                    )
                    
                    # Process results for each ASIN in this country
                    for asin in country_asins:
                        # Extract review count from result (result is a dict: {asin: review_count})
                        review_count = result.get(asin, 0) if isinstance(result, dict) else 0
                        
                        # Create success entry with actual review scraping data
                        success_entry = {
                            "asin": asin,
                            "country": country,
                            "scraped_at": datetime.now().isoformat(),
                            "total_reviews_scraped": review_count,
                            "keywords_used": keywords,
                            "product_category": product_category,
                            "max_count_requested": max_count,
                            # Keep compatibility with ASINListingCallbackPayload model
                            "title": f"Reviews for {asin} ({review_count} reviews scraped)",
                            "category": product_category,
                            "availability": "Available",
                            # Additional review-specific fields
                            "review_scraping_metadata": {
                                "keywords_count": len(keywords) if keywords else 0,
                                "star_ratings_scraped": ["five_star", "four_star", "three_star", "two_star", "one_star"],
                                "scraping_method": "scrape_reviews_only"
                            },
                            "badge_info": {},
                            "badges": [],
                            "amazon_choice": False,
                            "best_seller": False,
                            "amazon_recommended": False
                        }
                        successes.append(success_entry)
                    
                except Exception as e:
                    logger.error(f"Error scraping reviews for country {country}: {e}")
                    # Create error entries for all ASINs in this country
                    for asin in country_asins:
                        error_entry = {
                            "asin": asin,
                            "country": country,
                            "error_message": str(e),
                            "error_code": "SCRAPE_ERROR",
                            "failed_at": datetime.now().isoformat(),
                            "keywords_attempted": keywords,
                            "product_category": product_category
                        }
                        errors.append(error_entry)
            
            # Return structured result following ASINListingCallbackPayload model
            end_time = datetime.now()
            structured_result = {
                "status": "completed",
                "total_requested": len(asins),
                "successful_scrapes": len(successes),
                "failed_scrapes": len(errors),
                "successes": successes,
                "errors": errors,
                "started_at": start_time.isoformat(),
                "completed_at": end_time.isoformat(),
                # Additional metadata for review scraping
                "scraping_summary": {
                    "total_reviews_scraped": sum(s.get("total_reviews_scraped", 0) for s in successes),
                    "keywords_used": keywords,
                    "product_category": product_category,
                    "max_count_per_asin": max_count
                }
            }
            
            return structured_result
        except Exception as e:
            logger.error(f"Error in _handle_scrape_asin_reviews: {e}")
            raise
    
    def _handle_scrape_asin_info(self, data: Any, **kwargs) -> Any:
        """Handle ASIN information scraping tasks."""
        try:
            from datetime import datetime
            
            # Parse data - expecting dict with ASINs and countries
            asins, countries = self._parse_asin_country_data(data)
            
            # Extract product_category from kwargs
            product_category = kwargs.get('product_category')
            logger.info(f"Processing ASIN info scraping with product_category: {product_category}")
            
            # Multi-account support - select account if not specified
            account_id = kwargs.get('account_id')
            if not account_id:
                try:
                    from utils.account_manager import get_account_manager
                    account_manager = get_account_manager()
                    
                    # Use the first country for account selection
                    primary_country = countries[0] if countries else None
                    account_id = account_manager.get_next_account(
                        country=primary_country,
                        task_metadata=kwargs
                    )
                    
                    if account_id:
                        logger.info(f"Auto-selected account {account_id} for ASIN info scraping")
                        kwargs['account_id'] = account_id
                    else:
                        logger.warning("No available account for ASIN info scraping")
                        
                except Exception as e:
                    logger.warning(f"Failed to auto-select account: {e}")
                    account_id = None
            
            scrapedProducts = []
            errors = []
            start_time = datetime.now()
            
            # Process each unique country separately for efficiency
            country_groups = {}
            for asin, country in zip(asins, countries):
                if country not in country_groups:
                    country_groups[country] = []
                country_groups[country].append(asin)
            
            for country, country_asins in country_groups.items():
                logger.info(f"Scraping ASIN info for {len(country_asins)} ASINs in country: {country}, category: {product_category}")
                try:
                    # Use the optimized scrape_multiple_asins function
                    from service.amazon_asin_service import scrape_multiple_asins
                    task_id = kwargs.get('task_id')
                    results = scrape_multiple_asins(
                        country_asins, 
                        country=country, 
                        category=product_category, 
                        task_id=task_id,
                        account_id=account_id
                    )
                
                    # Process results and create success/error entries
                    for asin in country_asins:
                        product_data = results.get(asin)
                        if product_data:
                            # Create success entry following ScrapeASINSuccess model
                            success_entry = {
                                "asin": asin,
                                "country": country,
                                "scraped_at": product_data.get('scraped_at', datetime.now().isoformat()),
                                "title": product_data.get('title'),
                                "brand": product_data.get('brand'),
                                "main_image_url": product_data.get('main_image_url'),
                                "bullet_points": product_data.get('bullet_points'),
                                "current_price": product_data.get('current_price'),
                                "list_price": product_data.get('list_price'),
                                "discount_percentage": product_data.get('discount_percentage'),
                                "savings_amount": product_data.get('savings_amount'),
                                "is_deal": product_data.get('is_deal', False),
                                "deal_type": product_data.get('deal_type'),
                                "coupon_discount": product_data.get('coupon_discount'),
                                "coupon_text": product_data.get('coupon_text'),
                                "is_prime_exclusive": product_data.get('is_prime_exclusive', False),
                                "star": product_data.get('star'),
                                "ratings_count": product_data.get('ratings_count'),
                                "estimated_monthly_sales": product_data.get('estimated_monthly_sales'),
                                "product_details": product_data.get('product_details', {}),
                                "badge_info": product_data.get('badge_info', {}),
                                "badges": product_data.get('badge_info', {}).get('badges', []),
                                "amazon_choice": product_data.get('badge_info', {}).get('amazon_choice', False),
                                "best_seller": product_data.get('badge_info', {}).get('best_seller', False),
                                "amazon_recommended": product_data.get('badge_info', {}).get('amazon_recommended', False)
                            }
                            scrapedProducts.append(success_entry)
                        else:
                            # Create error entry following ScrapeASINError model
                            error_entry = {
                                "asin": asin,
                                "country": country,
                                "error_message": "Failed to scrape ASIN data",
                                "error_code": "SCRAPE_ERROR",
                                "failed_at": datetime.now().isoformat()
                            }
                            errors.append(error_entry)
                            
                except Exception as e:
                    logger.error(f"Error scraping ASINs for country {country}: {e}")
                    # Create error entries for all ASINs in this country
                    for asin in country_asins:
                        error_entry = {
                            "asin": asin,
                            "country": country,
                            "error_message": str(e),
                            "error_code": "SCRAPE_ERROR",
                            "failed_at": datetime.now().isoformat()
                        }
                        errors.append(error_entry)
            
            # Return structured result following ASINListingCallbackPayload model
            end_time = datetime.now()
            structured_result = {
                "status": "completed",
                "total_requested": len(asins),
                "successful_scrapes": len(scrapedProducts),
                "failed_scrapes": len(errors),
                "scrapedProducts": scrapedProducts,
                "errors": errors,
                "started_at": start_time.isoformat(),
                "completed_at": end_time.isoformat()
            }
            
            return structured_result
        except Exception as e:
            logger.error(f"Error in _handle_scrape_asin_info: {e}")
            raise
    
    def _handle_scrape_asins(self, data: Any, **kwargs) -> Any:
        """Handle detailed ASIN scraping tasks."""
        try:
            from datetime import datetime
            
            # Parse data - expecting dict with ASINs and countries
            asins, countries = self._parse_asin_country_data(data)
            
            # Extract product_category from kwargs
            product_category = kwargs.get('product_category')
            logger.info(f"Processing detailed ASIN scraping with product_category: {product_category}")
            
            successes = []
            errors = []
            start_time = datetime.now()
            
            # Group by country for efficiency
            country_groups = {}
            for asin, country in zip(asins, countries):
                if country not in country_groups:
                    country_groups[country] = []
                country_groups[country].append(asin)
            
            for country, country_asins in country_groups.items():
                logger.info(f"Scraping detailed info for {len(country_asins)} ASINs in country: {country}, category: {product_category}")
                try:
                    # Use the optimized scrape_multiple_asins function
                    from service.amazon_asin_service import scrape_multiple_asins
                    task_id = kwargs.get('task_id')
                    results = scrape_multiple_asins(country_asins, country=country, category=product_category, task_id=task_id)
                
                    # Process results and create success/error entries
                    for asin in country_asins:
                        product_data = results.get(asin)
                        if product_data:
                            # Create success entry following ScrapeASINSuccess model
                            success_entry = {
                                "asin": asin,
                                "country": country,
                                "scraped_at": product_data.get('scraped_at', datetime.now().isoformat()),
                                "title": product_data.get('title'),
                                "brand": product_data.get('brand'),
                                "main_image_url": product_data.get('main_image_url'),
                                "bullet_points": product_data.get('bullet_points'),
                                "current_price": product_data.get('current_price'),
                                "list_price": product_data.get('list_price'),
                                "discount_percentage": product_data.get('discount_percentage'),
                                "savings_amount": product_data.get('savings_amount'),
                                "is_deal": product_data.get('is_deal', False),
                                "deal_type": product_data.get('deal_type'),
                                "coupon_discount": product_data.get('coupon_discount'),
                                "coupon_text": product_data.get('coupon_text'),
                                "is_prime_exclusive": product_data.get('is_prime_exclusive', False),
                                "star": product_data.get('star'),
                                "ratings_count": product_data.get('ratings_count'),
                                "estimated_monthly_sales": product_data.get('estimated_monthly_sales'),
                                "product_details": product_data.get('product_details', {}),
                                "badge_info": product_data.get('badge_info', {}),
                                "badges": product_data.get('badge_info', {}).get('badges', []),
                                "amazon_choice": product_data.get('badge_info', {}).get('amazon_choice', False),
                                "best_seller": product_data.get('badge_info', {}).get('best_seller', False),
                                "amazon_recommended": product_data.get('badge_info', {}).get('amazon_recommended', False)
                            }
                            successes.append(success_entry)
                        else:
                            # Create error entry following ScrapeASINError model
                            error_entry = {
                                "asin": asin,
                                "country": country,
                                "error_message": "Failed to scrape ASIN data",
                                "error_code": "SCRAPE_ERROR",
                                "failed_at": datetime.now().isoformat()
                            }
                            errors.append(error_entry)
                            
                except Exception as e:
                    logger.error(f"Error scraping detailed ASINs for country {country}: {e}")
                    # Create error entries for all ASINs in this country
                    for asin in country_asins:
                        error_entry = {
                            "asin": asin,
                            "country": country,
                            "error_message": str(e),
                            "error_code": "SCRAPE_ERROR",
                            "failed_at": datetime.now().isoformat()
                        }
                        errors.append(error_entry)
            
            # Return structured result following ASINListingCallbackPayload model
            end_time = datetime.now()
            structured_result = {
                "status": "completed",
                "total_requested": len(asins),
                "successful_scrapes": len(successes),
                "failed_scrapes": len(errors),
                "successes": successes,
                "errors": errors,
                "started_at": start_time.isoformat(),
                "completed_at": end_time.isoformat()
            }
            
            return structured_result
        except Exception as e:
            logger.error(f"Error in _handle_scrape_asins: {e}")
            raise
    
    def _handle_amazon_keyword_search(self, data: Any, **kwargs) -> Any:
        """Handle Amazon keyword search tasks synchronously (single thread)."""
        try:
            from datetime import datetime
            import time
            
            # Parse parameters
            if isinstance(data, str):
                keywords = data
                country = kwargs.get('country', 'US')
                num_pages = kwargs.get('num_pages', 5)
            elif isinstance(data, dict):
                keywords = data.get('keywords', '')
                country = data.get('country', kwargs.get('country', 'US'))
                num_pages = data.get('num_pages', kwargs.get('num_pages', 5))
            else:
                raise ValueError(f"Invalid data format for keyword search: {type(data)}")
            
            logger.info("[sync] Searching Amazon for keywords '%s' in %s (pages=%d)", keywords, country, num_pages)
            
            # Direct synchronous call
            from service.amazon_search_service import search_amazon_products
            search_results = search_amazon_products(keywords, country_code=country, num_pages=num_pages)
            
            current_time = datetime.now()
            structured_result = {
                "result": search_results or [],
                "status": "completed",
                "timestamp": time.time(),
                "keyword_searched": keywords,
                "country_code": country,
                "search_datetime": current_time.isoformat(),
                "search_metadata": {
                    "num_pages": num_pages,
                    "total_products": len(search_results) if search_results else 0,
                },
            }
            return structured_result
        except Exception as e:
            logger.error(f"Error in _handle_amazon_keyword_search: {e}")
            raise
    
    def _handle_search_amazon_products(self, data: Any, **kwargs) -> Any:
        """Handle general Amazon product search tasks."""
        return self._handle_amazon_keyword_search(data, **kwargs)
    
    def _handle_batch_scrape_asins(self, data: Any, **kwargs) -> Any:
        """Handle batch ASIN scraping tasks."""
        try:
            from datetime import datetime
            
            # Parse data - expecting list of ASIN-country pairs or dict
            asins, countries = self._parse_asin_country_data(data)
            
            # Extract product_category from kwargs
            product_category = kwargs.get('product_category')
            logger.info(f"Processing batch ASIN scraping with product_category: {product_category}")
            
            successes = []
            errors = []
            start_time = datetime.now()
            
            # Batch process by country for efficiency
            country_groups = {}
            for asin, country in zip(asins, countries):
                if country not in country_groups:
                    country_groups[country] = []
                country_groups[country].append(asin)
            
            for country, country_asins in country_groups.items():
                logger.info(f"Batch scraping {len(country_asins)} ASINs for country: {country}, category: {product_category}")
                try:
                    # Use the optimized scrape_multiple_asins function
                    from service.amazon_asin_service import scrape_multiple_asins
                    task_id = kwargs.get('task_id')
                    results = scrape_multiple_asins(country_asins, country=country, category=product_category, task_id=task_id)
                
                    # Process results and create success/error entries
                    for asin in country_asins:
                        product_data = results.get(asin)
                        if product_data:
                            # Create success entry following ScrapeASINSuccess model
                            success_entry = {
                                "asin": asin,
                                "country": country,
                                "scraped_at": product_data.get('scraped_at', datetime.now().isoformat()),
                                "title": product_data.get('title'),
                                "brand": product_data.get('brand'),
                                "main_image_url": product_data.get('main_image_url'),
                                "bullet_points": product_data.get('bullet_points'),
                                "current_price": product_data.get('current_price'),
                                "list_price": product_data.get('list_price'),
                                "discount_percentage": product_data.get('discount_percentage'),
                                "savings_amount": product_data.get('savings_amount'),
                                "is_deal": product_data.get('is_deal', False),
                                "deal_type": product_data.get('deal_type'),
                                "coupon_discount": product_data.get('coupon_discount'),
                                "coupon_text": product_data.get('coupon_text'),
                                "is_prime_exclusive": product_data.get('is_prime_exclusive', False),
                                "star": product_data.get('star'),
                                "ratings_count": product_data.get('ratings_count'),
                                "estimated_monthly_sales": product_data.get('estimated_monthly_sales'),
                                "product_details": product_data.get('product_details', {}),
                                "badge_info": product_data.get('badge_info', {}),
                                "badges": product_data.get('badge_info', {}).get('badges', []),
                                "amazon_choice": product_data.get('badge_info', {}).get('amazon_choice', False),
                                "best_seller": product_data.get('badge_info', {}).get('best_seller', False),
                                "amazon_recommended": product_data.get('badge_info', {}).get('amazon_recommended', False)
                            }
                            successes.append(success_entry)
                        else:
                            # Create error entry following ScrapeASINError model
                            error_entry = {
                                "asin": asin,
                                "country": country,
                                "error_message": "Failed to scrape ASIN data",
                                "error_code": "SCRAPE_ERROR",
                                "failed_at": datetime.now().isoformat()
                            }
                            errors.append(error_entry)
                            
                except Exception as e:
                    logger.error(f"Error batch scraping ASINs for country {country}: {e}")
                    # Create error entries for all ASINs in this country
                    for asin in country_asins:
                        error_entry = {
                            "asin": asin,
                            "country": country,
                            "error_message": str(e),
                            "error_code": "SCRAPE_ERROR",
                            "failed_at": datetime.now().isoformat()
                        }
                        errors.append(error_entry)
            
            # Return structured result following ASINListingCallbackPayload model
            end_time = datetime.now()
            structured_result = {
                "status": "completed",
                "total_requested": len(asins),
                "successful_scrapes": len(successes),
                "failed_scrapes": len(errors),
                "successes": successes,
                "errors": errors,
                "started_at": start_time.isoformat(),
                "completed_at": end_time.isoformat()
            }
            
            return structured_result
        except Exception as e:
            logger.error(f"Error in _handle_batch_scrape_asins: {e}")
            raise
    
    def _handle_scrape_bsr_category(self, data: Any, **kwargs) -> Any:
        """Handle Amazon BSR (Best Sellers Rank) category scraping tasks."""
        try:
            from datetime import datetime
            import time
            
            # Parse data - expecting category_id or dict with category_id and other params
            if isinstance(data, str):
                category_id = data
                country = kwargs.get('country', 'US')
                max_pages = kwargs.get('max_pages', 2)
            elif isinstance(data, dict):
                category_id = data.get('category_id', '')
                country = data.get('country', kwargs.get('country', 'US'))
                max_pages = data.get('max_pages', kwargs.get('max_pages', 2))
            else:
                raise ValueError(f"Invalid data format for BSR scraping: {type(data)}. Expected string (category_id) or dict.")
            
            if not category_id:
                raise ValueError("category_id is required for BSR scraping")
            
            logger.info(f"Scraping Amazon BSR for category: {category_id}, Country: {country}, Max pages: {max_pages}")
            
            # Execute BSR scraping
            bsr_result = scrape_bsr_category(
                category_id=category_id,
                country=country,
                max_pages=max_pages
            )
            
            if not bsr_result:
                logger.warning(f"BSR scraping returned empty result for category: {category_id}")
                bsr_result = {}
            
            logger.info(f"BSR scraping completed for category {category_id}: {bsr_result.get('total_products', 0)} products")
            
            # Return structured result following BSRCategoryScrapingResult model
            current_time = datetime.now()
            structured_result = {
                "category_id": category_id,
                "country": country,
                "scraped_at": current_time.isoformat(),
                "timestamp": time.time(),
                "total_pages_scraped": max_pages,
                "total_products": bsr_result.get('total_products', 0) if bsr_result else 0,
                "products_with_price": bsr_result.get('products_with_price', 0) if bsr_result else 0,
                "products_with_rating": bsr_result.get('products_with_rating', 0) if bsr_result else 0,
                "products": bsr_result.get('products', []) if bsr_result else [],
                "status": "completed",
                "error_message": None
            }
            
            return structured_result
            
        except Exception as e:
            logger.error(f"Error in _handle_scrape_bsr_category: {e}")
            # Return error result following BSRCategoryScrapingResult model
            current_time = datetime.now()
            error_result = {
                "category_id": category_id if 'category_id' in locals() else None,
                "country": country if 'country' in locals() else "US",
                "scraped_at": current_time.isoformat(),
                "timestamp": time.time(),
                "total_pages_scraped": 0,
                "total_products": 0,
                "products_with_price": 0,
                "products_with_rating": 0,
                "products": [],
                "status": "failed",
                "error_message": str(e)
            }
            return error_result
    
    def _handle_scrape_review_page_summary(self, data: Any, **kwargs) -> Any:
        """Handle review page summary scraping tasks."""
        try:
            from datetime import datetime
            
            # Parse data - expecting dict with ASINs and countries
            asins, countries = self._parse_asin_country_data(data)
            
            logger.info(f"Scraping review page summary for {len(asins)} ASINs")
            
            successes = []
            errors = []
            start_time = datetime.now()
            
            # Group ASINs by country for batch processing
            country_groups = {}
            for asin, country in zip(asins, countries):
                if country not in country_groups:
                    country_groups[country] = []
                country_groups[country].append(asin)
            
            # Process each country group separately
            for country, country_asins in country_groups.items():
                logger.info(f"Scraping review page summary for {len(country_asins)} ASINs in country: {country}")
                try:
                    # Call scrape_review_page_summary with ASINs for this country
                    task_id = kwargs.get('task_id')
                    results = scrape_review_page_summary(
                        asins=country_asins,
                        country=country,
                        task_id=task_id
                    )
                    
                    # Process results for each ASIN in this country
                    for asin in country_asins:
                        asin_result = results.get(asin)
                        if asin_result and asin_result.get("status") == "success":
                            # Create success entry with review page summary data
                            success_entry = {
                                "asin": asin,
                                "country": country,
                                "status": "success",
                                "scraped_at": asin_result.get("scraped_at"),
                                
                                # Rating summary information
                                "overall_rating": asin_result.get("rating_summary", {}).get("overall_rating"),
                                "total_ratings": asin_result.get("rating_summary", {}).get("total_ratings", 0),
                                "rating_text": asin_result.get("rating_summary", {}).get("rating_text", ""),
                                
                                # First page reviews
                                "first_page_reviews": asin_result.get("first_page_reviews", []),
                                "first_page_review_count": asin_result.get("first_page_review_count", 0),
                                "badge_info": asin_result.get("badge_info", {}),
                                "badges": asin_result.get("badge_info", {}).get('badges', []),
                                "amazon_choice": asin_result.get("badge_info", {}).get('amazon_choice', False),
                                "best_seller": asin_result.get("badge_info", {}).get('best_seller', False),
                                "amazon_recommended": asin_result.get("badge_info", {}).get('amazon_recommended', False)
                            }
                            successes.append(success_entry)
                        else:
                            # Create error entry
                            error_message = asin_result.get("error_message", "Unknown error") if asin_result else "No result returned"
                            error_entry = {
                                "asin": asin,
                                "country": country,
                                "error_message": error_message,
                                "error_code": asin_result.get("error_type", "SCRAPE_ERROR") if asin_result else "NO_RESULT",
                                "failed_at": datetime.now().isoformat()
                            }
                            errors.append(error_entry)
                    
                except Exception as e:
                    logger.error(f"Error scraping review page summary for country {country}: {e}")
                    # Create error entries for all ASINs in this country
                    for asin in country_asins:
                        error_entry = {
                            "asin": asin,
                            "country": country,
                            "error_message": str(e),
                            "error_code": "SCRAPE_ERROR", 
                            "failed_at": datetime.now().isoformat()
                        }
                        errors.append(error_entry)
            
            # Return structured result
            end_time = datetime.now()
            structured_result = {
                "status": "completed",
                "task_type": "scrape_review_page_summary",
                "total_requested": len(asins),
                "successful_scrapes": len(successes),
                "failed_scrapes": len(errors),
                "successes": successes,
                "errors": errors,
                "started_at": start_time.isoformat(),
                "completed_at": end_time.isoformat()
            }
            
            return structured_result
            
        except Exception as e:
            logger.error(f"Error in _handle_scrape_review_page_summary: {e}")
            raise
    
    def _parse_asin_country_data(self, data: Any) -> Tuple[List[str], List[str]]:
        """Parse various data formats to extract ASINs and countries."""
        asins = []
        countries = []
        
        if isinstance(data, dict):
            # Format: {"B09C8DHMMX": "DE", "B07Q32KX3J": "US"}
            for asin, country in data.items():
                asins.append(asin)
                countries.append(country)
        elif isinstance(data, list):
            # Format: [{"asin": "B09C8DHMMX", "country": "DE"}, ...]
            # or ["B09C8DHMMX", "B07Q32KX3J"] (default country)
            for item in data:
                if isinstance(item, dict):
                    asins.append(item.get('asin', ''))
                    countries.append(item.get('country', 'US'))
                elif isinstance(item, str):
                    asins.append(item)
                    countries.append('US')  # Default country
        elif isinstance(data, str):
            # Single ASIN string
            asins.append(data)
            countries.append('US')  # Default country
        else:
            raise ValueError(f"Unsupported data format: {type(data)}")
        
        return asins, countries

# Global registry instance
task_registry = TaskRegistry()

def get_task_registry() -> TaskRegistry:
    """Get the global task registry instance."""
    return task_registry

def execute_task(task_type: str, data: Any, **kwargs) -> Any:
    """Convenience function to execute a task using the global registry."""
    return task_registry.execute_task(task_type, data, **kwargs)

def register_custom_function(task_type: str, func: Callable):
    """Convenience function to register a custom function."""
    task_registry.register_function(task_type, func)

def get_available_task_types() -> List[str]:
    """Get all available task types."""
    return task_registry.get_available_task_types() 