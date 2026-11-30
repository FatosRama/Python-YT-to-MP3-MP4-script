"""The Files tab, which converts files already on the computer."""
import os
import threading
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox

from mediaconverter.theme import FONT
from mediaconverter.formats import (AUDIO_FORMATS, AUDIO_QUALITIES, LOSSLESS_FORMATS, MEDIA_FILE_TYPES,
                                    VIDEO_CONTAINERS, VIDEO_SIZES)
from mediaconverter.services.converter import FileConverter, ffmpeg_args
from mediaconverter.ui.base_tab import BaseTab


class LocalFileTab(BaseTab):
    """Converts audio and video files that are already on the computer with FFmpeg. Nothing is downloaded."""

    def __init__(self, master, theme):
        super().__init__(master, "Files", theme)
        self.files = []
        self.output_format = tk.StringVar(value="MP3")
        self.audio_quality = tk.StringVar(value="192 kbps")
        self.video_size = tk.StringVar(value="Original")
        self.converter = FileConverter()
        self.build()

    def build(self):
        t = self.theme
        left, card = self.build_layout("Local File Converter",
                                       "Convert audio and video files on your computer. Nothing is downloaded.",
                                       "Output")

        self.section_label(left, "FILES")
        files_row = tk.Frame(left, bg=t.bg)
        files_row.pack(fill="x", pady=(6, 18))
        self.files_entry = self.make_entry(files_row)
        self.files_entry.config(state="readonly", cursor="hand2")
        self.files_entry.bind("<Button-1>", lambda e: self.choose_files())
        self.make_button(files_row, "Choose", self.choose_files).pack(side="left", fill="y", padx=(8, 0))

        self.build_folder_row(left)
        self.build_action_button(left, "Convert")
        self.build_status(left)

        grid = tk.Frame(card, bg=t.surface)
        grid.pack(anchor="w")
        cell = self.option_field(grid, "CONVERT TO", 0, 0)
        self.make_dropdown(cell, self.output_format, AUDIO_FORMATS + VIDEO_CONTAINERS).pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "AUDIO QUALITY", 0, 1)
        self.audio_quality_dropdown = self.make_dropdown(cell, self.audio_quality, AUDIO_QUALITIES)
        self.audio_quality_dropdown.pack(anchor="w", pady=(6, 0))
        cell = self.option_field(grid, "VIDEO SIZE", 1, 0)
        self.video_size_dropdown = self.make_dropdown(cell, self.video_size, VIDEO_SIZES)
        self.video_size_dropdown.pack(anchor="w", pady=(6, 0))
        tk.Label(card, text="New files are saved next to the originals by default and never overwrite "
                            "anything.", bg=t.surface, fg=t.muted, font=(FONT, 9), justify="left",
                 wraplength=250).pack(anchor="w", pady=(4, 0))
        self.trace(self.output_format, self.update_option_states)
        self.update_option_states()

    def update_option_states(self):
        fmt = self.output_format.get()
        # Bitrate doesn't apply to lossless audio, and size only applies to video
        self.audio_quality_dropdown.config(state="disabled" if fmt in LOSSLESS_FORMATS else "normal")
        self.video_size_dropdown.config(state="normal" if fmt in VIDEO_CONTAINERS else "disabled")

    def choose_files(self):
        if self.running:
            return
        files = filedialog.askopenfilenames(title="Choose files to convert", filetypes=MEDIA_FILE_TYPES)
        if not files:
            return
        self.files = list(files)
        self.show_files()
        # Save next to the originals by default
        self.folder_path_entry.delete(0, tk.END)
        self.folder_path_entry.insert(0, os.path.dirname(self.files[0]))
        self.open_folder_button.pack_forget()
        self.progress["value"] = 0
        count = len(self.files)
        self.set_status(f"{count} file{'s' if count > 1 else ''} ready to convert")

    def show_files(self):
        names = [os.path.basename(f) for f in self.files]
        text = names[0] if len(names) == 1 else f"{len(names)} files: {', '.join(names)}"
        self.files_entry.config(state="normal")
        self.files_entry.delete(0, tk.END)
        self.files_entry.insert(0, text)
        self.files_entry.config(state="readonly")

    def restore_state(self, state):
        super().restore_state(state)
        if self.files:
            self.show_files()

    def start(self):
        if self.running:
            return
        if not self.files:
            self.set_status("Please choose one or more files to convert.", "error")
            return
        folder_path = self.checked_folder()
        if not folder_path:
            return
        size = self.video_size.get()
        args = ffmpeg_args(self.output_format.get(), self.audio_quality.get().split()[0],
                           None if size == "Original" else int(size[:-1]))
        self.set_running(True, "Converting…")
        threading.Thread(target=self.run_conversion,
                         args=(list(self.files), folder_path, self.output_format.get(), args),
                         daemon=True).start()

    def run_conversion(self, files, folder_path, output_format, args):
        converted, failed = [], []
        for index, path in enumerate(files):
            name = os.path.basename(path)
            prefix = f"File {index + 1} of {len(files)}   ·   " if len(files) > 1 else ""

            def report(fraction, index=index, name=name, prefix=prefix):
                overall = (index + fraction) / len(files) * 100
                self.after(0, self.update_progress, overall, f"{prefix}Converting {name}…   {fraction * 100:.0f}%")
            try:
                converted.append(self.converter.convert(path, folder_path, output_format, args, report))
            except (ValueError, OSError) as e:
                failed.append(f"{name}: {e}")
        self.after(0, self.conversion_finished, converted, failed, len(files), output_format)

    def conversion_finished(self, converted, failed, total, output_format):
        self.set_running(False)
        if converted:
            self.last_folder = os.path.dirname(converted[-1])
            self.progress["value"] = 100
            if failed:
                self.set_status(f"✓  Converted {len(converted)} of {total} files   ·   "
                                f"{len(failed)} failed", "warning")
            elif total > 1:
                self.set_status(f"✓  Converted all {total} files to {output_format}", "success")
            else:
                self.set_status(f"✓  Converted to {output_format}", "success")
            self.open_folder_button.pack(side="right")
        else:
            self.progress["value"] = 0
            self.set_status("✕  Conversion failed", "error")
        if failed:
            messagebox.showerror("Error", "These files couldn't be converted:\n\n" + "\n".join(failed))

    def stop(self):
        # Don't leave FFmpeg running, or a half-written file behind, when the app closes
        self.converter.stop()
