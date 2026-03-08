# utils/device_events.py
import threading
import time
import platform
from app_code import bridge

class DeviceWatcher(threading.Thread):
    """
    Watches for all types of device connect/disconnect events:
    MTP, ADB, and Removable Drives.
    """
    def __init__(self, on_device_change=None, poll_interval=3.0):
        super().__init__(daemon=True)
        self._stop_flag = threading.Event()
        self._on_device_change = on_device_change
        self._poll_interval = poll_interval
        self._last_device_ids = set()

    def run(self):
        while not self._stop_flag.is_set():
            try:
                # Use unified bridge to get all current devices
                current_devices = bridge.get_all_connected_devices()
                current_ids = {d['id'] for d in current_devices}

                if current_ids != self._last_device_ids:
                    # Determine event type
                    if len(current_ids) > len(self._last_device_ids):
                        event = "added"
                    elif len(current_ids) < len(self._last_device_ids):
                        event = "removed"
                    else:
                        event = "updated"

                    if callable(self._on_device_change):
                        self._on_device_change(event, current_devices)
                    
                    self._last_device_ids = current_ids
            except Exception as e:
                pass # Silent in background thread

            time.sleep(self._poll_interval)

    def stop(self):
        self._stop_flag.set()
