# RabbitMQ Integration for AIGC Assistant

This document describes the RabbitMQ-based task processing system that has been added to the AIGC Assistant application.

## Overview

The RabbitMQ integration allows external systems to submit scraping tasks to a queue, which are then processed by dedicated workers. This provides a scalable, asynchronous way to handle scraping requests without blocking the main application.

## Features

- ✅ **Asynchronous Processing**: Tasks are processed in the background
- ✅ **Fault Tolerance**: Failed tasks are properly handled and reported
- ✅ **Callback Support**: Results are sent to specified callback URLs
- ✅ **Multiple Data Formats**: Supports various input data formats
- ✅ **Extensible**: Easy to add new task types
- ✅ **Non-Intrusive**: Existing functions remain unchanged

## Setup

### 1. Install Dependencies

The required dependency (`pika`) has been added to `requirements.txt`. Install it:

```bash
pip install pika
```

### 2. RabbitMQ Server

Ensure you have a RabbitMQ server running. You can use Docker:

```bash
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

### 3. Configuration

Configure RabbitMQ settings in your `server_config.json` file by adding a `rabbitmq` section:

```json
{
  "SERVER_ROLES": ["SCRAPE_SERVER", "LISTING_SCRAPE_SERVER", "REVIEW_SUMMARY_SERVER"],
  "browser_profile_path": "/Users/victor/Library/Application Support/Google/Chrome/scrape",
  "default_country": "US",
  "country_profiles": {
    "US": "/Users/victor/Library/Application Support/Google/Chrome/scrape/us",
    "UK": "/Users/victor/Library/Application Support/Google/Chrome/scrape/uk",
    "DE": "/Users/victor/Library/Application Support/Google/Chrome/scrape/de",
    "FR": "/Users/victor/Library/Application Support/Google/Chrome/scrape/fr",
    "IT": "/Users/victor/Library/Application Support/Google/Chrome/scrape/it",
    "ES": "/Users/victor/Library/Application Support/Google/Chrome/scrape/es"
  },
  "rabbitmq": {
    "host": "localhost",
    "port": 5672,
    "username": "user",
    "password": "password",
    "vhost": "/",
    "queue_name": "data_scraping_queue"
  }
}
```

**Configuration Options:**
- `host`: RabbitMQ server hostname (default: `localhost`)
- `port`: RabbitMQ server port (default: `5672`)
- `username`: Authentication username (default: `null` for guest access)
- `password`: Authentication password (default: `null` for guest access)
- `vhost`: Virtual host (default: `/`)
- `queue_name`: Queue name for scraping tasks (default: `data_scraping_queue`)

**Note**: If the `rabbitmq` section is missing from `server_config.json`, default values will be used. For guest access on localhost, set `username` and `password` to `null` or omit them.

## Message Format

### Required Message Structure

```json
{
  "argsrepr": ["task_type"],
  "data": { ... },
  "callback_url": "https://your-api.com/webhook/results"
}
```

### Field Descriptions

- **`argsrepr`**: Array containing the task type as the first element
- **`data`**: Task-specific data (format depends on task type)
- **`callback_url`**: URL where results will be sent via POST request

## Supported Task Types

### 1. `initiate_amazon_keyword_search`

Search Amazon for products using keywords.

**Example Message:**
```json
{
  "argsrepr": ["initiate_amazon_keyword_search"],
  "data": {
    "keywords": "wireless headphones",
    "country": "US",
    "num_pages": 3
  },
  "callback_url": "https://api.example.com/webhook/search-results"
}
```

**Data Formats:**
- String: `"wireless headphones"`
- Object: `{"keywords": "wireless headphones", "country": "US", "num_pages": 3}`

### 2. `scrape_asin_info`

Scrape detailed information for specific ASINs.

**Example Message:**
```json
{
  "argsrepr": ["scrape_asin_info"],
  "data": {
    "B09C8DHMMX": "DE",
    "B07Q32KX3J": "US"
  },
  "callback_url": "https://api.example.com/webhook/asin-results"
}
```

**Data Formats:**
- ASIN-Country pairs: `{"B09C8DHMMX": "DE", "B07Q32KX3J": "US"}`
- Array of objects: `[{"asin": "B09C8DHMMX", "country": "DE"}]`
- Array of ASINs: `["B09C8DHMMX", "B07Q32KX3J"]` (defaults to US)

### 3. `scrape_asin_reviews`

Scrape reviews for specific ASINs.

**Example Message:**
```json
{
  "argsrepr": ["scrape_asin_reviews"],
  "data": {
    "B09C8DHMMX": "DE"
  },
  "callback_url": "https://api.example.com/webhook/review-results"
}
```

### 4. `batch_scrape_asins`

Batch scrape multiple ASINs efficiently.

**Example Message:**
```json
{
  "argsrepr": ["batch_scrape_asins"],
  "data": {
    "B09C8DHMMX": "DE",
    "B07Q32KX3J": "US",
    "B08N5WRWNW": "UK"
  },
  "callback_url": "https://api.example.com/webhook/batch-results"
}
```

## Callback Response Format

### Success Response

```json
{
  "status": "success",
  "task_type": "scrape_asin_info",
  "data": { ... },           // Original input data
  "result": { ... },         // Scraped results
  "timestamp": 1640995200
}
```

### Error Response

```json
{
  "status": "error",
  "error": "Error message describing what went wrong",
  "timestamp": 1640995200
}
```

## Usage Examples

### Python Example (Publishing Tasks)

```python
import pika
import json

