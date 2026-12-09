# ⛅ 云枢 (Yunshu) · 基于异步 SSH 连接池的批量服务器巡检与故障自愈平台

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![AsyncSSH](https://img.shields.io/badge/AsyncIO-AsyncSSH-green.svg)](https://github.com/ronf/asyncssh)
[![Prometheus](https://img.shields.io/badge/Monitoring-Prometheus-orange.svg)](https://prometheus.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**云枢 (Yunshu)** 是一个轻量级、无 Agent 架构的 Linux 批量巡检与自动化运维平台。它基于 Python 异步生态构建，突破了传统多线程脚本的并发瓶颈，并具备完善的连接池管理、安全自愈与 Prometheus 可观测性。

## ✨ 核心特性

*   **⚡ 异步并发引擎**：基于 `asyncssh` 和 `asyncio`，单进程即可支撑对数百台服务器的并发巡检，性能远超传统多线程/多进程方案。
*   **🔄 自研高可用连接池**：拒绝无脑建连。内置连接探活（`is_alive`）、LRU（最近最少使用）淘汰、TTL（空闲超时）驱逐机制，防止 SSH 连接泄漏或打满目标机 `MaxSessions`。
*   **🛡️ 幂等安全自愈**：对 FAIL 状态的检查项自动触发修复动作（如重启不健康容器），默认开启 `dry-run` 演练模式，确保生产环境操作安全。
*   **📊 原生可观测性**：内置 `prometheus_client` 探针，将连接池状态（Busy/Total）、命令耗时直方图实时暴露给 Prometheus，配合 Grafana 实现全链路监控。
*   **🧩 声明式检查项 DSL**：基于 `CheckSpec` 定义巡检规则，极简扩展自定义采集命令、阈值解析与严重级别判定。

## 🏗️ 系统架构

```mermaid
graph TD
    subgraph Control_Plane ["控制平面 (Windows/Linux 客户端)"]
        CLI["CLI 入口 / Typer"]
        Inspector["调度器 / Inspector"]
        Executor["执行引擎 / Executor"]
        Pool["异步 SSH 连接池 / Connection Pool"]
        Checks["声明式检查项 DSL / Checks"]
        Action["自愈执行器 / ActionRunner"]
        Metrics["监控探针 / Metrics"]
    end

    subgraph Target_Machines ["被管目标机群 (Linux)"]
        NodeA["Target Node A"]
        NodeB["Target Node B"]
    end

    subgraph Observability ["可观测性底座 (云主机)"]
        Prometheus["Prometheus Server"]
        Grafana["Grafana Dashboard"]
    end

    CLI --> Inspector
    Inspector --> Checks
    Inspector --> Executor
    Executor -->|借还连接| Pool
    Pool -->|SSH 长连接| NodeA
    Pool -->|SSH 长连接| NodeB
    Inspector --> Action
    Action -->|执行修复| Executor
    Metrics -->|暴露 :8000/metrics| Prometheus
    Prometheus --> Grafana
```

## 🚀 快速开始

### 1. 环境准备
要求 Python >= 3.11。建议使用虚拟环境：
```bash
git clone https://github.com/[YOUR_GITHUB_USERNAME]/yunshu.git
cd yunshu
python -m venv .venv
source .venv/bin/activate  # Windows 下为 .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置主机清单
复制示例配置文件，并填入你要巡检的主机信息（建议使用 SSH 密钥认证）：
```bash
cp inventory.example.yaml inventory.yaml
vim inventory.yaml
```


### 3. 执行巡检
```bash
# 默认 dry-run 演练模式，不执行真实自愈动作
python -m yunshu.cli

# 开启指标暴露服务（供 Prometheus 抓取）
python -m yunshu.cli --metrics

# 谨慎操作：真实执行自愈动作（如重启容器）
python -m yunshu.cli --apply
```

这是揉合了所有细节、包含建目录、写配置、中心端自带 node-exporter 的完整版 Markdown 章节。直接全选复制，替换掉你 README 中的监控部署部分即可：

```markdown
## 📊 监控栈一键部署 (Observability Stack)

本仓库采用标准的 **中心端 (Center)** + **目标端 (Target)** 分布式架构。请确保两台机器均已安装 Docker 与 Docker Compose。

- **目标端 (Target)**：仅部署 `node-exporter`，负责采集硬件指标（CPU/内存/磁盘）。
- **中心端 (Center)**：部署 `prometheus`、`grafana` 以及自身的 `node-exporter`，负责抓取数据、展示大屏，并监控自身状态。

### 1. 目标端部署 (Target 机器)
在需要被监控的服务器上，执行以下命令创建目录、生成配置并启动：

```bash
# 1. 创建目录并进入
mkdir -p /opt/yunshu-monitor/target && cd /opt/yunshu-monitor/target

# 2. 生成 docker-compose.yml
cat > docker-compose.yml << 'EOF'
services:
  node_exporter:
    image: prom/node-exporter:v1.8.2
    container_name: yunshu-target-node
    restart: always
    ports:
      - "9100:9100"
    pid: host
    volumes:
      - "/:/host:ro,rslave"
    command: ["--path.rootfs=/host"]
    security_opt:
      - label=disable
EOF

# 3. 启动服务
docker compose up -d
```
*(注：请确保目标端防火墙或云厂商安全组已放行 `9100` 端口，以便中心端跨机抓取数据。)*

### 2. 中心端部署 (Center 机器)
在运行监控大屏的服务器上，执行以下命令创建目录、生成配置并启动：

```bash
# 1. 创建目录并进入
mkdir -p /opt/yunshu-monitor/center && cd /opt/yunshu-monitor/center

# 2. 生成 docker-compose.yml（包含 Prometheus、Grafana 和自身的 Node Exporter）
cat > docker-compose.yml << 'EOF'
services:
  node_exporter:
    image: prom/node-exporter:v1.8.2
    container_name: yunshu-center-node
    restart: always
    ports:
      - "9100:9100"
    pid: host
    volumes:
      - "/:/host:ro,rslave"
    command: ["--path.rootfs=/host"]
    security_opt:
      - label=disable

  prometheus:
    image: prom/prometheus:v2.53.0
    container_name: yunshu-prometheus
    restart: always
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus

  grafana:
    image: grafana/grafana:11.2.0
    container_name: yunshu-grafana
    restart: always
    ports:
      - "3000:3000"
    volumes:
      - ./grafana-data:/var/lib/grafana
EOF

# 3. 生成 prometheus.yml
# ★ 注意：请将下方的 TARGET_IP_HERE 替换为目标端真实的 IP
cat > prometheus.yml << 'EOF'
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'nodes'
    static_configs:
      - targets: 
          - '127.0.0.1:9100'       # 中心端自身
          - 'TARGET_IP_HERE:9100'  # ★ 替换为目标端机器 IP
EOF

# 4. 启动服务
docker compose up -d
```

### 3. 访问控制台
*   **Prometheus**: `http://<中心机IP>:9090`
*   **Grafana**: `http://<中心机IP>:3000` (默认账号密码: `admin` / `admin`)

### 4. 导入 Grafana 大盘
1. 登录 Grafana，在左侧菜单进入 `Data sources`，添加 `Prometheus`。
2. URL 填写 `http://127.0.0.1:9090`（中心端同机部署，直接走本地回环），点击 `Save & test`。
3. 进入 `Dashboards` -> `Import`，输入 ID **`1860`** (Node Exporter Full) 并导入。
4. 即可查看精美的服务器底层硬件监控大屏（左上角 Host 下拉框可切换中心端和目标端）。

### 5. 云枢业务监控 (可选)
若你想监控云枢程序自身的连接池状态与命令耗时，请修改中心端的 `prometheus.yml`，追加云枢程序的抓取任务，并重启 Prometheus (`docker restart yunshu-prometheus`)：

```yaml
  - job_name: 'yunshu'
    static_configs:
      - targets: ['YUNSHU_IP_HERE:8000'] # ★ 替换为运行云枢程序的机器 IP
```

之后在 Prometheus 或 Grafana 界面即可查询以下核心指标：
*   `yunshu_pool_connections` (当前池内连接数)
*   `yunshu_pool_connections_busy` (正在使用的连接数)
*   `yunshu_cmd_duration_ms_bucket` (远程命令耗时分布)

## 🖼️ 效果展示

![img.png](img.png)

![云舒grafana看板.png](%E4%BA%91%E8%88%92grafana%E7%9C%8B%E6%9D%BF.png)


## 🛠️ 进阶排坑指南 (核心工程挑战)

在这个项目的开发过程中，解决了一系列异步编程与底层网络管理的棘手问题，这也是本项目的核心工程价值：

1. **协程超时与底层通道泄漏**：在处理耗时较长的远程命令（如 `top`、大文件扫描）时，解决了 `asyncio.wait_for` 超时取消任务后，底层 SSH Channel 依然挂起无法释放的问题，导致连接池出现“僵尸连接”假死。通过升级至 `asyncio.timeout` 并在异常捕获中强制调用 `conn.abort()` 物理切断，彻底杜绝了死锁。
2. **异步并发下的竞态与死锁保护**：在连接池 `_acquire` 逻辑中，由于 `await` 切换协程会导致全局状态被其他任务修改，存在重复建连或超出单机并发上限的风险。通过引入 `asyncio.Lock` 严格串行化“探活”、“复用”与“新建”的判定逻辑，确保池状态强一致。
3. **跨网段采集与容器网络路由冲突**：在接入可观测性体系时，解决了 Tailscale 虚拟网卡（CGNAT 网段）与 Docker Bridge 网络的路由冲突，使得运行在容器内的 Prometheus 能够稳定、无缝地抓取处于异网段的目标机与本地宿主机的真实指标。

## 📄 License
This project is licensed under the MIT License.
```