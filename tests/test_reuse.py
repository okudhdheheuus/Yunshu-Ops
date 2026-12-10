
import asyncio
import pytest
from yunshu.config import Settings
from yunshu.inspector import Inspector

@pytest.mark.skipif(
    not __import__("os").path.exists("inventory.yaml"),
    reason="需要真实的 inventory.yaml 才能进行集成测试"
)
@pytest.mark.asyncio
async def test_connection_reuse_in_single_process():
    """
    集成测试：验证在同一个进程内连续巡检，连接池是否成功复用底层连接
    """
    settings = Settings.load("inventory.yaml")
    ins = Inspector(settings)

    # 跑第一次巡检
    await ins.run_suite()
    stats_1 = ins.pool.states()

    # 跑第二次巡检
    await ins.run_suite()
    stats_2 = ins.pool.states()

    # 断言： 跑第二次时， 池子里的连接总数没有增加，证明连接被复用
    assert stats_2["total"] == stats_1["total"],"连接池没有复用，产生了新的连接！"
    assert stats_2["busy"] == 0, "巡检结束后，连接没有被成功归还（发生了泄露）!"

    await ins.aclose()


