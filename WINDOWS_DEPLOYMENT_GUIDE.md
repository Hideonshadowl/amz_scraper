# 阿里云Windows服务器部署Python应用完整指南

## 🚀 部署概述

**服务器信息:**
- 阿里云 Windows Server ECS
- IP: 8.221.122.212 (新服务器)
- 备用IP: <your-ip> (旧服务器)
- 用户: Administrator
- SSH 访问已配置

**项目类型:**
- 复杂多服务 Python 应用 (FastAPI + Redis + RabbitMQ + Chrome)
- 60+ 依赖包
- 多国家支持的爬虫系统

## ⚠️ 部署前必读检查清单

**🔑 SSH配置检查（必须首先执行）:**
```bash
# 🚀 推荐方式：使用自动检查脚本
./check_ssh_config.sh

# 📋 或者手动检查：
# 1. 检查SSH配置是否正确
cat ~/.ssh/config | grep -A 5 "8.221.122.212"

# 2. 确认密钥文件存在
ls -la ~/.ssh/ecs_key_new

# 3. 测试SSH连接
ssh ecs-new "echo 'SSH connection test OK'"
```

**🔧 SSH配置检查脚本功能：**
- ✅ 检查SSH配置文件完整性
- ✅ 验证SSH密钥文件存在和权限
- ✅ 测试所有配置的服务器连接
- ✅ 显示具体的部署命令示例
- ✅ 提供问题修复建议

**📋 使用说明:**
- 本指南中的 `ssh ecs-new` 命令假设您已正确配置SSH密钥
- 如果连接失败，请先完成下面的SSH配置部分
- 不同IP地址需要使用不同的SSH密钥

## 🔧 环境准备关键步骤

### 1. SSH连接配置 🔑

**🔍 SSH配置检查和管理（必读）:**

⚠️ **重要提醒：** 不同的服务器IP使用不同的SSH密钥，使用前务必检查配置！

**1.1 检查SSH配置文件:**
```bash
# 查看完整SSH配置
cat ~/.ssh/config

# 查看可用的SSH密钥
ls -la ~/.ssh/ecs_key*

# 输出示例：
# -rw-------  ecs_key      (旧服务器 <your-ip>)
# -rw-------  ecs_key_new  (新服务器 8.221.122.212)
```

**1.2 验证SSH密钥对应关系:**
```bash
# 检查旧服务器密钥
grep -A 5 "<your-ip>" ~/.ssh/config
# 应该显示 IdentityFile /Users/victor/.ssh/ecs_key

# 检查新服务器密钥
grep -A 5 "8.221.122.212" ~/.ssh/config
# 应该显示 IdentityFile /Users/victor/.ssh/ecs_key_new
```

**1.3 多服务器SSH配置经验:**
```bash
# ~/.ssh/config 配置示例
# 新服务器 (当前主要使用)
Host ecs-new
    HostName 8.221.122.212
    User Administrator
    IdentityFile /Users/victor/.ssh/ecs_key_new
    IdentitiesOnly yes
    StrictHostKeyChecking no

# 旧服务器 (备用)
Host ecs
    HostName <your-ip>
    User Administrator
    IdentityFile /Users/victor/.ssh/ecs_key
    IdentitiesOnly yes
    StrictHostKeyChecking no
```

**1.4 SSH连接测试 (使用前必须执行):**
```bash
# 测试新服务器连接
ssh ecs-new "echo 'New server connection OK'"

# 测试旧服务器连接
ssh ecs "echo 'Old server connection OK'"

# 如果连接失败，检查密钥权限
chmod 600 ~/.ssh/ecs_key*
```

**免密码登录验证:**
```bash
# 测试新服务器连接
ssh ecs-new "dir"

# 测试文件复制
scp test_file.txt ecs-new:C:/yuwen-scrawler/

# 直接执行Windows命令
ssh ecs-new "cd /d C:\\ && dir"
```

