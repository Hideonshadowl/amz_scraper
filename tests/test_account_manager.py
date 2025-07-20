#!/usr/bin/env python3
"""
账号管理器单元测试

测试多账号轮转、统计和健康检查功能
"""

import os
import sys
import json
import time
import unittest
import tempfile
from unittest.mock import patch, MagicMock
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.account_manager import AmazonAccountManager, RotationStrategy, AccountStats, reset_account_manager

class TestAmazonAccountManager(unittest.TestCase):
    """账号管理器测试类"""
    
    def setUp(self):
        """测试前设置"""
        # 重置全局实例
        reset_account_manager()
        
        # 创建临时配置文件
        self.test_config = {
            "amazon_accounts": {
                "account_1": {
                    "enabled": True,
                    "name": "Test Account 1",
                    "login": {
                        "email": "test1@example.com",
                        "password": "password1"
                    },
                    "country_profiles": {
                        "US": "/test/path/account1/us",
                        "UK": "/test/path/account1/uk"
                    },
                    "proxy": {
                        "enabled": True,
                        "proxy_name": "test_proxy"
                    },
                    "login_state_storage": {
                        "local_path": "./login_states/account1",
                        "cloud_path": "/opt/test/login_states/account1",
                        "state_files": {
                            "US": "amazon_state_us.json",
                            "UK": "amazon_state_uk.json"
                        }
                    }
                },
                "account_2": {
                    "enabled": True,
                    "name": "Test Account 2",
                    "login": {
                        "email": "test2@example.com",
                        "password": "password2"
                    },
                    "country_profiles": {
                        "US": "/test/path/account2/us",
                        "UK": "/test/path/account2/uk"
                    },
                    "proxy": {
                        "enabled": False
                    },
                    "login_state_storage": {
                        "local_path": "./login_states/account2",
                        "cloud_path": "/opt/test/login_states/account2",
                        "state_files": {
                            "US": "amazon_state_us.json",
                            "UK": "amazon_state_uk.json"
                        }
                    }
                },
                "account_3": {
                    "enabled": False,
                    "name": "Test Account 3 (Disabled)",
                    "login": {
                        "email": "test3@example.com",
                        "password": "password3"
                    },
                    "country_profiles": {
                        "US": "/test/path/account3/us"
                    },
                    "proxy": {
                        "enabled": True,
                        "proxy_name": "test_proxy"
                    },
                    "login_state_storage": {
                        "local_path": "./login_states/account3",
                        "cloud_path": "/opt/test/login_states/account3",
                        "state_files": {
                            "US": "amazon_state_us.json"
                        }
                    }
                }
            },
            "account_rotation": {
                "strategy": "round_robin",
                "enabled": True,
                "max_tasks_per_account": 5,  # 设置为5方便测试
                "cooldown_minutes": 1,  # 设置为1分钟方便测试
                "health_check_interval": 300
            }
        }
        
        # 创建临时配置文件
        self.temp_config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        json.dump(self.test_config, self.temp_config_file, indent=2)
        self.temp_config_file.close()
        
        # Mock Redis连接避免依赖外部服务
        with patch('redis.Redis') as mock_redis:
            mock_redis.return_value.ping.side_effect = Exception("No Redis")
            self.account_manager = AmazonAccountManager(self.temp_config_file.name)
    
    def tearDown(self):
        """测试后清理"""
        # 删除临时配置文件
        if os.path.exists(self.temp_config_file.name):
            os.unlink(self.temp_config_file.name)
        reset_account_manager()
    
    def test_load_config(self):
        """测试配置加载"""
        self.assertEqual(len(self.account_manager.accounts_config), 3)
        self.assertIn('account_1', self.account_manager.accounts_config)
        self.assertIn('account_2', self.account_manager.accounts_config)
        self.assertIn('account_3', self.account_manager.accounts_config)
        
        # 验证轮转配置
        self.assertEqual(self.account_manager.rotation_config['strategy'], 'round_robin')
        self.assertTrue(self.account_manager.rotation_config['enabled'])
    
    def test_account_stats_initialization(self):
        """测试账号统计信息初始化"""
        self.assertEqual(len(self.account_manager.account_stats), 3)
        
        # 检查account_1的统计信息
        stats1 = self.account_manager.account_stats['account_1']
        self.assertEqual(stats1.account_id, 'account_1')
        self.assertEqual(stats1.name, 'Test Account 1')
        self.assertTrue(stats1.enabled)
        self.assertEqual(stats1.total_tasks, 0)
        self.assertEqual(stats1.health_status, 'unknown')
        
        # 检查account_3（禁用的账号）
        stats3 = self.account_manager.account_stats['account_3']
        self.assertFalse(stats3.enabled)
        self.assertFalse(stats3.is_available)  # 因为被禁用
    
    def test_get_available_accounts(self):
        """测试获取可用账号列表"""
        available = self.account_manager.get_available_accounts()
        
        # 只有account_1和account_2可用（account_3被禁用）
        self.assertEqual(len(available), 2)
        self.assertIn('account_1', available)
        self.assertIn('account_2', available)
        self.assertNotIn('account_3', available)
    
    def test_round_robin_rotation(self):
        """测试轮询轮转策略"""
        # 确保策略是轮询
        self.account_manager.rotation_config['strategy'] = 'round_robin'
        
        # 获取几次账号，应该轮换
        accounts = []
        for i in range(6):
            account = self.account_manager.get_next_account()
            accounts.append(account)
        
        # 应该按轮询顺序返回
        self.assertIsNotNone(accounts[0])
        self.assertIsNotNone(accounts[1])
        # 第3个应该回到第1个（因为只有2个可用账号）
        self.assertEqual(accounts[2], accounts[0])
        self.assertEqual(accounts[3], accounts[1])
    
    def test_least_used_rotation(self):
        """测试最少使用轮转策略"""
        self.account_manager.rotation_config['strategy'] = 'least_used'
        
        # 模拟account_1使用了几次
        self.account_manager.account_stats['account_1'].total_tasks = 5
        self.account_manager.account_stats['account_2'].total_tasks = 2
        
        # 应该返回使用次数最少的account_2
        account = self.account_manager.get_next_account()
        self.assertEqual(account, 'account_2')
        
        # 如果account_2使用次数增加后，应该返回account_1
        self.account_manager.account_stats['account_2'].total_tasks = 10
        account = self.account_manager.get_next_account()
        self.assertEqual(account, 'account_1')
    
    def test_random_rotation(self):
        """测试随机轮转策略"""
        self.account_manager.rotation_config['strategy'] = 'random'
        
        # 获取多次账号，应该都是可用账号之一
        for i in range(10):
            account = self.account_manager.get_next_account()
            self.assertIn(account, ['account_1', 'account_2'])
    
    def test_health_based_rotation(self):
        """测试基于健康状态的轮转策略"""
        self.account_manager.rotation_config['strategy'] = 'health_based'
        
        # 设置不同的健康状态
        self.account_manager.account_stats['account_1'].health_status = 'healthy'
        self.account_manager.account_stats['account_1'].total_tasks = 10
        self.account_manager.account_stats['account_1'].successful_tasks = 9
        
        self.account_manager.account_stats['account_2'].health_status = 'unknown'
        self.account_manager.account_stats['account_2'].total_tasks = 10
        self.account_manager.account_stats['account_2'].successful_tasks = 6
        
        # 应该选择健康状态更好的account_1
        account = self.account_manager.get_next_account()
        self.assertEqual(account, 'account_1')
    
    def test_mark_account_used(self):
        """测试标记账号使用"""
        account_id = 'account_1'
        task_id = 'test_task_1'
        
        # 标记使用前
        stats_before = self.account_manager.account_stats[account_id]
        self.assertEqual(stats_before.current_tasks, 0)
        self.assertIsNone(stats_before.last_used)
        
        # 标记使用
        self.account_manager.mark_account_used(account_id, task_id)
        
        # 验证状态变化
        stats_after = self.account_manager.account_stats[account_id]
        self.assertEqual(stats_after.current_tasks, 1)
        self.assertIsNotNone(stats_after.last_used)
    
    def test_mark_task_completed(self):
        """测试标记任务完成"""
        account_id = 'account_1'
        task_id = 'test_task_1'
        
        # 首先标记使用
        self.account_manager.mark_account_used(account_id, task_id)
        
        # 标记成功完成
        self.account_manager.mark_task_completed(account_id, task_id, success=True, response_time=1.5)
        
        stats = self.account_manager.account_stats[account_id]
        self.assertEqual(stats.current_tasks, 0)  # 应该减回0
        self.assertEqual(stats.total_tasks, 1)
        self.assertEqual(stats.successful_tasks, 1)
        self.assertEqual(stats.failed_tasks, 0)
        self.assertEqual(stats.success_rate, 1.0)
        self.assertEqual(stats.average_response_time, 1.5)
        
        # 标记失败完成
        self.account_manager.mark_account_used(account_id, 'test_task_2')
        self.account_manager.mark_task_completed(account_id, 'test_task_2', success=False, error_message="Test error")
        
        self.assertEqual(stats.total_tasks, 2)
        self.assertEqual(stats.successful_tasks, 1)
        self.assertEqual(stats.failed_tasks, 1)
        self.assertEqual(stats.success_rate, 0.5)
        self.assertEqual(stats.error_rate, 0.5)
    
    def test_account_cooldown(self):
        """测试账号冷却机制"""
        account_id = 'account_1'
        max_tasks = self.account_manager.rotation_config['max_tasks_per_account']  # 5
        
        # 执行足够多的任务触发冷却
        for i in range(max_tasks):
            self.account_manager.mark_account_used(account_id, f'task_{i}')
            self.account_manager.mark_task_completed(account_id, f'task_{i}', success=True)
        
        # 检查是否进入冷却状态
        stats = self.account_manager.account_stats[account_id]
        self.assertEqual(stats.health_status, 'cooldown')
        self.assertFalse(stats.is_available)  # 冷却期间不可用
    
    def test_health_check(self):
        """测试健康检查"""
        account_id = 'account_1'
        
        # 模拟高错误率
        stats = self.account_manager.account_stats[account_id]
        stats.total_tasks = 10
        stats.failed_tasks = 6  # 60%错误率
        stats.error_rate = 0.6
        
        # 健康检查应该返回False
        healthy = self.account_manager.check_account_health(account_id)
        self.assertFalse(healthy)
        self.assertEqual(stats.health_status, 'unhealthy')
        
        # 模拟低错误率
        stats.failed_tasks = 2  # 20%错误率
        stats.error_rate = 0.2
        
        # 健康检查应该返回True
        healthy = self.account_manager.check_account_health(account_id)
        self.assertTrue(healthy)
        self.assertEqual(stats.health_status, 'healthy')
    
    def test_enable_disable_account(self):
        """测试启用/禁用账号"""
        account_id = 'account_3'  # 默认禁用
        
        # 确认初始状态
        self.assertFalse(self.account_manager.account_stats[account_id].enabled)
        self.assertNotIn(account_id, self.account_manager.get_available_accounts())
        
        # 启用账号
        result = self.account_manager.enable_account(account_id)
        self.assertTrue(result)
        self.assertTrue(self.account_manager.account_stats[account_id].enabled)
        self.assertIn(account_id, self.account_manager.get_available_accounts())
        
        # 禁用账号
        result = self.account_manager.disable_account(account_id)
        self.assertTrue(result)
        self.assertFalse(self.account_manager.account_stats[account_id].enabled)
        self.assertNotIn(account_id, self.account_manager.get_available_accounts())
    
    def test_get_account_config(self):
        """测试获取账号配置"""
        config = self.account_manager.get_account_config('account_1')
        self.assertIsNotNone(config)
        self.assertEqual(config['name'], 'Test Account 1')
        self.assertEqual(config['login']['email'], 'test1@example.com')
        
        # 测试不存在的账号
        config = self.account_manager.get_account_config('nonexistent')
        self.assertIsNone(config)
    
    def test_get_account_stats(self):
        """测试获取账号统计信息"""
        # 获取单个账号统计
        stats = self.account_manager.get_account_stats('account_1')
        self.assertIsInstance(stats, dict)
        self.assertEqual(stats['account_id'], 'account_1')
        self.assertEqual(stats['name'], 'Test Account 1')
        
        # 获取所有账号统计
        all_stats = self.account_manager.get_account_stats()
        self.assertEqual(len(all_stats), 3)
        self.assertIn('account_1', all_stats)
        self.assertIn('account_2', all_stats)
        self.assertIn('account_3', all_stats)
    
    def test_get_rotation_stats(self):
        """测试获取轮转统计信息"""
        rotation_stats = self.account_manager.get_rotation_stats()
        
        self.assertEqual(rotation_stats['total_accounts'], 3)
        self.assertEqual(rotation_stats['enabled_accounts'], 2)  # account_1, account_2
        self.assertEqual(rotation_stats['available_accounts'], 2)
        self.assertEqual(rotation_stats['rotation_strategy'], 'round_robin')
        self.assertTrue(rotation_stats['rotation_enabled'])
        self.assertIn('account_stats', rotation_stats)
    
    def test_rotation_disabled(self):
        """测试轮转禁用时的行为"""
        # 禁用轮转
        self.account_manager.rotation_config['enabled'] = False
        
        # 应该总是返回第一个可用账号
        accounts = []
        for i in range(5):
            account = self.account_manager.get_next_account()
            accounts.append(account)
        
        # 所有返回的账号应该相同（第一个可用的）
        first_account = accounts[0]
        for account in accounts:
            self.assertEqual(account, first_account)

