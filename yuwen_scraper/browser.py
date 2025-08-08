"""
yuwen_scraper浏览器管理模块

封装utils.webdriver_utils的功能，提供简化的浏览器创建和管理接口。
"""

import os
import sys
import logging
from typing import Optional, Dict, Any
from selenium import webdriver

# 添加项目根目录到Python路径，以便导入utils模块
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from utils.webdriver_utils import (
    create_chrome_driver,
    cleanup_webdriver,
    detect_environment,
    load_webdriver_config,
    create_chrome_options,
    kill_existing_chrome_processes,
    get_account_from_driver,
    mark_account_task_completed
)
from .config import validate_country
from .exceptions import BrowserError, ProxyError, AccountError

logger = logging.getLogger(__name__)


class BrowserManager:
    """浏览器管理器，负责创建、配置和清理浏览器实例"""
    
    def __init__(self):
        self._active_drivers = []
    
    def create_driver(
        self,
        country: str = "US",
        account_id: Optional[str] = None,
        proxy_config: Optional[Dict] = None,
        headless: Optional[bool] = None,
        **kwargs
    ) -> webdriver.Chrome:
        """
        创建Chrome WebDriver实例
        
        Args:
            country: 国家代码
            account_id: 可选的账号ID
            proxy_config: 可选的代理配置（当前版本暂不支持直接传入，使用配置文件）
            headless: 是否无头模式，None时根据环境自动判断
            **kwargs: 其他可选参数
            
        Returns:
            webdriver.Chrome: 配置好的Chrome WebDriver实例
            
        Raises:
            BrowserError: 浏览器创建失败
            ProxyError: 代理配置错误
            AccountError: 账号配置错误
        """
        try:
            # 验证国家代码
            country = validate_country(country)
            
            # 创建WebDriver实例
            driver = create_chrome_driver(
                country=country,
                headless=headless,
                account_id=account_id
            )
            
            if driver is None:
                raise BrowserError("WebDriver创建失败", error_code="DRIVER_CREATION_FAILED")
            
            # 记录活跃的driver实例
            self._active_drivers.append(driver)
            
            logger.info(f"成功创建WebDriver实例，国家: {country}, 账号: {account_id}")
            return driver
            
        except Exception as e:
            error_msg = f"创建WebDriver失败: {str(e)}"
            logger.error(error_msg)
            
            # 根据错误类型抛出相应的异常
            if "proxy" in str(e).lower():
                raise ProxyError(error_msg, error_code="PROXY_ERROR", details={"country": country, "account_id": account_id})
            elif "account" in str(e).lower():
                raise AccountError(error_msg, error_code="ACCOUNT_ERROR", details={"country": country, "account_id": account_id})
            else:
                raise BrowserError(error_msg, error_code="BROWSER_ERROR", details={"country": country, "account_id": account_id})
    
    def cleanup_driver(self, driver: webdriver.Chrome):
        """
        清理WebDriver实例
        
        Args:
            driver: 要清理的WebDriver实例
        """
        try:
            if driver:
                cleanup_webdriver(driver)
                
                # 从活跃列表中移除
                if driver in self._active_drivers:
                    self._active_drivers.remove(driver)
                    
                logger.info("WebDriver实例已清理")
        except Exception as e:
            logger.warning(f"清理WebDriver时出错: {e}")
    
    def cleanup_all(self):
        """清理所有活跃的WebDriver实例"""
        for driver in self._active_drivers.copy():
            self.cleanup_driver(driver)
        self._active_drivers.clear()
        logger.info("已清理所有WebDriver实例")
    
    def kill_chrome_processes(self):
        """终止现有的Chrome进程"""
        try:
            kill_existing_chrome_processes()
            logger.info("已终止现有Chrome进程")
        except Exception as e:
            logger.warning(f"终止Chrome进程时出错: {e}")
    
    def get_driver_info(self, driver: webdriver.Chrome) -> Dict[str, Any]:
        """
        获取WebDriver实例的信息
        
        Args:
            driver: WebDriver实例
            
        Returns:
            dict: 包含驱动信息的字典
        """
        try:
            account_id = get_account_from_driver(driver)
            current_url = driver.current_url if driver else None
            
            return {
                'account_id': account_id,
                'current_url': current_url,
                'session_id': driver.session_id if driver else None,
                'window_handles': len(driver.window_handles) if driver else 0
            }
        except Exception as e:
            logger.warning(f"获取WebDriver信息时出错: {e}")
            return {}
    
    def mark_task_completed(
        self,
        driver: webdriver.Chrome,
        task_id: str,
        success: bool = True,
        response_time: Optional[float] = None,
        error_message: Optional[str] = None
    ):
        """
        标记任务完成，用于账号使用统计
        
        Args:
            driver: WebDriver实例
            task_id: 任务ID
            success: 是否成功
            response_time: 响应时间（秒）
            error_message: 错误信息
        """
        try:
            account_id = get_account_from_driver(driver)
            if account_id:
                mark_account_task_completed(
                    account_id=account_id,
                    task_id=task_id,
                    success=success,
                    response_time=response_time,
                    error_message=error_message
                )
                logger.debug(f"已标记任务完成: {task_id}, 账号: {account_id}")
        except Exception as e:
            logger.warning(f"标记任务完成时出错: {e}")


# 全局浏览器管理器实例
_browser_manager = None


def get_browser_manager() -> BrowserManager:
    """
    获取全局浏览器管理器实例
    
    Returns:
        BrowserManager: 浏览器管理器实例
    """
    global _browser_manager
    if _browser_manager is None:
        _browser_manager = BrowserManager()
    return _browser_manager


# 便捷函数
def create_driver(
    country: str = "US",
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> webdriver.Chrome:
    """
    便捷函数：创建WebDriver实例
    
    Args:
        country: 国家代码
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        webdriver.Chrome: WebDriver实例
    """
    manager = get_browser_manager()
    return manager.create_driver(
        country=country,
        account_id=account_id,
        proxy_config=proxy_config,
        headless=headless,
        **kwargs
    )


def cleanup_driver(driver: webdriver.Chrome):
    """
    便捷函数：清理WebDriver实例
    
    Args:
        driver: 要清理的WebDriver实例
    """
    manager = get_browser_manager()
    manager.cleanup_driver(driver)


def cleanup_all_drivers():
    """便捷函数：清理所有WebDriver实例"""
    manager = get_browser_manager()
    manager.cleanup_all()


def get_environment() -> str:
    """
    获取当前运行环境
    
    Returns:
        str: 'docker' 或 'local'
    """
    return detect_environment()


def get_webdriver_config() -> Dict[str, Any]:
    """
    获取WebDriver配置
    
    Returns:
        dict: WebDriver配置字典
    """
    return load_webdriver_config() 