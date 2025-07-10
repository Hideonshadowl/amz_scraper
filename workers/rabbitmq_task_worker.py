import json
import requests
import time
import threading
import socket
import uuid
import os
from typing import Dict, Any, Optional
from utils.logging_utils import get_logger
from utils.rabbitmq_utils import create_rabbitmq_connection, get_rabbitmq_config
from service.task_registry import execute_task, get_available_task_types
from utils.task_monitor import get_task_monitor

# Set up module logger
logger = get_logger(__name__)

def get_heartbeat_config() -> Dict[str, Any]:
    """Get worker heartbeat configuration from server_config.json file."""
    config_file_path = 'server_config.json'
    
    # Default configuration
    default_config = {
        'master_server_url': 'http://localhost:5001',
        'heartbeat_interval': 60,  # seconds
        'worker_timeout': 180  # seconds
    }
    
    try:
        if os.path.exists(config_file_path):
            with open(config_file_path, 'r', encoding='utf-8') as f:
                server_config = json.load(f)
                
            # Get heartbeat config from file, with fallback to defaults
            heartbeat_config = server_config.get('worker_heartbeat', {})
            
            # Merge with defaults, giving priority to file config
            config = default_config.copy()
            config.update(heartbeat_config)
            
            logger.info(f"Loaded worker heartbeat configuration from {config_file_path}")
            return config
        else:
            logger.warning(f"Config file {config_file_path} not found. Using default heartbeat configuration.")
            return default_config
            
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing {config_file_path}: {e}. Using default heartbeat configuration.")
        return default_config
    except Exception as e:
        logger.error(f"Error reading {config_file_path}: {e}. Using default heartbeat configuration.")
        return default_config

def get_worker_info() -> Dict[str, Any]:
    """Get worker identification information."""
    try:
        hostname = socket.gethostname()
        ip_address = socket.gethostbyname(hostname)
    except:
        hostname = "unknown"
        ip_address = "unknown"
    
    # Generate unique worker ID
    worker_id = f"{hostname}_{str(uuid.uuid4())[:8]}"
    
    return {
        'worker_id': worker_id,
        'hostname': hostname,
        'ip_address': ip_address,
        'pid': os.getpid(),
        'start_time': time.time()
    }

