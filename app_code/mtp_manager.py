# mtp_manager.py
"""
Helpers to detect COM / USB / mounted drives and to attempt MTP interactions.
Thread-safe for Windows COM.
"""

from app_code.mtp_wpd import enumerate_devices, filter_mtp_devices
import platform
import os
import subprocess
import threading
import time
import traceback
import pythoncom

# Optional imports
try:
    import serial.tools.list_ports as serial_ports
except Exception:
    serial_ports = None

try:
    import wmi
except Exception:
    wmi = None

try:
    import comtypes
    from comtypes import client as com_client
except Exception:
    comtypes = None
    com_client = None

# -------------------- Basic helpers --------------------
def list_com_ports():
    """Return list of dicts for COM ports."""
    ports = []
    if serial_ports:
        try:
            for p in serial_ports.comports():
                ports.append({"type": "COM", "name": p.device, "description": p.description, "hwid": p.hwid})
        except Exception:
            pass
    return ports

def list_pnp_devices():
    """Return heuristic list of PnP devices via WMI (Windows)."""
    devices = []
    if platform.system() == "Windows" and wmi:
        try:
            pythoncom.CoInitialize()
            c = wmi.WMI()
            for dev in c.Win32_PnPEntity():
                caption = (dev.Caption or "").strip()
                pid = getattr(dev, "PNPDeviceID", "") or ""
                devices.append({
                    "type": "PNP",
                    "caption": caption,
                    "deviceid": pid,
                    "status": getattr(dev, "Status", ""),
                    "service": getattr(dev, "Service", "")
                })
        except Exception:
            traceback.print_exc()
        finally:
            pythoncom.CoUninitialize()
    return devices

def list_mounted_drives():
    """Return a list of mounted paths."""
    mounts = []
    try:
        if platform.system() == "Windows":
            import ctypes
            bitmask = ctypes.windll.kernel32.GetLogicalDrives()
            for i in range(26):
                if bitmask & (1 << i):
                    drive = f"{chr(65+i)}:\\"
                    if os.path.exists(drive):
                        mounts.append(drive)
        else:
            for base in ("/media", "/run/media", "/mnt"):
                if os.path.exists(base):
                    for entry in os.listdir(base):
                        p = os.path.join(base, entry)
                        if os.path.ismount(p) or os.path.isdir(p):
                            mounts.append(p)
    except Exception:
        pass
    return mounts

# -------------------- WMI event watcher --------------------
def watch_pnp_events(callback, poll_interval=1.0):
    """Watch for PnP device add/remove events (Windows WMI)."""
    if platform.system() != "Windows" or not wmi:
        return None

    def _worker():
        pythoncom.CoInitialize()
        try:
            c = wmi.WMI()
            watcher_add = c.Win32_PnPEntity.watch_for(notification_type="Creation")
            watcher_remove = c.Win32_PnPEntity.watch_for(notification_type="Deletion")
            while True:
                try:
                    added = watcher_add(timeout_ms=500)
                    if added:
                        callback("added", {"caption": getattr(added, "Caption", ""),
                                           "deviceid": getattr(added, "PNPDeviceID", "")})
                except Exception:
                    pass
                try:
                    removed = watcher_remove(timeout_ms=500)
                    if removed:
                        callback("removed", {"caption": getattr(removed, "Caption", ""),
                                             "deviceid": getattr(removed, "PNPDeviceID", "")})
                except Exception:
                    pass
                time.sleep(poll_interval)
        except Exception:
            traceback.print_exc()
        finally:
            pythoncom.CoUninitialize()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

# -------------------- ADB helpers --------------------
def adb_available():
    try:
        subprocess.check_output(["adb", "version"], stderr=subprocess.STDOUT, timeout=5)
        return True
    except Exception:
        return False

def adb_list_devices():
    out = []
    try:
        res = subprocess.check_output(["adb", "devices"], stderr=subprocess.STDOUT, timeout=5).decode(errors="ignore")
        lines = res.strip().splitlines()
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2:
                out.append({"id": parts[0], "state": parts[1]})
    except Exception:
        pass
    return out

def adb_shell_list(device_id, path):
    try:
        res = subprocess.check_output(["adb", "-s", device_id, "shell", "ls", "-la", path],
                                      stderr=subprocess.STDOUT, timeout=10).decode(errors="ignore")
        return res.splitlines()
    except Exception:
        return []

def adb_pull(device_id, remote_path, local_path):
    try:
        subprocess.check_call(["adb", "-s", device_id, "pull", remote_path, local_path])
        return True
    except Exception:
        return False

def adb_push(device_id, local_path, remote_path):
    try:
        subprocess.check_call(["adb", "-s", device_id, "push", local_path, remote_path])
        return True
    except Exception:
        return False

# -------------------- Portable Device API --------------------
def try_portable_device_manager_ids():
    """Return list of Portable Device IDs (Windows, COM safe)."""
    if platform.system() != "Windows" or not com_client:
        return []
    device_ids = []
    pythoncom.CoInitialize()
    try:
        try:
            pdm = com_client.CreateObject("PortableDeviceApi.PortableDeviceManager")
        except Exception:
            pdm = com_client.CreateObject("PortableDeviceApi.PortableDeviceManager.1")
        import ctypes
        cDevices = ctypes.c_ulong()
        pdm.GetDevices(None, ctypes.byref(cDevices))
        n = cDevices.value
        if n == 0:
            return []
        from ctypes import c_wchar_p
        ids = (c_wchar_p * n)()
        pdm.GetDevices(ids, ctypes.byref(cDevices))
        device_ids = [ids[i] for i in range(n) if ids[i]]
    except Exception:
        traceback.print_exc()
    finally:
        pythoncom.CoUninitialize()
    return device_ids
