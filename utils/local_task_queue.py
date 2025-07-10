"""
Local file-based task queue implementation.
This queue stores tasks in a local JSON file and provides methods to add, get, and complete tasks.
"""

import os
import json
import time
import uuid
from datetime import datetime
import threading
from utils.logging_utils import get_logger

# Set up module logger
logger = get_logger(__name__)

class LocalTaskQueue:
    """
    A file-based task queue that stores tasks in a local JSON file.
    Provides methods to add, get, and complete tasks similar to the database-based TaskQueue.
    """
    
    def __init__(self, file_path=None):
        """
        Initialize the LocalTaskQueue with the specified file path.
        
        Args:
            file_path (str, optional): Path to the JSON file to store tasks.
                                      If None, defaults to 'local_tasks.json' in the project root.
        """
        self.file_path = file_path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'local_tasks.json')
        self.lock = threading.Lock()
        self._ensure_file_exists()
        logger.info(f"LocalTaskQueue initialized with file: {self.file_path}")
    
    def _ensure_file_exists(self):
        """Ensure the tasks file exists, create it if it doesn't."""
        if not os.path.exists(self.file_path):
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump([], f)
            logger.info(f"Created new local tasks file: {self.file_path}")
    
    def _read_tasks(self):
        """Read all tasks from the file."""
        try:
            with self.lock:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except json.JSONDecodeError:
            logger.error(f"Error decoding JSON from {self.file_path}, returning empty list")
            return []
        except Exception as e:
            logger.error(f"Error reading tasks file: {e}", exc_info=True)
            return []
    
    def _write_tasks(self, tasks):
        """Write tasks to the file."""
        try:
            with self.lock:
                with open(self.file_path, 'w', encoding='utf-8') as f:
                    json.dump(tasks, f, indent=2)
        except Exception as e:
            logger.error(f"Error writing to tasks file: {e}", exc_info=True)
    
    def add_task(self, category, asins, complete_task_link, country=None):
        """
        Add a new task to the queue.
        
        Args:
            category (str): The product category or tag ID
            asins (list): List of ASINs to process
            complete_task_link (str): Callback URL to notify when task is complete
            country (str, optional): Country code for the task
            
        Returns:
            str: The ID of the created task
        """
        tasks = self._read_tasks()
        
        # Generate a unique ID for the task
        task_id = str(uuid.uuid4())
        
        # Create the task object
        task = {
            "id": task_id,
            "tag_id": category,
            "asins": asins if isinstance(asins, list) else [asins],
            "complete_task_link": complete_task_link,
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        # Add country if provided
        if country:
            task["country"] = country
        
        # Add the task to the list
        tasks.append(task)
        self._write_tasks(tasks)
        
        logger.info(f"Added local task {task_id} for category {category}, ASINs: {asins}")
        return task_id
    
    def get_next_task_by_status(self, status, next_status):
        """
        Get the next task with the specified status and update its status.
        
        Args:
            status (str): Current status to look for
            next_status (str): Status to update to
            
        Returns:
            dict: The task if found, None otherwise
        """
        tasks = self._read_tasks()
        
        for task in tasks:
            if task.get("status") == status:
                # Update the task status
                task["status"] = next_status
                task["updated_at"] = datetime.now().isoformat()
                self._write_tasks(tasks)
                
                logger.info(f"Retrieved local task {task['id']} and updated status from {status} to {next_status}")
                return task
        
        return None
    
    def complete_task(self, task_id, next_status):
        """
        Update the status of a task.
        
        Args:
            task_id (str): The ID of the task to update
            next_status (str): The new status for the task
            
        Returns:
            bool: True if the task was updated, False otherwise
        """
        tasks = self._read_tasks()
        
        for task in tasks:
            if task.get("id") == task_id:
                # Update the task status
                task["status"] = next_status
                task["updated_at"] = datetime.now().isoformat()
                
                # If the task is in a final state, remove it
                if next_status in ['asin_report_completed', 'failed']:
                    logger.info(f"Removing completed local task {task_id} with status {next_status}")
                    tasks.remove(task)
                
                self._write_tasks(tasks)
                return True
        
        logger.warning(f"Task {task_id} not found for completion")
        return False
    
    def fail_task(self, task_id):
        """
        Mark a task as failed and remove it.
        
        Args:
            task_id (str): The ID of the task to mark as failed
            
        Returns:
            bool: True if the task was updated, False otherwise
        """
        return self.complete_task(task_id, 'failed')
