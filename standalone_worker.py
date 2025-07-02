#!/usr/bin/env python3
"""
Standalone RabbitMQ Worker for distributed deployment.
This script can be deployed on multiple machines to process scraping tasks.

Usage:
    python standalone_worker.py [--config CONFIG_FILE]
"""

import os
import sys
import argparse
import signal
import time
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, str(Path(__file__).parent))

# Import worker components
from workers.rabbitmq_task_worker import RabbitMQTaskWorker
from utils.logging_utils import get_logger

# Set up module logger
logger = get_logger(__name__)

class StandaloneWorker:
    """Standalone worker that can be deployed on remote machines."""
    
    def __init__(self, config_file: str = 'server_config.json'):
        self.config_file = config_file
        self.worker = None
        self.is_running = False
        
        # Set up signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}, shutting down...")
        self.stop()
    
    def start(self):
        """Start the standalone worker."""
        try:
            logger.info("=" * 60)
            logger.info("Starting Standalone RabbitMQ Worker")
            logger.info("=" * 60)
            
            # Check if config file exists
            if not os.path.exists(self.config_file):
                logger.error(f"Configuration file not found: {self.config_file}")
                logger.info("Please ensure server_config.json exists and contains RabbitMQ configuration.")
                return False
            
            # Create and start worker
            self.worker = RabbitMQTaskWorker()
            
            logger.info("Worker configuration:")
            logger.info(f"  - Worker ID: {self.worker.worker_info['worker_id']}")
            logger.info(f"  - Hostname: {self.worker.worker_info['hostname']}")
            logger.info(f"  - IP Address: {self.worker.worker_info['ip_address']}")
            
            # Get queue names from queue_configs
            queue_names = [q['name'] for q in self.worker.queue_configs]
            logger.info(f"  - Queues: {', '.join(queue_names)}")
            
            logger.info(f"  - Master Server: {self.worker.heartbeat_config['master_server_url']}")
            logger.info(f"  - Heartbeat Interval: {self.worker.heartbeat_config['heartbeat_interval']}s")
            
            self.is_running = True
            
            # Start the worker (this will block)
            logger.info("Starting worker... (Press Ctrl+C to stop)")
            success = self.worker.start()
            
            if not success:
                logger.error("Failed to start worker")
                return False
            
            return True
            
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
            self.stop()
            return True
        except Exception as e:
            logger.error(f"Error starting standalone worker: {e}", exc_info=True)
            return False
    
    def stop(self):
        """Stop the standalone worker."""
        if self.is_running and self.worker:
            logger.info("Stopping standalone worker...")
            self.worker.stop()
            self.is_running = False
            logger.info("Standalone worker stopped")

def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Standalone RabbitMQ Worker for distributed deployment"
    )
    parser.add_argument(
        '--config', 
        default='server_config.json',
        help='Path to configuration file (default: server_config.json)'
    )
    parser.add_argument(
        '--version', 
        action='version', 
        version='Standalone Worker 1.0.0'
    )
    
    args = parser.parse_args()
    
    # Create and start worker
    worker = StandaloneWorker(config_file=args.config)
    
    try:
        success = worker.start()
        if success:
            logger.info("Worker finished successfully")
            sys.exit(0)
        else:
            logger.error("Worker failed to start")
            sys.exit(1)
    except Exception as e:
        logger.error(f"Unhandled error: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main() 