# FastAPI Migration Guide

## Overview

The yuwen-scrawler project has been successfully migrated from Flask to FastAPI, providing:
- **Better Performance**: Async support and faster request handling
- **Automatic API Documentation**: Interactive docs at `/docs`
- **Type Validation**: Pydantic models for request/response validation
- **Modern Python**: Async/await support and type hints

## Running the Application

### Method 1: Direct Execution (Recommended)
```bash
python3 app.py
```

### Method 2: Using Uvicorn directly
```bash
python3 -m uvicorn app:app --host 0.0.0.0 --port 5001 --reload
```

### Method 3: With Environment Variables
```bash
export PORT=8000
export HOST=127.0.0.1
python3 app.py
```

## Server Information

- **Default URL**: http://localhost:5001
- **Interactive API Docs**: http://localhost:5001/docs
- **ReDoc Documentation**: http://localhost:5001/redoc
- **Health Check**: http://localhost:5001/status/health

## Available Endpoints

### System Status
- `GET /status/health` - Basic health check
- `GET /status/workers` - Worker status information
- `GET /status/system` - Overall system status

### Task Management
- `GET /api/tasks/queue` - Current task queue status
- `POST /api/add_full_task` - Add a scraping task to the queue

### Amazon Scraping
- `POST /api/scrape_listing` - Scrape Amazon listings for given ASINs
- `GET /api/open_amazon_login` - Open Amazon login pages
- `GET /api/countries` - Get supported countries for scraping

### Worker Management
- `POST /api/workers/rabbitmq/restart` - Restart RabbitMQ worker

## API Usage Examples

### Add a Scraping Task
```bash
curl -X POST "http://localhost:5001/api/add_full_task" \
     -H "Content-Type: application/json" \
     -d '{
       "Category": "electronics",
       "Asins": ["B08N5WRWNW", "B0932QJ2JZ"],
       "Country": "US",
       "complete_task_link": "https://your-callback-url.com/complete"
     }'
```

### Scrape Product Listings
```bash
curl -X POST "http://localhost:5001/api/scrape_listing" \
     -H "Content-Type: application/json" \
     -d '{
       "asins": ["B08N5WRWNW", "B0932QJ2JZ"]
     }'
```

### Check System Status
```bash
curl "http://localhost:5001/status/system"
```

### Open Amazon Login (for specific country)
```bash
curl "http://localhost:5001/api/open_amazon_login?country=US"
```

## Request/Response Models

### AddTaskRequest
```json
{
  "Category": "electronics",
  "Asins": ["B08N5WRWNW"],
  "Country": "US", 
  "complete_task_link": "https://callback-url.com"
}
```

### ScrapeListingRequest
```json
{
  "asins": ["B08N5WRWNW", "B0932QJ2JZ"]
}
```

## Features

### Automatic Documentation
FastAPI automatically generates interactive API documentation:
- **Swagger UI**: Available at `/docs`
- **ReDoc**: Available at `/redoc`
- **OpenAPI Schema**: Available at `/openapi.json`

### Type Validation
All requests and responses are validated using Pydantic models:
- Automatic validation of request data
- Clear error messages for invalid requests
- Type-safe response models

### Async Support
The application supports asynchronous operations:
- Non-blocking request handling
- Better performance under load
- Efficient resource utilization

### Error Handling
Comprehensive error handling:
- HTTP status codes for different error types
- Detailed error messages
- Global exception handler

## Migration Benefits

1. **Performance**: FastAPI is one of the fastest Python web frameworks
2. **Documentation**: Automatic API documentation generation
3. **Type Safety**: Pydantic models ensure data validation
4. **Modern**: Built with modern Python features (async/await, type hints)
5. **Standards-Based**: Based on OpenAPI and JSON Schema standards

## Worker System

The application automatically starts:
- **Review Task Worker**: Processes scraping tasks from the queue
- **RabbitMQ Worker**: Handles distributed task processing (if configured)

Worker status can be monitored via the `/status/workers` endpoint.

## Configuration

The application uses the same `server_config.json` configuration file:
- Server roles and capabilities
- Country-specific settings
- Browser profile paths
- Proxy configurations

## Development

For development with auto-reload:
```bash
python3 -m uvicorn app:app --host 0.0.0.0 --port 5001 --reload
```

The `--reload` flag enables automatic reloading when code changes are detected.

## Compatibility

The FastAPI version maintains full compatibility with:
- Existing configuration files
- Worker systems
- Database utilities
- Scraping services
- Task queue management

All existing functionality has been preserved while adding modern API features. 