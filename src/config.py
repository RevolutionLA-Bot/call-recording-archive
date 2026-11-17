"""Config loader: reads config.yaml, applies proxy env, resolves paths."""
from __future__ import annotations
import os
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"


def load(path: str | Path | None = None) -> dict:
    p = Path(path) if path else CONFIG_PATH
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    # resolve relative paths against project root
    for key in ("work_dir", "db_path", "voices_dir"):
        v = cfg.get(key)
        if v and not Path(v).is_absolute():
            cfg[key] = str(ROOT / v)
    apply_proxy(cfg)
    return cfg


def apply_proxy(cfg: dict):
    px = cfg.get("proxy") or {}
    # 国内站点永远直连（requests 在 Windows 会读注册表系统代理，必须显式 NO_PROXY）。
    # 注意是「追加」不是「覆盖」：用户环境里已有的直连白名单（公司内网、自建镜像、
    # 10.0.0.0/8 这类）被整段抹掉之后，那些地址会突然开始走代理然后超时，
    # 而且报错发生在完全无关的地方，极难定位。
    direct = ["localhost", "127.0.0.1", "*.modelscope.cn", "*.aliyuncs.com", "*.tuna.tsinghua.edu.cn"]
    current = os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or ""
    merged = [s.strip() for s in current.split(",") if s.strip()]
    for host in direct:
        if host not in merged:
            merged.append(host)
    value = ",".join(merged)
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = value

    if px.get("enabled"):
        os.environ["HTTP_PROXY"] = px.get("http", "")
        os.environ["HTTPS_PROXY"] = px.get("https", "")
    else:
        os.environ.pop("HTTP_PROXY", None)
        os.environ.pop("HTTPS_PROXY", None)
    # 不再替用户决定离线开关：原来无条件 setdefault("HF_HUB_OFFLINE", "0")，等于把
    # 「离线」这个默认按成「联网」。需要时由配置显式给出 hf_offline（"1"/"0"），
    # 未配置就保留用户环境里的值，什么都不动。
    hf_offline = px.get("hf_offline")
    if hf_offline is not None:
        os.environ["HF_HUB_OFFLINE"] = str(hf_offline)


if __name__ == "__main__":
    import json
    c = load()
    c.pop("filename_patterns", None)
    print(json.dumps(c, ensure_ascii=False, indent=2))
