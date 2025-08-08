#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
yuwen_scraper setup.py

Amazon数据爬虫包的安装配置文件
"""

from setuptools import setup, find_packages
import os

# 读取README文件
def read_readme():
    readme_path = os.path.join('yuwen_scraper', 'docs', 'README.md')
    if os.path.exists(readme_path):
        with open(readme_path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Amazon数据爬虫包"

# 读取requirements
def read_requirements():
    req_path = os.path.join('requirements', 'requirements.txt')
    if os.path.exists(req_path):
        with open(req_path, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip() and not line.startswith('#')]
    return []

setup(
    name='yuwen_scraper',
    version='1.0.0',
    description='Amazon数据爬虫包 - 提供ASIN、评论、BSR、搜索排名等数据的统一爬取接口',
    long_description=read_readme(),
    long_description_content_type='text/markdown',
    author='yuwen-scraper-team',
    author_email='admin@yuwen-scraper.com',
    url='https://github.com/yuwen-scraper/yuwen-scraper',
    
    # 包信息
    packages=find_packages(include=['yuwen_scraper*']),
    include_package_data=True,
    
    # Python版本要求
    python_requires='>=3.8',
    
    # 依赖包
    install_requires=read_requirements() or [
        'selenium>=4.0.0',
        'beautifulsoup4>=4.9.0',
        'webdriver-manager>=3.8.0',
        'lxml>=4.6.0',
        'requests>=2.25.0',
        'undetected-chromedriver>=3.4.0',
        'selenium-wire>=4.6.0'
    ],
    
    # 可选依赖
    extras_require={
        'dev': [
            'pytest>=6.0.0',
            'pytest-cov>=2.10.0',
            'black>=21.0.0',
            'flake8>=3.8.0',
            'mypy>=0.910'
        ],
        'docs': [
            'sphinx>=4.0.0',
            'sphinx-rtd-theme>=0.5.0'
        ]
    },
    
    # 分类信息
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Topic :: Software Development :: Libraries :: Python Modules',
        'Topic :: Internet :: WWW/HTTP :: Browsers',
        'Topic :: Internet :: WWW/HTTP :: Dynamic Content',
        'Operating System :: OS Independent',
    ],
    
    # 关键词
    keywords='amazon scraping crawler spider selenium webdriver ecommerce',
    
    # 项目URLs
    project_urls={
        'Bug Reports': 'https://github.com/yuwen-scraper/yuwen-scraper/issues',
        'Source': 'https://github.com/yuwen-scraper/yuwen-scraper',
        'Documentation': 'https://yuwen-scraper.readthedocs.io/',
    },
    
    # 入口点（如果需要命令行工具）
    entry_points={
        'console_scripts': [
            # 'yuwen-scraper=yuwen_scraper.cli:main',
        ],
    },
    
    # 数据文件
    package_data={
        'yuwen_scraper': [
            'docs/*.md',
            'docs/*.rst',
        ],
    },
    
    # 排除的包
    exclude_package_data={
        '': ['*.pyc', '__pycache__/*'],
    },
    
    # zip安全
    zip_safe=False,
) 