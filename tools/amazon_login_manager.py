#!/usr/bin/env python3
"""
Amazon本地登录管理工具

使用Playwright在本地浏览器中登录Amazon并保存登录状态，支持多国家管理。
"""

import asyncio
import sys
import os
import json
import argparse
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.login_state_manager import AmazonLoginStateManager
from utils.logging_utils import get_logger

logger = get_logger(__name__)

# Amazon域名映射
AMAZON_DOMAINS = {
    'US': 'https://www.amazon.com',
    'UK': 'https://www.amazon.co.uk', 
    'DE': 'https://www.amazon.de',
    'FR': 'https://www.amazon.fr',
    'IT': 'https://www.amazon.it',
    'ES': 'https://www.amazon.es',
    'CA': 'https://www.amazon.ca',
}

class AmazonLoginManager:
    """Amazon登录管理器"""
    
    def __init__(self):
        self.state_manager = AmazonLoginStateManager()
        self.playwright = None
        self.browser = None
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        try:
            from playwright.async_api import async_playwright
            self.playwright = await async_playwright().__aenter__()
            return self
        except ImportError:
            raise ImportError("Playwright not installed. Run: pip install playwright && playwright install chromium")
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.__aexit__(exc_type, exc_val, exc_tb)
    
    async def login_and_save_state(self, country: str, headless: bool = False, auto_login: bool = False) -> bool:
        """登录指定国家的Amazon并保存状态"""
        try:
            country = country.upper()
            if country not in AMAZON_DOMAINS:
                logger.error(f"Unsupported country: {country}")
                return False
            
            # 启动浏览器
            self.browser = await self.playwright.chromium.launch(
                headless=headless,
                args=['--start-maximized'] if not headless else []
            )
            
            # 创建上下文
            context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080} if not headless else None
            )
            
            page = await context.new_page()
            
            # 导航到Amazon登录页
            domain_url = AMAZON_DOMAINS[country]
            await page.goto(domain_url)
            
            print(f"\n🌍 已打开 {country} Amazon页面: {domain_url}")
            print(f"📧 请使用账号登录: {self.state_manager.get_login_credentials()[0]}")
            
            if auto_login:
                # 自动登录模式
                success = await self._auto_login(page, country)
                if not success:
                    logger.error(f"Auto login failed for {country}")
                    return False
            else:
                print("🖱️  请在浏览器中手动完成登录...")
                print("✅ 登录完成后请按 Enter 键继续...")
                input()
            
            # 验证登录状态
            if await self._verify_login_status(page):
                # 保存登录状态
                state = await context.storage_state()
                success = self.state_manager.save_login_state(country, state)
                
                if success:
                    print(f"✅ {country} 登录状态已保存成功！")
                    return True
                else:
                    print(f"❌ {country} 登录状态保存失败")
                    return False
            else:
                print(f"❌ {country} 登录验证失败，请检查登录状态")
                return False
                
        except Exception as e:
            logger.error(f"Login process failed for {country}: {e}")
            return False
        finally:
            if self.browser:
                await self.browser.close()
                self.browser = None
    
    async def _auto_login(self, page, country: str) -> bool:
        """自动登录流程"""
        try:
            email, password = self.state_manager.get_login_credentials()
            
            if not email or not password:
                logger.error("Login credentials not configured")
                return False
            
            # 查找并点击登录链接
            try:
                await page.click('a[data-nav-role="signin"]', timeout=10000)
                await page.wait_for_load_state('networkidle')
            except:
                # 如果没有找到登录链接，直接导航到登录页面
                domain = AMAZON_DOMAINS[country].replace('https://', '')
                login_url = f"https://{domain}/ap/signin"
                await page.goto(login_url)
                await page.wait_for_load_state('networkidle')
            
            # 输入邮箱
            await page.fill('#ap_email', email)
            await page.click('#continue')
            await page.wait_for_load_state('networkidle')
            
            # 输入密码
            await page.fill('#ap_password', password)
            await page.click('#signInSubmit')
            await page.wait_for_load_state('networkidle')
            
            # 等待可能的验证步骤
            await asyncio.sleep(3)
            
            return True
            
        except Exception as e:
            logger.error(f"Auto login failed: {e}")
            return False
    
    async def _verify_login_status(self, page) -> bool:
        """验证登录状态"""
        try:
            # 检查是否有账户菜单
            account_element = await page.query_selector('#nav-link-accountList')
            if account_element:
                text = await account_element.inner_text()
                # 如果不包含"Sign in"，说明已登录
                is_logged_in = 'Sign in' not in text
                if is_logged_in:
                    logger.info(f"Login verification successful: {text}")
                return is_logged_in
            return False
        except Exception as e:
            logger.warning(f"Login verification failed: {e}")
            return False
    
    async def batch_login(self, countries: list, headless: bool = False, auto_login: bool = False) -> dict:
        """批量登录多个国家"""
        results = {}
        
        for country in countries:
            print(f"\n🔄 开始处理 {country}...")
            success = await self.login_and_save_state(country, headless, auto_login)
            results[country] = success
            
            if success:
                print(f"✅ {country} 处理完成")
            else:
                print(f"❌ {country} 处理失败")
                
            # 等待一下再处理下一个国家
            if len(countries) > 1:
                await asyncio.sleep(2)
        
        return results

