#!/bin/bash

# SSH配置检查脚本
# 用于验证Windows ECS服务器的SSH配置

echo "🔍 SSH配置检查脚本 - Windows ECS部署"
echo "======================================="

# 检查SSH配置文件
echo ""
echo "📋 1. 检查SSH配置文件..."
if [ -f ~/.ssh/config ]; then
    echo "✅ SSH配置文件存在"
    echo ""
    echo "📄 当前SSH配置:"
    cat ~/.ssh/config
else
    echo "❌ SSH配置文件不存在: ~/.ssh/config"
    exit 1
fi

# 检查SSH密钥文件
echo ""
echo "📋 2. 检查SSH密钥文件..."
if [ -f ~/.ssh/ecs_key_new ]; then
    echo "✅ 新服务器SSH密钥存在: ~/.ssh/ecs_key_new"
    ls -la ~/.ssh/ecs_key_new
else
    echo "❌ 新服务器SSH密钥不存在: ~/.ssh/ecs_key_new"
fi

if [ -f ~/.ssh/ecs_key ]; then
    echo "✅ 旧服务器SSH密钥存在: ~/.ssh/ecs_key"
    ls -la ~/.ssh/ecs_key
else
    echo "❌ 旧服务器SSH密钥不存在: ~/.ssh/ecs_key"
fi

# 检查密钥权限
echo ""
echo "📋 3. 检查密钥权限..."
for key in ~/.ssh/ecs_key_new ~/.ssh/ecs_key; do
    if [ -f "$key" ]; then
        permissions=$(ls -la "$key" | cut -d' ' -f1)
        if [[ "$permissions" == "-rw-------" ]]; then
            echo "✅ $key 权限正确: $permissions"
        else
            echo "⚠️ $key 权限不正确: $permissions (应该是 -rw-------)"
            echo "   修复命令: chmod 600 $key"
        fi
    fi
done

# 测试SSH连接
echo ""
echo "📋 4. 测试SSH连接..."

# 测试新服务器
echo "🔍 测试新服务器连接 (8.221.122.212)..."
if ssh -o ConnectTimeout=10 ecs-new "echo 'New server connection OK'" 2>/dev/null; then
    echo "✅ 新服务器连接成功"
else
    echo "❌ 新服务器连接失败"
    echo "   检查命令: ssh -v ecs-new 'echo test'"
fi

# 测试旧服务器
echo "🔍 测试旧服务器连接 (<your-ip>)..."
if ssh -o ConnectTimeout=10 ecs "echo 'Old server connection OK'" 2>/dev/null; then
    echo "✅ 旧服务器连接成功"
else
    echo "❌ 旧服务器连接失败"
    echo "   检查命令: ssh -v ecs 'echo test'"
fi

# 显示部署命令示例
echo ""
echo "📋 5. 部署命令示例..."
echo "新服务器部署 (8.221.122.212):"
echo "  scp utils/webdriver_utils.py ecs-new:C:/yuwen-scrawler/utils/"
echo "  ssh ecs-new 'cd /d C:\\yuwen-scrawler && python app.py'"
echo ""
echo "旧服务器部署 (<your-ip>):"
echo "  scp utils/webdriver_utils.py ecs:C:/yuwen-scrawler/utils/"
echo "  ssh ecs 'cd /d C:\\yuwen-scrawler && python app.py'"

echo ""
echo "🎉 SSH配置检查完成！"
echo "如果发现问题，请按照上述提示进行修复。" 