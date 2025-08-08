"""
Yuwen Scraper FastAPI Controller

独立的FastAPI控制器，用于调用和测试 yuwen_scraper 包的功能。
简化接口设计，只需要传入业务参数，配置参数使用默认值。
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# 导入yuwen_scraper包
import yuwen_scraper

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="Yuwen Scraper API",
    description="Amazon数据爬虫API接口",
    version="1.0.0"
)

# Pydantic模型定义
class ScrapingResponse(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    scraped_at: str
    execution_time: Optional[float] = None

class ListingParams(BaseModel):
    asin: str = Field(..., description="Amazon商品ASIN码", example="B08N5WRWNW")
    country: str = Field(default="US", description="国家代码", example="US")

class ReviewsParams(BaseModel):
    asin: str = Field(..., description="Amazon商品ASIN码", example="B08N5WRWNW")
    country: str = Field(default="US", description="国家代码", example="US")
    max_pages: int = Field(default=10, description="最大抓取页数", example=5)

class BSRParams(BaseModel):
    category_id: str = Field(..., description="Amazon类目ID", example="172282")
    country: str = Field(default="US", description="国家代码", example="US")

class SearchParams(BaseModel):
    keyword: str = Field(..., description="搜索关键词", example="wireless earbuds")
    country: str = Field(default="US", description="国家代码", example="US")
    max_pages: int = Field(default=5, description="最大搜索页数", example=3)


# 默认配置
DEFAULT_CONFIG = {
    'account_id': None,
    'proxy_config': None,
    'headless': False  # 默认使用无头模式
}


def create_response(success: bool, data: Any = None, error: str = None, execution_time: float = None) -> ScrapingResponse:
    """创建标准响应格式"""
    return ScrapingResponse(
        success=success,
        data=data,
        error=error,
        scraped_at=datetime.now().isoformat(),
        execution_time=execution_time
    )


@app.get("/", response_model=Dict[str, str])
async def root():
    """根路径，返回API信息"""
    return {
        "name": "Yuwen Scraper API",
        "version": "1.0.0",
        "description": "Amazon数据爬虫API接口",
        "docs": "/docs"
    }


@app.get("/health", response_model=Dict[str, str])
async def health_check():
    """健康检查接口"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": yuwen_scraper.__version__
    }


@app.post("/api/scrape/listing", response_model=ScrapingResponse)
async def scrape_listing(params: ListingParams):
    """
    获取Amazon ASIN商品详情数据
    
    Args:
        params: 包含ASIN和国家代码的参数
        
    Returns:
        ScrapingResponse: 包含商品详情的响应
    """
    start_time = datetime.now()
    
    try:
        logger.info(f"开始抓取商品详情 - ASIN: {params.asin}, Country: {params.country}")
        
        # 调用yuwen_scraper包的get_listing方法
        result = yuwen_scraper.get_listing(
            asin=params.asin,
            country=params.country,
            **DEFAULT_CONFIG
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"商品详情抓取完成 - ASIN: {params.asin}, 耗时: {execution_time:.2f}秒")
        
        return create_response(
            success=True,
            data=result,
            execution_time=execution_time
        )
        
    except Exception as e:
        execution_time = (datetime.now() - start_time).total_seconds()
        error_msg = f"抓取商品详情失败: {str(e)}"
        logger.error(error_msg)
        
        return create_response(
            success=False,
            error=error_msg,
            execution_time=execution_time
        )


@app.post("/api/scrape/reviews", response_model=ScrapingResponse)
async def scrape_reviews(params: ReviewsParams):
    """
    获取Amazon ASIN评论数据
    
    Args:
        params: 包含ASIN、国家代码和最大页数的参数
        
    Returns:
        ScrapingResponse: 包含评论数据的响应
    """
    start_time = datetime.now()
    
    try:
        logger.info(f"开始抓取评论数据 - ASIN: {params.asin}, Country: {params.country}, Max Pages: {params.max_pages}")
        
        # 调用yuwen_scraper包的get_reviews方法
        result = yuwen_scraper.get_reviews(
            asin=params.asin,
            country=params.country,
            max_pages=params.max_pages,
            **DEFAULT_CONFIG
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"评论数据抓取完成 - ASIN: {params.asin}, 耗时: {execution_time:.2f}秒")
        
        return create_response(
            success=True,
            data=result,
            execution_time=execution_time
        )
        
    except Exception as e:
        execution_time = (datetime.now() - start_time).total_seconds()
        error_msg = f"抓取评论数据失败: {str(e)}"
        logger.error(error_msg)
        
        return create_response(
            success=False,
            error=error_msg,
            execution_time=execution_time
        )


