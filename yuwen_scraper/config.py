"""
yuwen_scraper配置管理模块

负责读取和管理配置文件，环境检测，以及提供统一的配置访问接口。
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from .exceptions import ConfigError

logger = logging.getLogger(__name__)

# 全局配置缓存
_config_cache: Optional[Dict[str, Any]] = None
_environment_cache: Optional[str] = None


def detect_environment() -> str:
    """
    检测运行环境（Docker容器或本地）
    
    Returns:
        str: 'docker' 如果在容器中运行，否则返回 'local'
    """
    global _environment_cache
    if _environment_cache is not None:
        return _environment_cache
    
    # 检查Docker环境指示器
    if os.path.exists('/.dockerenv'):
        _environment_cache = 'docker'
        return 'docker'
    
    if os.environ.get('DOCKER_CONTAINER') == 'true':
        _environment_cache = 'docker'
        return 'docker'
    
    # 检查cgroup来判断是否在容器中运行
    try:
        with open('/proc/1/cgroup', 'r') as f:
            if 'docker' in f.read():
                _environment_cache = 'docker'
                return 'docker'
    except:
        pass
    
    _environment_cache = 'local'
    return 'local'


def get_config_file_path() -> str:
    """
    根据环境获取配置文件路径
    
    Returns:
        str: 配置文件路径
    """
    environment = detect_environment()
    if environment == 'docker':
        return 'server_config.docker.json'
    else:
        return 'server_config.json'


def load_config() -> Dict[str, Any]:
    """
    加载配置文件
    
    Returns:
        dict: 配置字典
        
    Raises:
        ConfigError: 配置文件读取失败
    """
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    
    config_file_path = get_config_file_path()
    
    # 默认配置
    default_config = {
        'browser_profile_path': '',
        'country_profiles': {},
        'default_country': 'US',
        'amazon_login': {},
        'proxy_settings': {},
        'account_settings': {}
    }
    
    if os.path.exists(config_file_path):
        try:
            with open(config_file_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
                # 合并默认配置和文件配置
                config = {**default_config, **config_data}
                logger.info(f"成功加载配置文件: {config_file_path}")
        except json.JSONDecodeError as e:
            raise ConfigError(f"配置文件JSON格式错误: {config_file_path}", error_code="JSON_DECODE_ERROR", details={"file": config_file_path, "error": str(e)})
        except Exception as e:
            raise ConfigError(f"读取配置文件失败: {config_file_path}", error_code="FILE_READ_ERROR", details={"file": config_file_path, "error": str(e)})
    else:
        logger.warning(f"配置文件不存在: {config_file_path}，使用默认配置")
        config = default_config
    
    _config_cache = config
    return config


def get_browser_config() -> Dict[str, Any]:
    """
    获取浏览器相关配置
    
    Returns:
        dict: 浏览器配置
    """
    config = load_config()
    return {
        'browser_profile_path': config.get('browser_profile_path', ''),
        'country_profiles': config.get('country_profiles', {}),
        'default_country': config.get('default_country', 'US')
    }


def get_proxy_config() -> Dict[str, Any]:
    """
    获取代理相关配置
    
    Returns:
        dict: 代理配置
    """
    config = load_config()
    return config.get('proxy_settings', {})


def get_account_config() -> Dict[str, Any]:
    """
    获取账号相关配置
    
    Returns:
        dict: 账号配置
    """
    config = load_config()
    return config.get('account_settings', {})


def get_amazon_login_config() -> Dict[str, Any]:
    """
    获取Amazon登录相关配置
    
    Returns:
        dict: Amazon登录配置
    """
    config = load_config()
    return config.get('amazon_login', {})


def get_default_country() -> str:
    """
    获取默认国家代码
    
    Returns:
        str: 默认国家代码
    """
    config = load_config()
    return config.get('default_country', 'US')


def validate_country(country: str) -> str:
    """
    验证并标准化国家代码
    
    Args:
        country: 国家代码
        
    Returns:
        str: 标准化的国家代码
    """
    # 支持的国家代码
    supported_countries = {
        'US', 'UK', 'DE', 'FR', 'IT', 'ES', 'CA', 'JP', 'MX', 'IN'
    }
    
    if country and country.upper() in supported_countries:
        return country.upper()
    else:
        default_country = get_default_country()
        logger.warning(f"不支持的国家代码: {country}，使用默认值: {default_country}")
        return default_country


def get_country_domain(country: str) -> str:
    """
    根据国家代码获取Amazon域名
    
    Args:
        country: 国家代码
        
    Returns:
        str: Amazon域名
    """
    domains = {
        'US': 'www.amazon.com',
        'UK': 'www.amazon.co.uk',
        'DE': 'www.amazon.de',
        'FR': 'www.amazon.fr',
        'IT': 'www.amazon.it',
        'ES': 'www.amazon.es',
        'CA': 'www.amazon.ca',
        'JP': 'www.amazon.co.jp',
        'MX': 'www.amazon.com.mx',
        'IN': 'www.amazon.in'
    }
    
    country = validate_country(country)
    return domains.get(country, 'www.amazon.com')


def clear_config_cache():
    """清除配置缓存，用于测试或配置重新加载"""
    global _config_cache, _environment_cache
    _config_cache = None
    _environment_cache = None 