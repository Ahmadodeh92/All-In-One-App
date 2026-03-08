# app_code/frames/contacts_frame.py
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import csv
from pathlib import Path

class ContactsManagerFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#dcdcdc")
        self.controller = controller

        # Variables
        self.src_var = tk.StringVar(master=self)
        self.dst_var = tk.StringVar(master=self)
        self.progress_var = tk.IntVar(master=self, value=0)
        self.converted_count_var = tk.IntVar(master=self, value=0)

        self._build_ui()

    def _build_ui(self):
        # Return to main menu button
        tk.Button(
            self, 
            text="← Return to Main", 
            command=lambda: self.controller.show_frame("MainMenu"),  # fixed key
            bg="#e0e0e0"
        ).pack(anchor="nw", padx=6, pady=6)

        # Main container
        frame = tk.Frame(self, bg="#dcdcdc")
        frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        # Source selection
        srow = tk.Frame(frame, bg="#dcdcdc")
        srow.pack(fill=tk.X, pady=2)
        tk.Label(srow, text="Source (VCF or CSV):", bg="#dcdcdc").pack(side=tk.LEFT)
        tk.Entry(srow, textvariable=self.src_var, width=70).pack(side=tk.LEFT, padx=6)
        tk.Button(srow, text="Select", command=self._select_source).pack(side=tk.LEFT)

        # Conversion buttons
        btns = tk.Frame(frame, bg="#dcdcdc")
        btns.pack(pady=6)
        tk.Button(btns, text="VCF → CSV", width=20, height=2, command=self._start_vcf_to_csv).pack(side=tk.LEFT, padx=8)
        tk.Button(btns, text="CSV → VCF", width=20, height=2, command=self._start_csv_to_vcf).pack(side=tk.LEFT, padx=8)

        # Progress bar
        self.progress = ttk.Progressbar(frame, mode="determinate", variable=self.progress_var)
        self.progress.pack(fill=tk.X, pady=6)

    # --- File selection ---
    def _select_source(self):
        f = filedialog.askopenfilename(
            title="Select source (VCF or CSV)", 
            filetypes=[("Contacts", "*.vcf *.csv"), ("All files", "*.*")]
        )
        if f:
            self.src_var.set(f)

    # --- VCF → CSV conversion ---
    def _start_vcf_to_csv(self):
        src = self.src_var.get()
        if not src:
            messagebox.showerror("Error", "Select source file")
            return

        def worker():
            out = Path(src).with_suffix(".csv")
            try:
                with open(src, "r", encoding="utf-8", errors="ignore") as r, open(out, "w", newline="", encoding="utf-8") as w:
                    writer = csv.writer(w)
                    writer.writerow(["raw_vcf_line"])
                    lines = r.readlines()
                    total = len(lines)
                    for i, line in enumerate(lines, 1):
                        writer.writerow([line.strip()])
                        self.progress_var.set(int((i / total) * 100))
                messagebox.showinfo("Done", f"Saved CSV to {out}")
            except Exception as e:
                messagebox.showerror("Error", str(e))
            finally:
                self.progress_var.set(0)

        threading.Thread(target=worker, daemon=True).start()

    # --- CSV → VCF conversion ---
    def _start_csv_to_vcf(self):
        src = self.src_var.get()
        if not src:
            messagebox.showerror("Error", "Select source CSV file")
            return

        def worker():
            out = Path(src).with_suffix(".vcf")
            try:
                with open(src, "r", encoding="utf-8", errors="ignore") as r:
                    reader = csv.DictReader(r)
                    rows = list(reader)
                    total = len(rows)
                    if total == 0:
                        messagebox.showinfo("Info", "CSV is empty")
                        return
                    with open(out, "w", encoding="utf-8") as w:
                        for i, row in enumerate(rows, 1):
                            w.write("BEGIN:VCARD\n")
                            w.write("VERSION:3.0\n")
                            name = row.get("Name", "Unknown")
                            phone = row.get("Phone", "")
                            email = row.get("Email", "")
                            w.write(f"N:{name};;;;\n")
                            w.write(f"FN:{name}\n")
                            if phone:
                                w.write(f"TEL;TYPE=CELL:{phone}\n")
                            if email:
                                w.write(f"EMAIL;TYPE=INTERNET:{email}\n")
                            w.write("END:VCARD\n")
                            self.progress_var.set(int((i / total) * 100))
                messagebox.showinfo("Done", f"Saved VCF to {out}")
            except Exception as e:
                messagebox.showerror("Error", str(e))
            finally:
                self.progress_var.set(0)

        threading.Thread(target=worker, daemon=True).start()
