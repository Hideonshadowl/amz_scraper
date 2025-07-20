#!/usr/bin/env python3
"""
代理系统测试脚本

用于测试代理IP配置模块的各项功能，包括：
- vmess链接解析
- 代理健康检查
- 代理轮换策略
- WebDriver集成
"""

import sys
import os
import json
import argparse
from typing import Dict, Any

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_vmess_parsing():
    """测试vmess链接解析功能"""
    print("=== 测试vmess链接解析 ===")
    
    # 使用您提供的vmess链接
    vmess_url = "vmess://ewogICJ2IjogIjIiLAogICJwcyI6ICJ3dWxhYmluZ191czI0MDYuenlmLm1vbnN0ZXIiLAogICJhZGQiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicG9ydCI6ICI0NDMiLAogICJpZCI6ICJiNDNiMjM0Ni1kZTI3LTQ1NmEtOWZhZC0wZTEyODBlMDZiMDMiLAogICJhaWQiOiAiMCIsCiAgIm5ldCI6ICJ3cyIsCiAgInR5cGUiOiAibm9uZSIsCiAgImhvc3QiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicGF0aCI6ICIvNDQ3Yzg5ZDU5YjIvIiwKICAidGxzIjogInRscyIKfQo="
    
    try:
        from utils.proxy_utils import VmessParser
        
        # 解析vmess链接
        parsed_config = VmessParser.parse_vmess_url(vmess_url)
        if parsed_config:
            print("✅ vmess链接解析成功:")
            print(f"   服务器: {parsed_config.get('add')}")
            print(f"   端口: {parsed_config.get('port')}")
            print(f"   ID: {parsed_config.get('id')}")
            print(f"   备注: {parsed_config.get('ps')}")
            print(f"   网络: {parsed_config.get('net')}")
            print(f"   TLS: {parsed_config.get('tls')}")
        else:
            print("❌ vmess链接解析失败")
            return False
        
        # 转换为代理配置
        proxy = VmessParser.vmess_to_proxy_config(vmess_url, "test_vmess")
        if proxy:
            print("✅ 转换为代理配置成功:")
            print(f"   名称: {proxy.name}")
            print(f"   类型: {proxy.proxy_type.value}")
            print(f"   主机: {proxy.host}")
            print(f"   端口: {proxy.port}")
        else:
            print("❌ 转换为代理配置失败")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ vmess解析测试失败: {e}")
        return False


def test_proxy_config_loading():
    """测试代理配置加载"""
    print("\n=== 测试代理配置加载 ===")
    
    try:
        from utils.proxy_utils import ProxyManager
        
        # 测试配置文件是否存在
        config_files = ['server_config.json', 'server_config_proxy_example.json']
        config_file = None
        
        for file in config_files:
            if os.path.exists(file):
                config_file = file
                break
        
        if not config_file:
            print("⚠️  未找到配置文件，创建测试配置...")
            return create_test_config()
        
        print(f"📁 使用配置文件: {config_file}")
        
        # 创建代理管理器
        manager = ProxyManager(config_file)
        
        print(f"✅ 代理管理器初始化成功")
        print(f"   策略: {manager.strategy.value}")
        print(f"   代理数量: {len(manager.proxies)}")
        
        # 显示代理详情
        for proxy in manager.proxies:
            print(f"   - {proxy.name}: {proxy.proxy_type.value}://{proxy.host}:{proxy.port} ({proxy.country})")
        
        return True
        
    except Exception as e:
        print(f"❌ 代理配置加载测试失败: {e}")
        return False


def create_test_config():
    """创建测试配置文件"""
    print("创建测试配置文件...")
    
    test_config = {
        "proxy_config": {
            "strategy": "random",
            "health_check": {
                "enabled": True,
                "interval_minutes": 30,
                "timeout_seconds": 10
            },
            "proxies": [
                {
                    "name": "test_http_proxy",
                    "type": "http",
                    "host": "proxy.example.com",
                    "port": 8080,
                    "username": None,
                    "password": None,
                    "country": "US",
                    "active": False
                }
            ]
        }
    }
    
    with open('test_proxy_config.json', 'w', encoding='utf-8') as f:
        json.dump(test_config, f, ensure_ascii=False, indent=2)
    
    print("✅ 测试配置文件已创建: test_proxy_config.json")
    return True


