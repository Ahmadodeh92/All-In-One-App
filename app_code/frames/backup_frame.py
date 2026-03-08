import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, shutil, threading

class BaseBackupFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#c0d8f0")  # XP light blue background
        self.controller = controller

        # Variables
        self.src_var = tk.StringVar()
        self.dst_var = tk.StringVar()
        self.progress_var = tk.IntVar(value=0)
        self.progress_label_var = tk.StringVar(value="0%")
        self.full_backup_var = tk.BooleanVar(value=False)

        # Categories and extensions
        self.categories = {
            "Images": ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'],
            "Videos": ['.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm'],
            "Audio": ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma', '.m4a'],
            "Documents": ['.txt', '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.rtf'],
            "Compressed": ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.iso'],
            "Executables": ['.exe', '.msi', '.bat', '.cmd', '.jar', '.apk']
        }

        self.ext_vars = {cat: {ext: tk.BooleanVar(value=False) for ext in exts} for cat, exts in self.categories.items()}
        self.ext_frames = {}
        self.ext_visible = {cat: False for cat in self.categories}
        self.extension_counts = {}

        self._build_ui()

    # ------------------- UI -------------------
    def _build_ui(self):
        # Top Frame: Return + Buttons
        top_frame = tk.Frame(self, bg="#c0d8f0")
        top_frame.pack(fill=tk.X, padx=5, pady=5)

        tk.Button(top_frame, text="← Return to Main", command=lambda: self.controller.show_frame("MainMenu"),
                  bg="#a0c4e0").pack(side=tk.LEFT)

        # Fixed Button Box (top-right)
        button_box = tk.Frame(top_frame, bg="#c0d8f0")
        button_box.pack(side=tk.RIGHT)
        self._xp_button(button_box, "Start Copy", "#4CAF50", self._start_copy_thread).pack(side=tk.LEFT, padx=5)
        self._xp_button(button_box, "Delete Selected Files", "#f44336", self._delete_selected_files).pack(side=tk.LEFT, padx=5)

        # Full Backup checkbox
        tk.Checkbutton(self, text="Full Backup (all files)", variable=self.full_backup_var,
                       bg="#c0d8f0", font=("Segoe UI", 10, "bold"), command=self._update_stats).pack(anchor="w", padx=10, pady=2)

        # Source / Destination selectors
        self._path_selector("Source Folder:", self.src_var, self._browse_source)
        self._path_selector("Destination Folder:", self.dst_var, self._browse_destination)

        # Category Frames
        for cat, exts in self.categories.items():
            self._create_category_frame(cat, exts)

        # Activity Log
        log_frame = tk.Frame(self, bg="#e0ebf8")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        tk.Label(log_frame, text="Activity Log:", bg="#e0ebf8", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.log_text = tk.Text(log_frame, height=12, wrap="none", bg="white", font=("Segoe UI", 9))
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)

        # Progress Bar
        progress_frame = tk.Frame(self, bg="#c0d8f0")
        progress_frame.pack(fill=tk.X, padx=10, pady=5)
        self.progress_bar = ttk.Progressbar(progress_frame, length=400, mode="determinate",
                                            variable=self.progress_var)
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        tk.Label(progress_frame, textvariable=self.progress_label_var, bg="#c0d8f0", font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=6)

    # ------------------- Helpers -------------------
    def _xp_button(self, parent, text, color, command):
        """Create XP-style rounded button with gradient effect."""
        btn = tk.Canvas(parent, width=120, height=30, bg="#c0d8f0", highlightthickness=0)
        rect = btn.create_rectangle(2, 2, 118, 28, fill=color, outline="#ffffff")
        txt = btn.create_text(60, 15, text=text, font=("Segoe UI", 9, "bold"), fill="white")

        def on_enter(e): btn.itemconfig(rect, fill=self._lighter(color, 1.2))
        def on_leave(e): btn.itemconfig(rect, fill=color)
        def on_click(e): command()

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.bind("<Button-1>", on_click)
        return btn

    def _lighter(self, color, factor=1.2):
        """Return a lighter shade of a hex color."""
        color = color.lstrip("#")
        r, g, b = [int(color[i:i+2], 16) for i in (0, 2, 4)]
        r = min(int(r * factor), 255)
        g = min(int(g * factor), 255)
        b = min(int(b * factor), 255)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _path_selector(self, label, var, command):
        frame = tk.Frame(self, bg="#c0d8f0")
        frame.pack(fill=tk.X, padx=10, pady=2)
        tk.Label(frame, text=label, bg="#c0d8f0", font=("Segoe UI", 9)).pack(side=tk.LEFT)
        tk.Entry(frame, textvariable=var, width=50, font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=6)
        tk.Button(frame, text="Browse", bg="#a0c4e0", command=command).pack(side=tk.LEFT, padx=6)

    def _create_category_frame(self, category, exts):
        frame = tk.Frame(self, bg="#c0d8f0")
        frame.pack(fill=tk.X, padx=10, pady=2)
        btn = tk.Button(frame, text=f"▼ {category}", command=lambda c=category: self._toggle_category(c),
                        bg="#a0c4e0", font=("Segoe UI", 9, "bold"))
        btn.pack(anchor="w")
        cb_frame = tk.Frame(frame, bg="#d0e0f0")
        cb_frame.pack(fill=tk.X, padx=20, pady=2)
        cb_frame.pack_forget()
        self.ext_frames[category] = cb_frame

        # Select / Deselect All
        select_frame = tk.Frame(cb_frame, bg="#d0e0f0")
        select_frame.pack(fill=tk.X)
        tk.Button(select_frame, text="Select All", width=10, command=lambda c=category: self._select_all(c, True),
                  bg="#b0d4f0").pack(side=tk.LEFT, padx=2, pady=2)
        tk.Button(select_frame, text="Deselect All", width=10, command=lambda c=category: self._select_all(c, False),
                  bg="#b0d4f0").pack(side=tk.LEFT, padx=2, pady=2)

        # Individual checkbuttons
        for ext in exts:
            cb = tk.Checkbutton(cb_frame, text=ext, variable=self.ext_vars[category][ext],
                                bg="#d0e0f0", font=("Segoe UI", 9), command=lambda e=ext: self._update_extension_log(e))
            cb.pack(side=tk.LEFT, padx=3, pady=2)

    def _toggle_category(self, category):
        if self.ext_visible[category]:
            self.ext_frames[category].pack_forget()
            self.ext_visible[category] = False
        else:
            self.ext_frames[category].pack(fill=tk.X, padx=20, pady=2)
            self.ext_visible[category] = True

    def _select_all(self, category, value=True):
        for ext, var in self.ext_vars[category].items():
            var.set(value)
            self._update_extension_log(ext)

    # ------------------- Extension Log -------------------
    def _update_extension_log(self, ext):
        src = self.src_var.get()
        if not src:
            return
        selected = any(ext in cat_vars and cat_vars[ext].get() for cat_vars in self.ext_vars.values())
        count = 0
        if selected:
            for root, _, files in os.walk(src):
                count += sum(1 for f in files if f.lower().endswith(ext))
            self.extension_counts[ext] = count
        else:
            if ext in self.extension_counts:
                del self.extension_counts[ext]
        self._refresh_log()

    def _refresh_log(self):
        self.log_text.delete(1.0, tk.END)
        for ext, count in self.extension_counts.items():
            self.log_text.insert(tk.END, f"{ext} files found: {count}\n")

    # ------------------- Browse -------------------
    def _browse_source(self):
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            self.src_var.set(folder)
            self._update_stats()

    def _browse_destination(self):
        folder = filedialog.askdirectory(title="Select Destination Folder")
        if folder:
            self.dst_var.set(folder)

    # ------------------- Stats -------------------
    def _update_stats(self):
        if self.full_backup_var.get():
            src = self.src_var.get()
            if not src:
                return
            for cat, exts in self.categories.items():
                for ext in exts:
                    self._update_extension_log(ext)
            self._refresh_log()

    # ------------------- Copy -------------------
    def _start_copy_thread(self):
        threading.Thread(target=self._copy_files, daemon=True).start()

    def _copy_files(self):
        src, dst = self.src_var.get(), self.dst_var.get()
        if not src or not dst:
            messagebox.showerror("Error", "Please select source and destination folders")
            return

        selected_exts = [ext for cat in self.ext_vars.values() for ext, var in cat.items() if var.get()]
        all_files = []
        for root, _, files in os.walk(src):
            for f in files:
                if self.full_backup_var.get() or any(f.lower().endswith(ext) for ext in selected_exts):
                    all_files.append(os.path.join(root, f))

        total = len(all_files)
        if total == 0:
            messagebox.showinfo("Info", "No files matching selected extensions found")
            return

        self.log_text.delete(1.0, tk.END)
        for idx, file_path in enumerate(all_files, 1):
            try:
                dst_path = os.path.join(dst, os.path.basename(file_path))
                shutil.copy2(file_path, dst_path)
                self.log_text.insert(tk.END, f"{os.path.basename(file_path)} >>> PASS\n")
            except Exception as e:
                self.log_text.insert(tk.END, f"{os.path.basename(file_path)} >>> FAIL ({e})\n")
            pct = int((idx / total) * 100)
            self.progress_var.set(pct)
            self.progress_label_var.set(f"{pct}%")
            self.log_text.see(tk.END)
        messagebox.showinfo("Success", "Copy completed")
        self.progress_var.set(0)
        self.progress_label_var.set("0%")

    # ------------------- Delete -------------------
    def _delete_selected_files(self):
        src = self.src_var.get()
        if not src:
            return
        selected_exts = [ext for cat in self.ext_vars.values() for ext, var in cat.items() if var.get()]
        files_to_delete = []
        for root, _, files in os.walk(src):
            for f in files:
                if any(f.lower().endswith(ext) for ext in selected_exts):
                    files_to_delete.append(os.path.join(root, f))
        if not files_to_delete:
            messagebox.showinfo("Info", "No selected files to delete")
            return
        confirm = messagebox.askyesno("Confirm Delete",
                                      f"Are you sure you want to delete {len(files_to_delete)} files?")
        if confirm:
            for f in files_to_delete:
                try: os.remove(f)
                except: pass
            messagebox.showinfo("Deleted", f"{len(files_to_delete)} files deleted")
            for ext in selected_exts:
                self._update_extension_log(ext)
