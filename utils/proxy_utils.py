"""
代理IP管理工具模块

此模块提供完整的代理IP管理功能，包括：
- vmess协议解析和转换
- HTTP/SOCKS代理支持
- 代理轮换策略
- 代理健康检查
- 与WebDriver系统集成
"""

import json
import base64
import random
import time
import logging
import requests
import socket
from typing import Dict, List, Optional, Union, Tuple, Any
from urllib.parse import urlparse
from dataclasses import dataclass
from enum import Enum
import threading
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class ProxyType(Enum):
    """代理类型枚举"""
    HTTP = "http"
    HTTPS = "https"
    SOCKS4 = "socks4"
    SOCKS5 = "socks5"
    VMESS = "vmess"


class ProxyStrategy(Enum):
    """代理轮换策略枚举"""
    NONE = "none"           # 不使用代理
    FIXED = "fixed"         # 使用固定代理
    ROUND_ROBIN = "round_robin"  # 轮询
    RANDOM = "random"       # 随机选择
    COUNTRY_BASED = "country_based"  # 基于国家选择


@dataclass
class ProxyConfig:
    """代理配置数据类"""
    name: str
    proxy_type: ProxyType
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    country: Optional[str] = None
    is_active: bool = True
    last_check: Optional[datetime] = None
    response_time: Optional[float] = None
    success_rate: float = 1.0
    
    def to_selenium_proxy(self) -> str:
        """转换为Selenium可用的代理字符串"""
        if self.proxy_type in [ProxyType.HTTP, ProxyType.HTTPS]:
            if self.username and self.password:
                return f"http://{self.username}:{self.password}@{self.host}:{self.port}"
            return f"http://{self.host}:{self.port}"
        elif self.proxy_type in [ProxyType.SOCKS4, ProxyType.SOCKS5]:
            if self.username and self.password:
                return f"socks5://{self.username}:{self.password}@{self.host}:{self.port}"
            return f"socks5://{self.host}:{self.port}"
        return None
    
    def to_chrome_proxy_args(self) -> List[str]:
        """转换为Chrome启动参数"""
        args = []
        if self.proxy_type in [ProxyType.HTTP, ProxyType.HTTPS]:
            args.append(f"--proxy-server=http://{self.host}:{self.port}")
        elif self.proxy_type in [ProxyType.SOCKS4, ProxyType.SOCKS5]:
            args.append(f"--proxy-server=socks5://{self.host}:{self.port}")
        
        # 如果有认证信息，需要通过其他方式处理
        if self.username and self.password:
            # Chrome不支持在命令行中直接传递代理认证信息
            # 需要通过extension或其他方式处理
            logger.warning(f"Chrome代理认证需要额外处理: {self.name}")
        
        return args


class VmessParser:
    """vmess协议解析器"""
    
    @staticmethod
    def parse_vmess_url(vmess_url: str) -> Optional[Dict]:
        """
        解析vmess://链接
        
        Args:
            vmess_url: vmess://开头的链接
            
        Returns:
            解析后的配置字典或None
        """
        try:
            if not vmess_url.startswith('vmess://'):
                raise ValueError("不是有效的vmess链接")
            
            # 移除vmess://前缀并解码base64
            encoded_data = vmess_url[8:]  # 移除'vmess://'
            decoded_data = base64.b64decode(encoded_data).decode('utf-8')
            config = json.loads(decoded_data)
            
            return config
        except Exception as e:
            logger.error(f"解析vmess链接失败: {e}")
            return None
    
    @staticmethod
    def vmess_to_proxy_config(vmess_url: str, name: str = None) -> Optional[ProxyConfig]:
        """
        将vmess链接转换为代理配置
        
        注意: vmess协议通常需要专门的客户端来转换为HTTP/SOCKS代理
        这里提供解析功能，但实际使用时需要先启动v2ray等客户端
        """
        config = VmessParser.parse_vmess_url(vmess_url)
        if not config:
            return None
        
        proxy_name = name or config.get('ps', 'vmess_proxy')
        
        return ProxyConfig(
            name=proxy_name,
            proxy_type=ProxyType.VMESS,
            host=config.get('add', ''),
            port=int(config.get('port', 0)),
            username=config.get('id', ''),  # vmess的id作为username
            password=None,
            country=None,  # 可以从ps字段推断
            is_active=True
        )


