from pathlib import Path

import yaml


def merge(base, over):
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            out[key] = merge(base[key], value)       # e.g. llm: merge the two llm sections
        else:
            out[key] = value                         # a plain value: the local one wins
    return out


def load_config():
    cfg = yaml.safe_load(open("config.yaml"))
    local = Path("config.local.yaml")
    if local.exists():
        cfg = merge(cfg, yaml.safe_load(local.read_text()) or {})
    cfg["root"] = "."
    return cfg