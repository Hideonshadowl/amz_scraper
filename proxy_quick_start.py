#!/usr/bin/env python3
"""
代理IP配置模块 - 快速入门脚本

这个脚本将帮助您快速测试和配置代理系统。
"""

import sys
import os
import json
import base64

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def decode_vmess_example():
    """解码示例vmess链接"""
    print("🔍 解码您提供的vmess链接:")
    print("=" * 50)
    
    vmess_url = "vmess://ewogICJ2IjogIjIiLAogICJwcyI6ICJ3dWxhYmluZ191czI0MDYuenlmLm1vbnN0ZXIiLAogICJhZGQiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicG9ydCI6ICI0NDMiLAogICJpZCI6ICJiNDNiMjM0Ni1kZTI3LTQ1NmEtOWZhZC0wZTEyODBlMDZiMDMiLAogICJhaWQiOiAiMCIsCiAgIm5ldCI6ICJ3cyIsCiAgInR5cGUiOiAibm9uZSIsCiAgImhvc3QiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicGF0aCI6ICIvNDQ3Yzg5ZDU5YjIvIiwKICAidGxzIjogInRscyIKfQo="
    
    try:
        # 解码base64
        encoded_data = vmess_url[8:]  # 移除'vmess://'
        decoded_data = base64.b64decode(encoded_data).decode('utf-8')
        config = json.loads(decoded_data)
        
        print("✅ vmess配置解析成功:")
        print(f"   备注名称: {config.get('ps', 'N/A')}")
        print(f"   服务器地址: {config.get('add', 'N/A')}")
        print(f"   端口: {config.get('port', 'N/A')}")
        print(f"   用户ID: {config.get('id', 'N/A')}")
        print(f"   网络类型: {config.get('net', 'N/A')}")
        print(f"   传输层安全: {config.get('tls', 'N/A')}")
        print(f"   路径: {config.get('path', 'N/A')}")
        
        return config
    except Exception as e:
        print(f"❌ 解析失败: {e}")
        return None

def create_basic_proxy_config():
    """创建基础代理配置文件"""
    print("\n📝 创建基础代理配置文件:")
    print("=" * 50)
    
    config = {
        "SERVER_ROLES": ["SCRAPE_SERVER"],
        "browser_profile_path": "./chrome-data",
        "default_country": "US",
        "country_profiles": {
            "US": "./chrome-data/us",
            "UK": "./chrome-data/uk"
        },
        "proxy_config": {
            "strategy": "none",
            "health_check": {
                "enabled": True,
                "interval_minutes": 30,
                "timeout_seconds": 10,
                "retry_count": 3
            },
            "proxies": [
                {
                    "_comment": "示例HTTP代理配置",
                    "name": "example_http_proxy",
                    "type": "http",
                    "host": "proxy.example.com",
                    "port": 8080,
                    "username": None,
                    "password": None,
                    "country": "US",
                    "active": False
                },
                {
                    "_comment": "您的vmess代理转换后的本地代理配置",
                    "name": "vmess_local_proxy",
                    "type": "socks5",
                    "host": "127.0.0.1",
                    "port": 10808,
                    "username": None,
                    "password": None,
                    "country": "US",
                    "active": False,
                    "_note": "启动v2ray客户端后，将vmess转为本地SOCKS5代理，然后将此项的active设为true"
                }
            ]
        }
    }
    
    # 保存配置文件
    config_file = 'server_config.json'
    try:
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"✅ 基础配置文件已创建: {config_file}")
        print("ℹ️  您可以编辑此文件来配置您的代理设置")
        return True
    except Exception as e:
        print(f"❌ 创建配置文件失败: {e}")
        return False

