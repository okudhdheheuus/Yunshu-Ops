from __future__ import annotations
import os,stat
from pathlib import Path
import asyncssh
from .config import Server

class CredentialError(RuntimeError):
    pass

class CredentialProvider:
    def build_client_opts(self,s: Server) -> dict:
        known = os.path.expanduser('~/.ssh/known_hosts')
        base = {
            "host": s.host, "port": s.port, "username": s.username,
            "known_hosts": known,  # 严格校验主机指纹，防中间人
            "client_keys": None, "password": None,
        }
        if s.auth == "key":
            key_path = os.path.expanduser(s.key_file or "")
            if not key_path or not Path(key_path).exists():
                raise CredentialError(f"密钥不存在: {key_path}")
            self._check_key_perm(key_path)
            base["client_keys"] = key_path
        else:
            pw = os.environ.get(s.password_env or "")
            if not pw:
                raise CredentialError(f"环境变量 {s.password_env} 未设置密码")
            base["password"] = pw
        return base

    def _check_key_perm(self,path: str) -> None:
        # 私钥权限过宽(Windows 不强制则跳过)——生产 Linux(Rock/RHEL 系)上必须 600
        if os.name == "nt":
            return
        mode = Path(path).stat().st_mode
        if mode & stat.S_IROTH or mode & stat.S_IWOTH:
            raise CredentialError(f"私钥权限过宽，请 chmod 600 {path}")
# 全局单例
cred_provider = CredentialProvider()