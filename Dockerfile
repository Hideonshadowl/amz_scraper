# 使用官方 Python 3.11 slim 作为基础镜像
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

# 安装系统依赖（Chrome + 无头显示 + 常用工具）
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget gnupg curl unzip \
        xvfb x11vnc fluxbox wmctrl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# 安装 Google Chrome（适配多架构）
RUN wget -q -O /tmp/google-chrome-key.pub https://dl.google.com/linux/linux_signing_key.pub && \
    gpg --dearmor < /tmp/google-chrome-key.pub > /etc/apt/trusted.gpg.d/google-chrome.gpg && \
    echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list && \
    apt-get update && \
    (apt-get install -y --no-install-recommends google-chrome-stable || \
     echo "Chrome stable not available, trying chromium") && \
    (which google-chrome-stable || apt-get install -y --no-install-recommends chromium) && \
    rm -rf /var/lib/apt/lists/* /tmp/google-chrome-key.pub

# 复制依赖文件并安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 额外依赖（若 requirements.txt 中缺失）
RUN pip install --no-cache-dir pika neo4j psycopg2-binary schedule

# 安装 spaCy 英语模型
RUN python -m spacy download en_core_web_lg

# 复制项目代码
COPY . .

# 创建日志、备份目录（防止挂载缺失）
RUN mkdir -p logs backup chrome-data

# 设置 Chrome 相关环境变量
ENV CHROME_BIN=/usr/bin/google-chrome-stable \
    DISPLAY=:99

# 检测并设置正确的Chrome二进制路径
RUN if [ -f /usr/bin/google-chrome-stable ]; then \
        echo "Using google-chrome-stable"; \
    elif [ -f /usr/bin/chromium ]; then \
        ln -s /usr/bin/chromium /usr/bin/google-chrome-stable && \
        echo "Using chromium as google-chrome-stable"; \
    else \
        echo "No Chrome browser found!" && exit 1; \
    fi

# 启动脚本，包含虚拟显示
RUN echo '#!/bin/bash\n\n# 清理旧的X锁文件\nrm -f /tmp/.X99-lock /tmp/.X-unix/X99\n\n# 启动虚拟显示\nXvfb :99 -screen 0 1920x1080x24 &\n\n# 给 Chrome 一点启动时间\nsleep 2\n\n# 执行传入的 CMD\nexec "$@"' > /usr/local/bin/docker-entrypoint.sh && chmod +x /usr/local/bin/docker-entrypoint.sh

# 暴露常用端口（Flask/FastAPI 服务）
EXPOSE 5000 5001

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["python", "app.py"]