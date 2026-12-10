import pytest
from yunshu.actions import ActionRunner
from yunshu.executor import ExecResult
from yunshu.inspector import HostReport
from yunshu.checks import CheckResult, Severity
from yunshu.config import Server


class FakeExecutor:
    def __init__(self):
        self.calls = []
    async def run(self, server, command, timeout=None):
        self.calls.append(command)
        if command.startswith("docker ps"):
            return ExecResult(host=server.name, command=command,
                              stdout="c1\nc2", stderr="", exit_code=0,
                              elapsed_ms=1, ok=True)
        return ExecResult(host=server.name, command=command,
                          stdout="", stderr="", exit_code=0,
                          elapsed_ms=1, ok=True)

def make_fail_report():
    server = Server(name="h1", host="1.1.1.1", username="ops", auth="key", key_file="x")
    hr = HostReport(server=server)
    hr.results.append(CheckResult(name="异常容器数", severity=Severity.FAIL,
                                  observed="2", threshold="=0", command="...",
                                  action_id="restart_unhealthy"))
    return hr

@pytest.mark.asyncio
async def test_dry_run_does_not_execute():
    ex = FakeExecutor()
    runner = ActionRunner(ex, dry_run=True, auto_approve=True)
    taken = await runner.run([make_fail_report()])
    assert any("DRY-RUN" in t for t in taken)
    assert len(ex.calls) == 0          # dry-run 一条命令都没发

@pytest.mark.asyncio
async def test_apply_executes():
    ex = FakeExecutor()
    runner = ActionRunner(ex, dry_run=False, auto_approve=True)
    taken = await runner.run([make_fail_report()])
    assert any("重启" in t for t in taken)
    assert len(ex.calls) >= 2          # 先列出，再逐容器重启


@pytest.mark.asyncio
async def test_multi_host_all_processed():
    ex = FakeExecutor()
    runner = ActionRunner(ex, dry_run=True)
    taken = await runner.run([make_fail_report(), make_fail_report()])
    assert len(taken) == 2