**Windows服务器文件夹结构经验:**
```
C:\
├── yuwen-scrawler/                    # 项目根目录
│   ├── utils/                         # 工具模块
│   │   └── webdriver_utils.py        # WebDriver核心文件
│   ├── controller/                    # 控制器
│   ├── service/                       # 服务层
│   ├── workers/                       # 工作进程
│   ├── logs/                          # 日志目录
│   ├── venv/                          # 虚拟环境
│   ├── server_config.json             # 配置文件
│   └── app.py                         # 主应用
├── Users/Administrator/
│   └── .webdrivers/                   # ChromeDriver位置
│       └── chromedriver/
│           └── win32/
│               └── chromedriver.exe
└── Program Files/
    └── Google/Chrome/                 # Chrome浏览器
```

**关键路径验证命令:**
```bash
# 验证项目目录
ssh ecs-new "dir C:\\yuwen-scrawler"

# 验证ChromeDriver
ssh ecs-new "dir C:\\Users\\Administrator\\.webdrivers"

# 验证Chrome浏览器
ssh ecs-new "dir \"C:\\Program Files\\Google\\Chrome\\Application\""
```

### 2. Python 环境问题
```powershell
# 检查是否为 Windows Store 占位符
python --version
where python

# 如果是占位符，需要安装真实的 Python
# 下载并安装 Python 3.11.5+ 完整版本
```

**关键经验:**
- Windows Store 的 Python 是占位符，无法用于生产环境
- 必须安装官方 Python 完整版本
- 确保 pip 和 python 都可用

### 3. 虚拟环境和依赖安装
```powershell
# 检查虚拟环境是否存在
cd /d C:\yuwen-scrawler
dir venv

# 如果不存在，创建虚拟环境
python -m venv venv

# 激活虚拟环境
venv\Scripts\activate

# 安装依赖（关键步骤）
pip install -r requirements.txt

# 验证关键模块
python -c "import uvicorn; print('uvicorn OK')"
python -c "import fastapi; print('fastapi OK')"
python -c "import selenium; print('selenium OK')"
```

**常见依赖问题:**
- `ModuleNotFoundError: No module named 'uvicorn'` - 需要重新安装依赖
- `ModuleNotFoundError: No module named 'fastapi'` - 检查虚拟环境激活状态
- Chrome相关模块缺失 - 确保安装了selenium和webdriver-manager

### 4. Chrome 浏览器安装
```powershell
# 检查Chrome是否已安装
where chrome
# 或者
"C:\Program Files\Google\Chrome\Application\chrome.exe" --version

# 下载并安装 Chrome 浏览器（如果未安装）
# 确保 Chrome 在系统 PATH 中可用
```

## 📂 代码部署流程

### ✅ 部署前SSH配置验证

**部署前必须验证SSH配置:**
```bash
# 🔍 Step 1: 确认要部署的服务器IP和密钥
echo "当前配置的服务器："
grep -A 5 "ecs-new" ~/.ssh/config

# 🔍 Step 2: 测试SSH连接
ssh ecs-new "echo 'SSH test successful for IP: 8.221.122.212'"

# 🔍 Step 3: 验证目标服务器目录
ssh ecs-new "dir C:\\"
```

**如果SSH连接失败，请检查:**
- [ ] SSH配置文件是否正确 (`~/.ssh/config`)
- [ ] SSH密钥文件是否存在 (`~/.ssh/ecs_key_new`)
- [ ] 密钥权限是否正确 (`chmod 600 ~/.ssh/ecs_key_new`)
- [ ] 服务器IP是否正确 (当前: 8.221.122.212)

### 方式一：直接同步（推荐）⭐