async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Amazon登录状态管理工具')
    parser.add_argument('--country', '-c', nargs='*', 
                       choices=list(AMAZON_DOMAINS.keys()),
                       help='指定国家代码 (可多选)')
    parser.add_argument('--all', '-a', action='store_true',
                       help='处理所有支持的国家')
    parser.add_argument('--headless', action='store_true',
                       help='无头模式运行')
    parser.add_argument('--auto-login', action='store_true',
                       help='使用配置的凭据自动登录')
    parser.add_argument('--list', '-l', action='store_true',
                       help='列出现有的登录状态')
    parser.add_argument('--sync', '-s', 
                       help='同步状态到云端服务器 (格式: user@host)')
    parser.add_argument('--validate', '-v', nargs='*',
                       choices=list(AMAZON_DOMAINS.keys()),
                       help='验证指定国家的状态文件')
    
    args = parser.parse_args()
    
    # 检查Playwright是否安装
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ Playwright未安装，请运行:")
        print("   pip install playwright")
        print("   playwright install chromium")
        return 1
    
    state_manager = AmazonLoginStateManager()
    
    # 列出现有状态
    if args.list:
        states = state_manager.list_available_states()
        if states:
            print("\n📋 现有登录状态:")
            for state in states:
                created_at = state['created_at'] or 'Unknown'
                if created_at != 'Unknown':
                    # 格式化时间显示
                    try:
                        from datetime import datetime
                        dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                        created_at = dt.strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        pass
                print(f"  🌍 {state['country']}: {created_at} ({state['email']})")
        else:
            print("📋 暂无保存的登录状态")
        return 0
    
    # 验证状态文件
    if args.validate is not None:
        countries = args.validate if args.validate else list(AMAZON_DOMAINS.keys())
        print(f"\n🔍 验证状态文件: {', '.join(countries)}")
        
        for country in countries:
            is_valid = state_manager.validate_state_file(country)
            status = "✅ 有效" if is_valid else "❌ 无效"
            print(f"  {country}: {status}")
        return 0
    
    # 同步到云端
    if args.sync:
        if '@' not in args.sync:
            print("❌ 同步格式错误，应为: user@host")
            return 1
        
        user, host = args.sync.split('@', 1)
        success = state_manager.sync_states_to_cloud(host, user)
        if success:
            print("✅ 状态同步完成")
            return 0
        else:
            print("❌ 状态同步失败")
            return 1
    
    # 确定要处理的国家
    if args.all:
        countries = list(AMAZON_DOMAINS.keys())
    elif args.country:
        countries = [c.upper() for c in args.country]
    else:
        print("请指定国家 (--country) 或使用 --all 处理所有国家")
        print(f"支持的国家: {', '.join(AMAZON_DOMAINS.keys())}")
        return 1
    
    # 执行登录
    print(f"🚀 准备为以下国家保存登录状态: {', '.join(countries)}")
    if args.auto_login:
        print("🔐 使用自动登录模式")
    
    async with AmazonLoginManager() as login_manager:
        results = await login_manager.batch_login(countries, args.headless, args.auto_login)
    
    # 输出结果
    print("\n📊 处理结果:")
    success_count = 0
    for country, success in results.items():
        status = "✅ 成功" if success else "❌ 失败"
        print(f"  {country}: {status}")
        if success:
            success_count += 1
    
    print(f"\n🎯 总计: {success_count}/{len(countries)} 个国家处理成功")
    
    if success_count > 0:
        print("\n💡 下一步:")
        print("1. 使用 --sync user@server 将状态同步到云端")
        print("2. 在云端重启爬虫服务以加载新的登录状态")
    
    return 0 if success_count == len(countries) else 1

if __name__ == '__main__':
    sys.exit(asyncio.run(main()))
