"""
TranEPUB Desktop — Native GUI (tkinter)
No browser, no network, no pip install needed.
"""

import os
import sys
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

# Import EPUB engine from same directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from epub_engine import build_epub_from_folder, natural_sort_key, IMAGE_EXTS


class TranEPUBApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("TranEPUB Desktop v1.0")
        self.root.geometry("680x580")
        self.root.minsize(580, 500)
        self.root.configure(bg="#1e1e2e")

        # Dark theme colors
        self.bg = "#1e1e2e"
        self.fg = "#cdd6f4"
        self.accent = "#89b4fa"
        self.btn_bg = "#313244"
        self.btn_active = "#45475a"
        self.entry_bg = "#313244"
        self.success = "#a6e3a1"
        self.error = "#f38ba8"
        self.warn = "#f9e2af"

        self._configure_styles()
        self._build_ui()

        self.running = False

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background=self.bg)
        style.configure("TLabel", background=self.bg, foreground=self.fg,
                         font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=self.bg, foreground=self.accent,
                         font=("Segoe UI", 16, "bold"))
        style.configure("TButton", background=self.btn_bg, foreground=self.fg,
                         font=("Segoe UI", 10), borderwidth=0, padding=(12, 6))
        style.map("TButton",
                  background=[("active", self.btn_active), ("disabled", "#181825")],
                  foreground=[("disabled", "#585b70")])
        style.configure("Go.TButton", background=self.accent, foreground="#1e1e2e",
                         font=("Segoe UI", 12, "bold"), padding=(16, 10))
        style.map("Go.TButton",
                  background=[("active", "#74c7ec"), ("disabled", "#585b70")])
        style.configure("TRadiobutton", background=self.bg, foreground=self.fg,
                         font=("Segoe UI", 10))
        style.configure("TEntry", fieldbackground=self.entry_bg, foreground=self.fg,
                         insertcolor=self.fg)
        style.configure("TCombobox", fieldbackground=self.entry_bg, foreground=self.fg)
        style.configure("Horizontal.TProgressbar", background=self.accent,
                         troughcolor=self.btn_bg)

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=20)
        main.pack(fill="both", expand=True)

        # Title
        ttk.Label(main, text="TranEPUB Desktop", style="Title.TLabel").pack(pady=(0, 5))
        ttk.Label(main, text="Image Folder / ZIP  ->  EPUB",
                  foreground="#585b70").pack(pady=(0, 15))

        # --- Mode selection ---
        mode_frame = ttk.Frame(main)
        mode_frame.pack(fill="x", pady=(0, 10))
        ttk.Label(mode_frame, text="Mode:").pack(side="left", padx=(0, 10))
        self.mode_var = tk.StringVar(value="single")
        ttk.Radiobutton(mode_frame, text="Single folder -> 1 EPUB",
                        variable=self.mode_var, value="single").pack(side="left", padx=(0, 15))
        ttk.Radiobutton(mode_frame, text="Batch (subfolders -> N EPUBs)",
                        variable=self.mode_var, value="batch").pack(side="left")

        # --- Input path ---
        in_frame = ttk.Frame(main)
        in_frame.pack(fill="x", pady=4)
        ttk.Label(in_frame, text="Input:", width=8).pack(side="left")
        self.input_var = tk.StringVar()
        in_entry = ttk.Entry(in_frame, textvariable=self.input_var)
        in_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(in_frame, text="Browse...", command=self._browse_input).pack(side="left")

        # --- Output path ---
        out_frame = ttk.Frame(main)
        out_frame.pack(fill="x", pady=4)
        ttk.Label(out_frame, text="Output:", width=8).pack(side="left")
        self.output_var = tk.StringVar()
        out_entry = ttk.Entry(out_frame, textvariable=self.output_var)
        out_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(out_frame, text="Browse...", command=self._browse_output).pack(side="left")
        ttk.Label(main, text="(Leave empty = same as input folder)",
                  foreground="#585b70", font=("Segoe UI", 9)).pack(anchor="w", padx=(70, 0))

        # --- Title / Author / Direction ---
        opt_frame = ttk.Frame(main)
        opt_frame.pack(fill="x", pady=(10, 4))

        ttk.Label(opt_frame, text="Title:", width=8).pack(side="left")
        self.title_var = tk.StringVar()
        ttk.Entry(opt_frame, textvariable=self.title_var, width=20).pack(side="left", padx=(0, 15))

        ttk.Label(opt_frame, text="Author:").pack(side="left", padx=(0, 5))
        self.author_var = tk.StringVar()
        ttk.Entry(opt_frame, textvariable=self.author_var, width=15).pack(side="left", padx=(0, 15))

        ttk.Label(opt_frame, text="Direction:").pack(side="left", padx=(0, 5))
        self.dir_var = tk.StringVar(value="rtl")
        dir_combo = ttk.Combobox(opt_frame, textvariable=self.dir_var,
                                  values=["rtl", "ltr"], width=18, state="readonly")
        dir_combo["values"] = ["rtl  (Right-to-Left)", "ltr  (Left-to-Right)"]
        dir_combo.current(0)
        dir_combo.pack(side="left")

        # --- Generate button ---
        self.go_btn = ttk.Button(main, text="Generate EPUB", style="Go.TButton",
                                  command=self._on_generate)
        self.go_btn.pack(pady=15)

        # --- Progress bar ---
        self.progress = ttk.Progressbar(main, mode="determinate",
                                         style="Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 5))

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main, textvariable=self.status_var,
                  foreground="#585b70").pack(anchor="w")

        # --- Log area ---
        log_frame = ttk.Frame(main)
        log_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.log = tk.Text(log_frame, height=8, bg=self.entry_bg, fg=self.fg,
                           font=("Consolas", 9), relief="flat", wrap="word",
                           insertbackground=self.fg, selectbackground=self.accent,
                           borderwidth=0, padx=8, pady=6)
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        # Tag colors
        self.log.tag_configure("ok", foreground=self.success)
        self.log.tag_configure("err", foreground=self.error)
        self.log.tag_configure("warn", foreground=self.warn)
        self.log.tag_configure("info", foreground=self.accent)

    # ── UI helpers ──

    def _log(self, msg, tag=None):
        self.log.insert("end", msg + "\n", tag)
        self.log.see("end")

    def _set_status(self, text):
        self.status_var.set(text)

    def _browse_input(self):
        path = filedialog.askdirectory(title="Select image folder")
        if path:
            self.input_var.set(path)

    def _browse_output(self):
        path = filedialog.askdirectory(title="Select output folder")
        if path:
            self.output_var.set(path)

    # ── Generation logic ──

    def _on_generate(self):
        if self.running:
            return

        input_path = self.input_var.get().strip()
        if not input_path:
            messagebox.showwarning("TranEPUB", "Please select an input folder.")
            return

        input_p = Path(input_path)
        if not input_p.is_dir():
            messagebox.showerror("TranEPUB", f"Folder not found:\n{input_path}")
            return

        output_path = self.output_var.get().strip()
        out_dir = Path(output_path) if output_path else input_p.parent
        if not out_dir.is_dir():
            messagebox.showerror("TranEPUB", f"Output folder not found:\n{out_dir}")
            return

        self.running = True
        self.go_btn.configure(state="disabled")
        self.log.delete("1.0", "end")
        self.progress["value"] = 0

        mode = self.mode_var.get()
        title = self.title_var.get().strip()
        author = self.author_var.get().strip()
        direction = self.dir_var.get().split()[0]  # "rtl  (...)" -> "rtl"

        thread = threading.Thread(
            target=self._generate_worker,
            args=(mode, input_p, out_dir, title, author, direction),
            daemon=True,
        )
        thread.start()

    def _generate_worker(self, mode, input_p, out_dir, title, author, direction):
        try:
            if mode == "single":
                self._build_single(input_p, out_dir, title, author, direction)
            else:
                self._build_batch(input_p, out_dir, author, direction)
        except Exception as e:
            self.root.after(0, self._log, f"ERROR: {e}", "err")
        finally:
            self.root.after(0, self._finish)

    def _build_single(self, folder, out_dir, title, author, direction):
        if not title:
            title = folder.name
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', title)
        out_path = out_dir / f"{safe_name}.epub"

        self.root.after(0, self._log, f"Building: {title}", "info")
        self.root.after(0, self._set_status, f"Processing: {title}...")

        def on_progress(current, total, _title=""):
            pct = int(current / total * 100) if total else 0
            self.root.after(0, self._update_progress, pct)

        pages = build_epub_from_folder(folder, out_path, title, author, direction,
                                        on_progress=on_progress)

        if pages > 0:
            self.root.after(0, self._log, f"  -> {out_path.name} ({pages} pages)", "ok")
        else:
            self.root.after(0, self._log, f"  No images found in: {folder.name}", "warn")

    def _build_batch(self, parent_dir, out_dir, author, direction):
        subdirs = sorted(
            [d for d in parent_dir.iterdir() if d.is_dir()],
            key=lambda p: natural_sort_key(p.name)
        )

        if not subdirs:
            self.root.after(0, self._log, "No subfolders found!", "warn")
            return

        self.root.after(0, self._log, f"Batch: {len(subdirs)} subfolders found", "info")
        total_done = 0
        total_count = len(subdirs)

        for i, sub in enumerate(subdirs):
            safe_name = re.sub(r'[<>:"/\\|?*]', '_', sub.name)
            out_path = out_dir / f"{safe_name}.epub"
            title = sub.name

            self.root.after(0, self._set_status,
                            f"[{i+1}/{total_count}] {title}...")

            def on_progress(current, total, _title="", idx=i):
                base = int(idx / total_count * 100)
                step = int(current / total * (100 / total_count)) if total else 0
                self.root.after(0, self._update_progress, base + step)

            pages = build_epub_from_folder(sub, out_path, title, author, direction,
                                            on_progress=on_progress)

            if pages > 0:
                total_done += 1
                self.root.after(0, self._log,
                                f"  [{i+1}/{total_count}] {safe_name}.epub ({pages}p)", "ok")
            else:
                self.root.after(0, self._log,
                                f"  [{i+1}/{total_count}] {sub.name} - skipped (no images)", "warn")

        self.root.after(0, self._log,
                        f"\nDone! {total_done}/{total_count} EPUBs created.", "ok")

    def _update_progress(self, value):
        self.progress["value"] = min(value, 100)

    def _finish(self):
        self.running = False
        self.go_btn.configure(state="normal")
        self.progress["value"] = 100
        self._set_status("Done!")

    def run(self):
        self.root.mainloop()


def main():
    app = TranEPUBApp()
    app.run()


if __name__ == "__main__":
    main()