def test_proxy_strategies():
    """测试代理轮换策略"""
    print("\n=== 测试代理轮换策略 ===")
    
    try:
        from utils.proxy_utils import ProxyManager, ProxyStrategy, ProxyConfig, ProxyType
        
        # 创建测试代理
        test_proxies = [
            ProxyConfig("proxy1", ProxyType.HTTP, "host1.com", 8080, country="US"),
            ProxyConfig("proxy2", ProxyType.SOCKS5, "host2.com", 1080, country="UK"),
            ProxyConfig("proxy3", ProxyType.HTTP, "host3.com", 8080, country="US"),
        ]
        
        manager = ProxyManager()
        manager.proxies = test_proxies
        manager._build_country_proxy_map()
        
        # 测试不同策略
        strategies = [
            ProxyStrategy.FIXED,
            ProxyStrategy.RANDOM,
            ProxyStrategy.ROUND_ROBIN,
            ProxyStrategy.COUNTRY_BASED
        ]
        
        for strategy in strategies:
            print(f"\n🔄 测试策略: {strategy.value}")
            manager.strategy = strategy
            
            for i in range(3):
                proxy = manager.get_proxy_for_country("US")
                if proxy:
                    print(f"   第{i+1}次获取: {proxy.name}")
                else:
                    print(f"   第{i+1}次获取: 无代理")
        
        return True
        
    except Exception as e:
        print(f"❌ 代理策略测试失败: {e}")
        return False


def test_webdriver_integration():
    """测试WebDriver集成"""
    print("\n=== 测试WebDriver集成 ===")
    
    try:
        # 创建一个临时配置文件
        test_config = {
            "proxy_config": {
                "strategy": "none"  # 暂时不使用代理，避免真实网络问题
            }
        }
        
        with open('temp_test_config.json', 'w', encoding='utf-8') as f:
            json.dump(test_config, f)
        
        # 测试Chrome选项创建
        from utils.webdriver_utils import create_chrome_options
        
        options = create_chrome_options(country='US')
        
        print("✅ Chrome选项创建成功")
        print(f"   参数数量: {len(options.arguments)}")
        
        # 清理临时文件
        if os.path.exists('temp_test_config.json'):
            os.remove('temp_test_config.json')
        
        return True
        
    except Exception as e:
        print(f"❌ WebDriver集成测试失败: {e}")
        return False


def test_proxy_health_check():
    """测试代理健康检查（使用公共测试代理）"""
    print("\n=== 测试代理健康检查 ===")
    
    try:
        from utils.proxy_utils import ProxyConfig, ProxyType, ProxyHealthChecker
        
        # 使用公共测试代理（这些可能不一定可用）
        test_proxies = [
            ProxyConfig("test_public_proxy", ProxyType.HTTP, "httpbin.org", 80)
        ]
        
        for proxy in test_proxies:
            print(f"🔍 检查代理: {proxy.name}")
            
            # 首先检查连通性
            is_connected = ProxyHealthChecker.check_proxy_connectivity(proxy.host, proxy.port)
            print(f"   连通性: {'✅ 可连接' if is_connected else '❌ 无法连接'}")
            
            if is_connected:
                # 如果连通，则进行健康检查
                is_healthy, response_time = ProxyHealthChecker.check_proxy_health(proxy, timeout=5)
                print(f"   健康状态: {'✅ 健康' if is_healthy else '❌ 不健康'}")
                if response_time > 0:
                    print(f"   响应时间: {response_time:.2f}秒")
        
        print("ℹ️  注意: 公共代理测试结果仅供参考")
        return True
        
    except Exception as e:
        print(f"❌ 代理健康检查测试失败: {e}")
        return False