**单文件快速同步（推荐用于修复）：**
```bash
# 同步WebDriver修复文件（使用SSH配置别名）
scp utils/webdriver_utils.py ecs:/opt/yuwen-scrawler/utils/

# 同步配置文件
scp server_config.json ecs:/opt/yuwen-scrawler/

# 验证SSH配置
cat ~/.ssh/config | grep -A 5 "Host ecs"
# 应该显示:
# Host ecs
#     HostName <your-ip>
#     User Administrator
#     IdentityFile /Users/victor/.ssh/ecs_key
# 完整项目部署（使用 scp + tar 方式）
# 由于 Windows 服务器通常没有 rsync，推荐使用此方式
tar -czf deployment_temp.tar.gz \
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
    --exclude='*.tar.gz' \
    --exclude='*.zip' \
    --exclude='*.bat' \
    --exclude='*.ps1' \
    .

# 创建部署目录
ssh ecs "md C:\\opt\\yuwen-scrawler"

# 传输到服务器
scp deployment_temp.tar.gz ecs:C:/opt/yuwen-scrawler/

# 在服务器上解压
ssh ecs "cd C:\\opt\\yuwen-scrawler && tar -xzf deployment_temp.tar.gz"

# 清理临时文件
rm deployment_temp.tar.gz
ssh ecs "cd C:\\opt\\yuwen-scrawler && del deployment_temp.tar.gz"

# 验证部署
ssh ecs "cd C:\\opt\\yuwen-scrawler && dir"
```

**批量文件同步经验：**
```bash
# 同步多个核心文件
scp utils/webdriver_utils.py utils/throttle_utils.py ecs-new:C:/yuwen-scrawler/utils/

# 同步服务文件
scp service/*.py ecs-new:C:/yuwen-scrawler/service/

# 同步工作进程
scp workers/*.py ecs-new:C:/yuwen-scrawler/workers/
```

**使用部署脚本：**
```bash
# 完整部署
./deploy.sh Administrator@8.221.122.212

# 仅同步代码
./deploy.sh --no-sync-states Administrator@8.221.122.212

# 仅同步登录状态
./deploy.sh --no-sync-code Administrator@8.221.122.212
```

**手动 rsync 同步：**
```bash
# 同步代码到服务器（如果rsync可用）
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
    --exclude='*.tar.gz' \
    --exclude='*.zip' \
    --exclude='*.bat' \
    --exclude='*.ps1' \
    ./ ecs-new:/cygdrive/c/yuwen-scrawler/
```

### 方式二：压缩传输（不推荐）

> ⚠️ **注意：** 项目已配置 .gitignore 忽略压缩文件，建议使用直接同步方式

```bash
# 本地打包
tar -czf deployment.tar.gz \
  --exclude='.git' \
  --exclude='__pycache__' \
  --exclude='venv' \
  --exclude='*.pyc' \
  --exclude='logs/*' \
  --exclude='backup/*' \
  .

# 传输文件
scp deployment.tar.gz ecs-new:C:/yuwen-scrawler/

# 服务器上解压
ssh ecs-new 'cd C:/yuwen-scrawler && tar -xzf deployment.tar.gz'
```

## 🐛 关键问题解决

### 1. 依赖模块缺失问题 ⚠️
**问题:** `ModuleNotFoundError: No module named 'uvicorn'`

**解决方案:**
```powershell
# 进入项目目录
cd /d C:\yuwen-scrawler

# 检查虚拟环境
if exist venv (
    echo Virtual environment exists
    venv\Scripts\activate
) else (
    echo Creating virtual environment
    python -m venv venv
    venv\Scripts\activate
)

# 重新安装依赖
pip install --upgrade pip
pip install -r requirements.txt

# 验证安装
python -c "import uvicorn, fastapi, selenium; print('All modules OK')"
```

### 2. WebDriver卡住问题修复 ⚠️
**问题:** Chrome WebDriver在Windows上初始化时卡住

**解决方案:**
已通过最新的`utils/webdriver_utils.py`修复：
- 添加60秒超时机制
- 预配置SSL绕过
- 多级fallback机制
- Windows专用ChromeDriver准备功能

