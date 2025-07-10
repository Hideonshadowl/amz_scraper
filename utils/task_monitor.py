"""
Task Monitor Utility

This module provides functionality to monitor and track scraping tasks,
storing their status, screenshots, and execution details in Redis.
"""

import json
import time
import base64
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import redis
from io import BytesIO
from PIL import Image
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from utils.logging_utils import get_logger

logger = get_logger(__name__)

class TaskMonitor:
    """Task monitoring and status tracking system using Redis."""
    
    def __init__(self, redis_host='localhost', redis_port=6379, redis_db=0):
        """Initialize TaskMonitor with Redis connection."""
        try:
            self.redis_client = redis.Redis(
                host=redis_host, 
                port=redis_port, 
                db=redis_db,
                decode_responses=False  # Keep binary data as bytes for screenshots
            )
            # Test connection
            self.redis_client.ping()
            logger.info(f"TaskMonitor connected to Redis at {redis_host}:{redis_port}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None
    
    def record_task_start(self, task_id: str, task_type: str, task_data: Dict[str, Any], 
                         queue_name: str = '', execution_id: str = '') -> bool:
        """Record the start of a task."""
        if not self.redis_client:
            return False
            
        try:
            task_record = {
                'task_id': task_id,
                'task_type': task_type,
                'task_data': task_data,
                'queue_name': queue_name,
                'execution_id': execution_id,
                'status': 'started',
                'start_time': time.time(),
                'start_datetime': datetime.now().isoformat(),
                'end_time': None,
                'duration': None,
                'error_message': None,
                'screenshots': [],
                'page_urls': [],
                'success_count': 0,
                'total_count': 0
            }
            
            # Store main task record
            task_key = f"task:{task_id}"
            # Handle None values properly to avoid storing "None" as string
            redis_mapping = {}
            for k, v in task_record.items():
                if isinstance(v, (dict, list)):
                    redis_mapping[k] = json.dumps(v)
                elif v is None:
                    redis_mapping[k] = ''  # Store empty string instead of "None"
                else:
                    redis_mapping[k] = str(v)
            
            self.redis_client.hset(task_key, mapping=redis_mapping)
            
            # Add to daily task list
            today = datetime.now().strftime('%Y-%m-%d')
            daily_key = f"tasks:daily:{today}"
            self.redis_client.sadd(daily_key, task_id)
            
            # Set expiration for daily key (30 days)
            self.redis_client.expire(daily_key, 30 * 24 * 60 * 60)
            
            logger.info(f"Recorded task start: {task_id} ({task_type})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to record task start: {e}")
            return False
    
    def record_task_progress(self, task_id: str, status: str, message: str = '', 
                           current_count: int = None, total_count: int = None) -> bool:
        """Record task progress update."""
        if not self.redis_client:
            return False
            
        try:
            task_key = f"task:{task_id}"
            
            updates = {
                'status': status,
                'last_update': time.time(),
                'last_update_datetime': datetime.now().isoformat()
            }
            
            if message:
                updates['last_message'] = message
            
            if current_count is not None:
                updates['success_count'] = str(current_count)
                
            if total_count is not None:
                updates['total_count'] = str(total_count)
            
            self.redis_client.hset(task_key, mapping=updates)
            
            logger.debug(f"Updated task progress: {task_id} - {status}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to record task progress: {e}")
            return False
    
    def record_task_screenshot(self, task_id: str, driver, page_url: str, 
                              screenshot_name: str = '', max_screenshots: int = 1) -> bool:
        """Take and record a screenshot of the current page.
        
        Args:
            task_id: Task identifier
            driver: WebDriver instance
            page_url: URL of the page being screenshotted
            screenshot_name: Optional custom screenshot name
            max_screenshots: Maximum number of screenshots to keep per task (default: 1)
        """
        if not self.redis_client or not driver:
            return False
            
        try:
            # Generate screenshot name if not provided
            if not screenshot_name:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                screenshot_name = f"screenshot_{timestamp}"
            
            # Take screenshot
            screenshot_data = driver.get_screenshot_as_png()
            
            # Optimize screenshot size
            screenshot_data = self._optimize_screenshot(screenshot_data)
            
            # Update task record with screenshot info
            task_key = f"task:{task_id}"
            
            # Get current screenshots list
            current_screenshots = self.redis_client.hget(task_key, 'screenshots')
            if current_screenshots:
                screenshots = json.loads(current_screenshots.decode('utf-8'))
            else:
                screenshots = []
            
            # Get current page URLs
            current_urls = self.redis_client.hget(task_key, 'page_urls')
            if current_urls:
                page_urls = json.loads(current_urls.decode('utf-8'))
            else:
                page_urls = []
            
            # Clean up old screenshots if we exceed the limit
            if len(screenshots) >= max_screenshots:
                # Remove old screenshot data from Redis
                for old_screenshot in screenshots:
                    old_screenshot_key = f"screenshot:{task_id}:{old_screenshot['name']}"
                    self.redis_client.delete(old_screenshot_key)
                
                # Keep only the most recent (max_screenshots - 1) screenshots
                screenshots = screenshots[-(max_screenshots-1):] if max_screenshots > 1 else []
                page_urls = page_urls[-(max_screenshots-1):] if max_screenshots > 1 else []
            
            # Store new screenshot
            screenshot_key = f"screenshot:{task_id}:{screenshot_name}"
            self.redis_client.setex(screenshot_key, 7 * 24 * 60 * 60, screenshot_data)  # 7 days expiry
            
            # Add new screenshot info
            screenshot_info = {
                'name': screenshot_name,
                'url': page_url,
                'timestamp': time.time(),
                'datetime': datetime.now().isoformat()
            }
            
            screenshots.append(screenshot_info)
            page_urls.append(page_url)
            
            # Update task record
            self.redis_client.hset(task_key, mapping={
                'screenshots': json.dumps(screenshots),
                'page_urls': json.dumps(page_urls)
            })
            
            logger.info(f"Recorded screenshot for task {task_id}: {screenshot_name} (keeping max {max_screenshots} screenshots)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to record screenshot: {e}")
            return False
    
    def _optimize_screenshot(self, screenshot_data: bytes, max_width: int = None, quality: int = None) -> bytes:
        """Optimize screenshot size for storage using configuration parameters."""
        try:
            # Load configuration if parameters not provided
            if max_width is None or quality is None:
                config = self._get_screenshot_optimization_config()
                max_width = max_width or config['max_width']
                quality = quality or config['quality']
            
            # Open image
            image = Image.open(BytesIO(screenshot_data))
            
            # Resize if too wide
            if image.width > max_width:
                ratio = max_width / image.width
                new_height = int(image.height * ratio)
                image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
            
            # Convert to JPEG with compression
            output = BytesIO()
            image.convert('RGB').save(output, format='JPEG', quality=quality, optimize=True)
            
            return output.getvalue()
            
        except Exception as e:
            logger.warning(f"Failed to optimize screenshot: {e}")
            return screenshot_data
    
    def _get_screenshot_optimization_config(self) -> dict:
        """Get screenshot optimization configuration."""
        try:
            import os
            import json
            
            config_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server_config.json')
            
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    
                screenshot_config = config.get('task_monitor', {}).get('screenshot', {})
                return {
                    'max_width': screenshot_config.get('max_width', 1200),
                    'quality': screenshot_config.get('quality', 85)
                }
            else:
                return {'max_width': 1200, 'quality': 85}
                
        except Exception as e:
            logger.warning(f"Failed to load screenshot optimization config: {e}")
            return {'max_width': 1200, 'quality': 85}
    
    def record_task_completion(self, task_id: str, status: str, result: Any = None, 
                              error_message: str = '') -> bool:
        """Record task completion."""
        if not self.redis_client:
            return False
            
        try:
            task_key = f"task:{task_id}"
            
            # Get start time to calculate duration
            start_time_data = self.redis_client.hget(task_key, 'start_time')
            start_time = float(start_time_data.decode('utf-8')) if start_time_data else time.time()
            
            end_time = time.time()
            duration = end_time - start_time
            
            updates = {
                'status': status,
                'end_time': str(end_time),
                'end_datetime': datetime.now().isoformat(),
                'duration': str(duration),
                'last_update': str(end_time),
                'last_update_datetime': datetime.now().isoformat()
            }
            
            if error_message:
                updates['error_message'] = error_message
            
            if result is not None:
                updates['result_summary'] = json.dumps({
                    'success': status == 'completed',
                    'result_type': type(result).__name__,
                    'result_size': len(str(result)) if result else 0
                })
            
            self.redis_client.hset(task_key, mapping=updates)
            
            logger.info(f"Recorded task completion: {task_id} - {status} (duration: {duration:.2f}s)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to record task completion: {e}")
            return False
    
    def get_daily_tasks(self, date: str = None) -> List[Dict[str, Any]]:
        """Get all tasks for a specific day."""
        if not self.redis_client:
            return []
            
        try:
            if not date:
                date = datetime.now().strftime('%Y-%m-%d')
            
            daily_key = f"tasks:daily:{date}"
            task_ids = self.redis_client.smembers(daily_key)
            
            tasks = []
            for task_id in task_ids:
                task_data = self.get_task_details(task_id.decode('utf-8'))
                if task_data:
                    tasks.append(task_data)
            
            # Sort by start time
            tasks.sort(key=lambda x: x.get('start_time', 0), reverse=True)
            
            return tasks
            
        except Exception as e:
            logger.error(f"Failed to get daily tasks: {e}")
            return []
    
    def get_task_details(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific task."""
        if not self.redis_client:
            return None
            
        try:
            task_key = f"task:{task_id}"
            task_data = self.redis_client.hgetall(task_key)
            
            if not task_data:
                return None
            
            # Convert data back to proper types
            result = {}
            for key, value in task_data.items():
                key = key.decode('utf-8') if isinstance(key, bytes) else key
                value = value.decode('utf-8') if isinstance(value, bytes) else value
                
                # Convert empty strings back to None (from our storage format)
                if value == '':
                    value = None
                
                # Parse JSON fields
                if key in ['task_data', 'screenshots', 'page_urls', 'result_summary']:
                    try:
                        result[key] = json.loads(value) if value is not None else None
                    except:
                        result[key] = value
                else:
                    result[key] = value
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to get task details: {e}")
            return None
    
    def get_task_screenshot(self, task_id: str, screenshot_name: str) -> Optional[bytes]:
        """Get screenshot data for a task."""
        if not self.redis_client:
            return None
            
        try:
            screenshot_key = f"screenshot:{task_id}:{screenshot_name}"
            screenshot_data = self.redis_client.get(screenshot_key)
            
            return screenshot_data
            
        except Exception as e:
            logger.error(f"Failed to get screenshot: {e}")
            return None
    
    def cleanup_old_tasks(self, days_to_keep: int = 7) -> int:
        """Clean up old task records and screenshots."""
        if not self.redis_client:
            return 0
            
        try:
            cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
            cleaned_count = 0
            
            # Get all task keys
            task_keys = self.redis_client.keys("task:*")
            
            for task_key in task_keys:
                try:
                    start_time_data = self.redis_client.hget(task_key, 'start_time')
                    if start_time_data:
                        start_time = float(start_time_data.decode('utf-8'))
                        if start_time < cutoff_time:
                            # Delete task record
                            self.redis_client.delete(task_key)
                            
                            # Delete associated screenshots
                            task_id = task_key.decode('utf-8').split(':')[1]
                            screenshot_keys = self.redis_client.keys(f"screenshot:{task_id}:*")
                            if screenshot_keys:
                                self.redis_client.delete(*screenshot_keys)
                            
                            cleaned_count += 1
                            
                except Exception as e:
                    logger.warning(f"Error cleaning task {task_key}: {e}")
                    continue
            
            logger.info(f"Cleaned up {cleaned_count} old task records")
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Failed to cleanup old tasks: {e}")
            return 0

# Global task monitor instance
_task_monitor = None

def get_task_monitor() -> TaskMonitor:
    """Get global task monitor instance."""
    global _task_monitor
    if _task_monitor is None:
        _task_monitor = TaskMonitor()
    return _task_monitor

def record_task_screenshot_if_enabled(task_id: str, driver, page_url: str, screenshot_name: str = '', max_screenshots: int = None):
    """Helper function to record screenshot if monitoring is enabled.
    
    Args:
        task_id: Task identifier
        driver: WebDriver instance  
        page_url: URL of the page being screenshotted
        screenshot_name: Optional custom screenshot name
        max_screenshots: Maximum number of screenshots to keep per task (None = use config default)
    """
    try:
        # Load screenshot config from server_config.json if max_screenshots not specified
        if max_screenshots is None:
            max_screenshots = get_screenshot_config()
        
        monitor = get_task_monitor()
        if monitor and monitor.redis_client:
            return monitor.record_task_screenshot(task_id, driver, page_url, screenshot_name, max_screenshots)
    except Exception as e:
        logger.debug(f"Screenshot recording failed (non-critical): {e}")
    return False

def get_screenshot_config() -> int:
    """Get screenshot configuration from server_config.json or use default."""
    try:
        import os
        import json
        
        config_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server_config.json')
        
        if os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                
            # Get screenshot configuration with default fallback
            screenshot_config = config.get('task_monitor', {}).get('screenshot', {})
            max_screenshots = screenshot_config.get('max_per_task', 1)
            
            logger.debug(f"Loaded screenshot config: max_per_task={max_screenshots}")
            return max_screenshots
        else:
            logger.debug("server_config.json not found, using default screenshot config")
            return 1
            
    except Exception as e:
        logger.warning(f"Failed to load screenshot config: {e}, using default")
        return 1 