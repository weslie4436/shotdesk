# -*- coding: utf-8 -*-
"""設定檔。預設值在 home/config.default.json（會上 GitHub），這台電腦自己的在 home/config.json（不會上傳）。

路徑規則只有一條：相對路徑都從「上一層」算起。
  base   從專案資料夾算
  paths  從 base 算（寫完整路徑也可以，例如把模型放到別顆硬碟）
  backup 也從 base 算，平常寫另一顆硬碟的完整路徑
所以整套要搬到別的硬碟，只要改 base 一個地方。
"""
import json
import os

import core

HERE = os.path.dirname(os.path.abspath(__file__))


def _merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _read(path):
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8-sig") as f:      # 記事本存檔會多一個看不見的開頭記號，utf-8-sig 會吃掉它
        return json.load(f)


class Config(dict):
    def path(self, name, *more):
        base = os.path.normpath(os.path.join(core.ROOT, os.path.expandvars(self["base"])))
        return os.path.normpath(os.path.join(base, os.path.expandvars(self["backup"] if name == "backup" else self["paths"][name]), *more))


def load(local=None):
    cfg = _merge(_read(os.path.join(HERE, "config.default.json")),
                 _read(local or os.environ.get("SHOTDESK_CONFIG") or os.path.join(HERE, "config.json")))
    return Config(cfg)
