"""Memory safety for an 8 GB laptop.

- PyTorch / OpenCV / BLAS limited to a few threads (set before torch is imported).
- wait_for_memory(): pauses the run while free RAM is under the limit, instead of
  letting Windows run out of memory and kill the job.
"""
from __future__ import annotations

import ctypes
import gc
import os
import time

THREADS = int(os.environ.get("CLIPFINDER_THREADS", "2"))
MIN_FREE_GB = float(os.environ.get("CLIPFINDER_MIN_FREE_GB", "1.5"))  # before loading a model
# Between shots once the model is loaded: the big allocation is done, a shot needs only a few hundred MB.
IN_STAGE_MIN_FREE_GB = float(os.environ.get("CLIPFINDER_IN_STAGE_MIN_FREE_GB", "0.8"))

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = str(THREADS)


def limit_torch() -> None:
    import torch

    torch.set_num_threads(THREADS)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass  # can only be set once per process


def free_gb() -> float:
    """Free physical memory in GB (Windows API; falls back to 'plenty' elsewhere)."""
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    try:
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / 2**30
    except Exception:
        return 99.0


def wait_for_memory(log=print, min_gb: float = MIN_FREE_GB) -> None:
    """Blocks while free RAM is below min_gb. Logs once when pausing and once when resuming."""
    if free_gb() >= min_gb:
        return
    gc.collect()
    if free_gb() >= min_gb:
        return
    log(f"  .. paused: only {free_gb():.2f} GB free memory (need {min_gb} GB). Close some programs; "
        "the run continues by itself.")
    t0 = last = time.time()
    while free_gb() < min_gb:
        time.sleep(10)
        gc.collect()
        if time.time() - last > 300:
            log(f"  .. still paused ({(time.time() - t0) / 60:.0f} min), {free_gb():.2f} GB free")
            last = time.time()
    log(f"  .. resumed after {(time.time() - t0) / 60:.1f} min ({free_gb():.2f} GB free)")
