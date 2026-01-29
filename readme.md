# Simple Stupid Text Editor

Simple Stupid Text Editor (SSTE) is a small, classic Windows Notepad–style text editor written in pure Python using tkinter.

![Screenshot](./screenshot.jpg)

The goal of this project is not to reinvent text editing, but to behave exactly like the classic Windows Notepad: simple, predictable, boring, and correct.

No plugins.  
No themes.  
No smart features.  
No surprises.

The application consists of a single Python file (`notepad.py`) and can either be run directly from source or compiled into a standalone Windows executable.

To run it from source, simply execute:

python notepad.py

Optionally, you can place a Windows icon file named `sste.ico` in the same directory as `notepad.py`.  
If present, the icon will automatically be used for the application window on Windows systems.

The editor is designed to be distributed primarily as a standalone Windows executable.  
To build such an executable, Python and PyInstaller are required.

First, install PyInstaller:

pip install pyinstaller

Then build the executable using:

pyinstaller --onefile --windowed --name "Simple Stupid Text Editor" --icon sste.ico notepad.py

After the build finishes, the resulting executable will be located in the `dist` directory:

dist/
└── Simple Stupid Text Editor.exe

The generated `.exe` is a single file, does not require Python to be installed on the target system, uses the provided icon if available, and behaves like a native Windows GUI application.

Functionally, Simple Stupid Text Editor mirrors the classic Windows Notepad as closely as possible.

It supports basic file operations such as New, Open, Save, and Save As.  
Standard editing operations are available, including Undo, Cut, Copy, Paste, Delete, and inserting the current Time/Date using F5.

Word Wrap can be toggled on and off, and the status bar can be shown or hidden.

When enabled, the status bar displays the current cursor position (line and column), word count, character count, file encoding, and the line ending format used by the current file.

Encoding behavior is explicit and user-controlled. Supported encodings are ANSI (Windows cp1252), UTF-8, UTF-8 with BOM, and UTF-16 LE. The selected encoding affects how files are written to disk and is never changed implicitly.

Line ending behavior follows classic Notepad rules. When a file is opened, its line endings are detected (LF, CRLF, or legacy CR). The detected line ending style is preserved when saving the file. New documents default to CRLF, matching traditional Windows behavior. Line endings are displayed in the status bar but are not converted automatically.

The editor intentionally does not include modern features such as syntax highlighting, tabs, search and replace, auto-formatting, or background encoding conversion. If you need advanced editing features, tools like Notepad++ or Visual Studio Code are better choices.

Simple Stupid Text Editor exists for situations where you want a text editor that stays out of the way, behaves exactly as expected, and does nothing more than it claims.

Software does not always need to be smart.  
Sometimes it just needs to be correct.

This project is released under the MIT License.  
Do whatever you want with it.

Inspired by the original Windows Notepad — one of the simplest and most honest programs ever shipped.