class TestLegacyCompatibility(unittest.TestCase):
    """测试向后兼容性"""
    
    def setUp(self):
        """设置旧格式配置"""
        reset_account_manager()
        
        # 创建旧格式配置
        self.legacy_config = {
            "amazon_login": {
                "email": "legacy@example.com",
                "password": "legacy_password",
                "login_state_storage": {
                    "local_path": "./login_states",
                    "cloud_path": "/opt/yuwen-scrawler/login_states",
                    "state_files": {
                        "US": "amazon_state_us.json",
                        "UK": "amazon_state_uk.json"
                    }
                }
            },
            "country_profiles": {
                "US": "/legacy/path/us",
                "UK": "/legacy/path/uk"
            },
            "browser_profile_path": "/legacy/browser/path"
        }
        
        # 创建临时配置文件
        self.temp_config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        json.dump(self.legacy_config, self.temp_config_file, indent=2)
        self.temp_config_file.close()
    
    def tearDown(self):
        """清理"""
        if os.path.exists(self.temp_config_file.name):
            os.unlink(self.temp_config_file.name)
        reset_account_manager()
    
    def test_legacy_config_compatibility(self):
        """测试旧配置的兼容性处理"""
        with patch('redis.Redis') as mock_redis:
            mock_redis.return_value.ping.side_effect = Exception("No Redis")
            manager = AmazonAccountManager(self.temp_config_file.name)
        
        # 应该自动创建兼容性配置
        self.assertIn('amazon_accounts', manager.config)
        self.assertIn('account_1', manager.accounts_config)
        
        # 检查自动生成的账号配置
        account1_config = manager.accounts_config['account_1']
        self.assertEqual(account1_config['name'], 'Legacy Account')
        self.assertEqual(account1_config['login']['email'], 'legacy@example.com')
        
        # 轮转应该默认禁用以保持兼容性
        self.assertFalse(manager.rotation_config['enabled'])

