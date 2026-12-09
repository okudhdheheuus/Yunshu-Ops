
from __future__ import annotations
from dataclasses import dataclass,field
from enum import Enum
from typing import Callable, Optional
from .executor import ExecResult

class Severity(str,Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"

@dataclass
class CheckResult:
    name: str
    severity: Severity
    observed: str
    threshold: str
    command: str
    detail: str = ""
    action_id: Optional[str] = None

# 解析函数签名： (ExecResult) -> (observed_value, ok_bool)
# 阈值判定函数签名： (observed) -> Severity

@dataclass
class CheckSpec:
    name: str
    command: str
    parse: Callable[[ExecResult], Optional[float]]
    judge: Callable[[float], Severity]
    threshold: str
    action_id: Optional[str] = None

def _last_float(res: ExecResult) -> Optional[float]:
    text = res.stdout or ""
    for line in reversed(text.strip().splitlines()):
        try:
            return float(line.strip())
        except ValueError:
            continue
    return None

def cpu_check(threshold: float = 80.0) -> CheckSpec:
    # top 取空闲率，换算成使用率 (Rock/RHEL 的procps top 第8列 为idle)
    cmd = "awk '/^cpu /{u=$2+$4; t=$2+$3+$4+$5+$6+$7+$8; print (u/t)*100}' /proc/stat"
    return CheckSpec(
        name="CPU使用率", command=cmd, parse=_last_float,
        judge=lambda v: Severity.OK if v < threshold * 0.75
        else (Severity.WARN if v < threshold else Severity.FAIL),
        threshold=f"<{threshold}%", action_id="cpu_alert")

def mem_check(threshold: float = 85.0) -> CheckSpec:
    cmd = "free | awk '/Mem/ {print $3/$2*100}'"
    return CheckSpec(
        name="内存使用率",command=cmd,parse=_last_float,
        judge=lambda v: Severity.OK if v < threshold*0.8 else (Severity.WARN if v < threshold else Severity.FAIL),
        threshold=f"<{threshold}%"
    )

def disk_check(threshold: float = 90.0) -> CheckSpec:
    cmd = "df -P / | awk 'NR==2 {gsub(/%/,\"\",$5); print $5}'"
    return CheckSpec(
        name="根分区使用率", command=cmd, parse=_last_float,
        judge=lambda v: Severity.OK if v < threshold*0.85 else (Severity.WARN if v < threshold else Severity.FAIL),
        threshold=f"<{threshold}%"
    )

# 容器健康检查： 返回“不健康的容器数量”，>0 即FAIL，并触发重启自愈
# (Rock Linux 若用 podman-docker, 命令名 docker 已兼容)
def container_check() -> CheckSpec:
    cmd = ("docker ps -a --filter health=unhealthy "
           "--format '{{.Names}}' | wc -l")
    return CheckSpec(
        name="异常容器数",command=cmd,parse=_last_float,
        judge=lambda v: Severity.OK if v == 0 else Severity.FAIL,
        threshold="=0",action_id="restart_unhealthy")
# 自定义检查： 随便给命令 + 解析+判定，体现DSL的可拓展性
def custom_check(name:str,command: str,
                 parse: Callable[[ExecResult], Optional[float]],
                 judge: Callable[[float], Severity],
                 threshold: str, action_id: Optional[str] = None) -> CheckSpec:
    return CheckSpec( name=name, command=command, parse=parse,
                      judge=judge, threshold=threshold,
                      action_id=action_id)

def default_suite() -> list[CheckSpec]:
    return [cpu_check(), mem_check(), disk_check(), container_check()]









