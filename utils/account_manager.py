"""
Amazon账号轮转管理器

支持多Amazon账号的自动轮转、状态跟踪和健康检查
"""

import json
import os
import time
import random
import threading
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from dataclasses import dataclass, asdict
from enum import Enum

from utils.logging_utils import get_logger

logger = get_logger(__name__)

class RotationStrategy(Enum):
    """轮转策略枚举"""
    ROUND_ROBIN = "round_robin"
    RANDOM = "random"
    LEAST_USED = "least_used"
    HEALTH_BASED = "health_based"

@dataclass
class AccountStats:
    """账号统计信息"""
    account_id: str
    name: str
    enabled: bool
    total_tasks: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    last_used: Optional[datetime] = None
    last_health_check: Optional[datetime] = None
    health_status: str = "unknown"  # unknown, healthy, unhealthy, cooldown
    current_tasks: int = 0
    average_response_time: float = 0.0
    error_rate: float = 0.0
    
    @property
    def success_rate(self) -> float:
        """成功率"""
        if self.total_tasks == 0:
            return 1.0
        return self.successful_tasks / self.total_tasks
    
    @property
    def is_available(self) -> bool:
        """是否可用"""
        # 简化逻辑：只要账号启用且不在冷却期或不健康状态即可
        # 移除了current_tasks==0的限制，允许账号并发执行多个任务
        return (
            self.enabled and 
            self.health_status not in ["unhealthy", "cooldown"]
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        # 转换datetime为字符串
        if self.last_used:
            data['last_used'] = self.last_used.isoformat()
        if self.last_health_check:
            data['last_health_check'] = self.last_health_check.isoformat()
        data['success_rate'] = self.success_rate
        data['is_available'] = self.is_available
        return data

class AmazonAccountManager:
    """Amazon账号管理器"""
    
    def __init__(self, config_file: str = "server_config.json"):
        self.config_file = config_file
        self.config = self._load_config()
        self.accounts_config = self._load_accounts_config()
        self.rotation_config = self._load_rotation_config()
        
        # 账号统计信息
        self.account_stats: Dict[str, AccountStats] = {}
        self._init_account_stats()
        
        # 轮转状态
        self._round_robin_index = 0
        self._lock = threading.RLock()
        
        # Redis连接（用于持久化统计信息）
        self.redis_client = self._init_redis_client()
        
        # 加载持久化的统计信息
        self._load_persistent_stats()
        
        logger.info(f"Initialized AmazonAccountManager with {len(self.accounts_config)} accounts")
        logger.info(f"Rotation strategy: {self.rotation_config.get('strategy', 'round_robin')}")
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                
            # 检查是否是新格式配置
            if 'amazon_accounts' not in config:
                logger.warning("Old configuration format detected. Consider migrating with scripts/migrate_config.py")
                # 提供向后兼容支持
                return self._create_legacy_compatibility_config(config)
            
            return config
        except Exception as e:
            logger.error(f"Failed to load config from {self.config_file}: {e}")
            raise
    
    def _create_legacy_compatibility_config(self, old_config: Dict[str, Any]) -> Dict[str, Any]:
        """为旧配置创建兼容性适配"""
        logger.info("Creating legacy compatibility config")
        
        # 从旧配置提取信息
        amazon_login = old_config.get('amazon_login', {})
        country_profiles = old_config.get('country_profiles', {})
        browser_profile_path = old_config.get('browser_profile_path', '')
        
        # 创建默认账号配置
        default_account = {
            "enabled": True,
            "name": "Legacy Account",
            "login": {
                "email": amazon_login.get('email', ''),
                "password": amazon_login.get('password', '')
            },
            "country_profiles": country_profiles,
            "proxy": {
                "enabled": True,
                "proxy_name": "aliyun_external_proxy"
            },
            "login_state_storage": amazon_login.get('login_state_storage', {})
        }
        
        # 创建新格式配置
        new_config = old_config.copy()
        new_config["amazon_accounts"] = {"account_1": default_account}
        new_config["account_rotation"] = {
            "strategy": "round_robin",
            "enabled": False,  # 默认禁用轮转以保持兼容性
            "max_tasks_per_account": 100,
            "cooldown_minutes": 30,
            "health_check_interval": 300
        }
        
        return new_config
    
    def _load_accounts_config(self) -> Dict[str, Dict[str, Any]]:
        """加载账号配置"""
        accounts = self.config.get('amazon_accounts', {})
        if not accounts:
            logger.warning("No amazon_accounts found in configuration")
            return {}
        
        # 验证账号配置
        validated_accounts = {}
        for account_id, account_config in accounts.items():
            if self._validate_account_config(account_id, account_config):
                validated_accounts[account_id] = account_config
            else:
                logger.warning(f"Invalid configuration for account {account_id}, skipping")
        
        return validated_accounts
    
    def _validate_account_config(self, account_id: str, config: Dict[str, Any]) -> bool:
        """验证账号配置"""
        required_fields = ['enabled', 'name', 'login', 'country_profiles']
        
        for field in required_fields:
            if field not in config:
                logger.error(f"Account {account_id} missing required field: {field}")
                return False
        
        # 验证登录信息
        login = config.get('login', {})
        if not login.get('email') or not login.get('password'):
            logger.error(f"Account {account_id} missing email or password")
            return False
        
        return True
    
    def _load_rotation_config(self) -> Dict[str, Any]:
        """加载轮转配置"""
        return self.config.get('account_rotation', {
            "strategy": "round_robin",
            "enabled": True,
            "max_tasks_per_account": 100,
            "cooldown_minutes": 30,
            "health_check_interval": 300
        })
    
    def _init_account_stats(self):
        """初始化账号统计信息"""
        for account_id, account_config in self.accounts_config.items():
            self.account_stats[account_id] = AccountStats(
                account_id=account_id,
                name=account_config.get('name', account_id),
                enabled=account_config.get('enabled', True)
            )
    
    def _init_redis_client(self):
        """初始化Redis客户端用于持久化"""
        try:
            import redis
            # 尝试连接到Redis
            client = redis.Redis(host='localhost', port=6379, db=1, decode_responses=True)
            client.ping()  # 测试连接
            logger.info("Connected to Redis for account statistics persistence")
            return client
        except Exception as e:
            logger.warning(f"Failed to connect to Redis: {e}. Account stats will not be persistent.")
            return None
    
    def _load_persistent_stats(self):
        """加载持久化的统计信息"""
        if not self.redis_client:
            return
        
        try:
            for account_id in self.account_stats.keys():
                key = f"account_stats:{account_id}"
                data = self.redis_client.hgetall(key)
                if data:
                    # 更新统计信息
                    stats = self.account_stats[account_id]
                    stats.total_tasks = int(data.get('total_tasks', 0))
                    stats.successful_tasks = int(data.get('successful_tasks', 0))
                    stats.failed_tasks = int(data.get('failed_tasks', 0))
                    stats.current_tasks = int(data.get('current_tasks', 0))
                    stats.average_response_time = float(data.get('average_response_time', 0))
                    stats.health_status = data.get('health_status', 'unknown')
                    
                    if data.get('last_used'):
                        stats.last_used = datetime.fromisoformat(data['last_used'])
                    if data.get('last_health_check'):
                        stats.last_health_check = datetime.fromisoformat(data['last_health_check'])
            
            logger.info("Loaded persistent account statistics from Redis")
        except Exception as e:
            logger.error(f"Failed to load persistent stats: {e}")
    
    def _save_persistent_stats(self, account_id: str):
        """保存账号统计信息到Redis"""
        if not self.redis_client:
            return
        
        try:
            stats = self.account_stats[account_id]
            key = f"account_stats:{account_id}"
            data = {
                'total_tasks': stats.total_tasks,
                'successful_tasks': stats.successful_tasks,
                'failed_tasks': stats.failed_tasks,
                'current_tasks': stats.current_tasks,
                'average_response_time': stats.average_response_time,
                'health_status': stats.health_status
            }
            
            if stats.last_used:
                data['last_used'] = stats.last_used.isoformat()
            if stats.last_health_check:
                data['last_health_check'] = stats.last_health_check.isoformat()
            
            self.redis_client.hset(key, mapping=data)
            # 设置过期时间为30天
            self.redis_client.expire(key, 30 * 24 * 60 * 60)
        except Exception as e:
            logger.error(f"Failed to save persistent stats for {account_id}: {e}")
    
    def get_next_account(self, country: Optional[str] = None, task_metadata: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """根据轮转策略获取下一个可用账号"""
        with self._lock:
            if not self.rotation_config.get('enabled', True):
                # 轮转禁用时，返回第一个可用账号
                for account_id, stats in self.account_stats.items():
                    if stats.is_available:
                        return account_id
                return None
            
            strategy = RotationStrategy(self.rotation_config.get('strategy', 'round_robin'))
            
            if strategy == RotationStrategy.ROUND_ROBIN:
                return self._get_round_robin_account()
            elif strategy == RotationStrategy.RANDOM:
                return self._get_random_account()
            elif strategy == RotationStrategy.LEAST_USED:
                return self._get_least_used_account()
            elif strategy == RotationStrategy.HEALTH_BASED:
                return self._get_health_based_account()
            else:
                logger.warning(f"Unknown rotation strategy: {strategy}")
                return self._get_round_robin_account()
    
    def _get_round_robin_account(self) -> Optional[str]:
        """轮询策略选择账号"""
        available_accounts = [aid for aid, stats in self.account_stats.items() if stats.is_available]
        
        if not available_accounts:
            logger.warning("No available accounts for round-robin selection")
            return None
        
        # 从当前索引开始查找可用账号
        start_index = self._round_robin_index
        for i in range(len(available_accounts)):
            index = (start_index + i) % len(available_accounts)
            account_id = available_accounts[index]
            if self.account_stats[account_id].is_available:
                self._round_robin_index = (index + 1) % len(available_accounts)
                return account_id
        
        return None
    
    def _get_random_account(self) -> Optional[str]:
        """随机策略选择账号"""
        available_accounts = [aid for aid, stats in self.account_stats.items() if stats.is_available]
        
        if not available_accounts:
            logger.warning("No available accounts for random selection")
            return None
        
        return random.choice(available_accounts)
    
    def _get_least_used_account(self) -> Optional[str]:
        """最少使用策略选择账号"""
        available_accounts = [(aid, stats) for aid, stats in self.account_stats.items() if stats.is_available]
        
        if not available_accounts:
            logger.warning("No available accounts for least-used selection")
            return None
        
        # 按使用次数排序，选择使用最少的
        available_accounts.sort(key=lambda x: x[1].total_tasks)
        return available_accounts[0][0]
    
    def _get_health_based_account(self) -> Optional[str]:
        """基于健康状态的选择策略"""
        available_accounts = [(aid, stats) for aid, stats in self.account_stats.items() if stats.is_available]
        
        if not available_accounts:
            logger.warning("No available accounts for health-based selection")
            return None
        
        # 按成功率和健康状态排序
        def health_score(stats):
            base_score = stats.success_rate
            if stats.health_status == "healthy":
                base_score += 0.2
            elif stats.health_status == "unknown":
                base_score += 0.1
            # 考虑响应时间（越低越好）
            if stats.average_response_time > 0:
                base_score -= min(0.1, stats.average_response_time / 10000)
            return base_score
        
        available_accounts.sort(key=lambda x: health_score(x[1]), reverse=True)
        return available_accounts[0][0]
    
    def mark_account_used(self, account_id: str, task_id: str, task_metadata: Optional[Dict[str, Any]] = None):
        """标记账号被使用"""
        with self._lock:
            if account_id not in self.account_stats:
                logger.warning(f"Unknown account ID: {account_id}")
                return
            
            stats = self.account_stats[account_id]
            stats.current_tasks += 1
            stats.last_used = datetime.now()
            
            # 保存到Redis
            self._save_persistent_stats(account_id)
            
            logger.debug(f"Marked account {account_id} as used for task {task_id}")
    
    def mark_task_completed(self, account_id: str, task_id: str, success: bool = True, 
                          response_time: Optional[float] = None, error_message: Optional[str] = None):
        """标记任务完成"""
        with self._lock:
            if account_id not in self.account_stats:
                logger.warning(f"Unknown account ID: {account_id}")
                return
            
            stats = self.account_stats[account_id]
            stats.current_tasks = max(0, stats.current_tasks - 1)
            stats.total_tasks += 1
            
            if success:
                stats.successful_tasks += 1
            else:
                stats.failed_tasks += 1
                logger.warning(f"Task {task_id} failed for account {account_id}: {error_message}")
            
            # 更新平均响应时间
            if response_time is not None:
                if stats.average_response_time == 0:
                    stats.average_response_time = response_time
                else:
                    # 使用移动平均
                    stats.average_response_time = (stats.average_response_time * 0.8 + response_time * 0.2)
            
            # 更新错误率
            stats.error_rate = stats.failed_tasks / stats.total_tasks if stats.total_tasks > 0 else 0
            
            # 检查是否需要进入冷却状态
            max_tasks = self.rotation_config.get('max_tasks_per_account', 100)
            if stats.total_tasks >= max_tasks:
                cooldown_minutes = self.rotation_config.get('cooldown_minutes', 30)
                stats.health_status = "cooldown"
                logger.info(f"Account {account_id} entering cooldown for {cooldown_minutes} minutes")
                
                # 设置定时器恢复状态
                def restore_account():
                    time.sleep(cooldown_minutes * 60)
                    with self._lock:
                        if account_id in self.account_stats:
                            self.account_stats[account_id].health_status = "unknown"
                            logger.info(f"Account {account_id} cooldown period ended")
                
                threading.Thread(target=restore_account, daemon=True).start()
            
            # 保存到Redis
            self._save_persistent_stats(account_id)
            
            logger.debug(f"Task {task_id} completed for account {account_id}, success: {success}")
    
    def check_account_health(self, account_id: str) -> bool:
        """检查账号健康状态"""
        if account_id not in self.account_stats:
            logger.warning(f"Unknown account ID: {account_id}")
            return False
        
        stats = self.account_stats[account_id]
        
        # 简单的健康检查逻辑
        # 可以在未来扩展为更复杂的检查
        if stats.error_rate > 0.5:  # 错误率超过50%
            stats.health_status = "unhealthy"
            logger.warning(f"Account {account_id} marked as unhealthy due to high error rate: {stats.error_rate:.2%}")
            return False
        else:
            stats.health_status = "healthy"
            
        stats.last_health_check = datetime.now()
        self._save_persistent_stats(account_id)
        
        return True
    
    def get_account_config(self, account_id: str) -> Optional[Dict[str, Any]]:
        """获取指定账号的完整配置"""
        return self.accounts_config.get(account_id)
    
    def get_account_stats(self, account_id: Optional[str] = None) -> Dict[str, Any]:
        """获取账号统计信息"""
        if account_id:
            if account_id in self.account_stats:
                return self.account_stats[account_id].to_dict()
            else:
                return {}
        else:
            return {aid: stats.to_dict() for aid, stats in self.account_stats.items()}
    
    def get_available_accounts(self) -> List[str]:
        """获取所有可用账号列表"""
        return [aid for aid, stats in self.account_stats.items() if stats.is_available]
    
    def enable_account(self, account_id: str) -> bool:
        """启用账号"""
        if account_id not in self.account_stats:
            logger.warning(f"Unknown account ID: {account_id}")
            return False
        
        self.account_stats[account_id].enabled = True
        self.account_stats[account_id].health_status = "unknown"
        self._save_persistent_stats(account_id)
        
        logger.info(f"Account {account_id} enabled")
        return True
    
    def disable_account(self, account_id: str) -> bool:
        """禁用账号"""
        if account_id not in self.account_stats:
            logger.warning(f"Unknown account ID: {account_id}")
            return False
        
        self.account_stats[account_id].enabled = False
        self._save_persistent_stats(account_id)
        
        logger.info(f"Account {account_id} disabled")
        return True
    
    def get_rotation_stats(self) -> Dict[str, Any]:
        """获取轮转统计信息"""
        total_accounts = len(self.account_stats)
        available_accounts = len(self.get_available_accounts())
        enabled_accounts = len([aid for aid, stats in self.account_stats.items() if stats.enabled])
        
        return {
            "total_accounts": total_accounts,
            "enabled_accounts": enabled_accounts,
            "available_accounts": available_accounts,
            "rotation_strategy": self.rotation_config.get('strategy', 'round_robin'),
            "rotation_enabled": self.rotation_config.get('enabled', True),
            "current_round_robin_index": self._round_robin_index,
            "account_stats": self.get_account_stats()
        }

# 全局账号管理器实例
_account_manager_instance = None
_account_manager_lock = threading.Lock()

def get_account_manager(config_file: str = "server_config.json") -> AmazonAccountManager:
    """获取全局账号管理器实例（单例模式）"""
    global _account_manager_instance
    
    if _account_manager_instance is None:
        with _account_manager_lock:
            if _account_manager_instance is None:
                _account_manager_instance = AmazonAccountManager(config_file)
    
    return _account_manager_instance

def reset_account_manager():
    """重置账号管理器实例（主要用于测试）"""
    global _account_manager_instance
    with _account_manager_lock:
        _account_manager_instance = None 