def test_proxy_browser_connection():
    """测试代理浏览器连接 - 使用server_config.json中配置的代理打开浏览器并验证IP"""
    print("\n=== 测试代理浏览器连接 ===")
    
    try:
        import time
        from utils.proxy_utils import ProxyManager, ProxyConfig, ProxyType
        from utils.webdriver_utils import create_chrome_driver, cleanup_webdriver
        
        print("🔧 读取代理配置...")
        
        # 检查server_config.json是否存在
        config_file = 'server_config.json'
        if not os.path.exists(config_file):
            print(f"❌ 配置文件不存在: {config_file}")
            return False
        
        # 读取配置文件中的代理信息
        with open(config_file, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        
        proxy_config = config_data.get('proxy_config', {})
        if not proxy_config or not proxy_config.get('proxies'):
            print("❌ 配置文件中没有找到代理配置")
            return False
        
        # 显示配置的代理信息
        proxies = proxy_config.get('proxies', [])
        active_proxies = [p for p in proxies if p.get('active', True)]
        
        if not active_proxies:
            print("❌ 没有找到活动的代理配置")
            return False
        
        print("📋 找到以下活动代理:")
        for i, proxy in enumerate(active_proxies):
            print(f"   {i+1}. {proxy['name']}: {proxy['type']}://{proxy['host']}:{proxy['port']} ({proxy.get('country', 'Unknown')})")
        
        # 询问用户是否继续
        choice = input(f"\n使用配置文件中的代理进行测试? (y/n): ").strip().lower()
        if choice != 'y':
            print("❌ 用户取消测试")
            return False
        
        print("\n🌐 创建代理管理器...")
        manager = ProxyManager(config_file)
        
        # 获取代理
        proxy = manager.get_proxy_for_country("US")
        if not proxy:
            print("❌ 未找到可用的代理配置")
            return False
        
        print(f"✅ 使用代理: {proxy.name} ({proxy.host}:{proxy.port})")
        
        print("\n🔧 初始化WebDriver...")
        driver = None
        
        try:
            # 创建带代理的WebDriver
            driver = create_chrome_driver(country="US", headless=False)
            if not driver:
                print("❌ WebDriver初始化失败")
                return False
            
            print("✅ WebDriver初始化成功")
            print("🌍 浏览器已打开，正在访问IP检查网站...")
            
            # 访问IP检查网站
            test_urls = [
                "http://httpbin.org/ip",  # 显示当前IP
                "http://icanhazip.com",   # 简单IP显示
                "https://ipinfo.io/json"  # 详细IP信息
            ]
            
            for i, url in enumerate(test_urls, 1):
                try:
                    print(f"\n📍 测试网站 {i}: {url}")
                    driver.get(url)
                    time.sleep(3)  # 等待页面加载
                    
                    # 获取页面内容
                    page_content = driver.page_source
                    print(f"✅ 页面加载成功")
                    
                    # 尝试从页面中提取IP信息
                    if "httpbin.org" in url:
                        # httpbin.org返回JSON格式
                        try:
                            import re
                            ip_match = re.search(r'"origin":\s*"([^"]+)"', page_content)
                            if ip_match:
                                ip = ip_match.group(1)
                                print(f"   🌐 检测到IP: {ip}")
                            else:
                                print("   ⚠️  无法从页面中提取IP信息")
                        except:
                            print("   ⚠️  IP信息解析失败")
                    
                    elif "icanhazip.com" in url:
                        # icanhazip.com直接返回IP
                        try:
                            import re
                            # 从body标签中提取IP
                            ip_match = re.search(r'<body[^>]*>([^<]+)</body>', page_content)
                            if ip_match:
                                ip = ip_match.group(1).strip()
                                print(f"   🌐 检测到IP: {ip}")
                            else:
                                print("   ⚠️  无法从页面中提取IP信息")
                        except:
                            print("   ⚠️  IP信息解析失败")
                    
                    elif "ipinfo.io" in url:
                        # ipinfo.io返回JSON格式
                        try:
                            import re
                            ip_match = re.search(r'"ip":\s*"([^"]+)"', page_content)
                            if ip_match:
                                ip = ip_match.group(1)
                                print(f"   🌐 检测到IP: {ip}")
                                
                                # 尝试提取地理位置信息
                                city_match = re.search(r'"city":\s*"([^"]+)"', page_content)
                                country_match = re.search(r'"country":\s*"([^"]+)"', page_content)
                                if city_match and country_match:
                                    city = city_match.group(1)
                                    country = country_match.group(1)
                                    print(f"   📍 地理位置: {city}, {country}")
                            else:
                                print("   ⚠️  无法从页面中提取IP信息")
                        except:
                            print("   ⚠️  IP信息解析失败")
                    
                    # 如果是第一个网站，暂停让用户观察
                    if i == 1:
                        print("\n⏸️  浏览器将保持打开状态5秒，您可以观察页面内容...")
                        time.sleep(5)
                    
                except Exception as e:
                    print(f"   ❌ 访问失败: {e}")
                    continue
            
            print(f"\n✅ 代理浏览器测试完成")
            print("📊 测试总结:")
            print(f"   - 代理配置: {proxy.name}")
            print(f"   - 代理地址: {proxy.host}:{proxy.port}")
            print(f"   - 浏览器: Chrome (WebDriver)")
            print(f"   - 测试网站: {len(test_urls)} 个")
            
            return True
            
        except Exception as e:
            print(f"❌ 浏览器测试过程中出错: {e}")
            return False
            
        finally:
            # 清理WebDriver
            if driver:
                print("\n🧹 正在关闭浏览器...")
                try:
                    cleanup_webdriver(driver)
                    print("✅ 浏览器已关闭")
                except Exception as e:
                    print(f"⚠️  关闭浏览器时出错: {e}")
            
    except Exception as e:
        print(f"❌ 代理浏览器连接测试失败: {e}")
        return False


def run_interactive_test():
    """运行交互式测试"""
    print("🔧 代理系统交互式测试")
    print("========================")
    
    while True:
        print("\n请选择测试项目:")
        print("1. vmess链接解析")
        print("2. 代理配置加载")
        print("3. 代理轮换策略")
        print("4. WebDriver集成")
        print("5. 代理健康检查")
        print("6. 代理浏览器连接测试 🌐")
        print("7. 运行所有测试")
        print("0. 退出")
        
        choice = input("\n请输入选择 (0-7): ").strip()
        
        if choice == '0':
            break
        elif choice == '1':
            test_vmess_parsing()
        elif choice == '2':
            test_proxy_config_loading()
        elif choice == '3':
            test_proxy_strategies()
        elif choice == '4':
            test_webdriver_integration()
        elif choice == '5':
            test_proxy_health_check()
        elif choice == '6':
            test_proxy_browser_connection()
        elif choice == '7':
            run_all_tests()
        else:
            print("❌ 无效选择，请重试")


def run_all_tests():
    """运行所有测试"""
    print("🚀 运行所有代理系统测试")
    print("========================")
    
    tests = [
        ("vmess链接解析", test_vmess_parsing),
        ("代理配置加载", test_proxy_config_loading),
        ("代理轮换策略", test_proxy_strategies),
        ("WebDriver集成", test_webdriver_integration),
        ("代理健康检查", test_proxy_health_check),
    ]
    
    # 询问是否包含浏览器连接测试
    print("\n🌐 代理浏览器连接测试需要您的v2ray客户端正在运行。")
    include_browser_test = input("是否包含代理浏览器连接测试? (y/n): ").strip().lower()
    
    if include_browser_test == 'y':
        tests.append(("代理浏览器连接测试", test_proxy_browser_connection))
    
    results = []
    for test_name, test_func in tests:
        print(f"\n{'='*50}")
        result = test_func()
        results.append((test_name, result))
    
    # 总结结果
    print(f"\n{'='*50}")
    print("📊 测试结果总结:")
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"   {test_name}: {status}")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    print(f"\n🎯 总体结果: {passed}/{total} 项测试通过")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='代理系统测试脚本')
    parser.add_argument('--interactive', '-i', action='store_true', help='运行交互式测试')
    parser.add_argument('--test', '-t', choices=['vmess', 'config', 'strategy', 'webdriver', 'health', 'browser'], help='运行特定测试')
    
    args = parser.parse_args()
    
    if args.interactive:
        run_interactive_test()
    elif args.test:
        test_map = {
            'vmess': test_vmess_parsing,
            'config': test_proxy_config_loading,
            'strategy': test_proxy_strategies,
            'webdriver': test_webdriver_integration,
            'health': test_proxy_health_check,
            'browser': test_proxy_browser_connection
        }
        test_map[args.test]()
    else:
        run_all_tests()


if __name__ == '__main__':
    main() 