def run_basic_test():
    """运行基本功能测试"""
    print("Running basic account manager test...")
    
    # 创建测试配置
    test_config = {
        "amazon_accounts": {
            "test_account": {
                "enabled": True,
                "name": "Basic Test Account",
                "login": {
                    "email": "test@example.com",
                    "password": "test_password"
                },
                "country_profiles": {
                    "US": "/test/path/us"
                },
                "proxy": {
                    "enabled": False
                }
            }
        },
        "account_rotation": {
            "strategy": "round_robin",
            "enabled": True,
            "max_tasks_per_account": 100,
            "cooldown_minutes": 30,
            "health_check_interval": 300
        }
    }
    
    # 创建临时配置文件
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(test_config, f, indent=2)
        config_file = f.name
    
    try:
        # Mock Redis以避免依赖
        with patch('redis.Redis') as mock_redis:
            mock_redis.return_value.ping.side_effect = Exception("No Redis")
            
            # 创建账号管理器
            manager = AmazonAccountManager(config_file)
            
            print(f"✓ Loaded {len(manager.accounts_config)} accounts")
            print(f"✓ Rotation strategy: {manager.rotation_config['strategy']}")
            
            # 测试获取账号
            account = manager.get_next_account()
            print(f"✓ Selected account: {account}")
            
            # 测试标记使用
            manager.mark_account_used(account, "test_task")
            print("✓ Marked account as used")
            
            # 测试完成任务
            manager.mark_task_completed(account, "test_task", success=True, response_time=1.2)
            print("✓ Marked task as completed")
            
            # 获取统计信息
            stats = manager.get_account_stats(account)
            print(f"✓ Account stats: {stats['total_tasks']} tasks, {stats['success_rate']:.2%} success rate")
            
            print("✅ Basic test passed!")
            
    finally:
        # 清理临时文件
        if os.path.exists(config_file):
            os.unlink(config_file)
        reset_account_manager()

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Test account manager')
    parser.add_argument('--basic', action='store_true', help='Run basic functionality test')
    parser.add_argument('--unittest', action='store_true', help='Run unit tests')
    
    args = parser.parse_args()
    
    if args.basic:
        run_basic_test()
    elif args.unittest:
        unittest.main(argv=[''])
    else:
        # 默认运行基本测试
        run_basic_test()
        print("\nTo run full unit tests, use: python test/test_account_manager.py --unittest") 