class ProxyHealthChecker:
    """代理健康检查器"""
    
    @staticmethod
    def check_proxy_health(proxy: ProxyConfig, timeout: int = 10) -> Tuple[bool, float]:
        """
        检查代理健康状态
        
        Args:
            proxy: 代理配置
            timeout: 超时时间（秒）
            
        Returns:
            (是否可用, 响应时间)
        """
        try:
            start_time = time.time()
            
            # 构建代理字典
            proxy_dict = None
            if proxy.proxy_type in [ProxyType.HTTP, ProxyType.HTTPS]:
                if proxy.username and proxy.password:
                    proxy_url = f"http://{proxy.username}:{proxy.password}@{proxy.host}:{proxy.port}"
                else:
                    proxy_url = f"http://{proxy.host}:{proxy.port}"
                proxy_dict = {"http": proxy_url, "https": proxy_url}
            elif proxy.proxy_type in [ProxyType.SOCKS4, ProxyType.SOCKS5]:
                if proxy.username and proxy.password:
                    proxy_url = f"socks5://{proxy.username}:{proxy.password}@{proxy.host}:{proxy.port}"
                else:
                    proxy_url = f"socks5://{proxy.host}:{proxy.port}"
                proxy_dict = {"http": proxy_url, "https": proxy_url}
            
            if proxy_dict:
                # 测试HTTP请求
                response = requests.get(
                    "http://httpbin.org/ip",
                    proxies=proxy_dict,
                    timeout=timeout
                )
                
                if response.status_code == 200:
                    response_time = time.time() - start_time
                    logger.info(f"代理 {proxy.name} 健康检查通过，响应时间: {response_time:.2f}s")
                    return True, response_time
            
            return False, 0.0
            
        except Exception as e:
            logger.warning(f"代理 {proxy.name} 健康检查失败: {e}")
            return False, 0.0
    
    @staticmethod
    def check_proxy_connectivity(host: str, port: int, timeout: int = 5) -> bool:
        """检查代理服务器连通性"""
        try:
            sock = socket.create_connection((host, port), timeout)
            sock.close()
            return True
        except Exception:
            return False


