#!/usr/bin/env python3
"""
Backup & Restore Utility
(Standalone version – stripped from multi-app suite)
"""

import threading
import shutil
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import timedelta
import math


# -------------------
# Helpers
# -------------------
def ensure_unique_path(dst_dir: Path, filename: str) -> Path:
    """Ensure no overwrite occurs by adding _1, _2, etc. if needed."""
    candidate = dst_dir / filename
    if not candidate.exists():
        return candidate
    stem, suffix = Path(filename).stem, Path(filename).suffix
    i = 1
    while True:
        candidate = dst_dir / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1


def format_seconds(seconds: float) -> str:
    """Format ETA seconds as HH:MM:SS."""
    if seconds is None or seconds < 0 or math.isinf(seconds):
        return "N/A"
    return str(timedelta(seconds=int(seconds)))


# -------------------
# Collapsible panel
# -------------------
class Collapsible(tk.Frame):
    def __init__(self, parent, text=""):
        super().__init__(parent)
        self._open = tk.BooleanVar(value=False)
        header = tk.Frame(self, bg="#c0c0c0")
        header.pack(fill=tk.X)
        self.toggle_btn = tk.Button(
            header, width=2, text="+", command=self._toggle, relief="flat", bg="#c0c0c0"
        )
        self.toggle_btn.pack(side=tk.LEFT)
        tk.Label(
            header, text=text, font=("MS Sans Serif", 10, "bold"), bg="#c0c0c0"
        ).pack(side=tk.LEFT, padx=6)
        self.container = tk.Frame(self, bg="#dcdcdc")

    def _toggle(self):
        if self._open.get():
            self.container.forget()
            self._open.set(False)
            self.toggle_btn.config(text="+")
        else:
            self.container.pack(fill=tk.X, padx=6, pady=4)
            self._open.set(True)
            self.toggle_btn.config(text="−")