**验证修复:**
```powershell
# 检查修复文件是否最新
cd /d C:\yuwen-scrawler\utils
dir webdriver_utils.py

# 应该看到最新的文件大小（约42KB）和当前日期
```

### 3. UTF-8 编码问题 ⚠️
**问题:** Windows 默认使用 GBK 编码，导致 UTF-8 文件读取失败

**解决方案:**
```python
# 所有文件操作必须明确指定编码
with open('server_config.json', 'r', encoding='utf-8') as f:
    config = json.load(f)

# 不要使用
with open('server_config.json', 'r') as f:  # ❌ 错误
```

**需要修复的文件:**
- `utils/rabbitmq_utils.py` (line 435)
- `utils/webdriver_utils.py` (line 118) - 已修复
- `utils/task_monitor.py` (line 483)
- `workers/review_task_worker.py`
- `controller/tools_controller.py`
- `controller/tools_controller_fastapi.py`

### 4. ChromeDriver 路径问题 ⚠️
**问题:** `webdriver-manager` 在 Windows 上返回错误路径 (指向 `THIRD_PARTY_NOTICES.chromedriver`)

**解决方案:**
```python
# 使用自定义函数获取正确路径
from utils.webdriver_utils import get_correct_chromedriver_path

# 不要直接使用
driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()))  # ❌

# 应该使用
chromedriver_path = get_correct_chromedriver_path()
driver = webdriver.Chrome(service=ChromeService(chromedriver_path))  # ✅
```

### 5. 进程管理
```powershell
# 停止应用
taskkill /f /im python.exe

# 启动应用（前台测试）
cd /d C:\yuwen-scrawler
python app.py

# 启动应用（后台运行）
start /b python app.py

# 检查进程
tasklist | findstr python
```

## 🔍 部署验证

### 1. 逐步验证流程
```bash
# 1. 检查SSH连接
ssh ecs "echo Connection OK"

# 2. 检查Python环境
ssh ecs "cd C:\\opt\\yuwen-scrawler && python --version"

# 3. 检查依赖模块
ssh ecs "cd C:\\opt\\yuwen-scrawler && python -c \"import uvicorn; print('uvicorn OK')\""

# 4. 检查Chrome可执行文件
ssh ecs "cd C:\\opt\\yuwen-scrawler && python -c \"from utils.webdriver_utils import _find_chrome_executable; print(_find_chrome_executable())\""

# 5. 检查进程状态
ssh ecs "tasklist | findstr python"

# 6. 检查端口监听
ssh ecs "netstat -an | findstr :5001"

# 4. 检查Chrome浏览器
ssh ecs-new "\"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe\" --version"

# 5. 检查ChromeDriver路径
ssh ecs-new "cd /d C:\\Users\\Administrator\\.webdrivers && dir /s chromedriver.exe"

# 6. 检查WebDriver模块
ssh ecs-new "cd /d C:\\yuwen-scrawler && python -c \"from utils.webdriver_utils import create_chrome_driver; print('WebDriver utils OK')\""

# 7. 检查应用启动
ssh ecs-new "cd /d C:\\yuwen-scrawler && python app.py" &
sleep 10

# 8. 检查服务状态
curl http://8.221.122.212:5001/status/health
```

