#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Yuwen Scraper - 主入口程序

这是一个专门用于Amazon商品和评论爬取的项目，从aigc-assistant项目中独立出来。

支持的功能：
- Amazon商品信息爬取
- Amazon评论爬取和分析
- Amazon搜索结果爬取
- Amazon BSR (Best Sellers Rank) 爬取
- 分布式任务处理
- 代理IP管理
- HTML备份和存储
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from utils.logging_utils import get_logger

logger = get_logger(__name__)

def load_config(config_file='server_config.json'):
    """加载配置文件"""
    config_path = project_root / config_file
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        logger.warning(f"配置文件 {config_file} 不存在，使用默认配置")
        return {}

def start_worker():
    """启动分布式工作进程"""
    from workers.rabbitmq_task_worker import main as worker_main
    logger.info("启动RabbitMQ任务工作进程...")
    worker_main()

def start_review_worker():
    """启动评论任务工作进程"""
    from workers.review_task_worker import main as review_worker_main
    logger.info("启动评论任务工作进程...")
    review_worker_main()

def start_standalone_worker():
    """启动独立工作进程"""
    from standalone_worker import main as standalone_main
    logger.info("启动独立工作进程...")
    standalone_main()

def test_scraping():
    """测试爬取功能"""
    logger.info("开始测试爬取功能...")
    
    # 测试Amazon ASIN爬取
    try:
        from service.amazon_asin_service import scrape_asin_async
        import asyncio
        
        async def test_asin():
            test_asin = "B08N5WRWNW"  # 示例ASIN
            result = await scrape_asin_async(test_asin, country='US')
            if result:
                logger.info(f"成功爬取ASIN {test_asin}: {result.get('title', 'No Title')}")
                return True
            else:
                logger.error(f"爬取ASIN {test_asin} 失败")
                return False
        
        result = asyncio.run(test_asin())
        if result:
            logger.info("ASIN爬取测试通过")
        else:
            logger.error("ASIN爬取测试失败")
            
    except Exception as e:
        logger.error(f"测试ASIN爬取时出错: {e}")

def setup_environment():
    """设置环境"""
    logger.info("设置爬取环境...")
    
    # 创建必要的目录
    directories = [
        'logs',
        'backup',
        'backup/asin',
        'backup/search', 
        'backup/bsr'
    ]
    
    for directory in directories:
        dir_path = project_root / directory
        dir_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"创建目录: {dir_path}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Yuwen Scraper - Amazon爬取工具')
    parser.add_argument('--mode', choices=['worker', 'review-worker', 'standalone', 'test', 'setup'], 
                       default='setup', help='运行模式')
    parser.add_argument('--config', default='server_config.json', help='配置文件路径')
    
    args = parser.parse_args()
    
    # 加载配置
    config = load_config(args.config)
    
    logger.info(f"=== Yuwen Scraper 启动 ===")
    logger.info(f"运行模式: {args.mode}")
    logger.info(f"配置文件: {args.config}")
    logger.info(f"项目根目录: {project_root}")
    
    if args.mode == 'setup':
        setup_environment()
        logger.info("环境设置完成")
        
    elif args.mode == 'worker':
        start_worker()
        
    elif args.mode == 'review-worker':
        start_review_worker()
        
    elif args.mode == 'standalone':
        start_standalone_worker()
        
    elif args.mode == 'test':
        test_scraping()
    
    logger.info("=== Yuwen Scraper 结束 ===")

if __name__ == '__main__':
    main() 