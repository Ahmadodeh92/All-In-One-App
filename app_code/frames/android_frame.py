# app_code/frames/android_frame.py
import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
from app_code import bridge
import tempfile
import ctypes
import time

# --- Modern Professional Theme (Dr.Fone inspired) ---
MODERN_BG = "#f8f9fa"
MODERN_SIDEBAR = "#ffffff"
MODERN_ACCENT = "#3498db"
MODERN_TEXT = "#2c3e50"
MODERN_TEXT_LIGHT = "#7f8c8d"
MODERN_FONT = ("Segoe UI", 9)
MODERN_FONT_BOLD = ("Segoe UI", 9, "bold")
MODERN_FONT_TITLE = ("Segoe UI", 12, "bold")

class AndroidManagerFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=MODERN_BG)
        self.controller = controller

        self.connected_devices = []
        self.selected_device_info = None
        self.current_items = []
        self.current_path = "/"
        self.temp_dir = tempfile.gettempdir()
        
        # Path Variables
        self.src_folder_var = tk.StringVar(value="[Select a Device]")
        self.dst_folder_var = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Desktop"))
        self.transfer_pct_var = tk.StringVar(value="0%")
        
        self.categories = {
            "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff"],
            "Audio": [".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"],
            "Videos": [".mp4", ".mkv", ".avi", ".mov"],
            "Docs": [".pdf", ".txt", ".doc", ".docx", ".xls", ".xlsx"],
            "Compressed": [".zip", ".rar", ".7z", ".tar", ".gz"]
        }
        self.selected_exts = set()
        
        self.images = {} # Cache
        self._load_icons()
        self._apply_styles()
        self._build_ui()
        self.refresh_devices()

    def _load_icons(self):
        # Load small icons for sidebar
        script_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(script_dir, "../assets/icons")
        
        icon_mapping = {
            "Images": "image.png",
            "Audio": "music.png",
            "Files": "search-file.png",
            "Storage": "hard-disk.png",
            "Back": "close-window.png"
        }
        
        for key, name in icon_mapping.items():
            path = os.path.join(icon_path, name)
            if os.path.exists(path):
                img = Image.open(path).resize((18, 18), Image.Resampling.LANCZOS)
                self.images[key] = ImageTk.PhotoImage(img)

    def _apply_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Modern.Horizontal.TProgressbar", foreground=MODERN_ACCENT, background=MODERN_ACCENT, thickness=10)
        style.configure("Modern.Treeview", background="white", fieldbackground="white", font=MODERN_FONT, rowheight=28, borderwidth=0)
        style.map("Modern.Treeview", background=[('selected', MODERN_ACCENT)], foreground=[('selected', 'white')])
        style.configure("Modern.Treeview.Heading", font=MODERN_FONT_BOLD, background="#eeeeee", relief="flat")

    def _build_ui(self):
        # 1. Top Bar (Modern Header)
        top_bar = tk.Frame(self, bg=MODERN_SIDEBAR, height=60, bd=0)
        top_bar.pack(fill=tk.X, side=tk.TOP)
        top_bar.pack_propagate(False)

        # Return Button
        ret_btn = tk.Button(top_bar, text=" ←  Home", font=MODERN_FONT_BOLD, fg=MODERN_TEXT, 
                            bg=MODERN_SIDEBAR, bd=0, activebackground="#f0f0f0",
                            command=lambda: self.controller.show_frame("MainMenu"))
        ret_btn.pack(side=tk.LEFT, padx=15, fill=tk.Y)

        # Device Title / Status
        self.device_title_label = tk.Label(top_bar, text="No Device Connected", font=MODERN_FONT_TITLE, 
                                          bg=MODERN_SIDEBAR, fg=MODERN_TEXT)
        self.device_title_label.pack(side=tk.LEFT, padx=20)

        # 2. Sidebar + Main Content
        self.main_container = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg="#dddddd", sashwidth=1, bd=0)
        self.main_container.pack(fill=tk.BOTH, expand=True)

        # Left Sidebar
        self.sidebar = tk.Frame(self.main_container, bg=MODERN_SIDEBAR, width=200)
        self.main_container.add(self.sidebar)

        # Sidebar Categories
        self._add_sidebar_item("Photos", "Images", lambda: self._filter_by_cat("Images"))
        self._add_sidebar_item("Music", "Audio", lambda: self._filter_by_cat("Audio"))
        self._add_sidebar_item("Files", "Files", lambda: self._filter_by_cat(None))
        
        # 3. Right Content Area
        right_f = tk.Frame(self.main_container, bg=MODERN_BG)
        self.main_container.add(right_f)

        # Explorer Toolbar (White, Minimal)
        explorer_toolbar = tk.Frame(right_f, bg=MODERN_BG, pady=5)
        explorer_toolbar.pack(fill=tk.X)
        
        self.addr_var = tk.StringVar(value="/")
        tk.Entry(explorer_toolbar, textvariable=self.addr_var, font=MODERN_FONT, 
                 bd=1, relief=tk.FLAT, highlightthickness=1, highlightbackground="#cccccc").pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        # Content Tree
        tree_f = tk.Frame(right_f, bg="white")
        tree_f.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        self.tree = ttk.Treeview(tree_f, style="Modern.Treeview", columns=("Type", "Size"), selectmode="extended")
        self.tree.heading("#0", text="Name", anchor="w")
        self.tree.heading("Type", text="Type", anchor="center")
        self.tree.heading("Size", text="Size", anchor="center")
        
        self.tree_scroll = ttk.Scrollbar(tree_f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Bindings
        self.tree.bind("<<TreeviewSelect>>", self._on_item_select)
        self.tree.bind("<Double-1>", self._on_double_click)

    def _add_sidebar_item(self, text, icon_key, command):
        btn = tk.Button(self.sidebar, text=f"  {text}", image=self.images.get(icon_key), compound=tk.LEFT,
                        font=MODERN_FONT, fg=MODERN_TEXT, bg=MODERN_SIDEBAR, bd=0, 
                        anchor="w", padx=20, pady=10, activebackground="#f0f0f0", command=command)
        btn.pack(fill=tk.X)

        self.filter_tree = ttk.Treeview(filter_box, style="W2K.Treeview", show="tree", height=10); self.filter_tree.pack(fill=tk.BOTH, expand=True)
        self.filter_tree.bind("<Button-1>", self._on_filter_click); self._build_filter_tree()

        # 4. Status Bar
        status_bar = tk.Frame(self, bg=W2K_BG, bd=1, relief=tk.SUNKEN); status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_msg = tk.Label(status_bar, text="Ready", bg=W2K_BG, font=W2K_FONT); self.status_msg.pack(side=tk.LEFT, padx=5)
        self.pct_label = tk.Label(status_bar, textvariable=self.transfer_pct_var, bg=W2K_BG, font=W2K_FONT_BOLD, width=8); self.pct_label.pack(side=tk.RIGHT, padx=5)
        self.global_progress = ttk.Progressbar(status_bar, length=150, mode='determinate', style="W2K.Horizontal.TProgressbar"); self.global_progress.pack(side=tk.RIGHT, padx=5, pady=2)

    def _w2k_btn(self, parent, text, cmd):
        return tk.Button(parent, text=text, command=cmd, font=W2K_FONT, bg=W2K_BG, relief=tk.RAISED, bd=2)

    def _browse_dst(self):
        f = filedialog.askdirectory(title="Destination Folder"); 
        if f: self.dst_folder_var.set(f)

    def refresh_devices(self):
        # Run the blocking scan in a background thread to keep UI alive
        threading.Thread(target=self._scan_devices_worker, daemon=True).start()

    def _scan_devices_worker(self):
        all_devs = bridge.get_all_connected_devices()
        # Filter for MTP and ignore noise
        connected = [d for d in all_devs if d['type'] == "MTP" and "Composite" not in d['name']]
        # Schedule UI update on main thread
        self.after(0, self._update_device_list_ui, connected)

    def _update_device_list_ui(self, devices):
        self.connected_devices = devices
        # Clear existing
        for node in self.nav_tree.get_children(self.root_node):
            self.nav_tree.delete(node)
        
        # Add new
        for d in self.connected_devices:
            self.nav_tree.insert(self.root_node, "end", text=f"📱 {d['name']}", values=(d['id'],))

    def _on_device_nav_select(self, e):
        sel = self.nav_tree.selection()
        if not sel or sel[0] == self.root_node: return
        dev_id = self.nav_tree.item(sel[0], "values")[0]
        self.selected_device_info = next((d for d in self.connected_devices if d['id'] == dev_id), None)
        if self.selected_device_info:
            self.src_folder_var.set(self.selected_device_info['name'])
            self._browse("/")

    def _browse(self, path):
        self.current_path = path; self.addr_var.set(path)
        threading.Thread(target=self._load_data, args=(path,), daemon=True).start()

    def _load_data(self, path):
        items = bridge.get_device_file_list(path, self.selected_device_info['type'], device_id=self.selected_device_info['id'])
        self.current_items = items
        self.after(0, self._refresh_explorer)

    def _refresh_explorer(self):
        self.tree.delete(*self.tree.get_children())
        for i in self.current_items:
            ext = os.path.splitext(i['name'])[1].lower()
            if not self.selected_exts or i['is_dir'] or ext in self.selected_exts:
                icon = "📂" if i['is_dir'] else self._get_file_icon(ext)
                self.tree.insert("", "end", text=f"{icon} {i['name']}", values=(ext.upper() or "Folder", i.get('size', '-')))

    def _get_file_icon(self, ext):
        if ext in self.categories["Images"]: return "🖼️"
        if ext in self.categories["Audio"]: return "🎵"
        return "📄"

    def _on_item_select(self, e):
        # SILENT PREVIEW - NO COPY TO DESTINATION
        item_id = self.tree.focus()
        if not item_id: return
        name = self.tree.item(item_id, "text").split(" ", 1)[1]
        item = next((i for i in self.current_items if i['name'] == name), None)
        if item and not item['is_dir']:
            ext = os.path.splitext(item['name'])[1].lower()
            if ext in self.categories["Images"]:
                threading.Thread(target=self._load_preview_img, args=(item,), daemon=True).start()

    def _load_preview_img(self, item):
        # CRITICAL FIX: Always use system TEMP for preview, NEVER Destination
        tmp = os.path.join(self.temp_dir, "preview_" + item['name'])
        if bridge.copy_to_pc(item['path'], tmp, self.selected_device_info['type'], self.selected_device_info['id']):
            try:
                img = Image.open(tmp); img.thumbnail((200, 200))
                photo = ImageTk.PhotoImage(img)
                self.img_label.config(image=photo, text="")
                self.img_label.image = photo
            except: pass

    def _copy_to_pc_op(self): self._run_transfer(mode="copy")
    def _move_op(self): self._run_transfer(mode="move")

    def _run_transfer(self, mode="copy"):
        dst = self.dst_folder_var.get()
        items = self.tree.selection()
        if not items or not dst: return
        def transfer_thread():
            total = len(items); self.global_progress['maximum'] = total
            for idx, item_id in enumerate(items, 1):
                name = self.tree.item(item_id, "text").split(" ", 1)[1]
                file_item = next((i for i in self.current_items if i['name'] == name), None)
                if not file_item: continue
                m_id = self.monitor.insert("", "end", text=name, values=(file_item.get('size','-'), "Transferring..."))
                success = bridge.copy_to_pc(file_item['path'], os.path.join(dst, name), self.selected_device_info['type'], self.selected_device_info['id'])
                if success and mode == "move": bridge.delete_file(file_item['path'], self.selected_device_info['type'], self.selected_device_info['id'])
                self.after(0, lambda mid=m_id, st="Completed" if success else "Failed": self.monitor.item(mid, values=(file_item.get('size','-'), st)))
                pct = int((idx / total) * 100)
                self.after(0, lambda i=idx, v=f"{pct}%": (self.global_progress.configure(value=i), self.transfer_pct_var.set(v)))
            self.after(0, lambda: messagebox.showinfo("Done", f"Batch {mode.capitalize()} Finished"))
        threading.Thread(target=transfer_thread, daemon=True).start()

    def _on_double_click(self, e):
        iid = self.tree.focus(); name = self.tree.item(iid, "text").split(" ", 1)[1]
        item = next((i for i in self.current_items if i['name'] == name), None)
        if item['is_dir']: self._browse(item['path'])
        else: threading.Thread(target=self._execute_native, args=(item,), daemon=True).start()
        return "break"

    def _execute_native(self, item):
        # CRITICAL FIX: Buffer to TEMP, NEVER Destination
        tmp = os.path.join(self.temp_dir, "exec_" + item['name'])
        if bridge.copy_to_pc(item['path'], tmp, self.selected_device_info['type'], self.selected_device_info['id']):
            os.startfile(tmp)

    def _build_filter_tree(self):
        for cat, exts in self.categories.items():
            p = self.filter_tree.insert("", "end", text=f" [ ] {cat}", values=("cat", cat))
            for e in exts: self.filter_tree.insert(p, "end", text=f" [ ] {e}", values=("ext", e))

    def _on_filter_click(self, e):
        iid = self.filter_tree.identify_row(e.y); 
        if not iid: return
        tag, val = self.filter_tree.item(iid, "values"); txt = self.filter_tree.item(iid, "text")
        if "[ ]" in txt:
            nt = txt.replace("[ ]", "[x]")
            if tag == "cat": self.selected_exts.update([x.lower() for x in self.categories[val]])
            else: self.selected_exts.add(val.lower())
        else:
            nt = txt.replace("[x]", "[ ]")
            if tag == "cat": self.selected_exts.difference_update([x.lower() for x in self.categories[val]])
            else: self.selected_exts.discard(val.lower())
        self.filter_tree.item(iid, text=nt); self._refresh_explorer()

    def _select_all(self, event=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _delete_op(self):
        items = self.tree.selection()
        if messagebox.askyesno("Delete", f"Delete {len(items)} items?"):
            for i in items:
                name = self.tree.item(i, "text").split(" ", 1)[1]
                fi = next((it for it in self.current_items if it['name'] == name), None)
                if fi: bridge.delete_file(fi['path'], self.selected_device_info['type'], self.selected_device_info['id'])
            self._browse(self.current_path)

    def _nav_up(self):
        if self.current_path != "/": self._browse("/".join(self.current_path.strip("/").split("/")[:-1]) or "/")
    def _play_media(self): pass
    def _stop_media(self): pass

    # --- Drag & Drop Handler ---
    def _on_drop(self, event):
        if not self.selected_device_info:
            messagebox.showwarning("No Device", "Please select a device before uploading files.")
            return
        
        # Correctly parse the list of files using the tk interpreter's splitlist
        files = self.tk.splitlist(event.data)
        if not files: return

        def upload_worker():
            total = len(files)
            self.global_progress['maximum'] = total
            for idx, f in enumerate(files, 1):
                if os.path.isfile(f):
                    name = os.path.basename(f)
                    self.status_msg.config(text=f"Uploading: {name}")
                    # Upload to current device folder
                    success = bridge.upload_to_device(f, self.current_path, self.selected_device_info['type'], self.selected_device_info['id'])
                    
                    # Log to monitor
                    self.after(0, lambda n=name, s="Uploaded" if success else "Failed": 
                               self.monitor.insert("", "end", text=n, values=("-", s)))
                
                # Update progress
                pct = int((idx / total) * 100)
                self.after(0, lambda i=idx, v=f"{pct}%": (self.global_progress.configure(value=i), self.transfer_pct_var.set(v)))
            
            self.after(0, lambda: (self.status_msg.config(text="Ready"), self._browse(self.current_path)))
            messagebox.showinfo("Upload Done", f"Successfully uploaded {total} item(s)")

        threading.Thread(target=upload_worker, daemon=True).start()
