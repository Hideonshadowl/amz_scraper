#!/bin/bash
# Amazon爬虫云端部署脚本
# 支持本地登录状态同步到云端的完整部署流程

set -e

# 脚本配置
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="yuwen-scrawler"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 显示帮助信息
show_help() {
    cat << EOF
Amazon爬虫云端部署脚本

用法: $0 [OPTIONS] SERVER_USER@SERVER_HOST

选项:
  -h, --help          显示此帮助信息
  -p, --project-dir   云端项目目录 (默认: /opt/yuwen-scrawler)
  --no-sync-code      跳过代码同步
  --no-sync-states    跳过登录状态同步
  --no-deploy         跳过服务部署
  --force             强制重新构建Docker镜像

示例:
  $0 ubuntu@<your-ip>
  $0 --no-sync-code ubuntu@<your-ip>
  $0 --force ubuntu@<your-ip>

EOF
}

# 解析命令行参数
SYNC_CODE=true
SYNC_STATES=true
DEPLOY_SERVICE=true
FORCE_BUILD=false
PROJECT_DIR="/opt/yuwen-scrawler"

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -p|--project-dir)
            PROJECT_DIR="$2"
            shift 2
            ;;
        --no-sync-code)
            SYNC_CODE=false
            shift
            ;;
        --no-sync-states)
            SYNC_STATES=false
            shift
            ;;
        --no-deploy)
            DEPLOY_SERVICE=false
            shift
            ;;
        --force)
            FORCE_BUILD=true
            shift
            ;;
        *)
            if [[ -z "${SERVER_TARGET:-}" ]]; then
                SERVER_TARGET="$1"
            else
                log_error "未知参数: $1"
                show_help
                exit 1
            fi
            shift
            ;;
    esac
done

# 验证必需参数
if [[ -z "${SERVER_TARGET:-}" ]]; then
    log_error "缺少服务器地址参数"
    show_help
    exit 1
fi

# 解析服务器信息
if [[ ! "$SERVER_TARGET" =~ ^[^@]+@[^@]+$ ]]; then
    log_error "服务器地址格式错误，应为: user@host"
    exit 1
fi

SERVER_USER="${SERVER_TARGET%@*}"
SERVER_HOST="${SERVER_TARGET#*@}"

log_info "🚀 开始部署 ${PROJECT_NAME} 到云端..."
log_info "📡 目标服务器: ${SERVER_HOST}"
log_info "👤 用户: ${SERVER_USER}"
log_info "📁 项目目录: ${PROJECT_DIR}"

# 检查本地依赖
check_dependencies() {
    log_info "🔍 检查本地依赖..."
    
    # 检查rsync
    if ! command -v rsync &> /dev/null; then
        log_error "rsync 未安装，请先安装 rsync"
        exit 1
    fi
    
    # 检查ssh
    if ! command -v ssh &> /dev/null; then
        log_error "ssh 未安装，请先安装 ssh"
        exit 1
    fi
    
    # 测试SSH连接
    if ! ssh -o ConnectTimeout=10 -o BatchMode=yes "${SERVER_USER}@${SERVER_HOST}" exit &> /dev/null; then
        log_warning "SSH连接测试失败，请确保:"
        log_warning "1. SSH密钥已配置"
        log_warning "2. 服务器地址和用户名正确"
        log_warning "3. 服务器可访问"
        read -p "是否继续部署? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    log_success "依赖检查完成"
}

# 同步代码到服务器
sync_code() {
    if [[ "$SYNC_CODE" != "true" ]]; then
        log_info "⏭️  跳过代码同步"
        return
    fi
    
    log_info "📤 同步代码到服务器..."
    
    # 创建远程目录
    ssh "${SERVER_USER}@${SERVER_HOST}" "mkdir -p ${PROJECT_DIR}"
    
    # 同步代码，排除不必要的文件
    rsync -avz --progress \
        --exclude='.git' \
        --exclude='__pycache__' \
        --exclude='*.pyc' \
        --exclude='*.pyo' \
        --exclude='.pytest_cache' \
        --exclude='venv/' \
        --exclude='node_modules/' \
        --exclude='.DS_Store' \
        --exclude='logs/*.log' \
        --exclude='backup/*' \
        "${SCRIPT_DIR}/" "${SERVER_USER}@${SERVER_HOST}:${PROJECT_DIR}/"
    
    log_success "代码同步完成"
}

