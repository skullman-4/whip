"""Start something with the signed-in user's normal rights while Whip itself runs as admin.

Anything Whip opens would otherwise inherit its admin rights: the Riot Client (its path comes from a file under
ProgramData), the browser (its path comes from the user's own settings), or Whip itself when its files can be
changed by normal programs. The token of the desktop shell (explorer) is the user's normal one.
(A module of its own, not part of trust.py: an already running base copy keeps its older trust module loaded.)
"""
import ctypes
import os
import subprocess
import time
import webbrowser
from ctypes import wintypes as wt

import trust


class _STARTUPINFO(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD), ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", wt.HANDLE), ("hStdOutput", wt.HANDLE), ("hStdError", wt.HANDLE)]


class _PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE), ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]


def _shell_token(wait):
    """A primary copy of explorer's token, or None when explorer itself runs as admin (UAC off: nothing is lower)."""
    user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    user32.GetShellWindow.restype = wt.HWND
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    advapi32.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
    advapi32.DuplicateTokenEx.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                          ctypes.POINTER(wt.HANDLE)]
    end = time.time() + wait
    while not user32.GetShellWindow():                  # a logon task can start before the desktop is up
        if time.time() > end:
            raise OSError("desktop shell is not running")
        time.sleep(1)
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(user32.GetShellWindow(), ctypes.byref(pid))
    process = kernel32.OpenProcess(0x1000, False, pid.value)            # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())
    token, primary = wt.HANDLE(), wt.HANDLE()
    try:
        if not advapi32.OpenProcessToken(process, 0x000A, ctypes.byref(token)):         # TOKEN_QUERY | TOKEN_DUPLICATE
            raise ctypes.WinError(ctypes.get_last_error())
        elevated, size = wt.DWORD(), wt.DWORD()
        if not advapi32.GetTokenInformation(token, 20, ctypes.byref(elevated), 4, ctypes.byref(size)):  # TokenElevation
            raise ctypes.WinError(ctypes.get_last_error())
        if elevated.value:
            return None
        # QUERY, DUPLICATE, ASSIGN_PRIMARY, ADJUST_DEFAULT, ADJUST_SESSIONID; SecurityImpersonation, TokenPrimary
        if not advapi32.DuplicateTokenEx(token, 0x018B, None, 2, 1, ctypes.byref(primary)):
            raise ctypes.WinError(ctypes.get_last_error())
        return primary
    finally:
        if token:
            kernel32.CloseHandle(token)
        kernel32.CloseHandle(process)


def spawn(args, wait=90):
    """True: started with normal rights. False: there are no lower rights to use (not admin, or UAC is off), so the
    caller starts it as usual. OSError: it could not be done; the caller must not start it with admin rights."""
    if not trust.is_admin():
        return False
    token = _shell_token(wait)
    if token is None:
        return False
    advapi32, kernel32 = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32")
    advapi32.CreateProcessWithTokenW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPCWSTR, wt.LPWSTR, wt.DWORD, ctypes.c_void_p,
                                                 wt.LPCWSTR, ctypes.POINTER(_STARTUPINFO), ctypes.POINTER(_PROCESS_INFORMATION)]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    info, out = _STARTUPINFO(), _PROCESS_INFORMATION()
    info.cb = ctypes.sizeof(info)
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
    cwd = os.path.dirname(os.path.abspath(args[0])) or None
    try:
        if not advapi32.CreateProcessWithTokenW(token, 0, args[0], line, 0x08000000, None, cwd,      # CREATE_NO_WINDOW
                                                ctypes.byref(info), ctypes.byref(out)):
            raise ctypes.WinError(ctypes.get_last_error())
        kernel32.CloseHandle(out.hProcess)
        kernel32.CloseHandle(out.hThread)
        return True
    finally:
        kernel32.CloseHandle(token)


def open_url(url):
    """Open a page in the default browser, never with admin rights."""
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.kernel32.GetWindowsDirectoryW(buf, 260)
    try:
        if not spawn([os.path.join(buf.value, "explorer.exe"), url], wait=5):
            webbrowser.open(url)
    except OSError:
        pass                                            # better no page than a browser running as admin
