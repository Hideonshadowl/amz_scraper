#!/usr/bin/env python3
"""
WebDriver多账号功能测试

测试WebDriver utils对多账号的支持
"""

import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.account_manager import reset_account_manager
from utils import webdriver_utils

class TestWebDriverMultiAccount(unittest.TestCase):
    """WebDriver多账号测试类"""
    
    def setUp(self):
        """测试前设置"""
        # 重置全局实例
        reset_account_manager()
        
        # 创建测试配置
        self.test_config = {
            "amazon_accounts": {
                "test_account_1": {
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
                    }
                },
                "test_account_2": {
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
                    }
                }
            },
            "account_rotation": {
                "strategy": "round_robin",
                "enabled": True,
                "max_tasks_per_account": 100,
                "cooldown_minutes": 30,
                "health_check_interval": 300
            },
            # Legacy config for fallback
            "browser_profile_path": "/legacy/browser/path",
            "country_profiles": {
                "US": "/legacy/path/us",
                "UK": "/legacy/path/uk"
            },
            "default_country": "US"
        }
        
        # 创建临时配置文件
        self.temp_config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        json.dump(self.test_config, self.temp_config_file, indent=2)
        self.temp_config_file.close()
        
        # 清空config缓存
        webdriver_utils._config_cache = None
    
    def tearDown(self):
        """测试后清理"""
        # 删除临时配置文件
        if os.path.exists(self.temp_config_file.name):
            os.unlink(self.temp_config_file.name)
        reset_account_manager()
        webdriver_utils._config_cache = None
    
    @patch('utils.webdriver_utils.webdriver')
    @patch('utils.webdriver_utils._launch_native_chrome')
    @patch('redis.Redis')
    def test_create_driver_with_specific_account(self, mock_redis, mock_launch_chrome, mock_webdriver):
        """测试使用指定账号创建WebDriver"""
        # Mock Redis连接失败
        mock_redis.return_value.ping.side_effect = Exception("No Redis")
        
        # Mock Chrome启动
        mock_launch_chrome.return_value = (MagicMock(), 9222)
        
        # Mock WebDriver
        mock_driver = MagicMock()
        mock_webdriver.Chrome.return_value = mock_driver
        
        # Mock配置加载
        with patch('utils.webdriver_utils.load_webdriver_config') as mock_load_config:
            mock_load_config.return_value = self.test_config
            
            # Mock路径检查函数
            with patch('utils.webdriver_utils.get_correct_chromedriver_path') as mock_chromedriver_path:
                mock_chromedriver_path.return_value = '/usr/bin/chromedriver'
                
                # Mock登录相关函数
                with patch('utils.webdriver_utils._is_signed_in') as mock_is_signed_in:
                    mock_is_signed_in.return_value = True
                    
                    # 调用create_chrome_driver，指定账号
                    driver = webdriver_utils.create_chrome_driver(
                        country='US',
                        account_id='test_account_1'
                    )
                    
                    # 验证结果
                    self.assertIsNotNone(driver)
                    self.assertEqual(driver._account_id, 'test_account_1')
                    
                    # 验证Chrome启动时使用了正确的profile路径
                    mock_launch_chrome.assert_called_once()
                    # 检查传递给_launch_native_chrome的user_data_dir参数
                    call_args = mock_launch_chrome.call_args
                    if call_args and 'user_data_dir' in call_args.kwargs:
                        self.assertEqual(call_args.kwargs['user_data_dir'], '/test/path/account1/us')
    
    @patch('utils.webdriver_utils.webdriver')
    @patch('utils.webdriver_utils._launch_native_chrome')
    @patch('redis.Redis')
    def test_auto_account_selection(self, mock_redis, mock_launch_chrome, mock_webdriver):
        """测试自动账号选择"""
        # Mock Redis连接失败
        mock_redis.return_value.ping.side_effect = Exception("No Redis")
        
        # Mock Chrome启动
        mock_launch_chrome.return_value = (MagicMock(), 9222)
        
        # Mock WebDriver
        mock_driver = MagicMock()
        mock_webdriver.Chrome.return_value = mock_driver
        
        # Mock配置加载
        with patch('utils.webdriver_utils.load_webdriver_config') as mock_load_config:
            mock_load_config.return_value = self.test_config
            
            # Mock路径检查函数
            with patch('utils.webdriver_utils.get_correct_chromedriver_path') as mock_chromedriver_path:
                mock_chromedriver_path.return_value = '/usr/bin/chromedriver'
                
                # Mock登录相关函数
                with patch('utils.webdriver_utils._is_signed_in') as mock_is_signed_in:
                    mock_is_signed_in.return_value = True
                    
                    # 调用create_chrome_driver，不指定账号（自动选择）
                    driver = webdriver_utils.create_chrome_driver(country='US')
                    
                    # 验证结果
                    self.assertIsNotNone(driver)
                    # 应该自动选择了一个账号
                    self.assertIsNotNone(getattr(driver, '_account_id', None))
    
    def test_get_login_credentials_with_account_config(self):
        """测试使用账号配置获取登录凭据"""
        account_config = {
            "login": {
                "email": "test@example.com",
                "password": "testpass123"
            }
        }
        
        email, password = webdriver_utils._get_login_credentials(account_config=account_config)
        
        self.assertEqual(email, "test@example.com")
        self.assertEqual(password, "testpass123")
    
    def test_get_login_credentials_fallback(self):
        """测试登录凭据回退机制"""
        # 测试环境变量回退
        with patch.dict(os.environ, {'AMAZON_EMAIL': 'env@example.com', 'AMAZON_PASSWORD': 'envpass'}):
            email, password = webdriver_utils._get_login_credentials()
            self.assertEqual(email, "env@example.com")
            self.assertEqual(password, "envpass")
        
        # 测试默认回退
        with patch.dict(os.environ, {}, clear=True):
            with patch('utils.webdriver_utils.load_webdriver_config') as mock_load_config:
                mock_load_config.side_effect = Exception("No config")
                email, password = webdriver_utils._get_login_credentials()
                # 应该使用默认值
                self.assertIsInstance(email, str)
                self.assertIsInstance(password, str)
    
    def test_mark_account_task_completed(self):
        """测试标记账号任务完成"""
        # Mock账号管理器
        with patch('utils.webdriver_utils.get_account_manager') as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            
            # 调用函数
            webdriver_utils.mark_account_task_completed(
                account_id='test_account_1',
                task_id='test_task',
                success=True,
                response_time=1.5
            )
            
            # 验证调用
            mock_manager.mark_task_completed.assert_called_once_with(
                account_id='test_account_1',
                task_id='test_task',
                success=True,
                response_time=1.5,
                error_message=None
            )
    
    def test_get_account_from_driver(self):
        """测试从driver实例获取账号ID"""
        # 创建Mock driver
        mock_driver = MagicMock()
        mock_driver._account_id = 'test_account_1'
        
        account_id = webdriver_utils.get_account_from_driver(mock_driver)
        self.assertEqual(account_id, 'test_account_1')
        
        # 测试没有账号ID的情况
        mock_driver_no_account = MagicMock()
        delattr(mock_driver_no_account, '_account_id')
        
        account_id = webdriver_utils.get_account_from_driver(mock_driver_no_account)
        self.assertIsNone(account_id)

def run_basic_test():
    """运行基本功能测试"""
    print("Running basic WebDriver multi-account test...")
    
    # 简单的功能测试
    test_config = {
        "login": {
            "email": "test@example.com",
            "password": "test123"
        }
    }
    
    try:
        # 测试登录凭据获取
        email, password = webdriver_utils._get_login_credentials(account_config=test_config)
        print(f"✓ Credentials: {email} / {'*' * len(password)}")
        
        # 测试账号任务完成标记
        webdriver_utils.mark_account_task_completed('test_account', 'test_task', True, 1.0)
        print("✓ Task completion marking works")
        
        print("✅ Basic WebDriver multi-account test passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False
    
    return True

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Test WebDriver multi-account functionality')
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
        print("\nTo run full unit tests, use: python test/test_webdriver_multi_account.py --unittest") 