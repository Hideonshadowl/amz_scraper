# Amazon登录状态管理与云端部署指南

本指南介绍如何使用新的Amazon登录状态管理系统，实现本地登录+云端部署的完整方案。

## 🏗️ 架构概览

```
本地环境 (有界面)           云端环境 (Ubuntu无头)
┌─────────────────┐         ┌──────────────────┐
│ Playwright登录  │  同步    │ Selenium加载状态  │
│ 保存状态文件    │ ────→   │ 自动登录检查     │
│ 多国家管理      │         │ 云端爬虫服务     │
└─────────────────┘         └──────────────────┘
```

## ✨ 新增功能

### 1. 配置文件增强
- 在`server_config.json`中添加了`amazon_login`配置段
- 支持多国家登录状态文件管理
- 自动登录检查和重试机制

### 2. 登录状态管理
- **工具**: `utils/login_state_manager.py`
- **功能**: 保存/加载Playwright登录状态文件
- **特点**: 支持本地和云端环境自动检测

### 3. 本地登录工具
- **工具**: `tools/amazon_login_manager.py`
- **功能**: 使用Playwright在本地浏览器登录Amazon
- **支持**: 多国家批量处理、状态验证、云端同步

### 4. 增强的WebDriver
- **文件**: `utils/webdriver_utils.py`
- **功能**: 自动加载保存的登录状态到Selenium
- **兼容**: 完全向后兼容现有功能

### 5. 云端部署脚本
- **工具**: `deploy.sh`
- **功能**: 一键部署代码和登录状态到云端
- **特点**: 智能同步、服务管理、状态验证

## 🚀 快速开始

### 步骤1: 安装依赖

```bash
# 安装Playwright (仅本地需要)
pip install playwright
playwright install chromium
```

### 步骤2: 本地登录所有国家

```bash
# 为所有支持的国家保存登录状态
python tools/amazon_login_manager.py --all

# 或者只处理特定国家
python tools/amazon_login_manager.py --country US UK DE
```

### 步骤3: 部署到云端

```bash
# 一键部署 (替换为您的服务器信息)
./deploy.sh ubuntu@your-server-ip
```

### 步骤4: 验证部署

```bash
# 查看服务状态
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose ps"

# 查看登录状态文件
ssh ubuntu@your-server-ip "ls -la /opt/yuwen-scrawler/login_states/"
```

## 📋 详细使用指南

### 本地登录管理

#### 基本用法

```bash
# 显示帮助
python tools/amazon_login_manager.py --help

# 为单个国家登录
python tools/amazon_login_manager.py --country US

# 为多个国家登录
python tools/amazon_login_manager.py --country US UK DE

# 为所有国家登录
python tools/amazon_login_manager.py --all

# 自动登录模式（使用配置的凭据）
python tools/amazon_login_manager.py --auto-login --country US

# 无头模式（配合自动登录）
python tools/amazon_login_manager.py --headless --auto-login --all
```

#### 状态管理

```bash
# 列出现有登录状态
python tools/amazon_login_manager.py --list

# 验证状态文件
python tools/amazon_login_manager.py --validate US UK

# 验证所有状态文件
python tools/amazon_login_manager.py --validate

# 同步状态到云端
python tools/amazon_login_manager.py --sync ubuntu@your-server-ip
```

### 云端部署

#### 基本部署

```bash
# 完整部署
./deploy.sh ubuntu@your-server-ip

# 自定义项目目录
./deploy.sh --project-dir /custom/path ubuntu@your-server-ip

# 强制重新构建
./deploy.sh --force ubuntu@your-server-ip
```

#### 选择性部署

```bash
# 只同步代码，不部署服务
./deploy.sh --no-deploy ubuntu@your-server-ip

# 只同步登录状态
./deploy.sh --no-sync-code --no-deploy ubuntu@your-server-ip

# 跳过登录状态同步
./deploy.sh --no-sync-states ubuntu@your-server-ip
```

### 服务管理

```bash
# 查看服务状态
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose ps"

# 查看实时日志
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose logs -f"

# 重启服务
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose restart"

# 停止服务
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose down"

# 启动服务
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose up -d"
```

## 🔧 配置说明

### server_config.json 新增配置

