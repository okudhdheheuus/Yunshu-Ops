
import asyncio, pytest

from yunshu.credentials import cred_provider
from yunshu.pool import AsyncConnectionPool
from yunshu.config import PoolConf, Server

class FakeTransport:
    def __init__(self,alive=True): self._alive = alive
    def is_alive(self): return self._alive()

class FakeConn:
    def __init__(self,alive=True):
        self._tr = FakeTransport(alive);
        self.closed = False
        self._alive = alive
    def get_transport(self): return self._tr

    def is_closed(self): return not self._alive
    def close(self): self.closed = True
    async def wait_closed(self): pass

@pytest.fixture
def server():
    return Server(name="h1",host="1.1.1.1",username="ops",auth="key",key_file="x")
def patch_connect(monkeypatch,alive=True):
    conns = []
    async def fake_connect(**kw):
        c = FakeConn(alive); conns.append(c); return c
    monkeypatch.setattr("asyncssh.connect",fake_connect)
    monkeypatch.setattr(
        cred_provider,
        "build_client_opts",
        lambda server: {"host": server.host, "port": 22, "username": "test"}
    )
    return conns

@pytest.mark.asyncio
async def test_reuse_single_connection(monkeypatch,server):
    patch_connect(monkeypatch)
    pool = AsyncConnectionPool(PoolConf(max_size=5,max_per_host=3))
    async with pool.connection(server):
        pass
    async with pool.connection(server):
        pass
    st = pool.states()
    assert st["total"] == 1


@pytest.mark.asyncio
async def test_dead_conn_rebuilt(monkeypatch, server):
    conns = patch_connect(monkeypatch,alive=False)
    pool = AsyncConnectionPool(PoolConf(max_size=5, max_per_host=3))
    async with pool.connection(server):
        pass
    async with pool.connection(server):
        pass
    assert conns[0].closed is True
    # 断言： 因为旧连接死了，所以一共创建了2条连接
    assert len(conns) == 2

@pytest.mark.asyncio
async def test_lru_evict_when_full(monkeypatch, server):
    patch_connect(monkeypatch)
    pool = AsyncConnectionPool(PoolConf(max_size=1,max_per_host=1))
    s2 = Server(name="h2", host="2.2.2.2", username="ops",auth="key",key_file="x")
    async with pool.connection(server):
        pass
    async with pool.connection(s2):
        pass
    assert pool.states()["total"] <= 1