class ProxyManager:
    """代理管理器"""
    
    def __init__(self, config_file_path: str = None):
        """
        初始化代理管理器
        
        Args:
            config_file_path: 配置文件路径
        """
        self.proxies: List[ProxyConfig] = []
        self.current_index = 0
        self.strategy = ProxyStrategy.NONE
        self.country_proxy_map: Dict[str, List[ProxyConfig]] = {}
        self._lock = threading.Lock()
        self.config_file_path = config_file_path
        
        # 加载配置
        self.load_proxy_config()
    
    def load_proxy_config(self):
        """从配置文件加载代理配置"""
        from utils.webdriver_utils import detect_environment
        
        # 根据环境选择配置文件
        if not self.config_file_path:
            environment = detect_environment()
            if environment == 'docker':
                self.config_file_path = 'server_config.docker.json'
            else:
                self.config_file_path = 'server_config.json'
        
        try:
            with open(self.config_file_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            proxy_config = config.get('proxy_config', {})
            self.strategy = ProxyStrategy(proxy_config.get('strategy', 'none'))
            
            # 加载代理列表
            proxies_data = proxy_config.get('proxies', [])
            self.proxies = []
            
            for proxy_data in proxies_data:
                if proxy_data.get('type') == 'vmess':
                    # 解析vmess链接
                    proxy = VmessParser.vmess_to_proxy_config(
                        proxy_data['url'], 
                        proxy_data.get('name')
                    )
                    if proxy:
                        proxy.country = proxy_data.get('country')
                        proxy.is_active = proxy_data.get('active', True)
                        self.proxies.append(proxy)
                else:
                    # 普通HTTP/SOCKS代理
                    proxy = ProxyConfig(
                        name=proxy_data['name'],
                        proxy_type=ProxyType(proxy_data['type']),
                        host=proxy_data['host'],
                        port=proxy_data['port'],
                        username=proxy_data.get('username'),
                        password=proxy_data.get('password'),
                        country=proxy_data.get('country'),
                        is_active=proxy_data.get('active', True)
                    )
                    self.proxies.append(proxy)
            
            # 构建国家-代理映射
            self._build_country_proxy_map()
            
            logger.info(f"加载了 {len(self.proxies)} 个代理配置，策略: {self.strategy.value}")
            
        except FileNotFoundError:
            logger.warning(f"代理配置文件不存在: {self.config_file_path}")
        except Exception as e:
            logger.error(f"加载代理配置失败: {e}")
    
    def _build_country_proxy_map(self):
        """构建国家到代理的映射"""
        self.country_proxy_map.clear()
        for proxy in self.proxies:
            if proxy.country and proxy.is_active:
                if proxy.country not in self.country_proxy_map:
                    self.country_proxy_map[proxy.country] = []
                self.country_proxy_map[proxy.country].append(proxy)
    
    def get_proxy_for_country(self, country: str = None) -> Optional[ProxyConfig]:
        """
        根据国家和策略获取代理
        
        Args:
            country: 国家代码
            
        Returns:
            代理配置或None
        """
        with self._lock:
            if self.strategy == ProxyStrategy.NONE:
                return None
            
            available_proxies = []
            
            if self.strategy == ProxyStrategy.COUNTRY_BASED and country:
                available_proxies = self.country_proxy_map.get(country.upper(), [])
                if not available_proxies:
                    # 如果没有该国家的代理，使用所有可用代理
                    available_proxies = [p for p in self.proxies if p.is_active]
            else:
                available_proxies = [p for p in self.proxies if p.is_active]
            
            if not available_proxies:
                logger.warning("没有可用的代理")
                return None
            
            if self.strategy == ProxyStrategy.FIXED:
                return available_proxies[0]
            elif self.strategy == ProxyStrategy.RANDOM:
                return random.choice(available_proxies)
            elif self.strategy == ProxyStrategy.ROUND_ROBIN:
                proxy = available_proxies[self.current_index % len(available_proxies)]
                self.current_index += 1
                return proxy
            elif self.strategy == ProxyStrategy.COUNTRY_BASED:
                if available_proxies:
                    return random.choice(available_proxies)
            
            return None
    
    def check_all_proxies_health(self):
        """检查所有代理的健康状态"""
        logger.info("开始检查所有代理的健康状态...")
        
        for proxy in self.proxies:
            if proxy.proxy_type == ProxyType.VMESS:
                # vmess代理需要特殊处理，这里跳过健康检查
                logger.info(f"跳过vmess代理健康检查: {proxy.name}")
                continue
            
            is_healthy, response_time = ProxyHealthChecker.check_proxy_health(proxy)
            proxy.last_check = datetime.now()
            proxy.response_time = response_time
            
            if not is_healthy:
                proxy.is_active = False
                logger.warning(f"代理 {proxy.name} 不可用，已标记为非活动状态")
            else:
                proxy.is_active = True
        
        # 重新构建国家代理映射
        self._build_country_proxy_map()
        
        active_count = len([p for p in self.proxies if p.is_active])
        logger.info(f"代理健康检查完成，活动代理数量: {active_count}/{len(self.proxies)}")
    
    def get_proxy_stats(self) -> Dict:
        """获取代理统计信息"""
        active_proxies = [p for p in self.proxies if p.is_active]
        
        stats = {
            'total_proxies': len(self.proxies),
            'active_proxies': len(active_proxies),
            'strategy': self.strategy.value,
            'country_coverage': list(self.country_proxy_map.keys()),
            'proxy_details': []
        }
        
        for proxy in self.proxies:
            proxy_info = {
                'name': proxy.name,
                'type': proxy.proxy_type.value,
                'host': proxy.host,
                'port': proxy.port,
                'country': proxy.country,
                'active': proxy.is_active,
                'last_check': proxy.last_check.isoformat() if proxy.last_check else None,
                'response_time': proxy.response_time
            }
            stats['proxy_details'].append(proxy_info)
        
        return stats
    
    def get_proxy_by_name(self, proxy_name: str) -> Optional[ProxyConfig]:
        """
        根据代理名称获取代理配置
        
        Args:
            proxy_name: 代理名称
            
        Returns:
            代理配置或None
        """
        with self._lock:
            for proxy in self.proxies:
                if proxy.name == proxy_name and proxy.is_active:
                    logger.info(f"Found proxy by name: {proxy_name} ({proxy.host}:{proxy.port})")
                    return proxy
            
            logger.warning(f"Proxy not found or inactive: {proxy_name}")
            return None
    
    def get_proxy_for_account(self, account_config: Dict[str, Any], country: str = None) -> Optional[ProxyConfig]:
        """
        根据账户配置获取代理
        
        Args:
            account_config: 账户配置
            country: 国家代码
            
        Returns:
            代理配置或None
        """
        if not account_config:
            return None
            
        proxy_config = account_config.get('proxy', {})
        if not proxy_config.get('enabled', False):
            logger.info("Proxy disabled for this account")
            return None
            
        proxy_name = proxy_config.get('proxy_name')
        if proxy_name:
            return self.get_proxy_by_name(proxy_name)
        else:
            # 如果没有指定代理名称，使用全局策略
            logger.info("No specific proxy name, using global strategy")
            return self.get_proxy_for_country(country)


# 全局代理管理器实例
_proxy_manager = None


def get_proxy_manager() -> ProxyManager:
    """获取全局代理管理器实例"""
    global _proxy_manager
    if _proxy_manager is None:
        _proxy_manager = ProxyManager()
    return _proxy_manager


def get_proxy_for_webdriver(country: str = None) -> Optional[ProxyConfig]:
    """
    为WebDriver获取代理配置
    
    Args:
        country: 国家代码
        
    Returns:
        代理配置或None
    """
    manager = get_proxy_manager()
    return manager.get_proxy_for_country(country)


def create_proxy_extension(proxy: ProxyConfig) -> str:
    """
    创建Chrome代理扩展来处理代理认证
    
    Args:
        proxy: 代理配置
        
    Returns:
        扩展目录路径
    """
    import tempfile
    import json
    import os
    
    # 创建临时目录
    extension_dir = tempfile.mkdtemp(prefix='chrome_proxy_ext_')
    
    # manifest.json
    manifest = {
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "Proxy Extension",
        "permissions": [
            "proxy",
            "tabs",
            "unlimitedStorage",
            "storage",
            "<all_urls>",
            "webRequest",
            "webRequestBlocking"
        ],
        "background": {"scripts": ["background.js"], "persistent": True},
        "minimum_chrome_version": "22.0.0"
    }
    
    with open(os.path.join(extension_dir, 'manifest.json'), 'w') as f:
        json.dump(manifest, f)
    
    # background.js
    background_js = f"""
var config = {{
    mode: "fixed_servers",
    rules: {{
        singleProxy: {{
            scheme: "http",
            host: "{proxy.host}",
            port: parseInt("{proxy.port}")
        }},
        bypassList: ["localhost"]
    }}
}};

chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});

function callbackFn(details) {{
    return {{
        authCredentials: {{
            username: "{proxy.username}",
            password: "{proxy.password}"
        }}
    }};
}}

chrome.webRequest.onAuthRequired.addListener(
    callbackFn,
    {{urls: ["<all_urls>"]}},
    ['blocking']
);
"""
    
    with open(os.path.join(extension_dir, 'background.js'), 'w') as f:
        f.write(background_js)
    
    logger.info(f"创建代理扩展目录: {extension_dir}")
    return extension_dir


def add_proxy_to_chrome_options(options, proxy: ProxyConfig):
    """
    将代理配置添加到Chrome选项中
    
    Args:
        options: Chrome选项对象
        proxy: 代理配置
    """
    if not proxy:
        return options
    
    try:
        if proxy.username and proxy.password:
            # 有认证信息，使用扩展方式
            extension_dir = create_proxy_extension(proxy)
            options.add_argument(f'--load-extension={extension_dir}')
            logger.info(f"已添加代理扩展到Chrome选项: {proxy.name} ({proxy.host}:{proxy.port})")
            
            # 将扩展目录存储到options中，以便后续清理
            if not hasattr(options, '_proxy_extension_dirs'):
                options._proxy_extension_dirs = []
            options._proxy_extension_dirs.append(extension_dir)
        else:
            # 无认证信息，使用命令行参数
            proxy_args = proxy.to_chrome_proxy_args()
            for arg in proxy_args:
                options.add_argument(arg)
            logger.info(f"已添加代理到Chrome选项: {proxy.name} ({proxy.host}:{proxy.port})")
        
    except Exception as e:
        logger.error(f"添加代理到Chrome选项失败: {e}")
    
    return options


def is_proxy_enabled() -> bool:
    """检查是否启用了代理"""
    manager = get_proxy_manager()
    return manager.strategy != ProxyStrategy.NONE


def reload_proxy_config():
    """重新加载代理配置"""
    global _proxy_manager
    if _proxy_manager:
        _proxy_manager.load_proxy_config()
        logger.info("代理配置已重新加载") 