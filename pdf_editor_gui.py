
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import fitz  # PyMuPDF
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, colorchooser
from PIL import Image, ImageTk, ImageOps

RENDER_DPI = 144

TYPE_TEXT = "text"
TYPE_SIGN = "signature"
TYPE_REDACT = "redact"

class PDFEditorProFixed(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PDF Editor PRO — Live Canvas Editing (Fixed Colors)")
        self.geometry("1250x850")
        self.doc = None
        self.pdf_path = None
        self.page_index = 0
        self.scale = 1.0
        self.page_tk = None
        self.page_img = None

        self.pages = {}
        self._next_id = 1

        self.canvas = None
        self.canvas_bg_id = None
        self.canvas_item_to_model = {}
        self.model_id_to_canvas = {}
        self.preview_images = {}

        self.selected_id = None
        self.drag_start = None
        self.item_origin = None

        self._build_ui()
        self.bind("<Delete>", self.on_delete_selected)
        self.bind("<Control-s>", lambda e: self.save_pdf())

    def _build_ui(self):
        top = ttk.Frame(self); top.pack(fill=tk.X, padx=10, pady=8)
        ttk.Button(top, text="Open PDF", command=self.open_pdf).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Save As…", command=self.save_pdf).pack(side=tk.LEFT, padx=4)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        ttk.Label(top, text="Add:").pack(side=tk.LEFT)
        ttk.Button(top, text="Text", command=self.add_text_mode).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Signature", command=self.add_signature_mode).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Redaction", command=self.add_redact_mode).pack(side=tk.LEFT, padx=2)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        ttk.Button(top, text="Prev", command=self.prev_page).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Next", command=self.next_page).pack(side=tk.LEFT, padx=2)
        self.page_var = tk.IntVar(value=1)
        self.page_spin = ttk.Spinbox(top, from_=1, to=1, textvariable=self.page_var, width=6, command=self.on_page_spin)
        self.page_spin.pack(side=tk.LEFT, padx=6)

        self.status = tk.StringVar(value="Open a PDF to begin.")
        ttk.Label(self, textvariable=self.status, relief=tk.SUNKEN, anchor="w").pack(side=tk.BOTTOM, fill=tk.X)

        body = ttk.Frame(self); body.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)
        self.canvas = tk.Canvas(body, bg="#f5f5f7")
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Double-Button-1>", self.on_canvas_double_click)

        right = ttk.Frame(body, width=320); right.pack(side=tk.RIGHT, fill=tk.Y)
        ttk.Label(right, text="Properties").pack(pady=6)

        self.prop_type = tk.StringVar(value="-")
        self.prop_pos = tk.StringVar(value="x: -, y: -")
        self.prop_text = tk.StringVar(value="")
        self.prop_size = tk.IntVar(value=18)
        self.prop_sig_w = tk.DoubleVar(value=200.0)

        ttk.Label(right, textvariable=self.prop_type, font=("Segoe UI", 10, "bold")).pack(pady=4)
        ttk.Label(right, textvariable=self.prop_pos).pack()

        frm_text = ttk.LabelFrame(right, text="Text")
        frm_text.pack(fill=tk.X, padx=8, pady=8)
        ttk.Label(frm_text, text="Content").pack(anchor="w")
        ttk.Entry(frm_text, textvariable=self.prop_text).pack(fill=tk.X, padx=4, pady=4)
        ttk.Label(frm_text, text="Font size").pack(anchor="w")
        ttk.Spinbox(frm_text, from_=6, to=96, textvariable=self.prop_size).pack(fill=tk.X, padx=4, pady=4)
        ttk.Button(frm_text, text="Color…", command=self.pick_color).pack(padx=4, pady=4)
        ttk.Button(frm_text, text="Apply to selected", command=self.apply_text_props).pack(padx=4, pady=4)

        frm_sig = ttk.LabelFrame(right, text="Signature")
        frm_sig.pack(fill=tk.X, padx=8, pady=8)
        ttk.Label(frm_sig, text="Width (pt)").pack(anchor="w")
        ttk.Spinbox(frm_sig, from_=20, to=1000, increment=5, textvariable=self.prop_sig_w).pack(fill=tk.X, padx=4, pady=4)
        ttk.Button(frm_sig, text="Choose image…", command=self.choose_signature_image).pack(padx=4, pady=4)
        ttk.Button(frm_sig, text="Apply to selected", command=self.apply_signature_props).pack(padx=4, pady=4)

        ttk.Button(right, text="Delete selected (Del)", command=self.delete_selected).pack(padx=8, pady=8)

        self.mode = "select"

    # -------- PDF ops
    def open_pdf(self):
        path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if not path: return
        try:
            self.doc = fitz.open(path)
            self.pdf_path = path
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open PDF: {e}")
            return
        self.pages.clear(); self._next_id = 1
        self.page_index = 0
        self.page_spin.configure(to=len(self.doc))
        self.page_var.set(1)
        self.status.set(f"Opened {os.path.basename(path)} — {len(self.doc)} pages")
        self.render_page()

    def save_pdf(self):
        if not self.doc:
            messagebox.showinfo("No PDF", "Open a PDF first."); return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out: return
        try:
            src = fitz.open(self.pdf_path)
            for pno in range(len(src)):
                page = src[pno]
                for it in self.pages.get(pno, []):
                    if it["type"] == TYPE_TEXT:
                        color = tuple(c/255.0 for c in it["color"])
                        page.insert_text((it["x_pt"], it["y_pt"]), it["text"], fontsize=it["size"], color=color)
                    elif it["type"] == TYPE_SIGN:
                        if not os.path.exists(it["path"]): continue
                        pix = fitz.Pixmap(it["path"])
                        iw, ih = pix.width, pix.height
                        scale = it["width_pt"] / iw
                        h = ih * scale
                        rect = fitz.Rect(it["x_pt"], it["y_pt"], it["x_pt"]+it["width_pt"], it["y_pt"]+h)
                        page.insert_image(rect, filename=it["path"], keep_proportion=True)
                    elif it["type"] == TYPE_REDACT:
                        r = fitz.Rect(it["x0_pt"], it["y0_pt"], it["x1_pt"], it["y1_pt"])
                        page.add_redact_annot(r, fill=(1,1,1))
                        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_GRAPHICS_REMOVE)
            src.save(out, garbage=4, deflate=True, clean=True)
            src.close()
            messagebox.showinfo("Saved", f"Saved: {out}")
            self.status.set(f"Saved: {out}")
        except Exception as e:
            messagebox.showerror("Error", f"Save failed: {e}")

    def render_page(self):
        self.canvas.delete("all")
        self.canvas_item_to_model.clear()
        self.model_id_to_canvas.clear()
        self.preview_images.clear()
        if not self.doc: return
        page = self.doc[self.page_index]
        zoom = RENDER_DPI / 72.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        self.scale = 1.0/zoom
        self.page_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        self.page_tk = ImageTk.PhotoImage(self.page_img)
        self.canvas_bg_id = self.canvas.create_image(0, 0, image=self.page_tk, anchor="nw")
        self.canvas.config(scrollregion=(0,0,pix.width,pix.height))

        for it in self.pages.get(self.page_index, []):
            self.draw_item(it)

        self.update_prop_panel(None)

    def draw_item(self, it):
        if it["type"] == TYPE_TEXT:
            x_px = int(it["x_pt"] / self.scale); y_px = int(it["y_pt"] / self.scale)
            hexcol = "#%02x%02x%02x" % tuple(it["color"])
            # No alpha hex; draw two solid layers to simulate weight
            self._map_canvas_ids(it["id"], [
                self.canvas.create_text(x_px+1, y_px+1, text=it["text"], anchor="nw", fill="#777777"),
                self.canvas.create_text(x_px, y_px, text=it["text"], anchor="nw", fill=hexcol),
            ])
        elif it["type"] == TYPE_SIGN:
            x_px = int(it["x_pt"] / self.scale); y_px = int(it["y_pt"] / self.scale)
            try:
                img = Image.open(it["path"]).convert("RGBA")
                width_px = max(1, int(it["width_pt"] / self.scale))
                ratio = width_px / img.width
                img = img.resize((width_px, int(img.height*ratio)), Image.LANCZOS)
                img = ImageOps.expand(img, border=1, fill="#333333")
                tkimg = ImageTk.PhotoImage(img)
                self.preview_images[it["id"]] = tkimg
                cid = self.canvas.create_image(x_px, y_px, image=tkimg, anchor="nw")
                self._map_canvas_ids(it["id"], [cid])
            except Exception:
                cid = self.canvas.create_rectangle(x_px-5, y_px-5, x_px+205, y_px+55, outline="blue")
                self._map_canvas_ids(it["id"], [cid])
        elif it["type"] == TYPE_REDACT:
            x0 = int(it["x0_pt"]/self.scale); y0 = int(it["y0_pt"]/self.scale)
            x1 = int(it["x1_pt"]/self.scale); y1 = int(it["y1_pt"]/self.scale)
            cid = self.canvas.create_rectangle(x0, y0, x1, y1, outline="red", width=2)
            self._map_canvas_ids(it["id"], [cid])

    def _map_canvas_ids(self, item_id, canvas_ids):
        self.model_id_to_canvas[item_id] = canvas_ids
        for cid in canvas_ids:
            self.canvas_item_to_model[cid] = item_id

    def add_text_mode(self): self.mode = "add_text"; self.status.set("Click to place text.")
    def add_signature_mode(self):
        self.mode = "add_signature"; self.status.set("Choose image, then click to place.")
        self.choose_signature_image()
    def add_redact_mode(self): self.mode = "add_redact"; self.status.set("Drag to draw box.")

    def on_canvas_click(self, event):
        if not self.doc: return
        cx, cy = event.x, event.y
        hit = self.canvas.find_closest(cx, cy)
        if hit and hit[0] != self.canvas_bg_id and hit[0] in self.canvas_item_to_model:
            self.selected_id = self.canvas_item_to_model[hit[0]]
            self.mode = "select"
            self.drag_start = (cx, cy)
            it = self.get_item(self.selected_id)
            if it["type"] in (TYPE_TEXT, TYPE_SIGN):
                self.item_origin = (it["x_pt"], it["y_pt"])
            elif it["type"] == TYPE_REDACT:
                self.item_origin = (it["x0_pt"], it["y0_pt"], it["x1_pt"], it["y1_pt"])
            self.update_prop_panel(it)
            return

        if self.mode == "add_text": self.place_text(cx, cy)
        elif self.mode == "add_signature":
            if not hasattr(self, "sig_path") or not self.sig_path:
                messagebox.showinfo("Signature", "Choose an image first."); return
            self.place_signature(cx, cy)
        elif self.mode == "add_redact":
            self.drag_start = (cx, cy); self.selected_id = None

    def on_canvas_drag(self, event):
        if not self.doc: return
        if self.mode == "select" and self.selected_id and self.drag_start and self.item_origin:
            dx_px = event.x - self.drag_start[0]; dy_px = event.y - self.drag_start[1]
            dx_pt = dx_px * self.scale; dy_pt = dy_px * self.scale
            it = self.get_item(self.selected_id)
            if it["type"] in (TYPE_TEXT, TYPE_SIGN):
                it["x_pt"] = self.item_origin[0] + dx_pt; it["y_pt"] = self.item_origin[1] + dy_pt
            elif it["type"] == TYPE_REDACT:
                x0,y0,x1,y1 = self.item_origin
                it["x0_pt"] = x0 + dx_pt; it["y0_pt"] = y0 + dy_pt
                it["x1_pt"] = x1 + dx_pt; it["y1_pt"] = y1 + dy_pt
            self.render_page()
        elif self.mode == "add_redact" and self.drag_start:
            self.render_page()
            x0,y0 = self.drag_start; x1,y1 = event.x, event.y
            self.canvas.create_rectangle(x0, y0, x1, y1, outline="red", dash=(3,2), width=2)

    def on_canvas_release(self, event):
        if not self.doc: return
        if self.mode == "select": self.drag_start = None; self.item_origin = None
        elif self.mode == "add_redact" and self.drag_start:
            x0,y0 = self.drag_start; x1,y1 = event.x, event.y
            self.drag_start = None
            if abs(x1-x0) > 5 and abs(y1-y0) > 5: self.place_redact(x0, y0, x1, y1)

    def on_canvas_double_click(self, event):
        if not self.doc: return
        hit = self.canvas.find_closest(event.x, event.y)
        if not hit or hit[0] == self.canvas_bg_id: return
        item_id = self.canvas_item_to_model.get(hit[0]); 
        if not item_id: return
        it = self.get_item(item_id)
        if it["type"] == TYPE_TEXT:
            dlg = tk.Toplevel(self); dlg.title("Edit text")
            var = tk.StringVar(value=it["text"]); size_var = tk.IntVar(value=it["size"])
            ttk.Label(dlg, text="Text").pack(padx=10, pady=4)
            ttk.Entry(dlg, textvariable=var, width=40).pack(padx=10, pady=4)
            ttk.Label(dlg, text="Size").pack(padx=10, pady=4)
            ttk.Spinbox(dlg, from_=6, to=96, textvariable=size_var).pack(padx=10, pady=4)
            def ok():
                it["text"] = var.get(); it["size"] = int(size_var.get()); dlg.destroy(); self.render_page()
            ttk.Button(dlg, text="OK", command=ok).pack(padx=10, pady=8)
            dlg.grab_set(); self.wait_window(dlg)

    def place_text(self, cx, cy):
        x_pt, y_pt = cx*self.scale, cy*self.scale
        item = {"id": self._alloc_id(), "type": TYPE_TEXT, "x_pt": x_pt, "y_pt": y_pt,
                "text": "Approved by Shaheed", "size": 18, "color": (0,0,0)}
        self.pages.setdefault(self.page_index, []).append(item)
        self.status.set("Text added. Double-click to edit.")
        self.render_page()

    def choose_signature_image(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp;*.bmp")])
        self.sig_path = path if path else None
        if path: self.status.set(f"Signature image selected: {os.path.basename(path)}")

    def place_signature(self, cx, cy):
        x_pt, y_pt = cx*self.scale, cy*self.scale
        item = {"id": self._alloc_id(), "type": TYPE_SIGN, "x_pt": x_pt, "y_pt": y_pt,
                "path": getattr(self, "sig_path", None), "width_pt": 200.0}
        if not item["path"]:
            messagebox.showinfo("Signature", "No image selected."); return
        self.pages.setdefault(self.page_index, []).append(item)
        self.status.set("Signature added. Drag to move; adjust width in Properties.")
        self.render_page()

    def place_redact(self, x0, y0, x1, y1):
        x0_pt, y0_pt = x0*self.scale, y0*self.scale
        x1_pt, y1_pt = x1*self.scale, y1*self.scale
        if x1_pt < x0_pt: x0_pt, x1_pt = x1_pt, x0_pt
        if y1_pt < y0_pt: y0_pt, y1_pt = y1_pt, y0_pt
        item = {"id": self._alloc_id(), "type": TYPE_REDACT,
                "x0_pt": x0_pt, "y0_pt": y0_pt, "x1_pt": x1_pt, "y1_pt": y1_pt}
        self.pages.setdefault(self.page_index, []).append(item)
        self.status.set("Redaction box added.")
        self.render_page()

    def update_prop_panel(self, it):
        if not it:
            self.prop_type.set("-"); self.prop_pos.set("x: -, y: -"); return
        if it["type"] == TYPE_TEXT:
            self.prop_type.set("Text"); self.prop_pos.set(f"x: {int(it['x_pt'])}pt, y: {int(it['y_pt'])}pt")
            self.prop_text.set(it["text"]); self.prop_size.set(it["size"])
        elif it["type"] == TYPE_SIGN:
            self.prop_type.set("Signature"); self.prop_pos.set(f"x: {int(it['x_pt'])}pt, y: {int(it['y_pt'])}pt")
            self.prop_sig_w.set(it["width_pt"])
        else:
            self.prop_type.set("Redaction"); self.prop_pos.set(f"x0: {int(it['x0_pt'])}, y0: {int(it['y0_pt'])}, x1: {int(it['x1_pt'])}, y1: {int(it['y1_pt'])}")

    def apply_text_props(self):
        if not hasattr(self, 'selected_id') or not self.selected_id: return
        it = self.get_item(self.selected_id)
        if it and it["type"] == TYPE_TEXT:
            it["text"] = self.prop_text.get(); it["size"] = int(self.prop_size.get())
            self.render_page()

    def pick_color(self):
        if not hasattr(self, 'selected_id') or not self.selected_id: return
        it = self.get_item(self.selected_id)
        if not it or it["type"] != TYPE_TEXT: return
        initial = "#%02x%02x%02x" % tuple(it["color"])
        c = colorchooser.askcolor(initialcolor=initial)
        if c and c[0]:
            it["color"] = tuple(int(x) for x in c[0]); self.render_page()

    def apply_signature_props(self):
        if not hasattr(self, 'selected_id') or not self.selected_id: return
        it = self.get_item(self.selected_id)
        if it and it["type"] == TYPE_SIGN:
            it["width_pt"] = float(self.prop_sig_w.get())
            if hasattr(self, "sig_path") and self.sig_path: it["path"] = self.sig_path
            self.render_page()

    def delete_selected(self):
        if not hasattr(self, 'selected_id') or not self.selected_id: return
        items = self.pages.get(self.page_index, [])
        self.pages[self.page_index] = [x for x in items if x["id"] != self.selected_id]
        self.selected_id = None; self.render_page()

    def on_delete_selected(self, event): self.delete_selected()

    def get_item(self, item_id):
        for it in self.pages.get(self.page_index, []):
            if it["id"] == item_id: return it
        return None

    def _alloc_id(self): i = self._next_id; self._next_id += 1; return i

    def on_page_spin(self):
        if not self.doc: return
        idx = max(1, min(int(self.page_var.get()), len(self.doc))) - 1
        self.page_index = idx; self.render_page()

    def prev_page(self):
        if not self.doc: return
        if self.page_index > 0:
            self.page_index -= 1; self.page_var.set(self.page_index+1); self.render_page()

    def next_page(self):
        if not self.doc: return
        if self.page_index < len(self.doc)-1:
            self.page_index += 1; self.page_var.set(self.page_index+1); self.render_page()

def main():
    app = PDFEditorProFixed()
    app.mainloop()

if __name__ == "__main__":
    main()
