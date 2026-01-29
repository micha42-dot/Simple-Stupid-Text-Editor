# notepad.py
import os
import sys
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

APP_TITLE = "Simple Stupid Text Editor"
DEFAULT_EXT = ".txt"

# ---- Encoding options ----
ENC_ANSI = "cp1252"        # "ANSI" on typical Western Windows
ENC_UTF8 = "utf-8"
ENC_UTF8_BOM = "utf-8-sig" # write BOM on save
ENC_UTF16_LE = "utf-16-le"

ENC_LABELS = {
    ENC_ANSI: "ANSI",
    ENC_UTF8: "UTF-8",
    ENC_UTF8_BOM: "UTF-8 with BOM",
    ENC_UTF16_LE: "UTF-16 LE",
}

NL_LF = "\n"
NL_CRLF = "\r\n"
NL_CR = "\r"  # legacy Mac; we keep it detectable, but we normalize to LF/CRLF on save unless file had CR only.


def detect_encoding_and_newlines(raw: bytes):
    # Notepad-ish detection of encoding:
    if raw.startswith(b"\xEF\xBB\xBF"):
        enc = ENC_UTF8_BOM
    elif raw.startswith(b"\xFF\xFE"):
        enc = ENC_UTF16_LE
    elif raw.startswith(b"\xFE\xFF"):
        enc = "utf-16-be"
    else:
        try:
            raw.decode("utf-8")
            enc = ENC_UTF8
        except UnicodeDecodeError:
            enc = ENC_ANSI

    # Line ending detection (CRLF / LF / CR)
    crlf = raw.count(b"\r\n")
    # Count lone CR by removing CRLF first
    raw_no_crlf = raw.replace(b"\r\n", b"")
    cr = raw_no_crlf.count(b"\r")
    lf = raw_no_crlf.count(b"\n")

    # Heuristic: choose the dominant one present
    if crlf > 0 and crlf >= lf and crlf >= cr:
        nl = NL_CRLF
    elif lf > 0 and lf >= cr:
        nl = NL_LF
    elif cr > 0:
        nl = NL_CR
    else:
        # empty or single-line with no newline
        nl = NL_CRLF  # default like Notepad for new/unspecified
    return enc, nl


def decode_text(raw: bytes, enc: str) -> str:
    return raw.decode(enc, errors="replace")


def normalize_newlines(text: str, nl: str) -> str:
    # Tk Text uses \n internally; we normalize everything then emit chosen style on save.
    # If source file had NL_CR, we preserve it (rare, but "Notepad-ish" in spirit).
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if nl == NL_CRLF:
        return text.replace("\n", "\r\n")
    if nl == NL_CR:
        return text.replace("\n", "\r")
    return text


def encode_text(text: str, enc: str, nl: str) -> bytes:
    text = normalize_newlines(text, nl)
    if enc == ENC_UTF8_BOM:
        return text.encode("utf-8-sig", errors="replace")
    return text.encode(enc, errors="replace")