@app.post("/api/scrape/bsr", response_model=ScrapingResponse)
async def scrape_bsr(params: BSRParams):
    """
    获取Amazon BSR (Best Sellers Rank) 数据
    
    Args:
        params: 包含类目ID和国家代码的参数
        
    Returns:
        ScrapingResponse: 包含BSR数据的响应
    """
    start_time = datetime.now()
    
    try:
        logger.info(f"开始抓取BSR数据 - Category ID: {params.category_id}, Country: {params.country}")
        
        # 调用yuwen_scraper包的get_bsr方法
        result = yuwen_scraper.get_bsr(
            category_id=params.category_id,
            country=params.country,
            **DEFAULT_CONFIG
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"BSR数据抓取完成 - Category ID: {params.category_id}, 耗时: {execution_time:.2f}秒")
        
        return create_response(
            success=True,
            data=result,
            execution_time=execution_time
        )
        
    except Exception as e:
        execution_time = (datetime.now() - start_time).total_seconds()
        error_msg = f"抓取BSR数据失败: {str(e)}"
        logger.error(error_msg)
        
        return create_response(
            success=False,
            error=error_msg,
            execution_time=execution_time
        )


@app.post("/api/scrape/search", response_model=ScrapingResponse)
async def scrape_search_ranking(params: SearchParams):
    """
    获取关键词搜索排名数据
    
    Args:
        params: 包含关键词、国家代码和最大页数的参数
        
    Returns:
        ScrapingResponse: 包含搜索排名数据的响应
    """
    start_time = datetime.now()
    
    try:
        logger.info(f"开始抓取搜索排名数据 - Keyword: {params.keyword}, Country: {params.country}, Max Pages: {params.max_pages}")
        
        # 调用yuwen_scraper包的get_search_ranking方法
        result = yuwen_scraper.get_search_ranking(
            keyword=params.keyword,
            country=params.country,
            max_pages=params.max_pages,
            **DEFAULT_CONFIG
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"搜索排名数据抓取完成 - Keyword: {params.keyword}, 耗时: {execution_time:.2f}秒")
        
        return create_response(
            success=True,
            data=result,
            execution_time=execution_time
        )
        
    except Exception as e:
        execution_time = (datetime.now() - start_time).total_seconds()
        error_msg = f"抓取搜索排名数据失败: {str(e)}"
        logger.error(error_msg)
        
        return create_response(
            success=False,
            error=error_msg,
            execution_time=execution_time
        )


# 批量接口
@app.post("/api/scrape/batch/listings", response_model=List[ScrapingResponse])
async def scrape_batch_listings(asin_list: List[str], country: str = "US"):
    """
    批量获取多个ASIN的商品详情数据
    
    Args:
        asin_list: ASIN列表
        country: 国家代码
        
    Returns:
        List[ScrapingResponse]: 包含所有商品详情的响应列表
    """
    results = []
    
    for asin in asin_list:
        try:
            result = yuwen_scraper.get_listing(
                asin=asin,
                country=country,
                **DEFAULT_CONFIG
            )
            results.append(create_response(success=True, data=result))
        except Exception as e:
            results.append(create_response(
                success=False,
                error=f"ASIN {asin} 抓取失败: {str(e)}"
            ))
    
    return results


# 配置接口
@app.get("/api/config/countries", response_model=List[str])
async def get_supported_countries():
    """获取支持的国家代码列表"""
    return ["US", "UK", "DE", "FR", "IT", "ES", "CA", "JP", "MX", "IN"]


@app.get("/api/config/default", response_model=Dict[str, Any])
async def get_default_config():
    """获取默认配置"""
    return DEFAULT_CONFIG


# 错误处理
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """全局异常处理器"""
    logger.error(f"未处理的异常: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": f"服务器内部错误: {str(exc)}",
            "scraped_at": datetime.now().isoformat()
        }
    )


if __name__ == "__main__":
    import uvicorn
    
    # 启动FastAPI应用
    uvicorn.run(
        "yuwen_scraper_fastapi:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        log_level="info"
    ) 