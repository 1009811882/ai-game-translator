"""
通用 DLL 注入器
================
被 client.pyw 的 VN 游戏分支以 import + 线程方式调用。

Win32 API 绑定延迟到函数体内执行，便于在非 Windows 上 import 此模块
（用于开发期类型检查/语法测试），实际调用 launch_and_inject 仍需 Windows。
"""
import sys
import os
import ctypes
import subprocess
import time
from pathlib import Path

# Win32 专属：import 阶段不绑定，运行时按需初始化
_kernel32 = None


def _get_kernel32():
    """延迟绑定 kernel32 及其函数签名，仅在 Windows 上首次调用时执行。"""
    global _kernel32
    if _kernel32 is not None:
        return _kernel32
    if sys.platform != 'win32':
        raise RuntimeError("DLL 注入仅在 Windows 上可用")
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.VirtualAllocEx.restype = wintypes.LPVOID
    k.VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    k.WriteProcessMemory.restype = wintypes.BOOL
    k.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k.CreateRemoteThread.restype = wintypes.HANDLE
    k.CreateRemoteThread.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, wintypes.LPVOID]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.CloseHandle.restype = wintypes.BOOL
    k.GetLastError.restype = wintypes.DWORD
    _kernel32 = k
    return _kernel32


PROCESS_ALL_ACCESS = 0x1F0FFF
MEM_COMMIT_RESERVE = 0x3000
PAGE_READWRITE = 0x04


def _bundle_dir():
    """定位打包资源目录：打包态用 sys._MEIPASS，源码态用脚本所在目录。"""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(os.path.dirname(os.path.abspath(__file__)))


def inject_dll(pid, dll_path):
    kernel32 = _get_kernel32()
    dll_bytes = dll_path.encode('utf-8') + b'\x00'
    size = len(dll_bytes)

    h_proc = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h_proc:
        print(f"OpenProcess failed: {kernel32.GetLastError()}")
        return False
    print(f"Process opened: {h_proc}")

    addr = kernel32.VirtualAllocEx(h_proc, None, size, MEM_COMMIT_RESERVE, PAGE_READWRITE)
    if not addr:
        print(f"VirtualAllocEx failed: {kernel32.GetLastError()}")
        kernel32.CloseHandle(h_proc)
        return False
    print(f"Memory allocated at: {addr:#x}")

    written = ctypes.c_size_t(0)
    if not kernel32.WriteProcessMemory(h_proc, addr, dll_bytes, size, ctypes.byref(written)):
        print(f"WriteProcessMemory failed: {kernel32.GetLastError()}")
        kernel32.CloseHandle(h_proc)
        return False
    print(f"Written: {written.value} bytes")

    # 直接用 ctypes LoadLibraryA 的地址
    loadlib_addr = ctypes.cast(kernel32.LoadLibraryA, ctypes.c_void_p).value
    print(f"LoadLibraryA at: {loadlib_addr:#x}")

    h_thread = kernel32.CreateRemoteThread(h_proc, None, 0, loadlib_addr, addr, 0, None)
    if not h_thread:
        print(f"CreateRemoteThread failed: {kernel32.GetLastError()}")
        kernel32.CloseHandle(h_proc)
        return False
    print(f"Remote thread created: {h_thread}")

    kernel32.WaitForSingleObject(h_thread, 10000)
    kernel32.CloseHandle(h_thread)
    kernel32.CloseHandle(h_proc)

    print("Injection complete!")
    return True


def launch_and_inject(exe_path, dll_path=None):
    if dll_path is None:
        # 打包态从 BUNDLE_DIR 找 version.dll，源码态从脚本目录找
        dll_path = str(_bundle_dir() / "version.dll")
    dll_path = os.path.abspath(dll_path)
    exe_dir = os.path.dirname(exe_path)

    if not os.path.exists(dll_path):
        print(f"DLL not found: {dll_path}")
        return False

    proc = subprocess.Popen([exe_path], cwd=exe_dir)
    print(f"Game launched (PID: {proc.pid})")
    time.sleep(1)

    return inject_dll(proc.pid, dll_path)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python injector.py <exe> [dll]")
        sys.exit(1)
    exe = sys.argv[1]
    dll = sys.argv[2] if len(sys.argv) > 2 else None
    launch_and_inject(exe, dll)
