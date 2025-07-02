# AIGC Assistant

AI-powered tools for content generation and analysis, with support for multi-country Amazon scraping and review analysis.

## Overview

This application provides a suite of AI tools for content generation, review analysis, and data processing. It includes:

* GPT integration for AI-powered content generation
* Amazon product and review scraping with multi-country support
* Review analysis and classification
* Shopify integration for blog uploads
* Task queue system for background processing

## Technology Stack

* **Backend**: FastAPI (migrated from Flask)
* **Server**: Uvicorn ASGI server
* **Database**: MySQL
* **Task Processing**: Custom task queue with worker threads
* **Web Scraping**: Selenium with country-specific Chrome profiles
* **AI Integration**: OpenAI API

## Setup and Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure the application in `server_config.json`
4. Run the application:
   ```bash
   python app.py
   ```

## FastAPI Migration

The application has been migrated from Flask to FastAPI for improved performance and modern features:

* **Performance**: FastAPI with Uvicorn offers significantly better performance than Flask
* **Concurrency**: Native async/await support for handling concurrent requests
* **Documentation**: Automatic API documentation with OpenAPI
* **Type Safety**: Type checking with Python type hints
* **Dependency Injection**: Modern dependency injection system

### Running in Production

For production deployment, the application uses Uvicorn with multiple workers:

```bash
# Start directly with the app.py script
python app.py

# Or run with uvicorn directly
uvicorn app:app --host 0.0.0.0 --port 5001 --workers 4
```

## API Endpoints

### GPT Services

* `/interact_with_assistant` - Interact with an OpenAI assistant
* `/chat` - Simple chat with GPT
* `/chat_with_online_agent` - Chat with online search capabilities
* `/create_assistant` - Create a new assistant
* `/delete_assistant` - Delete an assistant
* `/add_tool_to_assistant` - Add a tool to an assistant
* `/remove_tool_from_assistant` - Remove a tool from an assistant

# Tools Services functionality has been removed as part of cleanup
# Removed endpoints:
# - /upload_blog_to_shopify: Blog content upload to Shopify
# - /check_prohibited_words: Prohibited words checking
# - /tier_assess: Content tier assessment
# - /combine_json_data: JSON data combination
# - /format_html_to_markdown: HTML to Markdown conversion
# - /format_json_to_markdown: JSON to Markdown conversion
* `/add_full_task` - Add a full review analysis task
* `/scrape_listing` - Scrape Amazon listings
* `/open_amazon_login` - Open Amazon login pages for country-specific profiles

## Multi-Country Support

The application supports scraping from multiple Amazon country sites:

* Each country (US, UK, DE, FR, IT, ES) has its own Chrome profile
* Country-specific Amazon domains are used automatically
* Date extraction supports multiple languages and formats


lsof -ti:5001 | xargs kill -9