### 1.1 浏览器状态专项检查 🔍
```bash
# 创建浏览器测试脚本
cat > test_browser.py << 'EOF'
import sys
import os
sys.path.append('C:/yuwen-scrawler')

from utils.webdriver_utils import create_chrome_driver, cleanup_webdriver
import logging

logging.basicConfig(level=logging.INFO)

def test_browser_setup():
    """测试浏览器环境配置"""
    try:
        print("🔍 开始检查浏览器环境...")
        
        # 检查Chrome安装
        chrome_path = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
        if os.path.exists(chrome_path):
            print("✅ Chrome 浏览器已安装")
        else:
            print("❌ Chrome 浏览器未找到")
            return False
        
        # 检查ChromeDriver
        print("🔍 检查 ChromeDriver...")
        from utils.webdriver_utils import get_correct_chromedriver_path
        chromedriver_path = get_correct_chromedriver_path()
        print(f"📁 ChromeDriver 路径: {chromedriver_path}")
        
        # 测试WebDriver初始化
        print("🔍 测试 WebDriver 初始化...")
        driver = create_chrome_driver()
        
        if driver:
            print("✅ WebDriver 初始化成功")
            
            # 测试基本功能
            print("🔍 测试基本浏览功能...")
            driver.get("https://www.baidu.com")
            print(f"✅ 成功访问百度，标题: {driver.title}")
            
            cleanup_webdriver(driver)
            print("✅ WebDriver 清理成功")
            return True
        else:
            print("❌ WebDriver 初始化失败")
            return False
            
    except Exception as e:
        print(f"❌ 浏览器测试失败: {e}")
        return False

if __name__ == "__main__":
    success = test_browser_setup()
    if success:
        print("\n🎉 浏览器环境检查通过！")
    else:
        print("\n💥 浏览器环境检查失败！")
EOF

# 上传测试脚本到服务器
scp test_browser.py ecs-new:C:/yuwen-scrawler/

# 运行浏览器测试
ssh ecs-new "cd /d C:\\yuwen-scrawler && python test_browser.py"
```

### 2. 服务健康检查
```bash
# 检查应用状态
curl http://8.221.122.212:5001/status/health

# 检查 API 文档
curl http://8.221.122.212:5001/docs

# 检查具体 API
curl http://8.221.122.212:5001/api/open_amazon_login

# 检查工作进程心跳
curl http://8.221.122.212:5001/api/worker/heartbeat
```

### 3. 日志监控
```powershell
# 查看应用日志
cd /d C:\yuwen-scrawler\logs
type app.log

# 查看最新日志（Windows方式）
powershell "Get-Content logs\app.log -Tail 20"

# 查看工作进程日志
type logs\worker.log
```

## 🚦 自动重启配置

### 1. 批处理脚本
```batch
@echo off
cd /d C:\yuwen-scrawler

REM 激活虚拟环境
call venv\Scripts\activate

REM 停止现有进程
taskkill /f /im python.exe 2>nul

REM 等待进程完全停止
timeout /t 3 /nobreak

REM 启动应用
start /b python app.py

echo Application started with virtual environment
```

### 2. Windows 服务（推荐）
```powershell
# 使用 NSSM 安装为 Windows 服务
nssm install YuwenScrawler C:\yuwen-scrawler\venv\Scripts\python.exe
nssm set YuwenScrawler Arguments "C:\yuwen-scrawler\app.py"
nssm set YuwenScrawler AppDirectory "C:\yuwen-scrawler"
nssm start YuwenScrawler
```

## 🔄 部署最佳实践

### 1. 快速修复部署
```bash
# 1. 同步修复文件
scp utils/webdriver_utils.py ecs-new:C:/yuwen-scrawler/utils/

# 2. 重启服务
ssh ecs-new "taskkill /f /im python.exe"
ssh ecs-new "cd /d C:\\yuwen-scrawler && start /b python app.py"

# 3. 验证修复
sleep 10
curl http://8.221.122.212:5001/status/health
```

### 2. 完整部署验证
```bash
# 在服务器上检查文件
ssh ecs-new "cd /d C:\\yuwen-scrawler && dir"

# 检查特定文件的修改时间
ssh ecs-new "cd /d C:\\yuwen-scrawler\\utils && dir webdriver_utils.py"

# 检查虚拟环境
ssh ecs-new "cd /d C:\\yuwen-scrawler && venv\\Scripts\\python --version"
```

### 3. 服务重启
```bash
# 重启 FastAPI 服务
ssh ecs-new "cd /d C:\\yuwen-scrawler && taskkill /f /im python.exe && start /b python app.py"

# 重启 Worker 服务
ssh ecs-new "cd /d C:\\yuwen-scrawler && start /b python standalone_worker.py"
```

