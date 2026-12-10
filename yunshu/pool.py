from __future__ import annotations
import time, asyncio, logging
from collections import OrderedDict
from contextlib import asynccontextmanager
from typing import List,Optional
import asyncssh
from .metrics import EVICT_TOTAL, LRU_EVICT_TOTAL
from .config import Server, PoolConf
from .credentials import cred_provider

log = logging.getLogger("yunshu.pool")

class _PooledConn:
    __slots__ = ("conn","server","created_at","last_used","in_use")
    def __init__(self,conn,server:Server):
        self.conn=conn
        self.server=server
        self.created_at=time.monotonic()
        self.last_used=self.created_at
        self.in_use=False

    def is_alive(self) -> bool:
        return not self.conn.is_closed()

class AsyncConnectionPool:
    def __init__(self,conf:PoolConf):
        self.conf = conf
        self._pool: OrderedDict[str, List[_PooledConn]] = OrderedDict()
        self._lock = asyncio.Lock()
        self._evictor: Optional[asyncio.Task] = None

    # ------建连-------
    async def _new_conn(self, server:Server):
        opts = cred_provider.build_client_opts(server)
        conn = await asyncssh.connect(
            **opts, connect_timeout=self.conf.connect_timeout_sec
        )
        log.info("建立连接 -> %s (%s:%d)",server.name,server.host,server.port)
        return _PooledConn(conn,server)

    # ---------- 借连接（探活失败则重建） --------
    async def _acquire(self,server:Server):
        async with self._lock:
            bucket = self._pool.get(server.name)
            if bucket:
                for i in range(len(bucket)-1, -1, -1):
                    pc = bucket[i]
                    if not pc.in_use:
                        if pc.is_alive():
                            pc.in_use = True
                            pc.last_used = time.monotonic()
                            return pc
                        else: # 死了，剔除
                            await self._close_conn(pc)
                            bucket.pop(i)
            if bucket is None:
                bucket = []
                self._pool[server.name] = bucket
            if len(bucket) >= self.conf.max_per_host:
                raise RuntimeError(
                    f"{server.name} 已达单机并发上限{self.conf.max_per_host}")
            await self._evict_if_full()
            pc = await self._new_conn(server)
            pc.in_use = True
            bucket.append(pc)
            return pc


    async def _release(self,pc) -> None:
        async with self._lock:
            pc.in_use = False
            pc.last_used = time.monotonic()


    # ----- LRU淘汰最久未使用空闲连接--------
    async def _evict_if_full(self) -> None:
        total = sum(len(b) for b in self._pool.values())
        if total < self.conf.max_size:
            return
        candidates = [
            (pc.last_used,name,pc)
            for name, b in self._pool.items()
            for pc in b if not pc.in_use
        ]
        if not candidates:
            return
        candidates.sort(key=lambda x: x[0])
        _, name, pc = candidates[0]
        await self._close_conn(pc)
        LRU_EVICT_TOTAL.inc()
        self._pool[name].remove(pc)
        if not self._pool[name]:
            del self._pool[name]
        log.info("LRU 淘汰空闲连接 %s", pc.server.name)

    async def _close_conn(self,pc) -> None:
        try:
            pc.conn.close()
            await pc.conn.wait_closed()
        except Exception:
            pass

    # --------公开：上下文借还--------
    @asynccontextmanager
    async def connection(self,server:Server):
        pc = await self._acquire(server)
        try:
            yield pc.conn
        finally:
            await self._release(pc)

    # ---------- TTL 空闲驱逐后台任务-------
    def start_evictor(self) -> None:
        if self._evictor and not self._evictor.done():
            return

        async def loop():
            while True:
                await asyncio.sleep(self.conf.idle_ttl_sec / 2)
                await self._evict_idle()
        self._evictor = asyncio.create_task(loop())

    async def _evict_idle(self) -> None:
        now = time.monotonic()
        async with self._lock:
            for name in list(self._pool):
                keep = []
                for pc in self._pool[name]:
                    idle = now - pc.last_used
                    if not pc.in_use and idle > self.conf.idle_ttl_sec:
                        await self._close_conn(pc)
                        EVICT_TOTAL.inc()
                        log.info("TTL"
                                 "驱逐 %s (idle=%.0fs)", pc.server.name, idle)
                    else:
                        keep.append(pc)
                if keep:
                    self._pool[name] = keep
                else:
                    del self._pool[name]

    async def close(self) -> None:
        if self._evictor:
            self._evictor.cancel()

        async with self._lock:
            for bucket in self._pool.values():
                for pc in bucket:
                    await self._close_conn(pc)
            self._pool.clear()

    def states(self) -> dict:
        total = sum(len(b) for b in self._pool.values())
        busy = sum(pc.in_use for b in self._pool.values() for pc in b)
        return {"total": total, "busy": busy,"hosts": len(self._pool)}