```json
{
  "amazon_login": {
    "email": "your_email@example.com",
    "password": "your_password_here",
    "login_state_storage": {
      "local_path": "./login_states",
      "cloud_path": "/opt/yuwen-scrawler/login_states",
      "state_files": {
        "US": "amazon_state_us.json",
        "CA": "amazon_state_ca.json",
        "UK": "amazon_state_uk.json",
        "DE": "amazon_state_de.json",
        "FR": "amazon_state_fr.json",
        "IT": "amazon_state_it.json",
        "ES": "amazon_state_es.json"
      }
    },
    "auto_login_check": {
      "enabled": true,
      "retry_attempts": 3,
      "retry_delay_seconds": 5
    }
  }
}
```

### 支持的国家

| 国家代码 | Amazon域名 | 状态文件 |
|---------|-----------|---------|
| US | amazon.com | amazon_state_us.json |
| UK | amazon.co.uk | amazon_state_uk.json |
| DE | amazon.de | amazon_state_de.json |
| FR | amazon.fr | amazon_state_fr.json |
| IT | amazon.it | amazon_state_it.json |
| ES | amazon.es | amazon_state_es.json |
| CA | amazon.ca | amazon_state_ca.json |

## 🔍 故障排除

### 常见问题

#### 1. Playwright未安装
```bash
# 错误: ModuleNotFoundError: No module named 'playwright'
pip install playwright
playwright install chromium
```

#### 2. SSH连接失败
```bash
# 确保SSH密钥已配置
ssh-copy-id ubuntu@your-server-ip

# 测试连接
ssh ubuntu@your-server-ip "echo 'Connection successful'"
```

#### 3. 登录状态无效
```bash
# 重新生成登录状态
python tools/amazon_login_manager.py --country US

# 验证状态文件
python tools/amazon_login_manager.py --validate US
```

#### 4. Docker服务异常
```bash
# 查看详细日志
ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose logs"

# 强制重建
./deploy.sh --force ubuntu@your-server-ip
```

### 日志文件位置

- **本地日志**: `./logs/`
- **云端日志**: `/opt/yuwen-scrawler/logs/`
- **Docker日志**: `docker-compose logs`

### 状态文件位置

- **本地状态**: `./login_states/`
- **云端状态**: `/opt/yuwen-scrawler/login_states/`

## 🔄 维护流程

### 定期更新登录状态

```bash
# 每月或登录过期时执行
python tools/amazon_login_manager.py --all
./deploy.sh --no-sync-code ubuntu@your-server-ip
```

### 更新代码部署

```bash
# 代码更新后执行
./deploy.sh ubuntu@your-server-ip
```

### 监控服务状态

```bash
# 建议添加到crontab进行定期检查
*/30 * * * * ssh ubuntu@your-server-ip "cd /opt/yuwen-scrawler && docker-compose ps --quiet" >/dev/null || echo "Service down" | mail -s "Scraper Alert" admin@example.com
```

## 🛡️ 安全注意事项

1. **凭据管理**: 登录凭据存储在配置文件中，确保文件权限正确
2. **状态文件**: 登录状态文件包含敏感cookie，避免公开分享
3. **SSH密钥**: 使用SSH密钥而非密码进行服务器访问
4. **网络安全**: 确保服务器防火墙配置正确

## 📈 性能优化

1. **批量处理**: 使用`--all`参数一次性处理所有国家
2. **增量同步**: 只在登录状态变化时重新同步
3. **缓存利用**: 系统会自动缓存有效的登录状态
4. **并发控制**: 避免同时运行多个登录管理实例

## 🤝 与现有功能的兼容性

- ✅ **完全兼容**: 所有现有的爬虫功能保持不变
- ✅ **无缝集成**: 新的登录系统自动替代旧的登录逻辑
- ✅ **渐进升级**: 可以逐步迁移到新的登录管理方式
- ✅ **回退支持**: 如果新系统出现问题，会自动回退到原有登录方式

## 📞 技术支持

如果遇到问题，请按以下顺序排查：

1. 查看本文档的故障排除部分
2. 检查日志文件中的错误信息
3. 验证配置文件格式是否正确
4. 确认网络连接和权限设置

---

**注意**: 此系统专为提高Amazon爬虫的登录成功率和部署便利性而设计，请合规使用。 