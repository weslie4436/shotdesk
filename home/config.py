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
import proc

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "config.default.json")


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
    file, seen = "", None                             # 這台電腦自己的那一份，和上次讀到它的時候

    def fresh(self):
        """用哪幾顆模型。設定檔改了馬上算數，不用重開主機；檔案寫壞了就先照舊的。"""
        try:
            now = os.stat(self.file).st_mtime_ns if self.file else self.seen
        except OSError:
            now = 0
        if now != self.seen:
            try:
                mine = _read(self.file).get("models")
            except (OSError, ValueError, AttributeError):
                return self["models"]
            self["models"], self.seen = _merge(_read(DEFAULT)["models"], mine if isinstance(mine, dict) else {}), now
        return self["models"]

    def path(self, name, *more):
        base = os.path.normpath(os.path.join(core.ROOT, os.path.expandvars(self["base"])))
        return os.path.normpath(os.path.join(base, os.path.expandvars(self["backup"] if name == "backup" else self["paths"][name]), *more))


def load(local=None):
    file = local or os.environ.get("SHOTDESK_CONFIG") or os.path.join(HERE, "config.json")
    cfg = Config(_merge(_read(DEFAULT), _read(file)))
    cfg.file = file
    cfg.fresh()
    return cfg


def put(cfg, part, values):
    """改設定檔裡的一段，其他的原封不動。寫壞的檔案不去碰，先請你修好。"""
    try:
        now = _read(cfg.file)
        now.keys()
    except (ValueError, AttributeError) as e:
        raise ValueError("%s 的格式壞了，先修好才能換（%s）" % (cfg.file, e)) from None
    now[part] = {**(now[part] if isinstance(now.get(part), dict) else {}), **values}
    with open(cfg.file + ".tmp", "w", encoding="utf-8") as f:
        json.dump(now, f, ensure_ascii=False, indent=2)
        f.write("\n")
    proc.swap(cfg.file + ".tmp", cfg.file)
    cfg.seen = None                                   # 同一瞬間改兩次，時間會一樣，所以直接叫它重讀
    cfg.fresh()
