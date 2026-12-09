
from __future__ import annotations
import asyncio, logging, os
from pathlib import Path
import typer
from .config import Settings
from .inspector import Inspector
from .actions import ActionRunner
from .report import render_console, render_markdown
from .metrics import serve_metrics, metrics_loop

app = typer.Typer()
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")

@app.command()
def inspect(
    inventory: str = "inventory.yaml",
    apply: bool = typer.Option(False, "--apply", help="真实执行自愈(默认dry-run)"),
    auto_approve: bool = typer.Option(False, help="自动批准所有变更"),
    metrics: bool = typer.Option(False, help="启动 Prometheus 指标端点"),
):
    settings = Settings.load(inventory)
    Path(settings.report_dir).mkdir(parents=True, exist_ok=True)

    async def _main():
        ins = Inspector(settings)
        if metrics:
            serve_metrics(8000)
            asyncio.create_task(metrics_loop(ins.pool))
        rep = await ins.run_suite()
        runner = ActionRunner(ins.executor, dry_run=not apply,
                              auto_approve=auto_approve)
        rep.actions_taken = await runner.run(rep.hosts)
        if rep.actions_taken and apply:
            rep = await ins.run_suite()
        render_console(rep)
        out = os.path.join(settings.report_dir,
                           f"inspect_{rep.ts.replace(':', '-')}.md")
        render_markdown(rep,out)
        typer.echo(f"报告已写入 {out}")
        if metrics:
            typer.echo("指标服务已启动：http://127.0.0.1:8000/metrics")
            typer.echo("按 Ctrl+C 退出程序")
            await asyncio.Event().wait() # 等待用户中断程序
        await ins.aclose()
    asyncio.run(_main())
if __name__ == "__main__":
    app()
