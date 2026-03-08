# app_code/bridge.py
import os
import subprocess
import json
import time
import platform
import logging
from app_code import mtp_wpd

# Device Types
MTP = "MTP"
ADB = "ADB"
REMOVABLE = "REMOVABLE"
COMPOSITE = "COMPOSITE"

# ---------------------------
# PnP / Driver Identification (The "Professional" Scanner)
# ---------------------------
def _get_pnp_device_info():
    """Scans Windows PnP Entities for specific drivers like Samsung, MTP, ADB."""
    devices = []
    if platform.system() != "Windows": return devices
    
    try:
        import wmi
        import pythoncom
        pythoncom.CoInitialize()
        c = wmi.WMI()
        
        # We look for entities that match mobile device patterns
        for dev in c.Win32_PnPEntity():
            caption = str(dev.Caption or "")
            description = str(dev.Description or "")
            pnp_id = str(dev.PNPDeviceID or "")
            
            # Heuristics for Samsung, ADB, MTP, and Composite
            is_target = any(x in caption.lower() for x in ["samsung", "mtp", "adb", "composite", "mobile", "phone"])
            
            if is_target:
                dev_type = COMPOSITE
                if "mtp" in caption.lower(): dev_type = MTP
                elif "adb" in caption.lower(): dev_type = ADB
                
                devices.append({
                    "type": dev_type,
                    "id": pnp_id,
                    "name": caption,
                    "driver": description,
                    "port": "USB"
                })
        pythoncom.CoUninitialize()
    except Exception as e:
        logging.error(f"PnP Scan Error: {e}")
    return devices

# ---------------------------
# Removable Drive Helpers
# ---------------------------
def _get_removable_drives():
    devices = []
    try:
        import ctypes
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            if bitmask & (1 << i):
                drive = f"{chr(65+i)}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(drive) == 2:
                    label = "USB Drive"
                    try:
                        import win32api
                        vol = win32api.GetVolumeInformation(drive)
                        label = vol[0] if vol[0] else "Removable Disk"
                    except: pass
                    devices.append({"type": REMOVABLE, "id": drive, "name": f"{label} ({drive})", "port": "USB"})
    except: pass
    return devices

# ---------------------------
# Public interface
# ---------------------------
def get_all_connected_devices():
    """
    Strictly identifies mobile phones and storage devices.
    Excludes HID (Mice/Keyboards) and Audio drivers.
    """
    final_list = []
    
    # 1. Get WPD Devices (This is the most accurate for Phones/MTP)
    mtp_devices = mtp_wpd.enumerate_devices()
    for m in mtp_devices:
        final_list.append({
            "type": MTP,
            "id": m['id'],
            "name": f"{m['manufacturer']} {m['name']}",
            "port": "USB"
        })

    # 2. Get Removable Drives (USB Sticks)
    removable = _get_removable_drives()
    final_list.extend(removable)

    # 3. Deep Scan for specific "Composite" devices that might be Android
    pnp_devices = _get_pnp_device_info()
    for p in pnp_devices:
        if any(x in p['name'].lower() for x in ["mouse", "keyboard", "audio", "headset", "speaker"]):
            continue
        if not any(p['name'] in x['name'] for x in final_list):
            final_list.append(p)
            
    return final_list

def get_device_file_list(path, connection_type, device_id=None):
    """Router for fetching files based on device type."""
    if connection_type == REMOVABLE:
        try:
            full_path = os.path.join(device_id, path.lstrip("/\\"))
            entries = []
            if os.path.exists(full_path):
                for item in os.listdir(full_path):
                    p = os.path.join(full_path, item)
                    is_dir = os.path.isdir(p)
                    entries.append({"name": item, "path": item, "is_dir": is_dir, "type": "dir" if is_dir else "file"})
            return entries
        except: return []
        
    elif connection_type in [MTP, COMPOSITE]:
        # Shell-based browsing using device name (device_id)
        raw_items = mtp_wpd.list_folder_contents(device_id, path)
        entries = []
        for r in raw_items:
            entries.append({
                "name": r['name'],
                "path": os.path.join(path, r['name']).replace("\\", "/"),
                "is_dir": r['is_dir'],
                "type": "dir" if r['is_dir'] else "file"
            })
        return entries
        
    return []

def delete_file(path, connection_type, device_id=None):
    """Deletes a file or folder from the device."""
    if connection_type == REMOVABLE:
        try:
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path)
            else:
                os.remove(path)
            return True
        except: return False
    elif connection_type in [MTP, COMPOSITE]:
        return mtp_wpd.delete_object(device_id, path)
    return False

def copy_to_pc(device_path, target_pc_path, connection_type, device_id=None):
    """Copies a file from the device to the PC."""
    if connection_type == REMOVABLE:
        try:
            import shutil
            shutil.copy2(device_path, target_pc_path)
            return True
        except: return False
    elif connection_type in [MTP, COMPOSITE]:
        return mtp_wpd.transfer_file(device_id, device_path, target_pc_path, mode="download")
    return False

def upload_to_device(pc_path, device_folder_path, connection_type, device_id=None):
    """Copies a file from the PC to the device."""
    if connection_type == REMOVABLE:
        try:
            import shutil
            shutil.copy2(pc_path, os.path.join(device_folder_path, os.path.basename(pc_path)))
            return True
        except: return False
    elif connection_type in [MTP, COMPOSITE]:
        return mtp_wpd.transfer_file(device_id, pc_path, device_folder_path, mode="upload")
    return False
