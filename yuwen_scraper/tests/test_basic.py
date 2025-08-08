"""
yuwen_scraper基础测试

测试包的基本功能和API接口
"""

import os
import sys
import unittest
from unittest.mock import Mock, patch

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入yuwen_scraper包
import yuwen_scraper
from yuwen_scraper.exceptions import ScraperError, BrowserError
from yuwen_scraper.config import validate_country, get_country_domain


class TestBasicFunctionality(unittest.TestCase):
    """测试基本功能"""
    
    def test_package_imports(self):
        """测试包导入"""
        # 测试主要API函数是否存在
        self.assertTrue(hasattr(yuwen_scraper, 'get_listing'))
        self.assertTrue(hasattr(yuwen_scraper, 'get_reviews'))
        self.assertTrue(hasattr(yuwen_scraper, 'get_bsr'))
        self.assertTrue(hasattr(yuwen_scraper, 'get_search_ranking'))
    
    def test_config_validation(self):
        """测试配置验证"""
        # 测试国家代码验证
        self.assertEqual(validate_country('us'), 'US')
        self.assertEqual(validate_country('UK'), 'UK')
        self.assertEqual(validate_country('invalid'), 'US')  # 默认值
        
        # 测试域名获取
        self.assertEqual(get_country_domain('US'), 'www.amazon.com')
        self.assertEqual(get_country_domain('UK'), 'www.amazon.co.uk')
        self.assertEqual(get_country_domain('DE'), 'www.amazon.de')
    
    def test_exceptions(self):
        """测试异常类"""
        # 测试基础异常
        error = ScraperError("测试错误", error_code="TEST_ERROR", details={"test": "data"})
        self.assertEqual(str(error), "[TEST_ERROR] 测试错误")
        self.assertEqual(error.error_code, "TEST_ERROR")
        self.assertEqual(error.details, {"test": "data"})
        
        # 测试浏览器异常
        browser_error = BrowserError("浏览器错误")
        self.assertIsInstance(browser_error, ScraperError)


class TestMockedScraping(unittest.TestCase):
    """使用Mock测试爬取功能"""
    
    @patch('yuwen_scraper.browser.create_driver')
    @patch('yuwen_scraper.browser.cleanup_driver')
    def test_get_listing_mock(self, mock_cleanup, mock_create_driver):
        """测试get_listing函数（Mock版本）"""
        # Mock WebDriver
        mock_driver = Mock()
        mock_create_driver.return_value = mock_driver
        
        # Mock页面内容
        mock_driver.get.return_value = None
        mock_driver.page_source = "<html>Mock HTML</html>"
        
        # Mock元素查找
        mock_element = Mock()
        mock_element.text = "Test Product Title"
        mock_driver.find_element.return_value = mock_element
        mock_driver.find_elements.return_value = [mock_element]
        
        # 测试函数调用（会抛出异常，因为缺少实际页面元素）
        with self.assertRaises(Exception):
            yuwen_scraper.get_listing("B08N5WRWNW", country="US")
        
        # 验证driver创建和清理被调用
        mock_create_driver.assert_called_once()
        mock_cleanup.assert_called_once()
    
    def test_parameter_validation(self):
        """测试参数验证"""
        # 测试空ASIN
        with self.assertRaises(ValueError):
            yuwen_scraper.get_listing("")
        
        with self.assertRaises(ValueError):
            yuwen_scraper.get_reviews("")
        
        with self.assertRaises(ValueError):
            yuwen_scraper.get_bsr("")
        
        with self.assertRaises(ValueError):
            yuwen_scraper.get_search_ranking("")


class TestDataStructures(unittest.TestCase):
    """测试数据结构"""
    
    def test_listing_data_structure(self):
        """测试listing数据结构的字段"""
        # 这里我们只能测试函数签名和文档
        doc = yuwen_scraper.get_listing.__doc__
        self.assertIn('asin', doc)
        self.assertIn('title', doc)
        self.assertIn('price', doc)
        self.assertIn('country', doc)
    
    def test_reviews_data_structure(self):
        """测试reviews数据结构的字段"""
        doc = yuwen_scraper.get_reviews.__doc__
        self.assertIn('reviews', doc)
        self.assertIn('total_reviews', doc)
        self.assertIn('average_rating', doc)
    
    def test_bsr_data_structure(self):
        """测试BSR数据结构的字段"""
        doc = yuwen_scraper.get_bsr.__doc__
        self.assertIn('rankings', doc)
        self.assertIn('category_id', doc)
        self.assertIn('category_name', doc)
    
    def test_search_data_structure(self):
        """测试search数据结构的字段"""
        doc = yuwen_scraper.get_search_ranking.__doc__
        self.assertIn('results', doc)
        self.assertIn('keyword', doc)
        self.assertIn('rank', doc)


if __name__ == '__main__':
    # 运行测试
    unittest.main(verbosity=2) 