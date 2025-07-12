#!/usr/bin/env python3
"""
测试WebDriver修复方案的有效性

这个脚本会：
1. 诊断Chrome环境
2. 测试WebDriver初始化
3. 验证快速fallback机制
4. 检查stealth设置
"""

import sys
import os
import time
import logging
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

# 导入相关模块
from utils.webdriver_utils import (
    create_chrome_driver, 
    diagnose_chrome_environment,
    print_chrome_diagnosis,
    cleanup_webdriver,
    kill_existing_chrome_processes
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_chrome_diagnosis():
    """测试Chrome环境诊断"""
    print("=== 测试Chrome环境诊断 ===")
    print_chrome_diagnosis()
    return True


def test_webdriver_initialization():
    """测试WebDriver初始化"""
    print("\n=== 测试WebDriver初始化 ===")
    
    # 清理现有进程
    kill_existing_chrome_processes()
    
    driver = None
    try:
        start_time = time.time()
        logger.info("Starting WebDriver initialization...")
        
        # 测试创建WebDriver
        driver = create_chrome_driver(country='US', headless=False)
        
        if driver is None:
            logger.error("WebDriver initialization failed")
            return False
        
        initialization_time = time.time() - start_time
        logger.info(f"WebDriver initialization successful, time taken: {initialization_time:.2f}s")
        
        # 测试基本功能
        logger.info("Testing WebDriver basic functionality...")
        driver.get("https://www.google.com")
        
        # 检查页面标题
        if "Google" in driver.title:
            logger.info("Page loaded successfully")
        else:
            logger.warning(f"Page title unexpected: {driver.title}")
        
        # 检查stealth设置
        logger.info("Checking stealth settings...")
        webdriver_property = driver.execute_script("return navigator.webdriver")
        if webdriver_property is None:
            logger.info("navigator.webdriver is hidden")
        else:
            logger.warning(f"navigator.webdriver value: {webdriver_property}")
        
        user_agent = driver.execute_script("return navigator.userAgent")
        logger.info(f"User-Agent: {user_agent}")
        
        return True
        
    except Exception as e:
        logger.error(f"WebDriver测试失败: {e}")
        return False
    finally:
        if driver:
            cleanup_webdriver(driver)


def test_fast_fallback():
    """测试快速fallback机制"""
    print("\n=== 测试快速fallback机制 ===")
    
    # 这个测试主要验证在问题环境中是否能快速回退到标准ChromeDriver
    # 而不是卡在undetected-chromedriver的patching过程中
    
    driver = None
    try:
        start_time = time.time()
        logger.info("测试快速fallback机制...")
        
        # 创建多个WebDriver实例来测试稳定性
        for i in range(3):
            logger.info(f"创建第{i+1}个WebDriver实例...")
            
            driver = create_chrome_driver(country='US', headless=True)
            if driver is None:
                logger.error(f"第{i+1}个WebDriver实例创建失败")
                return False
                
            # 快速测试
            driver.get("https://httpbin.org/user-agent")
            
            cleanup_webdriver(driver)
            driver = None
            
            logger.info(f"第{i+1}个WebDriver实例测试完成")
            
        total_time = time.time() - start_time
        logger.info(f"快速fallback测试完成，总耗时: {total_time:.2f}秒")
        
        if total_time > 120:  # 如果超过2分钟，说明可能还有卡顿问题
            logger.warning("测试耗时过长，可能仍有性能问题")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"快速fallback测试失败: {e}")
        return False
    finally:
        if driver:
            cleanup_webdriver(driver)


def test_amazon_access():
    """测试Amazon访问"""
    print("\n=== 测试Amazon访问 ===")
    
    driver = None
    try:
        logger.info("创建WebDriver进行Amazon访问测试...")
        
        driver = create_chrome_driver(country='US', headless=True)
        if driver is None:
            logger.error("WebDriver创建失败")
            return False
        
        # 访问Amazon
        logger.info("访问Amazon...")
        driver.get("https://www.amazon.com")
        
        # 检查是否被检测为机器人
        page_source = driver.page_source.lower()
        if "robot" in page_source or "captcha" in page_source:
            logger.warning("Amazon检测到机器人行为")
        else:
            logger.info("✓ Amazon访问正常")
        
        # 检查页面标题
        if "amazon" in driver.title.lower():
            logger.info(f"✓ 页面加载正常: {driver.title}")
        else:
            logger.warning(f"页面标题异常: {driver.title}")
        
        return True
        
    except Exception as e:
        logger.error(f"Amazon访问测试失败: {e}")
        return False
    finally:
        if driver:
            cleanup_webdriver(driver)


def main():
    """主测试函数"""
    print("开始WebDriver修复方案测试")
    print("=" * 50)
    
    test_results = []
    
    # 1. 诊断Chrome环境
    try:
        test_results.append(("Chrome环境诊断", test_chrome_diagnosis()))
    except Exception as e:
        logger.error(f"Chrome环境诊断失败: {e}")
        test_results.append(("Chrome环境诊断", False))
    
    # 2. 测试WebDriver初始化
    try:
        test_results.append(("WebDriver初始化", test_webdriver_initialization()))
    except Exception as e:
        logger.error(f"WebDriver初始化测试失败: {e}")
        test_results.append(("WebDriver初始化", False))
    
    # 3. 测试快速fallback机制
    try:
        test_results.append(("快速fallback机制", test_fast_fallback()))
    except Exception as e:
        logger.error(f"快速fallback测试失败: {e}")
        test_results.append(("快速fallback机制", False))
    
    # 4. 测试Amazon访问
    try:
        test_results.append(("Amazon访问", test_amazon_access()))
    except Exception as e:
        logger.error(f"Amazon访问测试失败: {e}")
        test_results.append(("Amazon访问", False))
    
    # 输出测试结果
    print("\n" + "=" * 50)
    print("测试结果总结:")
    print("=" * 50)
    
    passed = 0
    for test_name, result in test_results:
        status = "PASS" if result else "FAIL"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\nOverall Result: {passed}/{len(test_results)} tests passed")
    
    if passed == len(test_results):
        print("All tests passed! WebDriver fix is working correctly.")
        return True
    else:
        print("Some tests failed, please check the specific issues.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 