# -*- coding: utf-8 -*-
"""看這台電腦現在能不能用：人在不在、顯示卡忙不忙、記憶體多大。也負責不讓電腦在工作時睡著。"""
import shutil

import proc

WIN = proc.WIN


def idle_minutes():
    """多久沒碰滑鼠鍵盤。不是 Windows 就當作沒人在用。"""
    if not WIN:
        return 999.0
    import ctypes

    class Last(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]
    x = Last()
    x.size = ctypes.sizeof(x)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(x)):
        return 0.0
    now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((now - x.tick) & 0xFFFFFFFF) / 60000.0


def memory():
    """記憶體（GB）：total 總共、free 現在空著、limit 加上硬碟上的虛擬記憶體總共可以用多少、left 還可以要多少。"""
    if WIN:
        import ctypes

        class Mem(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
        x = Mem()
        x.size = ctypes.sizeof(x)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x))
        a = (x.a, x.b, x.c, x.d)
    else:
        with open("/proc/meminfo", encoding="ascii") as f:
            m = {k: int(v.split()[0]) * 1024 for k, v in (r.split(":", 1) for r in f)}
        a = (m["MemTotal"], m["MemAvailable"], m["MemTotal"] + m["SwapTotal"], m["MemAvailable"] + m["SwapFree"])
    return dict(zip(("total", "free", "limit", "left"), (n / 2 ** 30 for n in a)))


def ram_gb():
    return memory()["total"]


def gpus():
    """[{name, id, use, used, total}]。use 是忙碌百分比，used/total 是顯示記憶體（GB）。"""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        code, out = proc.run([exe, "--query-gpu=name,uuid,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], wait=20)
    except Exception:
        return []
    rows = []
    for line in out.splitlines() if code == 0 else []:
        c = [x.strip() for x in line.split(",")]
        if len(c) == 5:
            n = [float(x) if x.replace(".", "").isdigit() else 0.0 for x in c[2:]]
            rows.append({"name": c[0], "id": c[1], "use": n[0], "used": n[1] / 1024, "total": n[2] / 1024})
    return rows


def pick(name):
    """用名字找顯示卡，不用編號。"""
    return next((g for g in gpus() if name.lower() in g["name"].lower()), None)


def gpu_env(name):
    """指定顯示卡只有這一招：把別張藏起來，程式就只看得到這一張。
    用 CUDA 的程式認身分碼；用 Vulkan 的聲音引擎自己排編號，所以照名字找它的順位。"""
    all_ = gpus()
    g = next((x for x in all_ if name.lower() in x["name"].lower()), None)
    if not g:
        return {}
    env = {"CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": g["id"]}
    if len(all_) > 1:            # 只有一張 NVIDIA 就不要指定：它會自己挑獨立顯卡，硬寫編號反而可能指到處理器內建的那顆
        env["GGML_VK_VISIBLE_DEVICES"] = str(all_.index(g))
    return env


def stay_awake(on):
    """只在這個程式活著時有效，不會改你的電源設定。螢幕照樣會關。要在同一條執行緒開和關。"""
    if WIN:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
