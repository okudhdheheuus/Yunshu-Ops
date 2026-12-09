from __future__ import annotations
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich import box
from .inspector import InspectionReport
from .checks import Severity

SEV_STYLE = {Severity.OK: "green", Severity.WARN: "yellow",
             Severity.FAIL: "bold red"}

def render_console(rep: InspectionReport) -> None:
    console = Console()
    console.print(f"[bold]巡检报告[/] @ {rep.ts}")
    for hr in rep.hosts:
        # 这里全部换成了半角 {}
        t = Table(box=box.SIMPLE, title=f"{hr.server.name} "
                  f"[{SEV_STYLE[hr.worst]}] {hr.worst.value}[/]"
                  )
        t.add_column("检查项"); t.add_column("观测"); t.add_column("阈值")
        t.add_column("级别"); t.add_column("说明")
        if not hr.reachable:
            t.add_row("可达性", "-", "-", "[red]FAIL[/]", "无法建立连接")
        for r in hr.results:
            t.add_row(r.name, r.observed, r.threshold, 
                      f"[{SEV_STYLE[r.severity]}]{r.severity.value}[/]", 
                      r.detail or "-")
        console.print(t)

def render_markdown(rep: InspectionReport, out_path: str) -> str:
    lines = [f"# 巡检报告 {rep.ts}", ""]
    for hr in rep.hosts:
        # 这里也全换成了半角
        lines += [f"## {hr.server.name} ({hr.server.host})",
                  f"- 整体级别:**{hr.worst.value}**", ""]
        if not hr.reachable:
            lines += ["> 主机不可达，跳过明细。", ""]
            continue
        lines += ["| 检查项 | 观测 | 阈值 | 级别 | 说明 |",
                  "|---|---|---|---|---|"]
        for r in hr.results:
            lines.append(f"| {r.name} | {r.observed} | {r.threshold} "
                         f"| {r.severity.value} | {r.detail or '-'} |")
        lines.append("")
    if rep.actions_taken:
        lines += ["## 自愈动作", *[f"- {a}" for a in rep.actions_taken]]
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    return out_path