## 🎯 最佳实践总结

### 1. 部署前检查
- **确认SSH密钥配置正确** (`ecs-new`配置)
- **验证虚拟环境状态**
- **检查依赖包完整性**
- **确认WebDriver修复文件为最新版本**

### 2. 依赖管理
- **始终使用虚拟环境** - 避免系统Python冲突
- **重新安装依赖包** - 确保Windows兼容性
- **验证关键模块** - uvicorn, fastapi, selenium

### 3. 错误处理
- **预期WebDriver超时问题** - 已通过修复解决
- **处理模块缺失错误** - 重新安装依赖
- **监控应用启动过程** - 查看详细错误信息

### 4. 监控部署
- **配置健康检查端点**
- **实现自动重启机制**
- **设置日志轮转避免磁盘占满**

### 5. 部署方式选择
- **推荐使用scp直接同步** - 更高效、更安全
- **避免创建压缩文件** - 项目已配置忽略
- **使用单文件同步** - 适合快速修复

### 6. SSH配置管理 🔑
- **不同服务器使用不同SSH密钥** - 确保密钥对应关系正确
- **部署前必须验证SSH配置** - 使用 `./check_ssh_config.sh` 检查
- **定期检查SSH密钥权限** - 应为 `600` (`-rw-------`)
- **使用SSH配置别名** - `ecs-new` 和 `ecs` 更简洁
- **保持SSH配置文档化** - 记录每个服务器的用途和配置

## 🔄 部署检查清单

