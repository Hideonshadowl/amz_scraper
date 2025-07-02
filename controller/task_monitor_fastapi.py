"""
Task Monitor FastAPI Router

Provides API endpoints for task monitoring and status tracking.
"""

import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel
from io import BytesIO
import logging

from utils.task_monitor import get_task_monitor
from utils.logging_utils import get_logger

# Set up module logger
logger = get_logger(__name__)

# Create FastAPI router
monitor_router = APIRouter(tags=["task-monitor"])

# Pydantic models for responses
class TaskDetails(BaseModel):
    task_id: str
    task_type: str
    status: str
    start_datetime: Optional[str] = None
    end_datetime: Optional[str] = None
    duration: Optional[float] = None
    queue_name: Optional[str] = None
    error_message: Optional[str] = None
    screenshots: List[Dict[str, Any]] = []

class TasksResponse(BaseModel):
    status: str
    date: str
    total_tasks: int
    tasks: List[TaskDetails]

class TaskStatsResponse(BaseModel):
    status: str
    stats: Dict[str, Dict[str, Any]]

@monitor_router.get("/api/tasks/today", response_model=TasksResponse)
async def get_today_tasks(date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format")):
    """Get all tasks for a specific day (default: today)."""
    try:
        if not date:
            date = datetime.now().strftime('%Y-%m-%d')
        
        monitor = get_task_monitor()
        tasks = monitor.get_daily_tasks(date)
        
        # Convert to TaskDetails objects
        task_details = []
        for task in tasks:
            # Handle duration field safely - it could be None, "None", empty string, or a valid number
            duration_value = task.get('duration')
            if duration_value and duration_value != 'None' and str(duration_value).lower() != 'none' and duration_value != '':
                try:
                    duration = float(duration_value)
                except (ValueError, TypeError):
                    duration = None
            else:
                duration = None
            
            task_detail = TaskDetails(
                task_id=task.get('task_id', ''),
                task_type=task.get('task_type', ''),
                status=task.get('status', ''),
                start_datetime=task.get('start_datetime'),
                end_datetime=task.get('end_datetime'),
                duration=duration,
                queue_name=task.get('queue_name'),
                error_message=task.get('error_message'),
                screenshots=task.get('screenshots', [])
            )
            task_details.append(task_detail)
        
        return TasksResponse(
            status="success",
            date=date,
            total_tasks=len(tasks),
            tasks=task_details
        )
        
    except Exception as e:
        logger.error(f"Error getting daily tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@monitor_router.get("/api/tasks/{task_id}")
async def get_task_details(task_id: str):
    """Get detailed information about a specific task."""
    try:
        monitor = get_task_monitor()
        task_details = monitor.get_task_details(task_id)
        
        if not task_details:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {
            "status": "success",
            "task": task_details
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting task details: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@monitor_router.get("/api/tasks/{task_id}/screenshots/{screenshot_name}")
async def get_task_screenshot(task_id: str, screenshot_name: str):
    """Get a specific screenshot for a task."""
    try:
        monitor = get_task_monitor()
        screenshot_data = monitor.get_task_screenshot(task_id, screenshot_name)
        
        if not screenshot_data:
            raise HTTPException(status_code=404, detail="Screenshot not found")
        
        # Return the image as streaming response
        return StreamingResponse(
            BytesIO(screenshot_data),
            media_type="image/jpeg",
            headers={"Content-Disposition": f"inline; filename={screenshot_name}.jpg"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting screenshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@monitor_router.get("/api/tasks/stats", response_model=TaskStatsResponse)
async def get_task_stats():
    """Get task statistics for the last 7 days."""
    try:
        monitor = get_task_monitor()
        
        # Get tasks for last 7 days
        stats = {}
        for i in range(7):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            tasks = monitor.get_daily_tasks(date)
            
            # Count by status
            status_counts = {
                'completed': 0,
                'failed': 0,
                'started': 0,
                'executing': 0
            }
            
            for task in tasks:
                status = task.get('status', 'unknown')
                if status in status_counts:
                    status_counts[status] += 1
                else:
                    status_counts['started'] += 1  # Default for unknown status
            
            stats[date] = {
                'total': len(tasks),
                'status_counts': status_counts
            }
        
        return TaskStatsResponse(
            status="success",
            stats=stats
        )
        
    except Exception as e:
        logger.error(f"Error getting task stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@monitor_router.get("/monitor", response_class=HTMLResponse)
async def task_monitor_dashboard():
    """Main task monitoring dashboard."""
    
    # HTML template for the monitoring dashboard
    html_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>爬虫任务监控台</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            font-weight: 700;
        }
        
        .header p {
            font-size: 1.1em;
            opacity: 0.9;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 30px;
            background: #f8fafc;
        }
        
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
            text-align: center;
            transition: transform 0.3s ease;
        }
        
        .stat-card:hover {
            transform: translateY(-5px);
        }
        
        .stat-number {
            font-size: 2.5em;
            font-weight: bold;
            color: #2d3748;
            margin-bottom: 5px;
        }
        
        .stat-label {
            color: #718096;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        
        .stat-card.completed .stat-number { color: #48bb78; }
        .stat-card.failed .stat-number { color: #f56565; }
        .stat-card.executing .stat-number { color: #ed8936; }
        .stat-card.total .stat-number { color: #4299e1; }
        
        .content {
            padding: 30px;
        }
        
        .filter-section {
            margin-bottom: 30px;
            display: flex;
            gap: 15px;
            align-items: center;
            flex-wrap: wrap;
        }
        
        .filter-section input, .filter-section select {
            padding: 12px 15px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            font-size: 1em;
            transition: border-color 0.3s ease;
        }
        
        .filter-section input:focus, .filter-section select:focus {
            outline: none;
            border-color: #4299e1;
        }
        
        .refresh-btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 12px 25px;
            border-radius: 10px;
            cursor: pointer;
            font-size: 1em;
            font-weight: 600;
            transition: transform 0.2s ease;
        }
        
        .refresh-btn:hover {
            transform: scale(1.05);
        }
        
        .tasks-container {
            display: grid;
            gap: 20px;
        }
        
        .task-card {
            background: white;
            border: 1px solid #e2e8f0;
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 4px 20px rgba(0,0,0,0.05);
            transition: box-shadow 0.3s ease;
        }
        
        .task-card:hover {
            box-shadow: 0 8px 30px rgba(0,0,0,0.12);
        }
        
        .task-header {
            padding: 20px;
            border-bottom: 1px solid #f1f5f9;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .task-id {
            font-family: 'Courier New', monospace;
            background: #f7fafc;
            padding: 5px 10px;
            border-radius: 6px;
            font-size: 0.9em;
        }
        
        .task-status {
            padding: 6px 12px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: 600;
            text-transform: uppercase;
        }
        
        .status-completed { background: #c6f6d5; color: #22543d; }
        .status-failed { background: #fed7d7; color: #742a2a; }
        .status-executing { background: #feebc8; color: #7b341e; }
        .status-started { background: #bee3f8; color: #2a4365; }
        
        .task-info {
            padding: 20px;
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }
        
        .task-detail {
            display: flex;
            flex-direction: column;
            gap: 5px;
        }
        
        .task-detail-label {
            font-size: 0.85em;
            color: #718096;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        .task-detail-value {
            color: #2d3748;
            font-weight: 500;
        }
        
        .task-screenshots {
            padding: 20px;
            border-top: 1px solid #f1f5f9;
        }
        
        .screenshots-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }
        
        .screenshot-item {
            position: relative;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
            transition: transform 0.3s ease;
            cursor: pointer;
        }
        
        .screenshot-item:hover {
            transform: scale(1.05);
        }
        
        .screenshot-item img {
            width: 100%;
            height: 120px;
            object-fit: cover;
        }
        
        .screenshot-info {
            position: absolute;
            bottom: 0;
            left: 0;
            right: 0;
            background: linear-gradient(transparent, rgba(0,0,0,0.8));
            color: white;
            padding: 15px 10px 10px;
            font-size: 0.8em;
        }
        
        .no-tasks {
            text-align: center;
            padding: 60px 20px;
            color: #718096;
        }
        
        .loading {
            text-align: center;
            padding: 40px;
            color: #4299e1;
        }
        
        .error {
            background: #fed7d7;
            color: #742a2a;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        
        @media (max-width: 768px) {
            .task-info {
                grid-template-columns: 1fr;
            }
            
            .filter-section {
                flex-direction: column;
                align-items: stretch;
            }
            
            .task-header {
                flex-direction: column;
                gap: 10px;
                align-items: flex-start;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🕷️ 爬虫任务监控台</h1>
            <p>实时监控Amazon爬虫任务状态和执行情况</p>
        </div>
        
        <div class="stats-grid" id="statsGrid">
            <div class="stat-card total">
                <div class="stat-number" id="totalTasks">-</div>
                <div class="stat-label">总任务数</div>
            </div>
            <div class="stat-card completed">
                <div class="stat-number" id="completedTasks">-</div>
                <div class="stat-label">已完成</div>
            </div>
            <div class="stat-card failed">
                <div class="stat-number" id="failedTasks">-</div>
                <div class="stat-label">失败</div>
            </div>
            <div class="stat-card executing">
                <div class="stat-number" id="executingTasks">-</div>
                <div class="stat-label">执行中</div>
            </div>
        </div>
        
        <div class="content">
            <div class="filter-section">
                <input type="date" id="dateFilter" />
                <select id="statusFilter">
                    <option value="">所有状态</option>
                    <option value="completed">已完成</option>
                    <option value="failed">失败</option>
                    <option value="executing">执行中</option>
                    <option value="started">已开始</option>
                </select>
                <button class="refresh-btn" onclick="loadTasks()">🔄 刷新</button>
            </div>
            
            <div id="errorMessage" class="error" style="display: none;"></div>
            
            <div id="loadingMessage" class="loading">
                正在加载任务数据...
            </div>
            
            <div class="tasks-container" id="tasksContainer">
                <!-- Tasks will be dynamically loaded here -->
            </div>
        </div>
    </div>

    <script>
        // Set default date to today
        document.getElementById('dateFilter').value = new Date().toISOString().split('T')[0];
        
        // Load tasks on page load
        document.addEventListener('DOMContentLoaded', loadTasks);
        
        // Add event listeners for filters
        document.getElementById('dateFilter').addEventListener('change', loadTasks);
        document.getElementById('statusFilter').addEventListener('change', loadTasks);
        
        async function loadTasks() {
            const dateFilter = document.getElementById('dateFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;
            const loadingEl = document.getElementById('loadingMessage');
            const errorEl = document.getElementById('errorMessage');
            const tasksContainer = document.getElementById('tasksContainer');
            
            // Show loading
            loadingEl.style.display = 'block';
            errorEl.style.display = 'none';
            tasksContainer.innerHTML = '';
            
            try {
                // Fetch tasks
                const response = await fetch(`/api/tasks/today?date=${dateFilter}`);
                const data = await response.json();
                
                if (data.status === 'success') {
                    let tasks = data.tasks;
                    
                    // Filter by status if selected
                    if (statusFilter) {
                        tasks = tasks.filter(task => task.status === statusFilter);
                    }
                    
                    // Update stats
                    updateStats(data.tasks);
                    
                    // Render tasks
                    renderTasks(tasks);
                } else {
                    throw new Error(data.message || data.detail || 'Unknown error');
                }
            } catch (error) {
                console.error('Error loading tasks:', error);
                errorEl.textContent = '加载任务失败: ' + error.message;
                errorEl.style.display = 'block';
            } finally {
                loadingEl.style.display = 'none';
            }
        }
        
        function updateStats(tasks) {
            const stats = {
                total: tasks.length,
                completed: 0,
                failed: 0,
                executing: 0,
                started: 0
            };
            
            tasks.forEach(task => {
                const status = task.status || 'started';
                if (stats.hasOwnProperty(status)) {
                    stats[status]++;
                } else {
                    stats.started++;
                }
            });
            
            document.getElementById('totalTasks').textContent = stats.total;
            document.getElementById('completedTasks').textContent = stats.completed;
            document.getElementById('failedTasks').textContent = stats.failed;
            document.getElementById('executingTasks').textContent = stats.executing + stats.started;
        }
        
        function renderTasks(tasks) {
            const container = document.getElementById('tasksContainer');
            
            if (tasks.length === 0) {
                container.innerHTML = '<div class="no-tasks">今天还没有任务记录</div>';
                return;
            }
            
            container.innerHTML = tasks.map(task => `
                <div class="task-card">
                    <div class="task-header">
                        <div class="task-id">${task.task_id}</div>
                        <div class="task-status status-${task.status || 'started'}">
                            ${getStatusText(task.status)}
                        </div>
                    </div>
                    <div class="task-info">
                        <div class="task-detail">
                            <div class="task-detail-label">任务类型</div>
                            <div class="task-detail-value">${task.task_type || 'Unknown'}</div>
                        </div>
                        <div class="task-detail">
                            <div class="task-detail-label">队列</div>
                            <div class="task-detail-value">${task.queue_name || 'Unknown'}</div>
                        </div>
                        <div class="task-detail">
                            <div class="task-detail-label">开始时间</div>
                            <div class="task-detail-value">${formatDateTime(task.start_datetime)}</div>
                        </div>
                        <div class="task-detail">
                            <div class="task-detail-label">持续时间</div>
                            <div class="task-detail-value">${formatDuration(task.duration)}</div>
                        </div>
                        ${task.error_message ? `
                        <div class="task-detail" style="grid-column: 1 / -1;">
                            <div class="task-detail-label">错误信息</div>
                            <div class="task-detail-value" style="color: #e53e3e;">${task.error_message}</div>
                        </div>
                        ` : ''}
                    </div>
                    ${task.screenshots && task.screenshots.length > 0 ? `
                    <div class="task-screenshots">
                        <div class="task-detail-label">页面截图 (${task.screenshots.length})</div>
                        <div class="screenshots-grid">
                            ${task.screenshots.map(screenshot => `
                                <div class="screenshot-item" onclick="openScreenshot('${task.task_id}', '${screenshot.name}', '${screenshot.url}')">
                                    <img src="/api/tasks/${task.task_id}/screenshots/${screenshot.name}" 
                                         alt="Screenshot" 
                                         loading="lazy" />
                                    <div class="screenshot-info">
                                        <div style="font-weight: bold;">${screenshot.name}</div>
                                        <div style="opacity: 0.8; font-size: 0.7em;">${formatDateTime(screenshot.datetime)}</div>
                                    </div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                    ` : ''}
                </div>
            `).join('');
        }
        
        function getStatusText(status) {
            const statusMap = {
                'completed': '已完成',
                'failed': '失败',
                'executing': '执行中',
                'started': '已开始'
            };
            return statusMap[status] || '未知';
        }
        
        function formatDateTime(dateTimeStr) {
            if (!dateTimeStr) return 'N/A';
            const date = new Date(dateTimeStr);
            return date.toLocaleString('zh-CN');
        }
        
        function formatDuration(duration) {
            if (!duration) return 'N/A';
            const seconds = parseFloat(duration);
            if (seconds < 60) {
                return `${seconds.toFixed(1)}秒`;
            } else if (seconds < 3600) {
                return `${Math.floor(seconds / 60)}分${Math.floor(seconds % 60)}秒`;
            } else {
                const hours = Math.floor(seconds / 3600);
                const minutes = Math.floor((seconds % 3600) / 60);
                return `${hours}时${minutes}分`;
            }
        }
        
        function openScreenshot(taskId, screenshotName, url) {
            const modal = document.createElement('div');
            modal.style.cssText = `
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0,0,0,0.9);
                display: flex;
                justify-content: center;
                align-items: center;
                z-index: 1000;
                cursor: pointer;
            `;
            
            modal.innerHTML = `
                <div style="max-width: 90%; max-height: 90%; background: white; border-radius: 10px; overflow: hidden;">
                    <div style="padding: 20px; background: #f8fafc; border-bottom: 1px solid #e2e8f0;">
                        <h3 style="margin: 0; color: #2d3748;">${screenshotName}</h3>
                        <p style="margin: 5px 0 0; color: #718096; font-size: 0.9em;">${url}</p>
                    </div>
                    <img src="/api/tasks/${taskId}/screenshots/${screenshotName}" 
                         style="max-width: 100%; height: auto; display: block;" />
                </div>
            `;
            
            modal.onclick = () => modal.remove();
            document.body.appendChild(modal);
        }
        
        // Auto-refresh every 30 seconds
        setInterval(loadTasks, 30000);
    </script>
</body>
</html>
    """
    
    return HTMLResponse(content=html_template) 