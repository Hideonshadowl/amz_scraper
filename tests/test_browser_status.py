#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
浏览器状态测试脚本
用于检查Windows服务器上的Chrome和ChromeDriver状态
"""

import sys
import os
import logging
from pathlib import Path

# 添加项目路径到Python路径
sys.path.append('C:/yuwen-scrawler')

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('browser_test.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)

def check_chrome_installation():
    """检查Chrome浏览器安装状态"""
    logger.info("🔍 检查Chrome浏览器安装状态...")
    
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    
    for chrome_path in chrome_paths:
        if os.path.exists(chrome_path):
            logger.info(f"✅ 找到Chrome浏览器: {chrome_path}")
            
            # 尝试获取Chrome版本
            try:
                import subprocess
                result = subprocess.run([chrome_path, "--version"], 
                                     capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info(f"✅ Chrome版本: {result.stdout.strip()}")
                    return True
                else:
                    logger.warning(f"⚠️ Chrome版本检查失败: {result.stderr}")
            except Exception as e:
                logger.warning(f"⚠️ 无法获取Chrome版本: {e}")
            
            return True
    
    logger.error("❌ 未找到Chrome浏览器")
    return False

def check_chromedriver_installation():
    """检查ChromeDriver安装状态"""
    logger.info("🔍 检查ChromeDriver安装状态...")
    
    # 检查常见的ChromeDriver位置
    chromedriver_paths = [
        r"C:\Users\Administrator\.webdrivers\chromedriver\win32\chromedriver.exe",
        r"C:\Users\Administrator\.wdm\drivers\chromedriver\win32\chromedriver.exe"
    ]
    
    for driver_path in chromedriver_paths:
        if os.path.exists(driver_path):
            logger.info(f"✅ 找到ChromeDriver: {driver_path}")
            
            # 尝试获取ChromeDriver版本
            try:
                import subprocess
                result = subprocess.run([driver_path, "--version"], 
                                     capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info(f"✅ ChromeDriver版本: {result.stdout.strip()}")
                    return True
                else:
                    logger.warning(f"⚠️ ChromeDriver版本检查失败: {result.stderr}")
            except Exception as e:
                logger.warning(f"⚠️ 无法获取ChromeDriver版本: {e}")
            
            return True
    
    logger.error("❌ 未找到ChromeDriver")
    return False

def check_selenium_installation():
    """检查Selenium安装状态"""
    logger.info("🔍 检查Selenium安装状态...")
    
    try:
        import selenium
        logger.info(f"✅ Selenium已安装，版本: {selenium.__version__}")
        
        # 检查webdriver-manager
        try:
            import webdriver_manager
            logger.info(f"✅ webdriver-manager已安装")
        except ImportError:
            logger.warning("⚠️ webdriver-manager未安装")
        
        return True
    except ImportError:
        logger.error("❌ Selenium未安装")
        return False

def check_webdriver_utils():
    """检查webdriver_utils模块"""
    logger.info("🔍 检查webdriver_utils模块...")
    
    try:
        from utils.webdriver_utils import (
            create_chrome_driver, 
            cleanup_webdriver,
            get_correct_chromedriver_path
        )
        logger.info("✅ webdriver_utils模块导入成功")
        
        # 测试get_correct_chromedriver_path函数
        try:
            chromedriver_path = get_correct_chromedriver_path()
            logger.info(f"✅ ChromeDriver路径函数返回: {chromedriver_path}")
            
            if os.path.exists(chromedriver_path):
                logger.info("✅ ChromeDriver路径有效")
            else:
                logger.warning(f"⚠️ ChromeDriver路径无效: {chromedriver_path}")
        except Exception as e:
            logger.error(f"❌ 获取ChromeDriver路径失败: {e}")
        
        return True
    except ImportError as e:
        logger.error(f"❌ webdriver_utils模块导入失败: {e}")
        return False

def test_webdriver_initialization():
    """测试WebDriver初始化"""
    logger.info("🔍 测试WebDriver初始化...")
    
    try:
        from utils.webdriver_utils import create_chrome_driver, cleanup_webdriver
        
        logger.info("🔄 尝试创建Chrome WebDriver...")
        driver = create_chrome_driver()
        
        if driver:
            logger.info("✅ WebDriver创建成功")
            
            # 测试基本功能
            try:
                logger.info("🔍 测试基本浏览功能...")
                driver.get("https://www.baidu.com")
                title = driver.title
                logger.info(f"✅ 成功访问网页，标题: {title}")
                
                # 测试页面元素查找
                try:
                    search_box = driver.find_element("id", "kw")
                    logger.info("✅ 成功找到搜索框元素")
                except Exception as e:
                    logger.warning(f"⚠️ 查找页面元素失败: {e}")
                
            except Exception as e:
                logger.error(f"❌ 浏览器基本功能测试失败: {e}")
            
            # 清理WebDriver
            try:
                cleanup_webdriver(driver)
                logger.info("✅ WebDriver清理成功")
            except Exception as e:
                logger.warning(f"⚠️ WebDriver清理失败: {e}")
            
            return True
        else:
            logger.error("❌ WebDriver创建失败")
            return False
            
    except Exception as e:
        logger.error(f"❌ WebDriver初始化测试失败: {e}")
        return False

def main():
    """主函数"""
    logger.info("🚀 开始浏览器状态检查...")
    logger.info("=" * 50)
    
    # 检查项目列表
    checks = [
        ("Chrome浏览器", check_chrome_installation),
        ("ChromeDriver", check_chromedriver_installation),
        ("Selenium", check_selenium_installation),
        ("WebDriver工具", check_webdriver_utils),
        ("WebDriver初始化", test_webdriver_initialization)
    ]
    
    results = {}
    
    for check_name, check_func in checks:
        logger.info(f"\n📋 执行检查: {check_name}")
        try:
            results[check_name] = check_func()
        except Exception as e:
            logger.error(f"❌ 检查 {check_name} 时发生异常: {e}")
            results[check_name] = False
    
    # 总结结果
    logger.info("\n" + "=" * 50)
    logger.info("🎯 浏览器状态检查结果总结:")
    
    all_passed = True
    for check_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        logger.info(f"  {check_name}: {status}")
        if not result:
            all_passed = False
    
    if all_passed:
        logger.info("\n🎉 所有检查均通过！浏览器环境配置正确。")
    else:
        logger.error("\n💥 部分检查失败！请检查浏览器环境配置。")
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 