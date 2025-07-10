import os
import time
import requests
import json

from utils.task_queue import TaskQueue
from utils.local_task_queue import LocalTaskQueue
from service.review_analysis.scrape_reviews_service import scrape, scrape_asins
from utils.logging_utils import get_logger
from utils.rabbitmq_utils import create_rabbitmq_connection, get_rabbitmq_config
from utils.db_utils import update_reviews_tag_ids

# Set up module logger
logger = get_logger(__name__)

# Initialize both task queues
tasks_queue = TaskQueue()
local_tasks_queue = LocalTaskQueue()

# 尝试读取 server_config.json，如果不存在则 SERVER_ROLES 为空
config = {}
if os.path.exists('server_config.json'):
    with open('server_config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
    logger.info(f"Loaded server configuration from server_config.json")

SERVER_ROLES = config.get('SERVER_ROLES', [])

# 如果没有在配置文件中读取到任何角色，就只打印警告，不再抛出异常
if not SERVER_ROLES:
    logger.warning("No SERVER_ROLES found. This server will not process any tasks.")

# 存储待处理的回调任务
pending_callbacks = {}

def group_asins_by_country(asins):
    """按国家分组ASINs"""
    country_groups = {}
    
    for asin_info in asins:
        if isinstance(asin_info, dict):
            asin = asin_info.get('asin')
            country = asin_info.get('country', 'US')
        else:
            asin = asin_info
            country = 'US'  # 默认美国
        
        if country not in country_groups:
            country_groups[country] = []
        country_groups[country].append(asin)
    
    return country_groups

def scrape_review_summary_local(category, asins, callback_url=None):
    """本地处理review摘要爬取任务"""
    try:
        from service.review_analysis.scrape_reviews_service import scrape_review_page_summary
        
        logger.info(f"Starting local review summary scraping for category {category}, asins: {asins}, country: None")
        
        # 使用分组函数按国家分组处理
        country_groups = group_asins_by_country(asins)
        
        # 分别处理每个国家的ASINs
        all_results = {}
        for country, country_asins in country_groups.items():
            logger.info(f"Processing {len(country_asins)} ASINs for country {country}")
            country_results = scrape_review_page_summary(country_asins, country)
            all_results.update(country_results)
        
        # 如果有回调URL，发送结果
        if callback_url:
            successes = []
            errors = []
            
            for asin, result in all_results.items():
                # 找到对应的国家
                asin_country = None
                for country, country_asins in country_groups.items():
                    if asin in country_asins:
                        asin_country = country
                        break
                
                if result.get('status') == 'success':
                    success_data = {
                        'asin': asin,
                        'country': asin_country,
                        'overall_rating': result.get('rating_summary', {}).get('overall_rating'),
                        'rating_text': result.get('rating_summary', {}).get('rating_text', ''),
                        'total_ratings': result.get('rating_summary', {}).get('total_ratings'),
                        'first_page_reviews': result.get('first_page_reviews', []),
                        'first_page_review_count': result.get('first_page_review_count', 0)
                    }
                    successes.append(success_data)
                else:
                    error_data = {
                        'asin': asin,
                        'country': asin_country,
                        'error_message': result.get('error_message', 'Unknown error')
                    }
                    errors.append(error_data)
            
            # 构建回调数据
            callback_data = {
                'status': 'success' if successes else 'error',
                'successful_scrapes': len(successes),
                'failed_scrapes': len(errors),
                'successes': successes,
                'errors': errors
            }
            
            # 发送回调
            try:
                import requests
                response = requests.post(callback_url, json=callback_data, timeout=30)
                logger.info(f"Sent callback to {callback_url}, status: {response.status_code}")
            except Exception as e:
                logger.error(f"Failed to send callback to {callback_url}: {e}")
        
        logger.info(f"Completed local review summary scraping, processed {len(all_results)} ASINs")
        return True
        
    except Exception as e:
        logger.error(f"Error in local review summary scraping: {e}", exc_info=True)
        return False

def send_scraping_task_to_rabbitmq(task_type, task_id, tag_id, asins, country=None, high_priority=True):
    """将爬取任务发送到 RabbitMQ 队列"""
    try:
        # 在发送爬取任务之前，确保数据库中已存在的同一 ASIN 的 reviews 的 tag_id 更新到最新
        try:
            update_reviews_tag_ids(tag_id, asins)
        except Exception as e:
            logger.error(f"Failed to update tag_id for existing reviews before sending scraping task: {e}")

        rabbitmq_config = get_rabbitmq_config()
        connection = create_rabbitmq_connection()
        
        if not connection:
            logger.error("Failed to create RabbitMQ connection for scraping task")
            return False
            
        # 构建回调 URL
        callback_url = f"http://localhost:5001/api/scraping/callback"
        
        # 根据任务类型构建消息
        if task_type == 'LISTING_SCRAPE_SERVER':
            # 构建 batch_scrape_asins 消息格式
            data = {}
            for asin in asins:
                data[asin] = country or 'US'
            
            message = {
                "argsrepr": ["batch_scrape_asins"],
                "data": data,
                "callback_url": callback_url,
                "task_metadata": {
                    "task_id": task_id,
                    "task_type": task_type,
                    "category": tag_id,
                    "asins": asins,
                    "country": country
                }
            }
        elif task_type == 'SCRAPE_SERVER':
            # 构建 scrape_asin_info 消息格式（第一步）
            data = {}
            for asin in asins:
                data[asin] = country or 'US'
                
            message = {
                "argsrepr": ["scrape_asin_info"],
                "data": data,
                "callback_url": callback_url,
                "task_metadata": {
                    "task_id": task_id,
                    "task_type": task_type,
                    "category": tag_id,
                    "asins": asins,
                    "country": country,
                    "step": "asin_info"  # 标记当前步骤
                }
            }

        else:
            logger.error(f"Unknown scraping task type: {task_type}")
            connection.close()
            return False
            
        # 选择队列：review_task_worker 的任务使用高优先级队列
        if high_priority and 'high_priority_queue_name' in rabbitmq_config:
            queue_name = rabbitmq_config['high_priority_queue_name']
            logger.info(f"Sending task {task_id} to high priority queue: {queue_name}")
        else:
            queue_name = rabbitmq_config['queue_name']
            logger.info(f"Sending task {task_id} to normal priority queue: {queue_name}")
            
        # 发送消息到 RabbitMQ
        success = connection.publish_message(queue_name, message)
        
        if success:
            # 记录待处理的回调任务
            callback_key = f"{task_id}_{task_type}"
            step = message.get("task_metadata", {}).get("step", "single")
            pending_callbacks[callback_key] = {
                'task_id': task_id,
                'task_type': task_type,
                'category': tag_id,
                'asins': asins,
                'country': country,
                'current_step': step,
                'timestamp': time.time()
            }
            step_info = f" (step: {step})" if step != "single" else ""
            logger.info(f"Successfully sent {task_type} task {task_id} to RabbitMQ{step_info}")
        else:
            logger.error(f"Failed to send {task_type} task {task_id} to RabbitMQ")
            
        connection.close()
        return success
        
    except Exception as e:
        logger.error(f"Error sending scraping task to RabbitMQ: {e}", exc_info=True)
        return False

def send_reviews_scraping_task(task_id, category, asins, country=None, high_priority=True):
    """发送 reviews 爬取任务到 RabbitMQ（SCRAPE_SERVER 的第二步）"""
    try:
        rabbitmq_config = get_rabbitmq_config()
        connection = create_rabbitmq_connection()
        
        if not connection:
            logger.error("Failed to create RabbitMQ connection for reviews scraping task")
            return False
            
        # 构建回调 URL
        callback_url = f"http://localhost:5001/api/scraping/callback"
        
        # 构建 scrape_asin_reviews 消息格式
        data = {}
        for asin in asins:
            data[asin] = country or 'US'
            
        message = {
            "argsrepr": ["scrape_asin_reviews"],
            "data": data,
            "callback_url": callback_url,
            "task_metadata": {
                "task_id": task_id,
                "task_type": "SCRAPE_SERVER",
                "category": category,
                "asins": asins,
                "country": country,
                "step": "reviews"  # 标记当前步骤
            }
        }
        
        # 选择队列：review_task_worker 的任务使用高优先级队列
        if high_priority and 'high_priority_queue_name' in rabbitmq_config:
            queue_name = rabbitmq_config['high_priority_queue_name']
            logger.info(f"Sending reviews task {task_id} to high priority queue: {queue_name}")
        else:
            queue_name = rabbitmq_config['queue_name']
            logger.info(f"Sending reviews task {task_id} to normal priority queue: {queue_name}")
            
        # 发送消息到 RabbitMQ
        success = connection.publish_message(queue_name, message)
        
        if success:
            # 更新待处理回调任务的步骤
            callback_key = f"{task_id}_SCRAPE_SERVER"
            if callback_key in pending_callbacks:
                pending_callbacks[callback_key]['current_step'] = 'reviews'
                pending_callbacks[callback_key]['timestamp'] = time.time()
            logger.info(f"Successfully sent SCRAPE_SERVER reviews task {task_id} to RabbitMQ")
        else:
            logger.error(f"Failed to send SCRAPE_SERVER reviews task {task_id} to RabbitMQ")
            
        connection.close()
        return success
        
    except Exception as e:
        logger.error(f"Error sending reviews scraping task to RabbitMQ: {e}", exc_info=True)
        return False

def handle_scraping_callback(callback_data):
    """处理从 RabbitMQ 爬取任务返回的回调"""
    try:
        logger.info(f"Processing scraping callback: {callback_data}")
        
        # 提取回调元数据 - 优先使用直接传递的 task_metadata
        task_metadata = callback_data.get('task_metadata', {})
        
        # 如果有直接的 task_metadata，直接使用
        if task_metadata:
            logger.info(f"Using direct task_metadata from callback: {task_metadata}")
        else:
            # 如果没有直接的 task_metadata，尝试从其他字段重构
            # 从 original_request_task_id 获取任务信息
            task_id = callback_data.get('original_request_task_id')
            if task_id:
                # 查找待处理的回调记录
                matching_callback = None
                for callback_key, callback_info in pending_callbacks.items():
                    if callback_info['task_id'] == str(task_id):
                        matching_callback = callback_info
                        break
                
                if matching_callback:
                    task_metadata = {
                        'task_id': matching_callback['task_id'],
                        'task_type': matching_callback['task_type'],
                        'category': matching_callback['category'],
                        'asins': matching_callback['asins'],
                        'country': matching_callback['country'],
                        'step': matching_callback['current_step']
                    }
                    logger.info(f"Reconstructed task metadata from pending callbacks for task {task_id}")
                else:
                    logger.error(f"No pending callback found for task_id {task_id}. Cannot determine correct category/tag_id.")
                    logger.error(f"Available pending callbacks: {list(pending_callbacks.keys())}")
                    return False
            else:
                logger.error("No original_request_task_id found in callback data")
                return False
        
        task_id = task_metadata.get('task_id')
        task_type = task_metadata.get('task_type')
        category = task_metadata.get('category')
        asins = task_metadata.get('asins', [])
        country = task_metadata.get('country')
        step = task_metadata.get('step', 'single')
        
        if not all([task_id, task_type]):
            logger.error("Missing required task metadata in callback")
            return False
            
        # 验证 category 是否为有效的整数 tag_id
        if category is None:
            logger.error(f"Category/tag_id is None for task {task_id}")
            return False
            
        logger.info(f"Processing callback for task {task_id}, type: {task_type}, category: {category} (type: {type(category)}), step: {step}")
            
        # 检查回调状态 - 支持不同的状态字段
        callback_status = callback_data.get('status', 'unknown')
        if callback_status not in ['success', 'completed']:
            error_msg = callback_data.get('error_message', callback_data.get('error', 'Unknown error'))
            logger.error(f"Scraping task {task_id} (step: {step}) failed: {error_msg}")
            # 标记任务失败
            if task_type == 'LISTING_SCRAPE_SERVER':
                local_tasks_queue.fail_task(task_id)
            else:
                tasks_queue.fail_task(task_id)
            # 清理待处理的回调记录
            callback_key = f"{task_id}_{task_type}"
            if callback_key in pending_callbacks:
                del pending_callbacks[callback_key]
            return False
            
        # 根据任务类型和步骤更新状态到下一阶段
        if task_type == 'LISTING_SCRAPE_SERVER':
            # 移除待处理的回调记录
            callback_key = f"{task_id}_{task_type}"
            if callback_key in pending_callbacks:
                del pending_callbacks[callback_key]
                
            logger.info(f"Updating local task {task_id} status to local_task_completed")
            local_tasks_queue.complete_task(task_id, 'local_task_completed')
            
            # 发送结果到完成回调
            task = local_tasks_queue.get_task_by_id(task_id)
            if task and task.get('complete_task_link'):
                try:
                    result_data = callback_data.get('result', callback_data)
                    response = requests.post(task['complete_task_link'], json={
                        "status": "success",
                        "category": category,
                        "asins": asins,
                        "country": country,
                        "result": result_data
                    })
                    logger.debug(f"Callback response: {response.status_code}")
                except Exception as e:
                    logger.error(f"Error calling callback URL with results: {e}", exc_info=True)
                    

        elif task_type == 'SCRAPE_SERVER':
            if step == 'asin_info':
                # 第一步完成：scrape_asin_info 完成，现在开始 scrape_reviews
                logger.info(f"SCRAPE_SERVER task {task_id}: asin_info step completed, starting reviews step")
                
                # 发送 reviews 爬取任务（使用高优先级）
                reviews_success = send_reviews_scraping_task(task_id, category, asins, country, high_priority=True)
                
                if not reviews_success:
                    logger.error(f"Failed to send reviews scraping task for {task_id}")
                    tasks_queue.fail_task(task_id)
                    # 清理待处理回调记录
                    callback_key = f"{task_id}_{task_type}"
                    if callback_key in pending_callbacks:
                        del pending_callbacks[callback_key]
                    return False
                    
                logger.info(f"Successfully initiated reviews scraping for task {task_id}")
                
            elif step == 'reviews':
                # 第二步完成：scrape_reviews 完成，任务彻底完成
                logger.info(f"SCRAPE_SERVER task {task_id}: reviews step completed, task finished")
                
                # 移除待处理的回调记录
                callback_key = f"{task_id}_{task_type}"
                if callback_key in pending_callbacks:
                    del pending_callbacks[callback_key]
                    
                # 更新任务状态为最终完成状态
                tasks_queue.complete_task(task_id, 'asin_info_scraped')
                
            else:
                logger.warning(f"Unknown step '{step}' for SCRAPE_SERVER task {task_id}")
            
        logger.info(f"Successfully processed callback for task {task_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error handling scraping callback: {e}", exc_info=True)
        return False

# 定义角色与状态流程映射关系
role_mapping = {
     'LISTING_SCRAPE_SERVER': {
        'source_status': 'listing_scrape_pending',
        'next_status': 'scraping_in_progress',
        'process_task': lambda category, asins, country=None, task_id=None: send_scraping_task_to_rabbitmq(
            'LISTING_SCRAPE_SERVER', task_id, category, asins, country, high_priority=True
        )
    },
    'SCRAPE_SERVER': {
        'source_status': 'pending',
        'next_status': 'scraping_in_progress',
        'process_task': lambda category, asins, country=None, task_id=None: send_scraping_task_to_rabbitmq(
            'SCRAPE_SERVER', task_id, category, asins, country, high_priority=True
        )
    },
    'REVIEW_SUMMARY_SERVER': {
        'source_status': 'review_summary_pending',
        'next_status': 'review_summary_completed',
        'process_task': lambda category, asins, country=None: scrape_review_summary_local(
            category, asins, country
        )
    },

}


def task_worker():
    logger.info("Task worker started")
    while True:
        task_found = False

        # 如果没有角色，直接等待下次循环，啥也不做
        if not SERVER_ROLES:
            logger.debug("No server roles configured, waiting...")
            time.sleep(5)
            continue

        # 遍历该服务器拥有的所有角色
        for role in SERVER_ROLES:
            if role not in role_mapping:
                logger.warning(f"Unknown role {role} in configuration.")
                continue

            source_status = role_mapping[role]['source_status']
            next_status = role_mapping[role]['next_status']
            process_task = role_mapping[role]['process_task']

            # First try to get a task from the primary database queue
            task = tasks_queue.get_next_task_by_status(source_status, next_status)
            task_source = "database"
            
            # If no task found in primary queue, try the local file queue
            if not task:
                logger.debug(f"No tasks found in database queue for role {role}, trying local queue")
                task = local_tasks_queue.get_next_task_by_status(source_status, next_status)
                task_source = "local"
                
            if task:
                task_found = True
                task_id = task["id"]
                logger.info(f"Processing {task_source} task {task_id} with role {role}")

                category = task["tag_id"]
                # Handle both string and list formats for ASINs
                if isinstance(task["asins"], str):
                    try:
                        task["asins"] = json.loads(task["asins"])
                    except json.JSONDecodeError:
                        # If not valid JSON, treat as a single ASIN string
                        task["asins"] = [task["asins"]]
                asins = task["asins"]
                complete_task_link = task["complete_task_link"]
                
                # Extract country from task data if available
                country = task.get("country", None)
                logger.info(f"Task details: category={category}, asins={asins}, country={country}")
                
                try:
                    # 执行该角色对应的处理逻辑，传入country参数和task_id
                    logger.info(f"Executing task processing for role {role}")
                    
                    # 对于爬取任务，传递 task_id 参数
                    if role in ['LISTING_SCRAPE_SERVER', 'SCRAPE_SERVER']:
                        process_result = process_task(category, asins, country, task_id)
                    else:
                        process_result = process_task(category, asins, country)

                    # 对于爬取任务，如果成功发送到 RabbitMQ，更新状态为 scraping_in_progress
                    # 对于其他任务，继续原有逻辑
                    if role in ['LISTING_SCRAPE_SERVER', 'SCRAPE_SERVER']:
                        if process_result:  # 成功发送到 RabbitMQ
                            logger.info(f"Updating {task_source} task {task_id} status to {next_status} (RabbitMQ sent)")
                            if task_source == "database":
                                tasks_queue.complete_task(task_id, next_status)
                            else:  # task_source == "local"
                                local_tasks_queue.complete_task(task_id, next_status)
                            # 注意：实际的任务完成状态将通过回调更新
                        else:
                            logger.error(f"Failed to send {role} task {task_id} to RabbitMQ")
                            # 标记任务失败
                            if task_source == "database":
                                tasks_queue.fail_task(task_id)
                            else:  # task_source == "local"
                                local_tasks_queue.fail_task(task_id)
                            continue
                    else:
                        # 更新任务状态为下一个阶段（非爬取任务的原有逻辑）
                        logger.info(f"Updating {task_source} task {task_id} status to {next_status}")
                        
                        # Update task in the appropriate queue
                        if task_source == "database":
                            tasks_queue.complete_task(task_id, next_status)
                        else:  # task_source == "local"
                            local_tasks_queue.complete_task(task_id, next_status)

                        # For local_task_completed status, send the process_result to the callback URL
                        if next_status == 'local_task_completed':
                            logger.info(f"Local task {task_id} completed, sending results to callback URL")
                            try:
                                # Convert process_result to a serializable format if needed
                                if isinstance(process_result, str):
                                    try:
                                        # Try to parse as JSON if it's a JSON string
                                        result_data = json.loads(process_result)
                                    except json.JSONDecodeError:
                                        # If not valid JSON, use as is
                                        result_data = process_result
                                else:
                                    # Use the result directly
                                    result_data = process_result
                                    
                                response = requests.post(complete_task_link, json={
                                    "status": "success",
                                    "category": category,
                                    "asins": asins,
                                    "country": country,
                                    "result": result_data
                                })
                                logger.debug(f"Callback response: {response.status_code}")
                            except Exception as e:
                                logger.error(f"Error calling callback URL with results: {e}", exc_info=True)
                        
                        # For asin_report_completed status, call the callback URL with standard response
                        elif next_status == 'asin_report_completed':
                            logger.info(f"Task {task_id} completed, calling callback URL")
                            try:
                                response = requests.post(complete_task_link, json={
                                    "status": "success",
                                    "category": category,
                                    "asins": asins,
                                    "country": country  
                                })
                                logger.debug(f"Callback response: {response.status_code}")
                            except Exception as e:
                                logger.error(f"Error calling callback URL: {e}", exc_info=True)
                    

                except Exception as e:
                    logger.error(f"Error processing task {task_id}: {e}", exc_info=True)
                    # Mark task as failed in the appropriate queue
                    if task_source == "database":
                        tasks_queue.fail_task(task_id)
                    else:  # task_source == "local"
                        local_tasks_queue.fail_task(task_id)

                # 处理完一个任务后，跳出当前轮询，下次循环再获取下一个任务
                logger.debug("Task processing complete, breaking current loop")
                break

        # 如果该轮循环没有找到任何角色可处理的任务，则等待5秒
        if not task_found:
            logger.debug("No tasks found in any queue for any role, waiting 5 seconds")
            time.sleep(5)


if __name__ == '__main__':
    logger.info("Starting task worker from main")
    try:
        task_worker()
    except Exception as e:
        logger.error(f"Unhandled exception in task worker: {e}", exc_info=True)
