
#!/bin/bash

# Yuwen Scraper 项目设置脚本
# 用于快速部署和配置爬取环境

set -e  # 遇到错误立即退出

echo "🚀 Yuwen Scraper 项目设置开始..."

# 检查Python版本
echo "📋 检查Python环境..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 未安装，请先安装Python 3.8+"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "✅ Python 版本: $PYTHON_VERSION"

# 检查Chrome是否安装
echo "📋 检查Chrome浏览器..."
if command -v google-chrome &> /dev/null || command -v chromium-browser &> /dev/null || command -v /Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome &> /dev/null; then
    echo "✅ Chrome浏览器已安装"
else
    echo "⚠️  Chrome浏览器未检测到，请确保已安装Chrome"
fi

# 创建虚拟环境
echo "📋 创建Python虚拟环境..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✅ 虚拟环境创建完成"
else
    echo "✅ 虚拟环境已存在"
fi

# 激活虚拟环境
echo "📋 激活虚拟环境..."
source venv/bin/activate

# 安装依赖
echo "📋 安装Python依赖..."
if [ -f "requirements_scraper.txt" ]; then
    pip install -r requirements_scraper.txt
    echo "✅ 专用依赖安装完成"
elif [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
    echo "✅ 依赖安装完成"
else
    echo "❌ 未找到requirements文件"
    exit 1
fi

# 创建配置文件
echo "📋 设置配置文件..."
if [ ! -f "server_config.json" ]; then
    if [ -f "server_config_proxy_example.json" ]; then
        cp server_config_proxy_example.json server_config.json
        echo "✅ 已复制示例配置文件"
    else
        echo "⚠️  请手动创建server_config.json配置文件"
    fi
else
    echo "✅ 配置文件已存在"
fi

# 运行项目设置
echo "📋 运行项目初始化..."
python main.py --mode setup

# 创建启动脚本
echo "📋 创建启动脚本..."
cat > start_scraper.sh << 'EOF'
#!/bin/bash
# Yuwen Scraper 启动脚本

cd "$(dirname "$0")"
source venv/bin/activate

case "$1" in
    "worker")
        echo "🔄 启动RabbitMQ任务工作器..."
        python main.py --mode worker
        ;;
    "review-worker")
        echo "📝 启动评论任务工作器..."
        python main.py --mode review-worker
        ;;
    "standalone")
        echo "🔧 启动独立工作器..."
        python main.py --mode standalone
        ;;
    "test")
        echo "🧪 运行测试..."
        python main.py --mode test
        ;;
    *)
        echo "用法: $0 {worker|review-worker|standalone|test}"
        echo ""
        echo "模式说明:"
        echo "  worker        - 启动RabbitMQ任务工作器"
        echo "  review-worker - 启动评论任务工作器"
        echo "  standalone    - 启动独立工作器"
        echo "  test          - 运行功能测试"
        exit 1
        ;;
esac
EOF

chmod +x start_scraper.sh
echo "✅ 启动脚本创建完成"

# 测试项目
echo "📋 运行快速测试..."
if python -c "from service.amazon_asin_service import scrape_asin_async; print('✅ 核心模块导入成功')"; then
    echo "✅ 项目组件测试通过"
else
    echo "❌ 项目组件测试失败"
    exit 1
fi

# 显示使用说明
echo ""
echo "🎉 Yuwen Scraper 设置完成!"
echo ""
echo "📖 使用说明:"
echo "  1. 配置文件: 编辑 server_config.json"
echo "  2. 启动服务: ./start_scraper.sh [worker|review-worker|standalone|test]"
echo "  3. 直接运行: python main.py --mode [setup|worker|review-worker|standalone|test]"
echo ""
echo "📁 重要目录:"
echo "  - logs/     : 日志文件"
echo "  - backup/   : HTML备份文件"
echo "  - service/  : 核心爬取服务"
echo "  - utils/    : 工具库"
echo ""
echo "🔗 更多信息请查看 README_SCRAPER.md"
echo ""
echo "⚠️  注意事项:"
echo "  - 请遵守目标网站的robots.txt和服务条款"
echo "  - 合理控制爬取频率，避免被封禁"
echo "  - 建议配置代理IP以提高稳定性"
echo "" 