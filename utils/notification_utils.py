import requests
import json
import logging
import os

logger = logging.getLogger(__name__)

def _load_server_config():
    """Load server configuration from server_config.json"""
    try:
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'server_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load server config: {str(e)}")
        return {}

def send_feishu_notification(message, webhook_url=None):
    """
    Send a notification to Feishu using the webhook URL.
    
    Args:
        message (str): The message to send
        webhook_url (str, optional): The webhook URL. If not provided, uses the configured URL from server_config.json.
    
    Returns:
        bool: True if the notification was sent successfully, False otherwise
    """
    if webhook_url is None:
        # Load webhook URL from server config
        config = _load_server_config()
        feishu_config = config.get('feishu', {})
        
        # Check if Feishu notifications are enabled
        if not feishu_config.get('enabled', True):
            logger.info("Feishu notifications are disabled in server config")
            return True
            
        webhook_url = feishu_config.get('webhook_url')
        
        if not webhook_url:
            logger.error("No Feishu webhook URL configured in server_config.json")
            return False
    
    try:
        payload = {
            "msg_type": "text",
            "content": {
                "text": message
            }
        }
        
        headers = {
            "Content-Type": "application/json"
        }
        
        response = requests.post(webhook_url, headers=headers, data=json.dumps(payload))
        
        if response.status_code == 200:
            logger.info(f"Feishu notification sent successfully: {message}")
            return True
        else:
            logger.error(f"Failed to send Feishu notification. Status code: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending Feishu notification: {str(e)}")
        return False
