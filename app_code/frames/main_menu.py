import tkinter as tk
from PIL import Image, ImageTk, ImageDraw, ImageFilter
import os

class MainMenu(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        # --- Assets ---
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.assets_dir = os.path.join(script_dir, "../assets")
        self.icons_dir = os.path.join(self.assets_dir, "icons")
        wallpaper_path = os.path.join(self.assets_dir, "All-in-one-app.jpg")

        if os.path.exists(wallpaper_path):
            self.original_bg = Image.open(wallpaper_path)
        else:
            self.original_bg = None

        # --- UI State ---
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.cards = []
        self.card_data = [
            {
                "title": "Android Manager",
                "desc": "Explore files, manage media,\nand browse device storage.",
                "icon": "configuration.png",
                "cmd": lambda: self.controller.show_frame("AndroidManagerFrame")
            },
            {
                "title": "Backup & Restore",
                "desc": "Safely backup photos and files\nto your local PC.",
                "icon": "hard-disk.png",
                "cmd": lambda: self.controller.show_frame("BaseBackupFrame")
            },
            {
                "title": "Contacts Manager",
                "desc": "Convert and manage your\nphone contacts (VCF/CSV).",
                "icon": "edit-file.png",
                "cmd": lambda: self.controller.show_frame("ContactsManagerFrame")
            }
        ]

        self.images = {}  # Cache for PhotoImages
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        self.canvas.delete("all")
        width, height = event.width, event.height
        
        # 1. Background (Blurred/Darkened for focus)
        if self.original_bg:
            bg_resized = self.original_bg.resize((width, height), Image.Resampling.LANCZOS)
            # Add a slight dark overlay to make cards pop
            overlay = Image.new("RGBA", bg_resized.size, (0, 0, 0, 100))
            bg_resized.paste(overlay, (0, 0), overlay)
            
            bg_img = ImageTk.PhotoImage(bg_resized)
            self.images['bg'] = bg_img
            self.canvas.create_image(0, 0, anchor="nw", image=bg_img)

        # 2. Header
        self.canvas.create_text(width // 2, 60,
                                text="All-In-One Device Manager",
                                fill="white",
                                font=("Segoe UI", 32, "bold"))
        self.canvas.create_text(width // 2, 100,
                                text="Select a module to get started with your device",
                                fill="#cccccc",
                                font=("Segoe UI", 12))

        # 3. Draw Grid
        card_w, card_h = 280, 320
        gap = 40
        total_w = (card_w * 3) + (gap * 2)
        start_x = (width - total_w) // 2

        for i, data in enumerate(self.card_data):
            x = start_x + (i * (card_w + gap))
            y = (height // 2) - (card_h // 2) + 40
            self._draw_card(x, y, card_w, card_h, data)

    def _draw_card(self, x, y, w, h, data):
        # Create a card "base" (semi-transparent white)
        card_id = self._create_rounded_rect(x, y, x + w, y + h, radius=15, fill="#ffffff", alpha=230)
        
        # Icon
        icon_path = os.path.join(self.icons_dir, data['icon'])
        if os.path.exists(icon_path):
            icon_img = Image.open(icon_path).resize((80, 80), Image.Resampling.LANCZOS)
            icon_photo = ImageTk.PhotoImage(icon_img)
            self.images[f"icon_{data['title']}"] = icon_photo
            self.canvas.create_image(x + w//2, y + 80, image=icon_photo)

        # Title
        self.canvas.create_text(x + w//2, y + 160,
                                text=data['title'],
                                fill="#2c3e50",
                                font=("Segoe UI", 16, "bold"))

        # Description
        self.canvas.create_text(x + w//2, y + 210,
                                text=data['desc'],
                                fill="#7f8c8d",
                                font=("Segoe UI", 10),
                                justify="center")

        # Interaction Area (Hidden button)
        rect_id = self.canvas.create_rectangle(x, y, x + w, y + h, fill="", outline="", tags="card_btn")
        
        # Hover events
        def on_enter(e, rid=rect_id, x1=x, y1=y, x2=x+w, y2=y+h):
            self.canvas.create_rectangle(x1, y1, x2, y2, outline="#3498db", width=3, tags="hover_border")
            self.config(cursor="hand2")

        def on_leave(e):
            self.canvas.delete("hover_border")
            self.config(cursor="")

        def on_click(e):
            data['cmd']()

        self.canvas.tag_bind(rect_id, "<Enter>", on_enter)
        self.canvas.tag_bind(rect_id, "<Leave>", on_leave)
        self.canvas.tag_bind(rect_id, "<Button-1>", on_click)

    def _create_rounded_rect(self, x1, y1, x2, y2, radius=25, **kwargs):
        # Helper to draw a rounded rectangle with transparency on canvas
        # Since Tkinter canvas doesn't support alpha well, we use a PIL image
        w = int(x2 - x1)
        h = int(y2 - y1)
        alpha = kwargs.pop('alpha', 255)
        fill = kwargs.pop('fill', 'white')
        
        # Create image with transparency
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Convert hex fill to RGBA
        rgb = self.winfo_rgb(fill)
        rgba = (rgb[0]//256, rgb[1]//256, rgb[2]//256, alpha)
        
        draw.rounded_rectangle([(0, 0), (w, h)], radius=radius, fill=rgba)
        
        photo = ImageTk.PhotoImage(img)
        self.images[f"rect_{x1}_{y1}"] = photo
        return self.canvas.create_image(x1, y1, anchor="nw", image=photo)
