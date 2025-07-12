#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简化的浏览器状态检查脚本
避免Unicode字符，适配Windows GBK编码
"""

import sys
import os
import logging

# 添加项目路径
sys.path.append('C:/yuwen-scrawler')

# 配置日志 - 避免Unicode字符
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('browser_check.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)

def check_chrome():
    """检查Chrome浏览器"""
    print("=== Chrome浏览器检查 ===")
    
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    
    for path in chrome_paths:
        if os.path.exists(path):
            print(f"[OK] Chrome浏览器找到: {path}")
            return True
    
    print("[ERROR] Chrome浏览器未找到")
    return False

def check_chromedriver():
    """检查ChromeDriver"""
    print("\n=== ChromeDriver检查 ===")
    
    # 检查可能的ChromeDriver位置
    possible_paths = [
        r"C:\Users\Administrator\.webdrivers\chromedriver\win32\chromedriver.exe",
        r"C:\Users\Administrator\.wdm\drivers\chromedriver\win32\chromedriver.exe",
        r"C:\Users\Administrator\.webdrivers\chromedriver.exe"
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            print(f"[OK] ChromeDriver找到: {path}")
            return True
    
    print("[ERROR] ChromeDriver未找到")
    print("建议安装位置:")
    for path in possible_paths:
        print(f"  {path}")
    return False

def check_python_env():
    """检查Python环境"""
    print("\n=== Python环境检查 ===")
    
    print(f"Python版本: {sys.version}")
    print(f"Python路径: {sys.executable}")
    
    # 检查是否在虚拟环境中
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("[OK] 在虚拟环境中")
    else:
        print("[WARNING] 不在虚拟环境中")
    
    return True

def check_selenium():
    """检查Selenium"""
    print("\n=== Selenium检查 ===")
    
    try:
        import selenium
        print(f"[OK] Selenium已安装: {selenium.__version__}")
        return True
    except ImportError:
        print("[ERROR] Selenium未安装")
        print("安装命令: pip install selenium")
        return False

def check_webdriver_manager():
    """检查webdriver-manager"""
    print("\n=== webdriver-manager检查 ===")
    
    try:
        import webdriver_manager
        print("[OK] webdriver-manager已安装")
        return True
    except ImportError:
        print("[ERROR] webdriver-manager未安装")
        print("安装命令: pip install webdriver-manager")
        return False

def check_project_structure():
    """检查项目结构"""
    print("\n=== 项目结构检查 ===")
    
    key_files = [
        'utils/webdriver_utils.py',
        'server_config.json',
        'requirements.txt'
    ]
    
    all_exist = True
    for file_path in key_files:
        full_path = f"C:/yuwen-scrawler/{file_path}"
        if os.path.exists(full_path):
            print(f"[OK] {file_path} 存在")
        else:
            print(f"[ERROR] {file_path} 不存在")
            all_exist = False
    
    return all_exist

def install_missing_packages():
    """安装缺失的包"""
    print("\n=== 安装缺失包 ===")
    
    missing_packages = []
    
    # 检查selenium
    try:
        import selenium
    except ImportError:
        missing_packages.append('selenium')
    
    # 检查webdriver-manager
    try:
        import webdriver_manager
    except ImportError:
        missing_packages.append('webdriver-manager')
    
    if missing_packages:
        print(f"需要安装的包: {', '.join(missing_packages)}")
        
        import subprocess
        for package in missing_packages:
            print(f"正在安装 {package}...")
            try:
                result = subprocess.run([sys.executable, '-m', 'pip', 'install', package], 
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"[OK] {package} 安装成功")
                else:
                    print(f"[ERROR] {package} 安装失败: {result.stderr}")
            except Exception as e:
                print(f"[ERROR] 安装 {package} 时出错: {e}")
    else:
        print("[OK] 所有必需的包都已安装")

def main():
    """主函数"""
    print("浏览器环境检查工具")
    print("=" * 50)
    
    checks = [
        ("Python环境", check_python_env),
        ("Chrome浏览器", check_chrome),
        ("ChromeDriver", check_chromedriver),
        ("Selenium", check_selenium),
        ("webdriver-manager", check_webdriver_manager),
        ("项目结构", check_project_structure)
    ]
    
    results = {}
    for name, check_func in checks:
        results[name] = check_func()
    
    # 尝试安装缺失的包
    install_missing_packages()
    
    # 总结
    print("\n" + "=" * 50)
    print("检查结果总结:")
    
    all_passed = True
    for name, result in results.items():
        status = "通过" if result else "失败"
        print(f"  {name}: {status}")
        if not result:
            all_passed = False
    
    if all_passed:
        print("\n[SUCCESS] 所有检查通过!")
    else:
        print("\n[WARNING] 部分检查失败，请查看上面的详细信息")
    
    return all_passed

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[ERROR] 运行时错误: {e}")
        sys.exit(1) 