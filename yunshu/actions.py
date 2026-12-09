
from __future__ import annotations
import logging
from typing import Awaitable ,Callable, Dict, List
from .config import Server
from .executor import RemoteExecutor
from .inspector import HostReport
from .checks import Severity

log = logging.getLogger("yunshu.actions")

# 动作函数签名： (executor, server) -> 描述字符串
ActionFn = Callable[[RemoteExecutor, Server], Awaitable[str]]

async def restart_unhealthy(ex: RemoteExecutor, s: Server) -> str:
    # 只重启 unhealthy 容器，幂等；先列后重启，避免动到正常服务
    listed = await ex.run(s,"docker ps -a --filter health=unhealthy --format '{{.Names}}'")
    names = [n for n in listed.stdout.split() if n.strip()]
    if not names:
        return "无异常容器，跳过"
    out = []
    for n in names:
        r = await ex.run(s, f"docker restart {n}")
        out.append(f"{n}:{'OK' if r.ok else 'FAIL'}")
    return "重启 " + ", ".join(out)
async def cleanup_docker_logs(ex: RemoteExecutor, s: Server) -> str:
    # 磁盘高水位通用清理
    r = await ex.run(s, "truncate -s 0 /var/lib/docker/containers/*/*-json.log")
    return "清理容器日志 " + ("OK" if r.ok else "FAIL")

ACTIONS: Dict[str, ActionFn] = {
    "restart_unhealthy": restart_unhealthy,
    "cleanup_docker_logs": cleanup_docker_logs,
}

class ActionRunner:
    def __init__(self,executor: RemoteExecutor,dry_run: bool = True,auto_approve: bool = False):
        self.executor = executor
        self.dry_run = dry_run
        self.auto_approve = auto_approve

    async def run(self, host_reports: List[HostReport]) -> List[str]:
        taken: List[str] = []
        for hr in host_reports:
            if not hr.reachable:
                continue
            triggered = { r.action_id for r in hr.results if r.severity == Severity.FAIL and r.action_id}
            for action_id in triggered:
                fn = ACTIONS.get(action_id)
                if not fn:
                    taken.append(f"[{hr.server.name}] 未注册动作 ｛action_id｝")
                    continue
                if self.dry_run:
                    taken.append(f"[DRY-RUN][{hr.server.name}] 将执行 {action_id}"
                                 f" (未实际执行，加 --apply 启用) ")
                    continue
                    if not self.auto_approve:
                        # 真实审批位：生产可接通知渠道回调/人工确认
                        log.info("等待审批 %s on %s", action_id, hr.server.name)
                    desc = await fn(self.executor, hr.server)
                    taken.append(f"[{hr.server.name}] {action_id}: {desc}")
            return taken