# 同步登录状态文件
sync_login_states() {
    if [[ "$SYNC_STATES" != "true" ]]; then
        log_info "⏭️  跳过登录状态同步"
        return
    fi
    
    log_info "🔐 同步登录状态文件..."
    
    # 检查本地登录状态目录
    local login_states_dir="${SCRIPT_DIR}/login_states"
    if [[ ! -d "$login_states_dir" ]]; then
        log_warning "本地登录状态目录不存在: $login_states_dir"
        log_warning "请先运行登录管理工具创建登录状态:"
        log_warning "  python tools/amazon_login_manager.py --all"
        return
    fi
    
    # 检查是否有状态文件
    local state_files=$(find "$login_states_dir" -name "*.json" 2>/dev/null | wc -l)
    if [[ "$state_files" -eq 0 ]]; then
        log_warning "没有找到登录状态文件"
        log_warning "请先运行登录管理工具创建登录状态"
        return
    fi
    
    log_info "发现 $state_files 个登录状态文件"
    
    # 创建远程登录状态目录
    ssh "${SERVER_USER}@${SERVER_HOST}" "mkdir -p ${PROJECT_DIR}/login_states"
    
    # 同步登录状态文件
    rsync -avz --progress \
        "${login_states_dir}/" \
        "${SERVER_USER}@${SERVER_HOST}:${PROJECT_DIR}/login_states/"
    
    log_success "登录状态同步完成"
}

# 部署服务
deploy_service() {
    if [[ "$DEPLOY_SERVICE" != "true" ]]; then
        log_info "⏭️  跳过服务部署"
        return
    fi
    
    log_info "🔧 在服务器上部署服务..."
    
    # 构建部署命令
    local deploy_commands="
        cd ${PROJECT_DIR}
        
        # 创建必要的目录
        mkdir -p logs backup login_states chrome_profiles
        
        # 设置权限
        chmod +x deploy.sh || true
        
        # 停止现有服务
        echo '停止现有服务...'
        docker-compose down 2>/dev/null || true
        
        # 清理旧容器和镜像（如果强制构建）
        if [[ '$FORCE_BUILD' == 'true' ]]; then
            echo '清理旧容器和镜像...'
            docker system prune -f || true
            docker-compose build --no-cache
        fi
        
        # 构建并启动服务
        echo '构建并启动服务...'
        docker-compose up -d --build
        
        # 等待服务启动
        echo '等待服务启动...'
        sleep 15
        
        # 检查服务状态
        echo '检查服务状态...'
        docker-compose ps
        
        # 显示服务日志
        echo '最近的服务日志:'
        docker-compose logs --tail=20
    "
    
    # 执行部署命令
    ssh "${SERVER_USER}@${SERVER_HOST}" "$deploy_commands"
    
    log_success "服务部署完成"
}

# 验证部署
verify_deployment() {
    log_info "🔍 验证部署状态..."
    
    # 检查服务状态
    ssh "${SERVER_USER}@${SERVER_HOST}" "
        cd ${PROJECT_DIR}
        echo '=== Docker Compose 服务状态 ==='
        docker-compose ps
        
        echo -e '\n=== 登录状态文件 ==='
        ls -la login_states/ 2>/dev/null || echo '登录状态目录为空'
        
        echo -e '\n=== 最近日志 ==='
        docker-compose logs --tail=10 2>/dev/null || echo '无法获取日志'
    "
}

# 显示部署后说明
show_post_deploy_info() {
    log_success "🎉 部署完成！"
    
    cat << EOF

📋 部署后操作指南:

1. 查看服务状态:
   ssh ${SERVER_USER}@${SERVER_HOST} "cd ${PROJECT_DIR} && docker-compose ps"

2. 查看服务日志:
   ssh ${SERVER_USER}@${SERVER_HOST} "cd ${PROJECT_DIR} && docker-compose logs -f"

3. 重启服务:
   ssh ${SERVER_USER}@${SERVER_HOST} "cd ${PROJECT_DIR} && docker-compose restart"

4. 更新登录状态:
   # 本地更新状态后重新同步
   python tools/amazon_login_manager.py --sync ${SERVER_USER}@${SERVER_HOST}

5. 服务管理命令:
   # 停止服务
   ssh ${SERVER_USER}@${SERVER_HOST} "cd ${PROJECT_DIR} && docker-compose down"
   
   # 启动服务
   ssh ${SERVER_USER}@${SERVER_HOST} "cd ${PROJECT_DIR} && docker-compose up -d"

🔗 如果服务有Web界面，请检查:
   http://${SERVER_HOST}:8000

EOF
}

# 主执行流程
main() {
    check_dependencies
    sync_code
    sync_login_states
    deploy_service
    verify_deployment
    show_post_deploy_info
}

# 错误处理
trap 'log_error "部署过程中发生错误，请检查上面的错误信息"; exit 1' ERR

# 执行主流程
main 