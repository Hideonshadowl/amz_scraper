import pika
import json
import os
import ssl
import time
from typing import Dict, Any, Optional, Callable
from utils.logging_utils import get_logger

# Set up module logger
logger = get_logger(__name__)

class RabbitMQConnection:
    """Manages RabbitMQ connection and channel operations."""
    
    def __init__(self, host: str = 'localhost', port: int = 5672, username: str = None, password: str = None, vhost: str = '/', use_ssl: bool = False, ssl_port: int = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.vhost = vhost
        self.use_ssl = use_ssl
        self.ssl_port = ssl_port
        self.connection = None
        self.channel = None
        self._stop_consuming = False  # Flag to stop priority consumption
        
    def connect(self) -> bool:
        """Establish connection to RabbitMQ server."""
        try:
            # Determine the port to use
            connection_port = self.ssl_port if self.use_ssl and self.ssl_port else self.port
            
            if self.username and self.password:
                credentials = pika.PlainCredentials(self.username, self.password)
                
                if self.use_ssl:
                    ssl_context = ssl.create_default_context()
                    ssl_context.check_hostname = False
                    ssl_context.verify_mode = ssl.CERT_NONE
                    
                    parameters = pika.ConnectionParameters(
                        host=self.host,
                        port=connection_port,
                        virtual_host=self.vhost,
                        credentials=credentials,
                        ssl_options=pika.SSLOptions(ssl_context),
                        heartbeat=600,  # 10 minutes
                        blocked_connection_timeout=300,  # 5 minutes
                        socket_timeout=5
                    )
                else:
                    parameters = pika.ConnectionParameters(
                        host=self.host,
                        port=connection_port,
                        virtual_host=self.vhost,
                        credentials=credentials,
                        heartbeat=600,  # 10 minutes
                        blocked_connection_timeout=300,  # 5 minutes
                        socket_timeout=5
                    )
            else:
                if self.use_ssl:
                    ssl_context = ssl.create_default_context()
                    ssl_context.check_hostname = False
                    ssl_context.verify_mode = ssl.CERT_NONE
                    
                    parameters = pika.ConnectionParameters(
                        host=self.host,
                        port=connection_port,
                        virtual_host=self.vhost,
                        ssl_options=pika.SSLOptions(ssl_context),
                        heartbeat=600,  # 10 minutes
                        blocked_connection_timeout=300,  # 5 minutes
                        socket_timeout=5
                    )
                else:
                    parameters = pika.ConnectionParameters(
                        host=self.host,
                        port=connection_port,
                        virtual_host=self.vhost,
                        heartbeat=600,  # 10 minutes
                        blocked_connection_timeout=300,  # 5 minutes
                        socket_timeout=5
                    )
                
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            ssl_info = " (SSL)" if self.use_ssl else ""
            logger.info(f"Successfully connected to RabbitMQ at {self.host}:{connection_port} (vhost: {self.vhost}){ssl_info}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            return False
    
    def declare_queue(self, queue_name: str, durable: bool = True) -> bool:
        """Declare a queue."""
        try:
            if not self.channel:
                logger.error("No active channel. Please connect first.")
                return False
                
            self.channel.queue_declare(queue=queue_name, durable=durable)
            logger.info(f"Queue '{queue_name}' declared successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to declare queue '{queue_name}': {e}")
            return False
    
    def publish_message(self, queue_name: str, message: Dict[str, Any]) -> bool:
        """Publish a message to a queue."""
        try:
            if not self.channel:
                logger.error("No active channel. Please connect first.")
                return False
                
            self.channel.basic_publish(
                exchange='',
                routing_key=queue_name,
                body=json.dumps(message),
                properties=pika.BasicProperties(delivery_mode=2)  # Make message persistent
            )
            logger.info(f"Message published to queue '{queue_name}'")
            return True
            
        except Exception as e:
            logger.error(f"Failed to publish message to queue '{queue_name}': {e}")
            return False
    
    def consume_messages(self, queue_name: str, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Start consuming messages from a queue with robust error handling."""
        max_retries = 5
        retry_delay = 5  # seconds
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                if not self.is_connected():
                    logger.warning("Connection lost, attempting to reconnect...")
                    if not self.connect():
                        raise Exception("Failed to reconnect to RabbitMQ")
                    
                    # Redeclare queue after reconnection
                    self.declare_queue(queue_name)
                
                def wrapper_callback(ch, method, properties, body):
                    """Wrapper callback to handle message parsing and acknowledgment."""
                    try:
                        message = json.loads(body.decode('utf-8'))
                        logger.debug(f"Received message from queue '{queue_name}': {message}")
                        
                        # Process the message
                        callback(message)
                        
                        # -----------------------------
                        # Acknowledge the message safely
                        # -----------------------------
                        try:
                            if getattr(ch, "is_open", False):
                                ch.basic_ack(delivery_tag=method.delivery_tag)
                                logger.info("Message acknowledged")
                            else:
                                # Channel already closed – we cannot ack, message will be re-queued by the broker
                                logger.warning("Channel closed before ack; message left un-acked and may be redelivered")
                        except Exception as ack_error:
                            # Log ack failure but do not raise, to avoid consumer crash
                            logger.error(f"Failed to send basic_ack: {ack_error}")
                            # Do not raise further – next loop iteration will reconnect
                        
                    except Exception as e:
                        logger.error(f"Error processing message: {e}", exc_info=True)
                        # Attempt to nack (without requeue) only if channel is still open
                        try:
                            if getattr(ch, "is_open", False):
                                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                            else:
                                logger.warning("Channel closed, cannot nack message after error")
                        except Exception as nack_error:
                            logger.error(f"Error sending nack: {nack_error}")
                
                # Configure QoS and start consuming
                self.channel.basic_qos(prefetch_count=1)  # Process one message at a time
                self.channel.basic_consume(
                    queue=queue_name,
                    on_message_callback=wrapper_callback
                )
                
                logger.info(f"Starting to consume messages from queue '{queue_name}'")
                self.channel.start_consuming()
                
                # If we reach here, consumption was stopped normally
                break
                
            except KeyboardInterrupt:
                logger.info("Message consumption interrupted by user")
                break
                
            except Exception as e:
                retry_count += 1
                logger.error(f"Error consuming messages from queue '{queue_name}' (attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count < max_retries:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                else:
                    logger.error(f"Max retries exceeded for queue '{queue_name}'. Stopping consumption.")
                    break
    
    def consume_multiple_queues_with_priority(self, queue_configs: list, callback: Callable[[Dict[str, Any], str], None]) -> None:
        """
        Start consuming messages from multiple queues with true priority handling.
        Higher priority queues are checked first using basic_get polling.
        
        Args:
            queue_configs: List of dicts with 'name' and 'priority' keys, sorted by priority (highest first)
            callback: Callback function that receives (message, queue_name)
        """
        max_retries = 10  # Increased from 5 to 10
        retry_delay = 3  # Reduced initial delay from 5 to 3 seconds
        retry_count = 0
        poll_interval = 0.1  # 100ms polling interval
        
        while retry_count < max_retries:
            try:
                if not self.is_connected():
                    logger.warning("Connection lost, attempting to reconnect...")
                    if not self.connect():
                        raise Exception("Failed to reconnect to RabbitMQ")
                    
                    # Redeclare all queues after reconnection
                    for queue_config in queue_configs:
                        self.declare_queue(queue_config['name'])
                
                logger.info(f"Starting priority-based message consumption from {len(queue_configs)} queues")
                
                # Reset stop flag
                self._stop_consuming = False
                
                # Track performance metrics
                last_health_check = time.time()
                health_check_interval = 300  # 5 minutes
                messages_processed = 0
                
                # Main priority polling loop
                while not self._stop_consuming:
                    message_processed = False
                    
                    # Periodic health check
                    current_time = time.time()
                    if current_time - last_health_check > health_check_interval:
                        logger.info(f"RabbitMQ worker health check - Processed {messages_processed} messages in last {health_check_interval/60:.1f} minutes")
                        messages_processed = 0
                        last_health_check = current_time
                    
                    # Check connection health before processing queues
                    if not self.is_connected():
                        logger.warning("Connection lost during processing, breaking out of queue processing loop")
                        break
                    
                    # Check queues in priority order (highest priority first)
                    for queue_config in queue_configs:
                        queue_name = queue_config['name']
                        priority = queue_config['priority']
                        
                        try:
                            # Double-check channel is available before basic_get
                            if not self.channel:
                                logger.warning(f"Channel is None when trying to poll queue '{queue_name}', breaking out of queue loop")
                                break
                            
                            # Use basic_get to poll for messages without blocking
                            method_frame, header_frame, body = self.channel.basic_get(queue=queue_name, auto_ack=False)
                            
                            if method_frame:
                                # Message found in this queue
                                try:
                                    message = json.loads(body.decode('utf-8'))
                                    logger.debug(f"Received priority message from queue '{queue_name}' (priority: {priority}): {message}")
                                    
                                    # Process the message with queue name
                                    callback(message, queue_name)
                                    
                                    # Acknowledge the message
                                    self.channel.basic_ack(delivery_tag=method_frame.delivery_tag)
                                    logger.info(f"Priority message from '{queue_name}' processed and acknowledged")
                                    
                                    message_processed = True
                                    messages_processed += 1
                                    break  # Break to restart priority checking from highest priority queue
                                    
                                except Exception as e:
                                    logger.error(f"Error processing priority message from '{queue_name}': {e}", exc_info=True)
                                    # Nack the message without requeue
                                    try:
                                        self.channel.basic_nack(delivery_tag=method_frame.delivery_tag, requeue=False)
                                    except Exception as nack_error:
                                        logger.error(f"Error sending nack for '{queue_name}': {nack_error}")
                                    
                                    message_processed = True
                                    break  # Break to restart priority checking
                            
                        except Exception as e:
                            logger.error(f"Error polling queue '{queue_name}': {e}")
                            # Check if it's a connection issue
                            error_str = str(e).lower()
                            if ("connection" in error_str or 
                                "channel" in error_str or 
                                "nonetype" in error_str or 
                                "socket" in error_str or
                                "broken pipe" in error_str):
                                logger.warning(f"Connection issue detected for queue '{queue_name}': {e}. Will attempt reconnection in next cycle")
                                # Force reconnection in next cycle
                                self.connection = None
                                self.channel = None
                                break
                            # Continue to next queue for other errors
                            continue
                    
                    # If no message was processed in this cycle, sleep briefly to avoid busy waiting
                    if not message_processed:
                        time.sleep(poll_interval)
                
            except KeyboardInterrupt:
                logger.info("Priority-based message consumption interrupted by user")
                break
                
            except Exception as e:
                retry_count += 1
                logger.error(f"Error in priority message consumption (attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count < max_retries:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60)  # Exponential backoff, max 60 seconds
                    
                    # Try to close the current connection before retrying
                    try:
                        if self.connection and not self.connection.is_closed:
                            self.connection.close()
                    except:
                        pass
                    self.connection = None
                    self.channel = None
                else:
                    logger.error(f"Max retries ({max_retries}) exceeded. Stopping consumption.")
                    # Instead of breaking completely, wait longer and try one final restart
                    logger.info("Attempting final recovery after extended wait...")
                    time.sleep(30)  # Wait 30 seconds
                    retry_count = 0  # Reset retry count for final attempt
                    retry_delay = 3  # Reset delay
                    continue
    
    def stop_consuming(self) -> None:
        """Stop consuming messages."""
        try:
            self._stop_consuming = True
            if self.channel:
                self.channel.stop_consuming()
                logger.info("Stopped consuming messages")
        except Exception as e:
            logger.error(f"Error stopping message consumption: {e}")
    
    def is_connected(self) -> bool:
        """Check if the connection is still active."""
        try:
            # Check if connection object exists and is not closed
            if not self.connection or self.connection.is_closed:
                return False
            
            # Check if channel object exists and is not closed
            if not self.channel or self.channel.is_closed:
                return False
            
            # Additional health check - try to send a heartbeat
            try:
                # This will raise an exception if connection is dead
                self.connection.process_data_events(time_limit=0)
                return True
            except Exception as heartbeat_error:
                logger.debug(f"Heartbeat check failed: {heartbeat_error}")
                return False
                
        except Exception as e:
            logger.debug(f"Connection check failed: {e}")
            return False
    
    def close(self) -> None:
        """Close the connection."""
        try:
            if self.connection and not self.connection.is_closed:
                self.connection.close()
                logger.info("RabbitMQ connection closed")
        except Exception as e:
            logger.error(f"Error closing RabbitMQ connection: {e}")

def get_rabbitmq_config() -> Dict[str, Any]:
    """Get RabbitMQ configuration from server_config.json file."""
    config_file_path = 'server_config.json'
    
    # Default configuration
    default_config = {
        'host': 'localhost',
        'port': 5672,
        'username': None,
        'password': None,
        'vhost': '/',
        'queue_name': 'data_scraping_queue',
        'use_ssl': False,
        'ssl_port': 5671
    }
    
    try:
        if os.path.exists(config_file_path):
            with open(config_file_path, 'r', encoding='utf-8') as f:
                server_config = json.load(f)
                
            # Get RabbitMQ config from file, with fallback to defaults
            rabbitmq_config = server_config.get('rabbitmq', {})
            
            # Merge with defaults, giving priority to file config
            config = default_config.copy()
            config.update(rabbitmq_config)
            
            logger.info(f"Loaded RabbitMQ configuration from {config_file_path}")
            return config
        else:
            logger.warning(f"Config file {config_file_path} not found. Using default RabbitMQ configuration.")
            return default_config
            
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing {config_file_path}: {e}. Using default RabbitMQ configuration.")
        return default_config
    except Exception as e:
        logger.error(f"Error reading {config_file_path}: {e}. Using default RabbitMQ configuration.")
        return default_config

def create_rabbitmq_connection() -> Optional[RabbitMQConnection]:
    """Create and return a configured RabbitMQ connection."""
    config = get_rabbitmq_config()
    
    try:
        connection = RabbitMQConnection(
            host=config['host'],
            port=config['port'],
            username=config['username'],
            password=config['password'],
            vhost=config['vhost'],
            use_ssl=config.get('use_ssl', False),
            ssl_port=config.get('ssl_port', 5671)
        )
        
        if connection.connect():
            return connection
        else:
            return None
            
    except Exception as e:
        logger.error(f"Failed to create RabbitMQ connection: {e}")
        return None 