# 使用轻量级 Python 镜像
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝项目代码
COPY . .

# 暴露 Prometheus 指标端口 （默认 8000）
EXPOSE 8000

# 默认执行巡检命令 （可以通过 docker run 覆盖）
ENTRYPOINT ["python","-m","yunshu.cli"]
CMD ["--metrics"]
