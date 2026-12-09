from __future__ import annotations
import yaml, os
from  pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Server(BaseModel):
    name: str
    host: str
    port: int = 22
    username: str
    auth: Literal["key", "password"] = "key"
    key_file: Optional[str] = None  # 私钥路径，~ 会展开
    password_env: Optional[str] = None  # 密码从环境变量取，绝不写死
    tags: list[str] = Field(default_factory=list)

class PoolConf(BaseModel):
    max_size: int = 10
    max_per_host: int = 4
    idle_ttl_sec: float = 120.0
    connect_timeout_sec: float = 10.0

class RetryConf(BaseModel):
    attempts: int = 3
    base_delay_sec: float = 0.5
    max_delay_sec: float = 8.0

class Settings(BaseModel):
    servers: list[Server]
    pool: PoolConf = PoolConf()
    retry: RetryConf = RetryConf()
    cmd_timeout_sec: float = 30.0
    report_dir: str = "./reports"

    @classmethod
    def load(cls, path: str) -> "Settings":
        raw = Path(path).read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        return cls(**data)




