#!/usr/bin/env python3
"""
Yuwen Scraper API 启动脚本

独立启动脚本，用于启动 Yuwen Scraper FastAPI 服务。
"""

import os
import sys
import logging
import uvicorn

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """启动FastAPI服务"""
    try:
        logger.info("正在启动 Yuwen Scraper API 服务...")
        
        # 检查yuwen_scraper包是否可用
        try:
            import yuwen_scraper
            logger.info(f"yuwen_scraper 包版本: {yuwen_scraper.__version__}")
        except ImportError as e:
            logger.error(f"无法导入 yuwen_scraper 包: {e}")
            logger.error("请确保 yuwen_scraper 包已正确安装")
            sys.exit(1)
        
        # 启动FastAPI应用
        uvicorn.run(
            "controller.yuwen_scraper_fastapi:app",
            host="0.0.0.0",
            port=8080,
            reload=True,
            log_level="info",
            access_log=True
        )
        
    except KeyboardInterrupt:
        logger.info("服务已停止")
    except Exception as e:
        logger.error(f"启动服务时发生错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 