# Connect to RabbitMQ
connection = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
channel = connection.channel()

# Declare queue
channel.queue_declare(queue='data_scraping_queue', durable=True)

# Prepare task message
message = {
    "argsrepr": ["initiate_amazon_keyword_search"],
    "data": {
        "keywords": "bluetooth speakers",
        "country": "US",
        "num_pages": 2
    },
    "callback_url": "https://myapi.example.com/webhook/results"
}

# Publish message
channel.basic_publish(
    exchange='',
    routing_key='data_scraping_queue',
    body=json.dumps(message),
    properties=pika.BasicProperties(delivery_mode=2)  # Make message persistent
)

print("Task published successfully!")
connection.close()
```

### cURL Example

```bash
# First, you'll need to publish to RabbitMQ using their management API or other tools
# This is an example of what your callback endpoint might receive:

curl -X POST https://myapi.example.com/webhook/results \
  -H "Content-Type: application/json" \
  -d '{
    "status": "success",
    "task_type": "initiate_amazon_keyword_search",
    "data": {"keywords": "bluetooth speakers", "country": "US"},
    "result": [
      {
        "asin": "B08C7W1X2N",
        "title": "Example Bluetooth Speaker",
        "price": 29.99,
        "rating": 4.5
      }
    ],
    "timestamp": 1640995200
  }'
```

## Monitoring

### Check Worker Status

```bash
curl http://localhost:5001/status/workers
```

**Response:**
```json
{
  "review_task_worker": {
    "running": true
  },
  "rabbitmq_task_worker": {
    "running": true
  }
}
```

### Logs

The RabbitMQ worker logs all activities. Check the application logs for:
- Connection status
- Task processing progress
- Errors and failures
- Callback delivery status

## Error Handling

### Common Issues

1. **RabbitMQ Connection Failed**
   - Ensure RabbitMQ server is running
   - Check connection parameters (host, port, vhost)
   - Verify firewall settings

2. **Authentication Failed (ACCESS_REFUSED)**
   - Check `username` and `password` in the `rabbitmq` section of `server_config.json`
   - Ensure the user exists in RabbitMQ
   - Verify the user has permissions for the specified vhost
   - For Docker: default guest/guest only works from localhost

3. **Invalid Message Format**
   - Ensure `argsrepr` is a non-empty array
   - Include required fields: `argsrepr`, `data`
   - Use valid JSON format

4. **Unknown Task Type**
   - Check available task types in logs
   - Ensure task type is registered in the system

5. **Callback Delivery Failed**
   - Verify callback URL is accessible
   - Check for network connectivity
   - Ensure callback endpoint accepts POST requests

6. **Configuration Issues**
   - Check `server_config.json` syntax: Ensure valid JSON format
   - Verify `rabbitmq` section: Make sure all required fields are present  
   - File permissions: Ensure the application can read `server_config.json`
   - Check logs for "Loaded RabbitMQ configuration from server_config.json" message

### Graceful Degradation

If RabbitMQ is unavailable:
- The application will continue running normally
- Only RabbitMQ-based task processing will be unavailable
- Existing review task worker continues to function
- Warning logs will indicate RabbitMQ unavailability

## Adding New Task Types

To add a new task type:

1. **Create the handler function** in `service/task_registry.py`:
   ```python
   def _handle_my_new_task(self, data: Any, **kwargs) -> Any:
       # Your task logic here
       return result
   ```

2. **Register the function** in `_register_default_functions()`:
   ```python
   self.register_function('my_new_task', self._handle_my_new_task)
   ```

3. **Create task messages** with your new task type:
   ```json
   {
     "argsrepr": ["my_new_task"],
     "data": { ... },
     "callback_url": "..."
   }
   ```

## Best Practices

1. **Message Durability**: Use persistent messages for important tasks
2. **Callback Timeouts**: Implement timeouts in your callback handlers
3. **Error Handling**: Always handle both success and error callbacks
4. **Monitoring**: Monitor queue depth and worker status
5. **Testing**: Test with small batches before large-scale deployment

## Troubleshooting

### Debug Mode

Set logging level to DEBUG to see detailed processing information:

```python
import logging
logging.getLogger('workers.rabbitmq_task_worker').setLevel(logging.DEBUG)
```

### Manual Testing

You can test the worker directly:

```bash
cd /path/to/your/project
python -m workers.rabbitmq_task_worker
```

This will start the worker in standalone mode for testing. 