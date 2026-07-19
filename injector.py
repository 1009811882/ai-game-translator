"""
通用 DLL 注入器
"""
import sys, os, ctypes, subprocess, time
from ctypes import wintypes

kernel32 = ctypes.windll.kernel32

kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.VirtualAllocEx.restype = wintypes.LPVOID
kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
kernel32.WriteProcessMemory.restype = wintypes.BOOL
kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
kernel32.CreateRemoteThread.restype = wintypes.HANDLE
kernel32.CreateRemoteThread.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, wintypes.LPVOID]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.GetLastError.restype = wintypes.DWORD

PROCESS_ALL_ACCESS = 0x1F0FFF
MEM_COMMIT_RESERVE = 0x3000
PAGE_READWRITE = 0x04


def inject_dll(pid, dll_path):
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
        dll_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "version.dll")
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
