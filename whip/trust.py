"""Which code may run with admin rights.

An elevated Whip must only run files that a normal-rights program cannot change, otherwise anything already on the PC
could get admin rights by editing them. "Cannot change" here means: under Program Files. Standard library only,
because server.py needs this before it imports anything else of Whip.
"""
import ctypes
import os
import sys


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def protected_roots():
    """Program Files folders as Windows reports them (environment variables can be changed by the user)."""
    roots = []
    for csidl in (0x26, 0x2A):                  # ProgramFiles, ProgramFilesX86
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0 and buf.value:
            roots.append(buf.value)
    return roots


def under_protected(path):
    p = os.path.normcase(os.path.realpath(path))
    return any(p.startswith(os.path.normcase(os.path.realpath(r)).rstrip("\\/") + os.sep) for r in protected_roots())


def install_dir(here):
    """The app folder the setup program made, seen from itself or from its update copy; else None."""
    if os.path.exists(os.path.join(here, "installed.ini")):
        return here
    parent = os.path.dirname(here)
    if os.path.basename(here).lower() == "app" and os.path.basename(parent).lower() == "update":
        base = os.path.join(os.path.dirname(parent), "app")
        if os.path.exists(os.path.join(base, "installed.ini")):
            return base
    return None


def protected_copy(base):
    """Where an elevated Whip puts downloaded builds: next to the installed app, so only admins can write it."""
    return os.path.join(os.path.dirname(base), "update", "app")


def safe_to_elevate(here):
    return under_protected(sys.executable) and under_protected(here)
