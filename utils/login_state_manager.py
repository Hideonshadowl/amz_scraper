"""
Amazon登录状态管理工具

提供本地登录状态保存和云端加载功能，支持多国家Amazon账户管理。
"""

import json
import os
import logging
from pathlib import Path
from typing import Dict, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)

class AmazonLoginStateManager:
    """Amazon登录状态管理器"""
    
    def __init__(self, config_file: str = "server_config.json"):
        """
        初始化登录状态管理器
        
        Args:
            config_file: 配置文件路径
        """
        self.config = self._load_config(config_file)
        self.login_config = self.config.get('amazon_login', {})
        self.state_storage = self.login_config.get('login_state_storage', {})
        
        # 确保状态存储目录存在
        self._ensure_directories()
    
    def _load_config(self, config_file: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config file {config_file}: {e}")
            return {}
    
    def _ensure_directories(self):
        """确保必要的目录存在"""
        local_path = self.state_storage.get('local_path', './login_states')
        cloud_path = self.state_storage.get('cloud_path', '/opt/yuwen-scrawler/login_states')
        
        # 创建本地目录
        Path(local_path).mkdir(parents=True, exist_ok=True)
        
        # 如果在云端环境，创建云端目录
        if self._is_cloud_environment():
            Path(cloud_path).mkdir(parents=True, exist_ok=True)
    
    def _is_cloud_environment(self) -> bool:
        """检测是否在云端环境"""
        # 检测是否在Docker或Linux服务器环境
        return (
            os.path.exists('/.dockerenv') or  # Docker环境
            os.path.exists('/opt/yuwen-scrawler') or  # 云端部署路径
            not os.path.exists('/System/Library')  # 非macOS环境
        )
    
    def get_login_credentials(self) -> tuple:
        """获取Amazon登录凭据"""
        email = self.login_config.get('email', '')
        password = self.login_config.get('password', '')
        
        if not email or not password:
            logger.warning("Amazon login credentials not found in config")
            # 回退到环境变量
            email = os.getenv('AMAZON_EMAIL', email)
            password = os.getenv('AMAZON_PASSWORD', password)
        
        return email, password
    
    def get_state_file_path(self, country: str, for_cloud: bool = None) -> str:
        """获取指定国家的登录状态文件路径"""
        if for_cloud is None:
            for_cloud = self._is_cloud_environment()
        
        base_path = (
            self.state_storage.get('cloud_path', '/opt/yuwen-scrawler/login_states')
            if for_cloud
            else self.state_storage.get('local_path', './login_states')
        )
        
        state_files = self.state_storage.get('state_files', {})
        filename = state_files.get(country.upper(), f'amazon_state_{country.lower()}.json')
        
        return os.path.join(base_path, filename)
    
    def save_login_state(self, country: str, state_data: dict) -> bool:
        """保存登录状态到文件"""
        try:
            state_file = self.get_state_file_path(country, for_cloud=False)
            
            # 添加元数据
            enhanced_state = {
                'state_data': state_data,
                'metadata': {
                    'country': country.upper(),
                    'created_at': datetime.now().isoformat(),
                    'email': self.login_config.get('email', ''),
                    'version': '1.0'
                }
            }
            
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(enhanced_state, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Successfully saved login state for {country} to {state_file}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save login state for {country}: {e}")
            return False
    
    def load_login_state(self, country: str) -> Optional[dict]:
        """加载登录状态"""
        try:
            state_file = self.get_state_file_path(country)
            
            if not os.path.exists(state_file):
                logger.debug(f"Login state file not found for {country}: {state_file}")
                return None
            
            with open(state_file, 'r', encoding='utf-8') as f:
                enhanced_state = json.load(f)
            
            # 验证状态文件格式
            if 'state_data' not in enhanced_state:
                logger.warning(f"Invalid state file format for {country}")
                return None
            
            metadata = enhanced_state.get('metadata', {})
            logger.info(f"Loaded login state for {country} (created: {metadata.get('created_at', 'unknown')})")
            
            return enhanced_state['state_data']
            
        except Exception as e:
            logger.error(f"Failed to load login state for {country}: {e}")
            return None
    
    def list_available_states(self) -> List[Dict]:
        """列出所有可用的登录状态"""
        states = []
        is_cloud = self._is_cloud_environment()
        base_path = (
            self.state_storage.get('cloud_path', '/opt/yuwen-scrawler/login_states')
            if is_cloud
            else self.state_storage.get('local_path', './login_states')
        )
        
        if not os.path.exists(base_path):
            return states
        
        state_files = self.state_storage.get('state_files', {})
        
        for country, filename in state_files.items():
            file_path = os.path.join(base_path, filename)
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    metadata = data.get('metadata', {})
                    states.append({
                        'country': country,
                        'file_path': file_path,
                        'created_at': metadata.get('created_at'),
                        'email': metadata.get('email'),
                        'file_size': os.path.getsize(file_path)
                    })
                except Exception as e:
                    logger.warning(f"Failed to read state file {file_path}: {e}")
        
        return states
    
    def validate_state_file(self, country: str) -> bool:
        """验证状态文件是否有效"""
        try:
            state_data = self.load_login_state(country)
            if not state_data:
                return False
            
            # 检查关键字段
            required_fields = ['cookies', 'origins']
            for field in required_fields:
                if field not in state_data:
                    logger.warning(f"Missing required field '{field}' in state file for {country}")
                    return False
            
            # 检查cookies数量
            cookies = state_data.get('cookies', [])
            if len(cookies) < 5:  # Amazon通常有多个cookies
                logger.warning(f"Too few cookies in state file for {country}: {len(cookies)}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating state file for {country}: {e}")
            return False
