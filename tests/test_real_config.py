#!/usr/bin/env python3
"""
使用真实配置的账号管理器测试

测试账号管理器是否能正确加载和使用迁移后的配置
"""

import os
import sys

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.account_manager import get_account_manager, reset_account_manager
from utils.logging_utils import get_logger

logger = get_logger(__name__)

def test_real_config():
    """测试使用真实配置文件"""
    print("🔄 Testing account manager with real configuration...")
    
    try:
        # 重置实例以确保重新加载配置
        reset_account_manager()
        
        # 创建账号管理器（使用项目根目录的server_config.json）
        manager = get_account_manager("server_config.json")
        
        print(f"✅ Account manager initialized successfully")
        print(f"📊 Loaded {len(manager.accounts_config)} account(s)")
        
        # 显示账号信息
        for account_id, account_config in manager.accounts_config.items():
            print(f"   • {account_id}: {account_config.get('name', 'Unknown')} ({'enabled' if account_config.get('enabled') else 'disabled'})")
        
        # 测试轮转配置
        rotation_config = manager.rotation_config
        print(f"🔄 Rotation strategy: {rotation_config.get('strategy', 'unknown')}")
        print(f"🔄 Rotation enabled: {rotation_config.get('enabled', False)}")
        
        # 测试账号选择
        selected_account = manager.get_next_account(country='US')
        if selected_account:
            print(f"🎯 Auto-selected account: {selected_account}")
            
            # 获取账号配置
            account_config = manager.get_account_config(selected_account)
            if account_config:
                print(f"   • Login email: {account_config['login']['email']}")
                print(f"   • Countries: {list(account_config['country_profiles'].keys())}")
                proxy_config = account_config.get('proxy', {})
                print(f"   • Proxy enabled: {proxy_config.get('enabled', False)}")
                if proxy_config.get('enabled'):
                    print(f"   • Proxy name: {proxy_config.get('proxy_name', 'N/A')}")
        else:
            print("⚠️  No account selected")
        
        # 测试账号统计
        available_accounts = manager.get_available_accounts()
        print(f"📈 Available accounts: {len(available_accounts)}")
        
        # 测试轮转统计
        rotation_stats = manager.get_rotation_stats()
        print(f"📊 Rotation stats:")
        print(f"   • Total accounts: {rotation_stats['total_accounts']}")
        print(f"   • Enabled accounts: {rotation_stats['enabled_accounts']}")
        print(f"   • Available accounts: {rotation_stats['available_accounts']}")
        
        print("✅ All tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_webdriver_integration():
    """测试WebDriver集成"""
    print("\n🔄 Testing WebDriver integration...")
    
    try:
        from utils import webdriver_utils
        
        # 测试获取登录凭据（不指定账号，应该使用默认账号）
        email, password = webdriver_utils._get_login_credentials()
        print(f"✅ Default credentials: {email} / {'*' * len(password)}")
        
        # 测试使用特定账号配置
        reset_account_manager()
        manager = get_account_manager("server_config.json")
        
        # 获取第一个可用账号
        available_accounts = manager.get_available_accounts()
        if available_accounts:
            account_id = available_accounts[0]
            account_config = manager.get_account_config(account_id)
            
            if account_config:
                email, password = webdriver_utils._get_login_credentials(account_config=account_config)
                print(f"✅ Account-specific credentials: {email} / {'*' * len(password)}")
            else:
                print("⚠️  No account config found")
        else:
            print("⚠️  No available accounts")
        
        print("✅ WebDriver integration test passed!")
        return True
        
    except Exception as e:
        print(f"❌ WebDriver integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_backward_compatibility():
    """测试向后兼容性"""
    print("\n🔄 Testing backward compatibility...")
    
    try:
        # 测试旧格式配置的处理
        reset_account_manager()
        manager = get_account_manager("server_config.json")
        
        # 检查legacy config是否存在
        legacy_config = manager.config.get('_legacy_config')
        if legacy_config:
            print("✅ Legacy configuration preserved")
            print(f"   • Legacy email: {legacy_config.get('amazon_login', {}).get('email', 'N/A')}")
            print(f"   • Legacy countries: {list(legacy_config.get('country_profiles', {}).keys())}")
        else:
            print("ℹ️  No legacy configuration (this is normal for new setups)")
        
        # 检查原配置字段是否仍然存在
        if 'amazon_login' in manager.config:
            print("✅ Original amazon_login field preserved")
        
        if 'country_profiles' in manager.config:
            print("✅ Original country_profiles field preserved")
        
        print("✅ Backward compatibility test passed!")
        return True
        
    except Exception as e:
        print(f"❌ Backward compatibility test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主测试函数"""
    print("🚀 Starting real configuration tests...\n")
    
    results = []
    
    # 运行各项测试
    results.append(("Account Manager Basic", test_real_config()))
    results.append(("WebDriver Integration", test_webdriver_integration()))
    results.append(("Backward Compatibility", test_backward_compatibility()))
    
    # 显示结果
    print("\n" + "="*50)
    print("📋 Test Results Summary:")
    print("="*50)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
    
    # 总体结果
    all_passed = all(result[1] for result in results)
    if all_passed:
        print("\n🎉 All tests passed! Multi-account system is ready.")
    else:
        print("\n⚠️  Some tests failed. Please check the errors above.")
    
    return all_passed

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1) 