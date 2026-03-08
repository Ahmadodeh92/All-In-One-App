# app_code/mtp_wpd.py
"""
Windows 2000 Professional Shell Engine for MTP/Android.
Optimized for REAL-TIME DELETION and VERIFIED TRANSFERS.
"""

import os
import platform
import pythoncom
import time
from win32com.client import Dispatch

def enumerate_devices():
    if platform.system() != "Windows": return []
    pythoncom.CoInitialize()
    devices = []
    try:
        shell = Dispatch("Shell.Application")
        this_pc = shell.Namespace(17)
        for item in this_pc.Items():
            if any(x in item.Type for x in ["Portable", "Smartphone", "Phone", "Camera"]):
                devices.append({
                    "id": item.Name,
                    "name": item.Name,
                    "manufacturer": "Samsung/Android",
                    "type": "MTP"
                })
        return devices
    except: return []

def list_folder_contents(device_name, path="/"):
    pythoncom.CoInitialize()
    items = []
    try:
        shell = Dispatch("Shell.Application")
        this_pc = shell.Namespace(17)
        device_item = next((i for i in this_pc.Items() if i.Name == device_name), None)
        if not device_item: return []

        folder = device_item.GetFolder
        if path and path != "/":
            parts = path.strip("/").split("/")
            for part in parts:
                items_in_folder = folder.Items()
                found = False
                for i in range(items_in_folder.Count):
                    sub = items_in_folder.Item(i)
                    if sub.Name.lower() == part.lower():
                        folder = sub.GetFolder
                        found = True
                        break
                if not found: return []

        folder_items = folder.Items()
        for i in range(folder_items.Count):
            child = folder_items.Item(i)
            items.append({
                "name": child.Name,
                "is_dir": child.IsFolder,
                "size": f"{child.Size // 1024} KB" if child.Size > 0 else "-",
                "path": os.path.join(path, child.Name).replace("\\", "/")
            })
        return items
    except: return []

def transfer_file(device_name, device_path, pc_path, mode="download"):
    pythoncom.CoInitialize()
    try:
        shell = Dispatch("Shell.Application")
        this_pc = shell.Namespace(17)
        device_item = next((i for i in this_pc.Items() if i.Name == device_name), None)
        if not device_item: return False

        if mode == "download":
            pc_dir = os.path.abspath(os.path.dirname(pc_path))
            if not os.path.exists(pc_dir): os.makedirs(pc_dir)
            target_ns = shell.Namespace(pc_dir)
            
            folder = device_item.GetFolder
            parts = device_path.strip("/").split("/")
            file_name = parts[-1]
            
            for part in parts[:-1]:
                itms = folder.Items()
                for i in range(itms.Count):
                    sub = itms.Item(i)
                    if sub.Name.lower() == part.lower():
                        folder = sub.GetFolder
                        break
            
            itms = folder.Items()
            item_to_copy = next((itms.Item(i) for i in range(itms.Count) if itms.Item(i).Name == file_name), None)
            
            if item_to_copy:
                target_ns.CopyHere(item_to_copy, 4 | 16 | 1024)
                # Verification
                for _ in range(30):
                    if os.path.exists(pc_path) and os.path.getsize(pc_path) > 0: return True
                    time.sleep(1)
        return False
    except: return False

def delete_object(device_name, path):
    """
    PERFORMANCE DELETION: Navigates to object and triggers Shell Verb.
    """
    pythoncom.CoInitialize()
    try:
        shell = Dispatch("Shell.Application")
        this_pc = shell.Namespace(17)
        device_item = next((i for i in this_pc.Items() if i.Name == device_name), None)
        if not device_item: return False

        folder = device_item.GetFolder
        parts = path.strip("/").split("/")
        target_name = parts[-1]

        # Navigate
        for part in parts[:-1]:
            itms = folder.Items()
            for i in range(itms.Count):
                sub = itms.Item(i)
                if sub.Name.lower() == part.lower():
                    folder = sub.GetFolder
                    break
        
        # Find and Delete
        itms = folder.Items()
        for i in range(itms.Count):
            item = itms.Item(i)
            if item.Name == target_name:
                item.InvokeVerb("delete")
                return True
        return False
    except Exception as e:
        print(f"Deletion Error: {e}")
        return False