- [ ] SSH免密登录配置正确 (`ecs-new`)
- [ ] Python 环境正确安装（非 Windows Store 版本）
- [ ] 虚拟环境已创建并激活
- [ ] 所有依赖包安装成功（特别是uvicorn, fastapi）
- [ ] Chrome 浏览器已安装
- [ ] WebDriver修复文件已更新到最新版本
- [ ] 代码中文件 I/O 都指定了 UTF-8 编码
- [ ] 应用能够正常启动并响应健康检查
- [ ] 外网访问测试通过 (http://8.221.122.212:5001)
- [ ] 自动重启脚本配置完成
- [ ] 工作进程心跳端点正常响应
- [ ] 本地压缩文件已清理并配置忽略

## 📞 常见问题快速解决

### 问题：`ModuleNotFoundError: No module named 'uvicorn'`
**解决：** 
```powershell
cd /d C:\yuwen-scrawler
venv\Scripts\activate
pip install -r requirements.txt
```

### 问题：WebDriver初始化卡住
**解决：** 确保`utils/webdriver_utils.py`已更新到最新版本（约42KB）

### 问题：`[WinError 193] %1 不是有效的 Win32 应用程序`
**解决：** ChromeDriver 路径问题，已通过WebDriver修复解决

### 问题：`UnicodeDecodeError: 'gbk' codec can't decode`
**解决：** 文件操作添加 `encoding='utf-8'`

### 问题：端口 8.221.122.212:5001 无法访问
**解决：** 
1. 检查Python进程是否在运行：`tasklist | findstr python`
2. 检查应用启动日志：`type logs\app.log`
3. 检查防火墙设置，确保端口开放

### 问题：RabbitMQ 连接失败
**解决：** 应用会自动降级到本地任务处理，不影响核心功能

### 问题：SSH连接失败
**解决：** 
```bash
# 检查SSH配置
cat ~/.ssh/config | grep -A5 ecs-new

# 测试连接
ssh -v ecs-new "echo test"
```

---

**🎯 实际部署验证（<your-ip>）：**

**SSH配置确认：**
```bash
# 查看SSH配置
cat ~/.ssh/config | grep -A 5 "Host ecs"
# 输出：
# Host ecs
#     HostName <your-ip>
#     User Administrator
#     IdentityFile /Users/victor/.ssh/ecs_key
#     IdentitiesOnly yes
#     StrictHostKeyChecking no

# 连接测试
ssh ecs "echo 'Connection successful'"
# 输出：Connection successful

# Python环境验证
ssh ecs "cd C:\\opt\\yuwen-scrawler && python --version"
# 输出：3.11.5 (tags/v3.11.5:cce6ba9, Aug 24 2023, 14:38:34) [MSC v.1936 64 bit (AMD64)]
```

**Chrome路径修复验证：**
```bash
# 验证Chrome可执行文件路径
ssh ecs "cd C:\\opt\\yuwen-scrawler && python -c \"from utils.webdriver_utils import _find_chrome_executable; print(_find_chrome_executable())\""
# 输出：C:\Program Files\Google\Chrome\Application\chrome.exe

# 验证进程状态
ssh ecs "tasklist | findstr python"
# 输出：python.exe                     908 RDP-Tcp#0                  3     83,536 K

# 验证端口监听
ssh ecs "netstat -an | findstr :5001"
# 输出：TCP    0.0.0.0:5001           0.0.0.0:0              LISTENING
```

**服务健康检查：**
```bash
# 健康检查端点
curl -v http://<your-ip>:5001/status/health
# 输出：
# HTTP/1.1 200 OK
# {"status":"healthy","service":"yuwen-scrawler"}
```

**部署流程总结：**
1. ✅ 使用SSH配置别名 `ecs` 连接到 <your-ip>
2. ✅ 通过scp + tar方式完成代码部署
3. ✅ WebDriver修复生效，Chrome路径正确识别
4. ✅ 应用正常启动，端口5001正常监听
5. ✅ 健康检查端点返回200状态
6. ✅ 清理临时部署文件

**最新部署经验（2025-07-12）：**
- ✅ SSH免密登录配置成功 (`ecs` - <your-ip>)
- ✅ WebDriver修复文件同步成功 (约42KB)
- ✅ Chrome可执行文件路径正确识别
- ✅ 应用服务正常启动并响应健康检查
- ✅ 使用scp + tar方式替代rsync（Windows服务器无rsync）
- ✅ 自动清理临时部署文件

---

**部署成功标志：**
✅ http://8.221.122.212:5001/status/health 返回 200
✅ http://8.221.122.212:5001/docs 可正常访问
✅ http://8.221.122.212:5001/api/worker/heartbeat 返回 200
✅ API 调用正常响应
✅ WebDriver不再卡住，任务正常处理
✅ 无压缩文件残留，使用直接同步方式

**最新部署经验（2025-07-12）：**
- ✅ SSH免密登录配置成功 (`ecs-new` - 8.221.122.212)
- ✅ WebDriver修复文件同步成功 (42KB)
- ✅ 依赖包自动安装成功 (selenium 4.34.2, webdriver-manager)
- ✅ ChromeDriver自动下载成功 (路径: `.wdm/drivers/chromedriver/win64/`)
- ✅ WebDriver创建测试通过
- ✅ 浏览器状态检查脚本运行正常
- ⚠️ 需要避免Unicode字符解决Windows GBK编码问题
- ⚠️ Chrome需要无头模式运行（服务器环境）

**🔧 新增工具脚本：**
- `check_ssh_config.sh` - SSH配置检查和连接测试
- `simple_browser_check.py` - 浏览器环境检查和依赖自动安装
- `test_browser_status.py` - 完整的浏览器状态测试

**💡 重要经验：**
1. **SSH配置管理** - 不同IP对应不同密钥，使用前必须验证
2. **编码问题解决** - 避免Unicode字符，使用纯ASCII输出
3. **依赖自动安装** - 脚本可自动检测并安装缺失包
4. **ChromeDriver路径** - 会自动下载到`.wdm/drivers/`目录
5. **WebDriver工作验证** - 创建成功即表示环境配置正确 