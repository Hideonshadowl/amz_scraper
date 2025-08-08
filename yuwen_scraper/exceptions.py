"""
yuwen_scraper异常定义模块

定义爬虫包专用的异常类型，用于错误处理和异常传播。
"""


class ScraperError(Exception):
    """爬虫基础异常类"""
    def __init__(self, message: str, error_code: str = None, details: dict = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
    
    def __str__(self):
        if self.error_code:
            return f"[{self.error_code}] {self.message}"
        return self.message


class BrowserError(ScraperError):
    """浏览器相关错误"""
    pass


class ProxyError(ScraperError):
    """代理相关错误"""
    pass


class AccountError(ScraperError):
    """账号相关错误"""
    pass


class ParseError(ScraperError):
    """数据解析错误"""
    pass


class NetworkError(ScraperError):
    """网络连接错误"""
    pass


class ConfigError(ScraperError):
    """配置文件错误"""
    pass


class ValidationError(ScraperError):
    """参数验证错误"""
    pass


class RateLimitError(ScraperError):
    """频率限制错误"""
    pass


class LoginError(ScraperError):
    """登录失败错误"""
    pass


class TimeoutError(ScraperError):
    """超时错误"""
    pass 