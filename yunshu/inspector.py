
from __future__ import annotations
import asyncio, logging
from dataclasses import dataclass, field
from typing import Optional
from .config import Server, Settings
from .pool import AsyncConnectionPool
from .executor import RemoteExecutor, ExecResult
from .checks import CheckSpec, CheckResult, Severity, default_suite

log = logging.getLogger("yunshu.inspector")

@dataclass
class HostReport:
    server: Server
    results: list[CheckResult] = field(default_factory=list)
    reachable: bool = True

    @property
    def worst(self) -> Severity:
        if not self.reachable:
            return Severity.FAIL
        order = [Severity.OK, Severity.WARN, Severity.FAIL]
        worst = Severity.OK
        for r in self.results:
            if order.index(r.severity) > order.index(worst):
                worst = r.severity
        return worst

@dataclass
class InspectionReport:
    ts: str
    hosts: list[HostReport]
    actions_taken: list[str] = field(default_factory=list)

class Inspector:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.pool = AsyncConnectionPool(settings.pool)
        self.executor = RemoteExecutor(
            self.pool, settings.retry, settings.cmd_timeout_sec)

    async def check_one(self,server: Server,spec: CheckSpec) -> Optional[CheckResult]:
        res: ExecResult = await self.executor.run(server, spec.command)
        if res.exit_code == -1: # 完全跑不起来(连接失败/重试耗尽)
            return CheckResult(
                name=spec.name, severity=Severity.FAIL,
                observed="-", threshold=spec.threshold, command=spec.command,
                detail=f"执行失败: {res.error}", action_id=spec.action_id)
        observed = spec.parse(res)
        if observed is None:
            return CheckResult(
                name=spec.name, severity=Severity.FAIL,
                observed="-", threshold=spec.threshold, command=spec.command,
                detail="输出解析失败", action_id=spec.action_id)

        sev = spec.judge(observed)
        detail = ""
        return CheckResult(
            name=spec.name, severity=sev, observed=f"{observed:.2f}"
            if isinstance(observed, float) else str(observed),
            threshold=spec.threshold, command=spec.command, detail=detail,
            action_id=spec.action_id
        )

    async def inspect_host(self, server: Server,
                           suite: list[CheckSpec]) -> HostReport:
        hr = HostReport(server=server)
        # 先用一个清亮命令探活， 连不上则整台标 unreachable
        probe = await self.executor.run(server, "echo __up__",timeout=8)
        if "__up__" not in probe.stdout:
            hr.reachable = False
            return hr
        for spec in suite:
            hr.results.append(await self.check_one(server, spec))
        return hr

    async def run_suite(self, suite: Optional[list[CheckSpec]] = None) -> InspectionReport:
        import datetime
        suite = suite or default_suite()
        self.pool.start_evictor()
        tasks = [self.inspect_host(s, suite) for s in self.settings.servers]
        hosts = await asyncio.gather(*tasks, return_exceptions=False)
        ts = datetime.datetime.now().isoformat(timespec="seconds")
        return InspectionReport(ts=ts,hosts=list(hosts))

    async def aclose(self) -> None:
        await self.pool.close()




