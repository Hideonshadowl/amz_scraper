#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Yuwen Scraper - FastAPI主应用程序

Amazon爬取系统的主要API服务器，提供：
- Amazon商品信息爬取
- Amazon评论爬取和分析  
- Amazon搜索结果爬取
- Amazon BSR (Best Sellers Rank) 爬取
- 分布式任务处理和管理
- 代理IP管理
- HTML备份和存储
"""

import os
import sys
import json
import threading
import time
import uvicorn
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from workers.review_task_worker import task_worker, tasks_queue
from workers.rabbitmq_task_worker import start_rabbitmq_worker, stop_rabbitmq_worker, is_rabbitmq_worker_running
from utils.logging_utils import get_logger, app_logger

# Set up module logger
logger = get_logger(__name__)
logger.info("Starting Yuwen Scraper FastAPI application")
app_logger.info("Application startup initiated")

# Create FastAPI app
app = FastAPI(
    title="Yuwen Scraper API", 
    description="Amazon scraping system with distributed task processing",
    version="2.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods
    allow_headers=["*"],  # Allow all headers
)

# Import routers - converting Flask blueprints to FastAPI routers
from controller.tools_controller_fastapi import tools_router
from controller.task_monitor_fastapi import monitor_router

# Include routers
app.include_router(tools_router, prefix="/api")
app.include_router(monitor_router)

# Load configuration
def load_config(config_file='server_config.json'):
    """加载配置文件"""
    config_path = project_root / 'config' / config_file
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        logger.warning(f"配置文件 {config_file} 不存在，使用默认配置")
        return {}

config = load_config()

# Add worker status endpoint
@app.get("/status/workers")
async def get_worker_status():
    """Get the status of all workers."""
    return {
        "review_task_worker": {
            "running": worker_thread is not None and worker_thread.is_alive(),
            "queue_size": len(tasks_queue.tasks) if hasattr(tasks_queue, 'tasks') else 0
        },
        "rabbitmq_task_worker": {
            "running": is_rabbitmq_worker_running()
        }
    }

# Add system status endpoints
@app.get("/status/system")
async def get_system_status():
    """Get overall system status."""
    try:
        return {
            "status": "success",
            "data": {
                "server_roles": config.get("SERVER_ROLES", []),
                "default_country": config.get("default_country", "US"),
                "proxy_enabled": config.get("PROXY_ENABLED", False),
                "workers": {
                    "review_task_worker": worker_thread is not None and worker_thread.is_alive(),
                    "rabbitmq_task_worker": is_rabbitmq_worker_running()
                }
            }
        }
    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        return {"status": "error", "message": str(e)}

@app.post("/api/scraping/callback")
async def handle_scraping_callback(request: Request):
    """Handle callbacks from RabbitMQ scraping tasks."""
    try:
        callback_data = await request.json()
        logger.info(f"Received scraping callback: {callback_data}")
        
        # Import here to avoid circular imports
        from workers.review_task_worker import handle_scraping_callback
        
        # Process the callback
        result = handle_scraping_callback(callback_data)
        
        if result:
            return {"status": "success", "message": "Callback processed successfully"}
        else:
            return {"status": "error", "message": "Failed to process callback"}
            
    except Exception as e:
        logger.error(f"Error processing scraping callback: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}

@app.get("/status/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "yuwen-scrawler"}

# Task management endpoints
@app.get("/api/tasks/queue")
async def get_task_queue_status():
    """Get current task queue status."""
    try:
        queue_info = {
            "total_tasks": len(tasks_queue.tasks) if hasattr(tasks_queue, 'tasks') else 0,
            "status": "active" if worker_thread and worker_thread.is_alive() else "inactive"
        }
        return {"status": "success", "data": queue_info}
    except Exception as e:
        logger.error(f"Error getting task queue status: {e}")
        return {"status": "error", "message": str(e)}

# RabbitMQ worker management functions are imported from workers.rabbitmq_task_worker

@app.post("/api/workers/rabbitmq/restart")
async def restart_rabbitmq_worker():
    """Manually restart the RabbitMQ task worker."""
    try:
        # Stop the current worker if running
        if is_rabbitmq_worker_running():
            logger.info("Stopping current RabbitMQ worker before restart...")
            stop_rabbitmq_worker()
            time.sleep(2)  # Wait a moment for clean shutdown
        
        # Start the worker again
        success = start_rabbitmq_worker()
        if success:
            return {"status": "success", "message": "RabbitMQ worker restarted successfully"}
        else:
            return {"status": "error", "message": "Failed to restart RabbitMQ worker"}
            
    except Exception as e:
        logger.error(f"Error restarting RabbitMQ worker: {e}")
        return {"status": "error", "message": str(e)}

# Exception handler for global error handling
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "An exception occurred", "exception": str(exc)},
    )

# Worker thread variable to store the thread reference
worker_thread = None

# Startup event handler that runs when FastAPI starts
@app.on_event("startup")
async def startup_event():
    global worker_thread
    logger.info("Starting Yuwen Scraper FastAPI application")
    
    # Create necessary directories
    directories = [
        'data/logs',
        'data/backup',
        'data/backup/asin',
        'data/backup/search', 
        'data/backup/bsr'
    ]
    
    for directory in directories:
        dir_path = project_root / directory
        dir_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"Ensured directory exists: {dir_path}")
    
    # Start the existing review task worker thread
    worker_thread = threading.Thread(target=task_worker, daemon=True)
    worker_thread.start()
    logger.info("Review task worker thread started")
    
    # Start the RabbitMQ task worker
    try:
        logger.info("Starting RabbitMQ task worker...")
        rabbitmq_started = start_rabbitmq_worker()
        if rabbitmq_started:
            logger.info("RabbitMQ task worker started successfully")
        else:
            logger.warning("Failed to start RabbitMQ task worker - continuing with local task processing")
            logger.info("Application will continue running. RabbitMQ can be restarted manually if needed.")
    except Exception as e:
        logger.error(f"Error starting RabbitMQ task worker: {e}")
        logger.warning("Continuing without RabbitMQ support")
        logger.info("Application will continue running. RabbitMQ can be restarted manually if needed.")
    
    logger.info("=== Yuwen Scraper FastAPI application startup completed ===")

# Shutdown event handler
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Yuwen Scraper FastAPI application")
    
    # Stop the RabbitMQ task worker
    try:
        if is_rabbitmq_worker_running():
            logger.info("Stopping RabbitMQ task worker...")
            stop_rabbitmq_worker()
            logger.info("RabbitMQ task worker stopped")
    except Exception as e:
        logger.error(f"Error stopping RabbitMQ task worker: {e}")
    
    logger.info("=== Yuwen Scraper FastAPI application shutdown completed ===")

if __name__ == '__main__':
    # Run the FastAPI app with Uvicorn
    port = int(os.environ.get('PORT', 5001))  # Use PORT env var or default to 5001
    host = os.environ.get('HOST', '0.0.0.0')  # Use HOST env var or default to 0.0.0.0
    
    logger.info(f"Starting server on {host}:{port}")
    
    uvicorn.run(
        "app:app", 
        host=host, 
        port=port, 
        reload=False,  # Set to True for development
        workers=1,  # Use single worker for now
        log_level="info"
    ) 