def test_proxy_module():
    """测试代理模块是否正常工作"""
    print("\n🧪 测试代理模块:")
    print("=" * 50)
    
    try:
        from utils.proxy_utils import ProxyManager, VmessParser
        print("✅ 代理模块导入成功")
        
        # 测试vmess解析
        vmess_url = "vmess://ewogICJ2IjogIjIiLAogICJwcyI6ICJ3dWxhYmluZ191czI0MDYuenlmLm1vbnN0ZXIiLAogICJhZGQiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicG9ydCI6ICI0NDMiLAogICJpZCI6ICJiNDNiMjM0Ni1kZTI3LTQ1NmEtOWZhZC0wZTEyODBlMDZiMDMiLAogICJhaWQiOiAiMCIsCiAgIm5ldCI6ICJ3cyIsCiAgInR5cGUiOiAibm9uZSIsCiAgImhvc3QiOiAidXMyNDA2Lnp5Zi5tb25zdGVyIiwKICAicGF0aCI6ICIvNDQ3Yzg5ZDU5YjIvIiwKICAidGxzIjogInRscyIKfQo="
        
        parsed_config = VmessParser.parse_vmess_url(vmess_url)
        if parsed_config:
            print("✅ vmess解析功能正常")
        else:
            print("❌ vmess解析功能异常")
        
        # 测试代理管理器
        manager = ProxyManager()
        print(f"✅ 代理管理器初始化成功 (策略: {manager.strategy.value})")
        
        return True
    except ImportError as e:
        print(f"❌ 模块导入失败: {e}")
        print("💡 请确保已安装所有依赖: pip install -r requirements.txt")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

def show_next_steps():
    """显示后续配置步骤"""
    print("\n📋 后续配置步骤:")
    print("=" * 50)
    
    steps = [
        "1. 如果您要使用vmess代理:",
        "   - 安装v2ray客户端 (v2ray-core, Qv2ray等)",
        "   - 导入您的vmess配置",
        "   - 启动客户端，确保本地监听端口 (通常是10808)",
        "   - 在server_config.json中启用vmess_local_proxy (active: true)",
        "",
        "2. 如果您有HTTP/SOCKS代理:",
        "   - 在server_config.json中配置您的代理信息",
        "   - 设置正确的host、port、username、password",
        "   - 将active设置为true",
        "",
        "3. 设置代理策略:",
        "   - none: 不使用代理",
        "   - fixed: 使用列表中第一个活动代理",
        "   - random: 随机选择代理",
        "   - round_robin: 轮询选择代理",
        "   - country_based: 根据国家选择代理",
        "",
        "4. 测试配置:",
        "   - 运行: python test_proxy_system.py",
        "   - 或者: python test_proxy_system.py --interactive",
        "",
        "5. 开始使用:",
        "   - 您的现有爬虫代码无需修改",
        "   - 代理会自动应用到WebDriver",
        "   - 查看日志确认代理使用情况"
    ]
    
    for step in steps:
        print(step)

def main():
    """主函数"""
    print("🚀 代理IP配置模块 - 快速入门")
    print("=" * 50)
    print("这个脚本将帮助您快速设置和测试代理系统。")
    print()
    
    # 1. 解码vmess示例
    vmess_config = decode_vmess_example()
    
    # 2. 创建基础配置文件
    if not os.path.exists('server_config.json'):
        create_basic_proxy_config()
    else:
        print("\n📁 配置文件已存在: server_config.json")
        print("ℹ️  如需重新创建，请删除现有文件后重新运行此脚本")
    
    # 3. 测试代理模块
    test_result = test_proxy_module()
    
    # 4. 显示后续步骤
    if test_result:
        show_next_steps()
        
        print("\n🎯 快速测试命令:")
        print("=" * 50)
        print("# 运行完整测试")
        print("python test_proxy_system.py")
        print()
        print("# 运行交互式测试")
        print("python test_proxy_system.py --interactive")
        print()
        print("# 测试vmess解析")
        print("python test_proxy_system.py --test vmess")
        print()
        print("# 查看详细文档")
        print("cat PROXY_CONFIGURATION_GUIDE.md")
    else:
        print("\n❌ 代理模块测试失败，请检查依赖安装:")
        print("pip install -r requirements.txt")
    
    print("\n✅ 快速入门完成!")
    print("📖 更多详细信息请查看: PROXY_CONFIGURATION_GUIDE.md")

if __name__ == '__main__':
    main() 