class RabbitMQTaskWorker:
    """Worker that processes scraping tasks from RabbitMQ queues with priority handling."""
    
    def __init__(self):
        self.connection = None
        self.is_running = False
        self.config = get_rabbitmq_config()
        
        # Set up queue configurations with priority
        self.queue_configs = []
        
        # High priority queue (if configured)
        if 'high_priority_queue_name' in self.config:
            self.queue_configs.append({
                'name': self.config['high_priority_queue_name'],
                'priority': 1  # Higher priority (lower number = higher priority)
            })
        
        # Normal priority queue
        self.queue_configs.append({
            'name': self.config['queue_name'],
            'priority': 2  # Lower priority
        })
        
        # Heartbeat configuration
        self.heartbeat_config = get_heartbeat_config()
        self.worker_info = get_worker_info()
        self.heartbeat_thread = None
        self.heartbeat_stop_event = threading.Event()
        
        logger.info(f"Worker initialized: {self.worker_info['worker_id']} on {self.worker_info['hostname']}")
        queue_info = [f"{q['name']} (priority: {q['priority']})" for q in self.queue_configs]
        logger.info(f"Configured queues: {queue_info}")
        
    def start(self):
        """Start the RabbitMQ task worker with robust error handling."""
        logger.info("Starting RabbitMQ task worker...")
        
        max_connection_retries = 5  # Increased from 3 to 5
        connection_retry_count = 0
        
        while connection_retry_count < max_connection_retries:
            try:
                # Create RabbitMQ connection
                self.connection = create_rabbitmq_connection()
                if not self.connection:
                    connection_retry_count += 1
                    if connection_retry_count < max_connection_retries:
                        logger.warning(f"Failed to create RabbitMQ connection. Retrying in 10 seconds... (attempt {connection_retry_count}/{max_connection_retries})")
                        time.sleep(10)
                        continue
                    else:
                        logger.error("Failed to create RabbitMQ connection after multiple attempts. Worker will not start.")
                        return False
                
                # Declare all queues
                for queue_config in self.queue_configs:
                    if not self.connection.declare_queue(queue_config['name']):
                        logger.error(f"Failed to declare queue '{queue_config['name']}'. Worker will not start.")
                        return False
                
                self.is_running = True
                queue_names = [q['name'] for q in self.queue_configs]
                logger.info(f"RabbitMQ task worker started, listening to queues: {queue_names}")
                logger.info(f"Available task types: {get_available_task_types()}")
                
                # Start heartbeat thread
                self._start_heartbeat()
                
                # Start consuming messages with priority handling
                self.connection.consume_multiple_queues_with_priority(self.queue_configs, self._process_message_with_queue)
                
                # If we reach here, consumption was stopped normally
                break
                
            except KeyboardInterrupt:
                logger.info("RabbitMQ task worker interrupted by user")
                break
            except Exception as e:
                logger.error(f"Error in RabbitMQ task worker: {e}", exc_info=True)
                connection_retry_count += 1
                
                if connection_retry_count < max_connection_retries:
                    backoff_delay = min(10 + (connection_retry_count * 5), 60)  # Progressive backoff: 10, 15, 20, 25, 30 seconds max
                    logger.info(f"Restarting worker in {backoff_delay} seconds... (attempt {connection_retry_count}/{max_connection_retries})")
                    time.sleep(backoff_delay)
                    
                    # Clean up current connection
                    try:
                        if self.connection:
                            self.connection.close()
                    except:
                        pass
                    self.connection = None
                else:
                    logger.error("Max connection retries exceeded. Entering recovery mode...")
                    # Instead of stopping completely, enter a recovery loop
                    recovery_attempts = 0
                    max_recovery_attempts = 3
                    
                    while recovery_attempts < max_recovery_attempts:
                        recovery_attempts += 1
                        recovery_delay = 60 + (recovery_attempts * 30)  # 90, 120, 150 seconds
                        logger.info(f"Recovery attempt {recovery_attempts}/{max_recovery_attempts} in {recovery_delay} seconds...")
                        time.sleep(recovery_delay)
                        
                        # Reset connection retry count and try again
                        connection_retry_count = 0
                        logger.info("Attempting to restart after recovery period...")
                        break  # Exit the while loop to retry the main connection loop
                    
                    if recovery_attempts >= max_recovery_attempts:
                        logger.error("All recovery attempts failed. Worker stopping.")
                        break
        
        self.stop()
        return True
    
    def stop(self):
        """Stop the RabbitMQ task worker."""
        logger.info("Stopping RabbitMQ task worker...")
        self.is_running = False
        
        # Stop heartbeat thread
        self._stop_heartbeat()
        
        if self.connection:
            try:
                self.connection.stop_consuming()
                self.connection.close()
            except Exception as e:
                logger.error(f"Error stopping RabbitMQ connection: {e}")
        
        logger.info("RabbitMQ task worker stopped")
    
    def _process_message_with_queue(self, message: Dict[str, Any], queue_name: str):
        """Process a single message from a specific queue."""
        task_monitor = get_task_monitor()
        task_id = None
        
        try:
            logger.info(f"Processing message from queue '{queue_name}': {message}")
            
            # Validate message format
            if not self._validate_message(message):
                logger.error(f"Invalid message format from queue '{queue_name}': {message}")
                return
            
            # Extract message components
            task_type = self._extract_task_type(message)
            data = message.get('data', {})
            callback_url = message.get('callback_url') or message.get('callbackUrl', '')
            
            task_metadata = message.get('task_metadata', {})
            
            # 记录 execution_id 用于任务追踪
            execution_id = task_metadata.get('execution_id') if task_metadata else None
            task_id = task_metadata.get('task_id') or execution_id or f"task_{int(time.time())}"
            
            if execution_id:
                logger.info(f"Processing task with execution_id: {execution_id}")
            
            if not task_type:
                logger.error(f"No valid task type found in message from queue '{queue_name}': {message}")
                if task_monitor and task_id:
                    task_monitor.record_task_completion(task_id, 'failed', error_message="No valid task type found in message")
                self._send_error_callback(callback_url, "No valid task type found in message", task_metadata, data, task_type)
                return
            
            # Record task start in monitoring system
            if task_monitor:
                task_monitor.record_task_start(
                    task_id=task_id,
                    task_type=task_type,
                    task_data=data,
                    queue_name=queue_name,
                    execution_id=execution_id or ''
                )
            
            # Log priority information
            is_high_priority = 'high_priority' in queue_name
            priority_info = "HIGH PRIORITY" if is_high_priority else "NORMAL PRIORITY"
            logger.info(f"Executing {priority_info} task: {task_type} with data: {data}")
            
            # Update task progress
            if task_monitor:
                task_monitor.record_task_progress(task_id, 'executing', f"Starting {task_type} task")
            
            # Execute the task
            try:
                # Extract additional parameters from task_metadata for task execution
                kwargs = {}
                if task_metadata:
                    # Map task_metadata fields to kwargs that the task functions expect
                    if 'category' in task_metadata:
                        kwargs['product_category'] = task_metadata['category']
                    if 'country' in task_metadata:
                        kwargs['country'] = task_metadata['country']
                    # Add other relevant metadata fields as needed
                    
                # Pass task_id to task execution for monitoring
                kwargs['task_id'] = task_id
                
                result = execute_task(task_type, data, **kwargs)
                execution_info = f" (execution_id: {execution_id})" if execution_id else ""
                logger.info(f"Task {task_type} completed successfully{execution_info}")
                
                # Record task completion
                if task_monitor:
                    task_monitor.record_task_completion(task_id, 'completed', result)
                
                # Send successful result to callback URL
                if callback_url:
                    self._send_success_callback(callback_url, task_type, data, result, task_metadata)
                else:
                    logger.warning("No callback URL provided, skipping callback")
                    
            except ValueError as e:
                # Unknown task type
                logger.error(f"Unknown task type '{task_type}': {e}")
                if task_monitor:
                    task_monitor.record_task_completion(task_id, 'failed', error_message=f"Unknown task type: {task_type}")
                self._send_error_callback(callback_url, f"Unknown task type: {task_type}", task_metadata, data, task_type)
                
            except Exception as e:
                # Task execution error
                logger.error(f"Error executing task '{task_type}': {e}", exc_info=True)
                if task_monitor:
                    task_monitor.record_task_completion(task_id, 'failed', error_message=str(e))
                self._send_error_callback(callback_url, f"Task execution failed: {str(e)}", task_metadata, data, task_type)
        
        except Exception as e:
            logger.error(f"Error processing message from queue '{queue_name}': {e}", exc_info=True)
            
            # Record error in monitoring system
            if task_monitor and task_id:
                task_monitor.record_task_completion(task_id, 'failed', error_message=f"Message processing failed: {str(e)}")
            
            # Try to send error callback if we can extract callback URL
            try:
                callback_url = message.get('callback_url', '') if isinstance(message, dict) else ''
                task_metadata = message.get('task_metadata', {}) if isinstance(message, dict) else {}
                data = message.get('data', {}) if isinstance(message, dict) else {}
                task_type = self._extract_task_type(message) if isinstance(message, dict) else None
                if callback_url:
                    self._send_error_callback(callback_url, f"Message processing failed: {str(e)}", task_metadata, data, task_type)
            except:
                pass  # Best effort callback
    
    def _process_message(self, message: Dict[str, Any]):
        """Legacy method for backward compatibility. Processes message as normal priority."""
        self._process_message_with_queue(message, "normal_priority_queue")
    
    def _validate_message(self, message: Dict[str, Any]) -> bool:
        """Validate the message format."""
        if not isinstance(message, dict):
            logger.error("Message is not a dictionary")
            return False
        
        # Check for required fields
        required_fields = ['argsrepr', 'data']
        for field in required_fields:
            if field not in message:
                logger.error(f"Missing required field: {field}")
                return False
        
        # Validate argsrepr format
        argsrepr = message.get('argsrepr')
        if not isinstance(argsrepr, list) or len(argsrepr) == 0:
            logger.error("argsrepr must be a non-empty list")
            return False
        
        return True
    
    def _extract_task_type(self, message: Dict[str, Any]) -> Optional[str]:
        """Extract task type from message argsrepr."""
        try:
            argsrepr = message.get('argsrepr', [])
            if isinstance(argsrepr, list) and len(argsrepr) > 0:
                return argsrepr[0]
            return None
        except Exception as e:
            logger.error(f"Error extracting task type: {e}")
            return None
    
    def _build_success_payload(self, result: Any, task_metadata: Dict[str, Any] = None, original_data: Any = None, task_type: str = None) -> Dict[str, Any]:
        """Build a success payload using the structured data returned by task handlers.
        
        All task handlers now return data that matches their respective Pydantic models:
        - Amazon keyword search: ActualScrapingServiceCallbackPayload
        - ASIN tasks: ASINListingCallbackPayload  
        - BSR tasks: BSRCategoryScrapingResult
        
        This method simply adds the metadata identifiers and returns the payload.
        """
        
        # Task handlers return structured data that matches Pydantic models
        # Use the result directly as the base payload
        payload = result.copy() if isinstance(result, dict) else {"result": result}
        
                # Add metadata identifiers from task_metadata
        if task_metadata and isinstance(task_metadata, dict):
            # Job and task IDs mapping (保持与现有系统的兼容性)
            key_mappings = {
                "job_id": "original_request_job_id",
                "jobId": "original_request_job_id", 
                "task_id": "original_request_task_id",
                "taskId": "original_request_task_id",
            }
            for src, dest in key_mappings.items():
                if src in task_metadata:
                    payload[dest] = task_metadata[src]
            
            # 添加 execution_id 支持以进行全过程任务追踪
            if 'execution_id' in task_metadata:
                payload['original_request_execution_id'] = task_metadata['execution_id']
            
            # Include the complete task_metadata in the callback payload
            # This allows the callback handler to access all original metadata
            payload["task_metadata"] = task_metadata.copy()
        
        return payload

    # ------------------------------------------------------------------
    # Callback helpers
    # ------------------------------------------------------------------
    def _send_success_callback(self, callback_url: str, task_type: str, original_data: Any, result: Any, task_metadata: Dict[str, Any] = None):
        """Send successful result to callback URL.

        The payload matches ActualScrapingServiceCallbackPayload structure.
        """
        try:
            payload = self._build_success_payload(result, task_metadata, original_data, task_type)

            response = requests.post(
                callback_url,
                json=payload,
                timeout=30,
                headers={'Content-Type': 'application/json'}
            )
            execution_id = payload.get('original_request_execution_id', 'N/A')
            if response.status_code == 200:
                logger.info(f"Successfully sent callback to {callback_url} (execution_id: {execution_id})")
            else:
                logger.warning(f"Callback returned status {response.status_code}: {response.text} (execution_id: {execution_id})")
        except requests.exceptions.Timeout:
            logger.error(f"Timeout sending callback to {callback_url}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending callback to {callback_url}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error sending callback: {e}")

    def _send_error_callback(self, callback_url: str, error_message: str, task_metadata: Dict[str, Any] = None, original_data: Any = None, task_type: str = None):
        """Send error result to callback URL using the same structure as success callbacks."""
        if not callback_url:
            return
        try:
            payload = {
                "result": [],  # Empty result for error case
                "status": "error",
                "error_message": error_message,
                "timestamp": time.time()
            }
            
            # Add metadata identifiers
            if task_metadata and isinstance(task_metadata, dict):
                key_mappings = {
                    "job_id": "original_request_job_id",
                    "jobId": "original_request_job_id",
                    "task_id": "original_request_task_id",
                    "taskId": "original_request_task_id",
                }
                for src, dest in key_mappings.items():
                    if src in task_metadata:
                        payload[dest] = task_metadata[src]
                
                # 添加 execution_id 支持以进行全过程任务追踪
                if 'execution_id' in task_metadata:
                    payload['original_request_execution_id'] = task_metadata['execution_id']
                
                # Include the complete task_metadata in the error callback payload
                payload["task_metadata"] = task_metadata.copy()
            
            response = requests.post(
                callback_url,
                json=payload,
                timeout=30,
                headers={'Content-Type': 'application/json'}
            )
            execution_id = payload.get('original_request_execution_id', 'N/A')
            if response.status_code == 200:
                logger.info(f"Successfully sent error callback to {callback_url} (execution_id: {execution_id})")
            else:
                logger.warning(f"Error callback returned status {response.status_code}: {response.text} (execution_id: {execution_id})")
        except requests.exceptions.Timeout:
            logger.error(f"Timeout sending error callback to {callback_url}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending error callback to {callback_url}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error sending error callback: {e}")
    
    def _start_heartbeat(self):
        """Start the heartbeat thread."""
        try:
            self.heartbeat_stop_event.clear()
            self.heartbeat_thread = threading.Thread(
                target=self._heartbeat_loop, 
                daemon=True, 
                name=f"HeartbeatThread-{self.worker_info['worker_id']}"
            )
            self.heartbeat_thread.start()
            logger.info(f"Heartbeat thread started for worker {self.worker_info['worker_id']}")
        except Exception as e:
            logger.error(f"Error starting heartbeat thread: {e}")
    
    def _stop_heartbeat(self):
        """Stop the heartbeat thread."""
        try:
            if self.heartbeat_thread and self.heartbeat_thread.is_alive():
                self.heartbeat_stop_event.set()
                self.heartbeat_thread.join(timeout=5)
                logger.info("Heartbeat thread stopped")
        except Exception as e:
            logger.error(f"Error stopping heartbeat thread: {e}")
    
    def _heartbeat_loop(self):
        """Heartbeat loop that runs in a separate thread."""
        master_url = self.heartbeat_config['master_server_url']
        interval = self.heartbeat_config['heartbeat_interval']
        
        # Send initial registration
        self._send_heartbeat(is_registration=True)
        
        while not self.heartbeat_stop_event.is_set():
            try:
                # Wait for the interval or until stop event is set
                if self.heartbeat_stop_event.wait(timeout=interval):
                    break  # Stop event was set
                
                # Send heartbeat
                self._send_heartbeat()
                
            except Exception as e:
                logger.error(f"Error in heartbeat loop: {e}")
                # Continue the loop even if one heartbeat fails
        
        # Send offline notification when stopping
        self._send_heartbeat(is_offline=True)
        logger.info("Heartbeat loop ended")
    
    def _send_heartbeat(self, is_registration=False, is_offline=False):
        """Send heartbeat to master server."""
        try:
            master_url = self.heartbeat_config['master_server_url']
            heartbeat_endpoint = f"{master_url}/api/worker/heartbeat"
            
            # Get queue names from queue_configs
            queue_names = [q['name'] for q in self.queue_configs]
            primary_queue = queue_names[0] if queue_names else 'unknown'
            
            # Prepare heartbeat data
            heartbeat_data = {
                'worker_info': self.worker_info,
                'status': 'offline' if is_offline else 'online',
                'is_registration': is_registration,
                'timestamp': time.time(),
                'queue_name': primary_queue,  # Use primary queue for compatibility
                'queue_names': queue_names,   # Include all queue names
                'available_task_types': get_available_task_types()
            }
            
            response = requests.post(
                heartbeat_endpoint,
                json=heartbeat_data,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 200:
                if is_registration:
                    logger.info(f"Worker {self.worker_info['worker_id']} registered with master server")
                elif is_offline:
                    logger.info(f"Worker {self.worker_info['worker_id']} sent offline notification")
                else:
                    logger.debug(f"Heartbeat sent successfully to {heartbeat_endpoint}")
            else:
                logger.warning(f"Heartbeat failed: {response.status_code} - {response.text}")
                
        except requests.exceptions.Timeout:
            logger.error(f"Heartbeat timeout to {heartbeat_endpoint}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Heartbeat network error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error sending heartbeat: {e}")

# Global worker instance
_worker_instance = None
_worker_thread = None

def start_rabbitmq_worker():
    """Start the RabbitMQ worker in a separate thread."""
    global _worker_instance, _worker_thread
    
    if _worker_instance and _worker_instance.is_running:
        logger.warning("RabbitMQ worker is already running")
        return True
    
    _worker_instance = RabbitMQTaskWorker()
    
    def worker_thread():
        """Worker thread function."""
        try:
            _worker_instance.start()
        except Exception as e:
            logger.error(f"RabbitMQ worker thread error: {e}", exc_info=True)
    
    _worker_thread = threading.Thread(target=worker_thread, daemon=True, name="RabbitMQWorker")
    _worker_thread.start()
    
    # Wait for worker to start with proper timeout for network connections
    max_wait_time = 10  # Increased to 10 seconds for network connections
    check_interval = 0.5  # Check every 500ms
    waited_time = 0
    
    while waited_time < max_wait_time:
        time.sleep(check_interval)
        waited_time += check_interval
        
        if _worker_instance.is_running:
            logger.info(f"RabbitMQ worker started successfully after {waited_time:.1f} seconds")
            return True
    
    logger.error(f"Failed to start RabbitMQ worker within {max_wait_time} seconds")
    return False

def stop_rabbitmq_worker():
    """Stop the RabbitMQ worker."""
    global _worker_instance, _worker_thread
    
    if _worker_instance:
        _worker_instance.stop()
        _worker_instance = None
    
    if _worker_thread and _worker_thread.is_alive():
        _worker_thread.join(timeout=5)
        _worker_thread = None
    
    logger.info("RabbitMQ worker stopped")

def is_rabbitmq_worker_running() -> bool:
    """Check if the RabbitMQ worker is running."""
    global _worker_instance
    return _worker_instance is not None and _worker_instance.is_running

if __name__ == '__main__':
    """Run the worker directly for testing."""
    logger.info("Starting RabbitMQ task worker from main")
    
    worker = RabbitMQTaskWorker()
    try:
        worker.start()
    except KeyboardInterrupt:
        logger.info("Worker interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
    finally:
        worker.stop()

 