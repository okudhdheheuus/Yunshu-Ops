from __future__ import annotations
from .metrics import CMD_HIST
import asyncio,random,logging
from dataclasses import dataclass
from typing import Optional, Sequence
import asyncssh
from .config import Server,RetryConf
from .pool import AsyncConnectionPool

log = logging.getLogger("yunshu.executor")
@dataclass
class ExecResult:
    host: str
    command: str
    stdout: str
    stderr: str
    exit_code: int
    elapsed_ms: int
    ok: bool
    error: Optional[str] = None

class RemoteExecutor:
    def __init__(self, pool: AsyncConnectionPool,retry: RetryConf,cmd_timeout: float):
        self.pool = pool
        self.retry = retry
        self.cmd_timeout = cmd_timeout

    def _delay(self,attempt: int) -> float:
        base = min(self.retry.base_delay_sec * (2 ** attempt),
                   self.retry.max_delay_sec)
        return base + random.uniform(0,base * 0.25)

    async def run(self,server: Server,command: str,timeout: Optional[float] = None) -> ExecResult:
        timeout = timeout or self.cmd_timeout
        loop = asyncio.get_running_loop()
        last_err: Optional[str] = None
        for attempt in range(self.retry.attempts):
            t0 = loop.time()
            try:
                async with self.pool.connection(server) as conn:
                    try:
                        async with asyncio.timeout(timeout):
                            res = await conn.run(command,check=False)
                    except TimeoutError:
                        conn.abort()
                        raise
                    elapsed = int((loop.time() - t0) * 1000)
                    CMD_HIST.observe(elapsed)
                    if res.exit_status == 0 or attempt == self.retry.attempts - 1:
                        return ExecResult(
                            host=server.name,command=command,
                            stdout=res.stdout or "", stderr=res.stderr or "",
                            exit_code=res.exit_status,
                            elapsed_ms=elapsed,
                            ok=res.exit_status == 0,
                            error=last_err,
                        )
                    last_err = f"非零退出码 {res.exit_status}"
            except asyncio.TimeoutError:
                last_err = f"命令超时 {timeout}s"
            except asyncssh.Error as e:
                last_err = f"SSH 错误: {e}"  # 下次借连接时探活会重建
            except Exception as e:
                last_err = f"未知错误: {e}"
            if attempt < self.retry.attempts - 1:
                await asyncio.sleep(self._delay(attempt))
                log.warning("重试 %s (%d/%d): %s",server.name, attempt + 1, self.retry.attempts, last_err)
        return ExecResult(host=server.name,command=command,stdout="",stderr="", exit_code=-1, elapsed_ms=0,ok=False, error=last_err)
    async def run_argv(self,server:Server,argv:Sequence[str],timeout:Optional[float] = None) -> ExecResult:
        safe = " ".join(asyncssh.quote(str(a)) for a in argv)
        return await self.run(server, safe, timeout)

    async def fetch_file(self,server: Server,remote: str, local:str) -> None:
        async with self.pool.connection(server) as conn:
            async with conn.start_sftp_client() as sftp:
                await sftp.get(remote,local)