# -------------------
# Backup / Restore Frame
# -------------------
class BackupRestoreApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Backup & Restore Utility")
        self.geometry("1024x720")
        self.minsize(900, 600)
        self.configure(bg="#dcdcdc")
        self._build_ui()

    def _build_ui(self):
        tk.Label(
            self,
            text="Backup / Restore Utility",
            font=("Arial", 18, "bold"),
            bg="#dcdcdc",
        ).pack(pady=10)

        frame = tk.Frame(self, bg="#dcdcdc")
        frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self.src_var = tk.StringVar()
        self.dst_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="copy")
        self.full_backup_var = tk.BooleanVar(value=False)
        self.progress_pct_var = tk.StringVar(value="0%")
        self.eta_var = tk.StringVar(value="ETA: N/A")
        self.current_file_var = tk.StringVar(value="")

        # File categories
        self.categories = {
            "Documents": [
                ".pdf",
                ".doc",
                ".docx",
                ".xls",
                ".xlsx",
                ".ppt",
                ".pptx",
                ".txt",
                ".rtf",
                ".odt",
                ".md",
                ".csv",
            ],
            "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"],
            "Video": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
            "Images": [
                ".jpg",
                ".jpeg",
                ".png",
                ".gif",
                ".bmp",
                ".tiff",
                ".svg",
                ".heic",
                ".heif",
            ],
            "Compressed": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
            "Executables": [".exe", ".msi", ".apk", ".jar"],
        }

        self.ext_vars = {
            cat: {ext: tk.BooleanVar(value=False) for ext in exts}
            for cat, exts in self.categories.items()
        }
        self.cat_all_vars = {
            cat: tk.BooleanVar(value=False) for cat in self.categories.keys()
        }

        # Source
        src_row = tk.Frame(frame, bg="#dcdcdc")
        src_row.pack(fill=tk.X, pady=2)
        tk.Label(src_row, text="Source:", bg="#dcdcdc").pack(side=tk.LEFT)
        tk.Entry(src_row, textvariable=self.src_var, width=80).pack(
            side=tk.LEFT, padx=6
        )
        tk.Button(src_row, text="Select", command=self._select_source).pack(
            side=tk.LEFT
        )

        # Destination
        dst_row = tk.Frame(frame, bg="#dcdcdc")
        dst_row.pack(fill=tk.X, pady=2)
        tk.Label(dst_row, text="Destination:", bg="#dcdcdc").pack(side=tk.LEFT)
        tk.Entry(dst_row, textvariable=self.dst_var, width=80).pack(
            side=tk.LEFT, padx=6
        )
        tk.Button(dst_row, text="Select", command=self._select_dest).pack(side=tk.LEFT)

        # Full backup
        tk.Checkbutton(
            frame,
            text="Full Backup (ignore extensions)",
            variable=self.full_backup_var,
            bg="#dcdcdc",
        ).pack(anchor="w", pady=4)

        # Body
        body = tk.Frame(frame, bg="#dcdcdc")
        body.pack(fill=tk.BOTH, expand=True)

        # Left: controls + log
        left = tk.Frame(body, bg="#dcdcdc")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Start/pause/stop buttons
        btn_row = tk.Frame(left, bg="#dcdcdc")
        btn_row.pack(fill=tk.X, pady=4)
        self.start_btn = tk.Button(btn_row, text="Start", width=14, command=self._start)
        self.start_btn.pack(side=tk.LEFT, padx=4)
        self.pause_btn = tk.Button(
            btn_row,
            text="Pause",
            width=12,
            state=tk.DISABLED,
            command=self._toggle_pause,
        )
        self.pause_btn.pack(side=tk.LEFT, padx=4)
        self.stop_btn = tk.Button(
            btn_row, text="Stop", width=12, state=tk.DISABLED, command=self._stop
        )
        self.stop_btn.pack(side=tk.LEFT, padx=4)

        # Activity Log
        log_frame = tk.LabelFrame(left, text="Activity Log", bg="white")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 2))
        self.log_text = tk.Text(
            log_frame, height=16, wrap=tk.NONE, state=tk.DISABLED, font=("Courier", 10)
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vscroll = tk.Scrollbar(
            log_frame, orient=tk.VERTICAL, command=self.log_text.yview
        )
        vscroll.pack(side=tk.RIGHT, fill=tk.Y)
        hscroll = tk.Scrollbar(
            log_frame, orient=tk.HORIZONTAL, command=self.log_text.xview
        )
        hscroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.log_text.config(yscrollcommand=vscroll.set, xscrollcommand=hscroll.set)

        # Right: extensions
        right = tk.Frame(body, bg="#dcdcdc")
        right.pack(side=tk.LEFT, fill=tk.Y, padx=(8, 0))

        self.right_canvas = tk.Canvas(right, bg="#dcdcdc", width=360, height=400)
        self.right_scroll = tk.Scrollbar(
            right, orient=tk.VERTICAL, command=self.right_canvas.yview
        )
        self.right_canvas.configure(yscrollcommand=self.right_scroll.set)
        self.right_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.right_canvas.pack(side=tk.LEFT, fill=tk.Y)
        self.ext_frame = tk.Frame(self.right_canvas, bg="#dcdcdc")
        self.right_canvas.create_window((0, 0), window=self.ext_frame, anchor="nw")
        self.ext_frame.bind(
            "<Configure>",
            lambda e: self.right_canvas.configure(
                scrollregion=self.right_canvas.bbox("all")
            ),
        )

        for cat in self.categories:
            cframe = Collapsible(self.ext_frame, text=cat)
            cframe.pack(fill=tk.X, pady=2)
            tk.Checkbutton(
                cframe.container,
                text="Select All",
                variable=self.cat_all_vars[cat],
                command=lambda c=cat: self._on_cat_select(c),
                bg="#dcdcdc",
            ).grid(row=0, column=0, sticky="w")
            for i, ext in enumerate(self.categories[cat], start=1):
                tk.Checkbutton(
                    cframe.container,
                    text=ext,
                    variable=self.ext_vars[cat][ext],
                    command=self._on_individual_toggle,
                    bg="#dcdcdc",
                ).grid(
                    row=(i - 1) // 5 + 1, column=(i - 1) % 5, sticky="w", padx=4, pady=2
                )

    # -------------------
    # Handlers
    # -------------------
    def _on_cat_select(self, cat):
        val = self.cat_all_vars[cat].get()
        for ext, var in self.ext_vars[cat].items():
            var.set(val)

    def _on_individual_toggle(self):
        pass

    def _log_append(self, text):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def get_selected_exts(self):
        sels = set()
        for cat, exts in self.ext_vars.items():
            for ext, var in exts.items():
                if var.get():
                    sels.add(ext.lower())
        return sels

    def _select_source(self):
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            self.src_var.set(folder)

    def _select_dest(self):
        folder = filedialog.askdirectory(title="Select Destination Folder")
        if folder:
            self.dst_var.set(folder)

    def _start(self):
        src = self.src_var.get()
        dst = self.dst_var.get()
        if not src or not dst:
            messagebox.showerror("Error", "Select source and destination")
            return
        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self.stop_event = threading.Event()
        self.pause_flag = threading.Event()
        self.worker_thread = threading.Thread(
            target=self._worker, args=(src, dst), daemon=True
        )
        self.worker_thread.start()

    def _toggle_pause(self):
        if self.pause_flag.is_set():
            self.pause_flag.clear()
            self.pause_btn.config(text="Pause")
        else:
            self.pause_flag.set()
            self.pause_btn.config(text="Resume")

    def _stop(self):
        if hasattr(self, "stop_event") and self.stop_event:
            self.stop_event.set()
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)

    def _worker(self, src, dst):
        src_path = Path(src)
        dst_path = Path(dst)
        exts = self.get_selected_exts() if not self.full_backup_var.get() else None
        all_files = [
            f
            for f in src_path.rglob("*")
            if f.is_file() and (exts is None or f.suffix.lower() in exts)
        ]
        total = len(all_files)
        start = time.time()
        for i, f in enumerate(all_files, 1):
            if hasattr(self, "stop_event") and self.stop_event.is_set():
                break
            while hasattr(self, "pause_flag") and self.pause_flag.is_set():
                time.sleep(0.2)
            dst_file = ensure_unique_path(dst_path, f.name)
            try:
                if self.mode_var.get() == "copy":
                    shutil.copy2(f, dst_file)
                else:
                    shutil.move(f, dst_file)
            except Exception as e:
                self._log_append(f"Error copying {f}: {e}")
                continue
            self._log_append(f"{f} → {dst_file}")
            pct = int(i / total * 100)
            self.progress["value"] = pct
            self.progress_pct_var.set(f"{pct}%")
            elapsed = time.time() - start
            remaining = (elapsed / i) * (total - i)
            self.eta_var.set(format_seconds(remaining))
        self._log_append("Operation Completed")
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)


# -------------------
# Run
# -------------------
if __name__ == "__main__":
    app = BackupRestoreApp()
    app.mainloop()