class App:
    def __init__(self, root: tk.Tk):
        self.root = root

        self.file_path = None
        self.file_encoding = ENC_UTF8
        self.file_newlines = NL_CRLF  # Notepad default for new files
        self.new_doc_default_newlines = NL_CRLF

        self._ignore_modified = False
        self._status_job = None
        self._count_job = None
        self._cached_counts = (0, 0)

        self._build_ui()
        self._bind_events()

        self._apply_wrap_layout()
        self._apply_statusbar_visibility()

        self._set_modified(False)
        self._update_title()
        self._schedule_status_update(force=True)

    # ---------- UI ----------
    def _build_ui(self):
        self.root.title(APP_TITLE)
        self.root.geometry("900x600")

        # user-provided icon
        try:
            if sys.platform.startswith("win"):
                base = os.path.dirname(os.path.abspath(__file__))
                icon_path = os.path.join(base, "sste.ico")
                if os.path.exists(icon_path):
                    self.root.iconbitmap(icon_path)
        except Exception:
            pass

        self._build_menu()

        self.editor_frame = tk.Frame(self.root, bd=0)
        self.editor_frame.pack(fill="both", expand=True)

        self.text = tk.Text(
            self.editor_frame,
            undo=True,
            autoseparators=True,
            maxundo=-1,
            wrap="word",
            bg="white",
            fg="black",
            insertbackground="black",
            bd=1,
            relief="sunken",
            highlightthickness=0,
        )

        self.v_scroll = tk.Scrollbar(self.editor_frame, orient="vertical", command=self.text.yview)
        self.h_scroll = tk.Scrollbar(self.editor_frame, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)

        self.v_scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        self.status_frame = tk.Frame(self.root, bd=1, relief="sunken", bg=self.root.cget("bg"))
        self.status_left = tk.Label(self.status_frame, anchor="w", padx=6, bg=self.root.cget("bg"))
        self.status_right = tk.Label(self.status_frame, anchor="e", padx=6, bg=self.root.cget("bg"))
        self.status_left.pack(side="left", fill="x", expand=True)
        self.status_right.pack(side="right")

    def _build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New", accelerator="Ctrl+N", command=self.new_file)
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Save As...", accelerator="Ctrl+Shift+S", command=self.save_as_file)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.exit_app)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo)
        edit_menu.add_separator()
        edit_menu.add_command(label="Cut", accelerator="Ctrl+X", command=self.cut)
        edit_menu.add_command(label="Copy", accelerator="Ctrl+C", command=self.copy)
        edit_menu.add_command(label="Paste", accelerator="Ctrl+V", command=self.paste)
        edit_menu.add_command(label="Delete", accelerator="Del", command=self.delete_selection)
        edit_menu.add_separator()
        edit_menu.add_command(label="Time/Date", accelerator="F5", command=self.insert_time_date)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        format_menu = tk.Menu(menubar, tearoff=0)
        self.wrap_var = tk.BooleanVar(value=True)
        format_menu.add_checkbutton(label="Word Wrap", variable=self.wrap_var, command=self.toggle_wrap)

        self.status_var = tk.BooleanVar(value=True)
        format_menu.add_checkbutton(label="Status Bar", variable=self.status_var, command=self.toggle_statusbar)
        menubar.add_cascade(label="Format", menu=format_menu)

        encoding_menu = tk.Menu(menubar, tearoff=0)
        self.encoding_var = tk.StringVar(value=self.file_encoding)

        def add_enc(enc_value: str):
            encoding_menu.add_radiobutton(
                label=ENC_LABELS[enc_value],
                value=enc_value,
                variable=self.encoding_var,
                command=self.set_encoding_from_menu,
            )

        add_enc(ENC_ANSI)
        add_enc(ENC_UTF8)
        add_enc(ENC_UTF8_BOM)
        add_enc(ENC_UTF16_LE)
        menubar.add_cascade(label="Encoding", menu=encoding_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    # ---------- Events ----------
    def _bind_events(self):
        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

        self.root.bind_all("<Control-n>", lambda e: self.new_file())
        self.root.bind_all("<Control-o>", lambda e: self.open_file())
        self.root.bind_all("<Control-s>", lambda e: self.save_file())
        self.root.bind_all("<Control-Shift-s>", lambda e: self.save_as_file())
        self.root.bind_all("<Control-z>", lambda e: self.undo())
        self.root.bind_all("<Control-x>", lambda e: self.cut())
        self.root.bind_all("<Control-c>", lambda e: self.copy())
        self.root.bind_all("<Control-v>", lambda e: self.paste())
        self.root.bind_all("<Delete>", lambda e: self.delete_selection())
        self.root.bind_all("<F5>", lambda e: self.insert_time_date())

        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyRelease>", lambda e: self._schedule_status_update())
        self.text.bind("<ButtonRelease-1>", lambda e: self._schedule_status_update())
        self.text.bind("<MouseWheel>", lambda e: self._schedule_status_update())

    # ---------- Wrap / Statusbar ----------
    def _apply_wrap_layout(self):
        if self.wrap_var.get():
            self.text.config(wrap="word")
            self.h_scroll.pack_forget()
            try:
                self.text.xview_moveto(0)
            except tk.TclError:
                pass
        else:
            self.text.config(wrap="none")
            self.h_scroll.pack(side="bottom", fill="x")

    def toggle_wrap(self):
        self._apply_wrap_layout()
        self._schedule_status_update(force=True)

    def _apply_statusbar_visibility(self):
        if self.status_var.get():
            self.status_frame.pack(side="bottom", fill="x")
        else:
            self.status_frame.pack_forget()

    def toggle_statusbar(self):
        self._apply_statusbar_visibility()
        self._schedule_status_update(force=True)

    # ---------- Encoding ----------
    def set_encoding_from_menu(self):
        self.file_encoding = self.encoding_var.get()
        self._schedule_status_update(force=True)

    # ---------- About ----------
    def show_about(self):
        messagebox.showinfo(
            "About",
            f"{APP_TITLE}\n\n"
            "Notepad-like editor in Python/tkinter.\n"
            "Preserves line endings per file (LF/CRLF/CR) and shows them in the status bar.\n"
        )

    # ---------- Status / counts ----------
    def _schedule_status_update(self, force=False):
        if self._status_job:
            self.root.after_cancel(self._status_job)
        self._status_job = self.root.after(1 if force else 30, self._update_status)
        if force:
            self._schedule_counts_update(True)

    def _schedule_counts_update(self, immediate=False):
        if self._count_job:
            self.root.after_cancel(self._count_job)
        self._count_job = self.root.after(1 if immediate else 200, self._update_counts)

    def _update_status(self):
        try:
            idx = self.text.index("insert")
            line, col = map(int, idx.split("."))
            col += 1
        except Exception:
            line, col = 1, 1

        w, c = self._cached_counts
        enc_label = ENC_LABELS.get(self.file_encoding, self.file_encoding)

        if self.file_newlines == NL_CRLF:
            nl_label = "CRLF"
        elif self.file_newlines == NL_CR:
            nl_label = "CR"
        else:
            nl_label = "LF"

        if self.status_var.get():
            self.status_left.config(text=f"Ln {line}, Col {col}")
            self.status_right.config(text=f"Words {w} | Chars {c} | {enc_label} | {nl_label}")

    def _update_counts(self):
        text = self.text.get("1.0", "end-1c")
        chars = len(text)
        words = len(text.split()) if text.strip() else 0
        self._cached_counts = (words, chars)
        self._update_status()

    # ---------- Modified / Title ----------
    def _is_modified(self):
        return bool(self.text.edit_modified())

    def _set_modified(self, val):
        self._ignore_modified = True
        self.text.edit_modified(val)
        self._ignore_modified = False
        self._update_title()

    def _on_modified(self, _):
        if not self._ignore_modified:
            self._update_title()
            self._schedule_counts_update()
        self.text.edit_modified(True)

    def _update_title(self):
        name = os.path.basename(self.file_path) if self.file_path else "Untitled"
        mark = "*" if self._is_modified() else ""
        self.root.title(f"{name}{mark} - {APP_TITLE}")

    # ---------- File ----------
    def _confirm_discard(self):
        if not self._is_modified():
            return True
        name = os.path.basename(self.file_path) if self.file_path else "Untitled"
        res = messagebox.askyesnocancel(APP_TITLE, f"Do you want to save changes to {name}?")
        if res is None:
            return False
        if res:
            return self.save_file()
        return True

    def new_file(self):
        if not self._confirm_discard():
            return
        self.file_path = None
        self.file_encoding = ENC_UTF8
        self.file_newlines = self.new_doc_default_newlines  # CRLF
        self.encoding_var.set(self.file_encoding)

        self.text.delete("1.0", "end")
        self.text.edit_reset()
        self._cached_counts = (0, 0)
        self._set_modified(False)
        self._schedule_status_update(force=True)

    def open_file(self):
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(
            filetypes=[("Text Documents", "*.txt"), ("All Files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
            enc, nl = detect_encoding_and_newlines(raw)
            text = decode_text(raw, enc)

            self.text.delete("1.0", "end")
            self.text.insert("1.0", text)
            self.text.edit_reset()

            self.file_path = path
            self.file_encoding = enc
            self.file_newlines = nl

            if self.file_encoding in ENC_LABELS:
                self.encoding_var.set(self.file_encoding)
            else:
                self.encoding_var.set(self.file_encoding)

            self._cached_counts = (0, 0)
            self._set_modified(False)
            self._schedule_counts_update(True)
            self._schedule_status_update(force=True)
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Cannot open file:\n{e}")

    def save_file(self):
        if not self.file_path:
            return self.save_as_file()
        try:
            text = self.text.get("1.0", "end-1c")
            raw = encode_text(text, self.file_encoding, self.file_newlines)
            with open(self.file_path, "wb") as f:
                f.write(raw)
            self._set_modified(False)
            self._schedule_counts_update(True)
            self._schedule_status_update(force=True)
            return True
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"Cannot save file:\n{e}")
            return False

    def save_as_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=DEFAULT_EXT,
            initialfile=os.path.basename(self.file_path) if self.file_path else "Untitled.txt",
            filetypes=[("Text Documents", "*.txt"), ("All Files", "*.*")],
        )
        if not path:
            return False
        self.file_path = path
        ok = self.save_file()
        self._update_title()
        return ok

    def exit_app(self):
        if self._confirm_discard():
            self.root.destroy()

    # ---------- Edit ----------
    def undo(self):
        try:
            self.text.edit_undo()
        except tk.TclError:
            pass

    def cut(self):
        self.text.event_generate("<<Cut>>")

    def copy(self):
        self.text.event_generate("<<Copy>>")

    def paste(self):
        self.text.event_generate("<<Paste>>")

    def delete_selection(self):
        try:
            self.text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass

    def insert_time_date(self):
        stamp = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        self.text.insert("insert", stamp)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
