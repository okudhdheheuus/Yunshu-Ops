
from __future__ import annotations
import asyncio
from prometheus_client import Counter, Gauge, Histogram, start_http_server
from .pool import AsyncConnectionPool

POOL_SIZE = Gauge("yunshu_pool_connections", "当前池内连接数")
POOL_BUSY = Gauge("yunshu_pool_connections_busy","正在使用的连接数")
CMD_HIST = Histogram("yunshu_cmd_duration_ms","远程命令耗时(ms)",
                     buckets=[50,100,250,500,1000,2500,5000,10000])


EVICT_TOTAL = Counter("yunshu_pool_idle_evictions_total",
                      "TTL 空闲驱逐累计次数")
LRU_EVICT_TOTAL = Counter("yunshu_pool_lru_evictions_total","LRU淘汰次数")

async def metrics_loop(pool: AsyncConnectionPool, interval: float = 5.0):
    while True:
        st = pool.status()
        POOL_SIZE.set(st["total"])
        POOL_BUSY.set(st["busy"])
        await asyncio.sleep(interval)

def serve_metrics(port: int = 8000) -> None:
    start_http_server(port)
