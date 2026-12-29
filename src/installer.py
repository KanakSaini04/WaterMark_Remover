"""
Watermark Studio — Standalone Windows Setup Installer (v1.2)
- Requests Administrator permission automatically via UAC manifest (--uac-admin)
- Extracts bundled WatermarkStudio payload to C:\\Program Files\\Watermark Studio
- Creates Desktop shortcut & Start Menu shortcut with custom app_icon.ico
- Registers an uninstaller in Windows Installed Apps (Apps & Features)
- Auto-launches Watermark Studio when finished
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
import winreg
import zipfile


APP_NAME = "Watermark Studio"
APP_VERSION = "1.2.0"
PUBLISHER = "Kanak"
INSTALL_DIR = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / APP_NAME
EXE_NAME = "WatermarkStudio.exe"
ICON_NAME = "app_icon.ico"

BG = "#141417"
BG_CARD = "#1c1d22"
ACCENT = "#e07a38"
ACCENT_HOVER = "#f08d4d"
TXT = "#ececef"
TXT_MUTED = "#989aa3"
GREEN = "#48b36d"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


def create_shortcut(target: Path, shortcut_path: Path, work_dir: Path, icon_path: Path) -> None:
    ps = (
        f'$ws = New-Object -ComObject WScript.Shell; '
        f'$s = $ws.CreateShortcut("{shortcut_path}"); '
        f'$s.TargetPath = "{target}"; '
        f'$s.WorkingDirectory = "{work_dir}"; '
        f'$s.IconLocation = "{icon_path}"; '
        f'$s.Description = "{APP_NAME} — 100% Offline AI Watermark Remover"; '
        f'$s.Save()'
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def register_uninstall(install_dir: Path, icon_path: Path, uninstall_bat: Path) -> None:
    key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\WatermarkStudio"
    try:
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
            winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(icon_path))
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd /c "{uninstall_bat}"')
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    except OSError:
        pass


def write_uninstaller(install_dir: Path, desktop_lnk: Path, start_lnk: Path) -> Path:
    bat = install_dir / "Uninstall_WatermarkStudio.bat"
    content = (
        "@echo off\r\n"
        f'taskkill /F /IM "{EXE_NAME}" >nul 2>&1\r\n'
        f'del /F /Q "{desktop_lnk}" >nul 2>&1\r\n'
        f'del /F /Q "{start_lnk}" >nul 2>&1\r\n'
        'reg delete "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\WatermarkStudio" /f >nul 2>&1\r\n'
        f'cd /d "%TEMP%"\r\n'
        f'rmdir /S /Q "{install_dir}" >nul 2>&1\r\n'
    )
    bat.write_text(content, encoding="utf-8")
    return bat


class SetupWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} Setup")
        self.geometry("500x295")
        self.resizable(False, False)
        self.configure(bg=BG)

        # Center on screen
        self.update_idletasks()
        sx = (self.winfo_screenwidth() - 500) // 2
        sy = (self.winfo_screenheight() - 295) // 2
        self.geometry(f"500x295+{sx}+{sy}")

        ico = resource_path(ICON_NAME)
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception:
                pass

        # Header
        hdr = tk.Frame(self, bg=BG_CARD, height=74)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Frame(hdr, bg=ACCENT, width=5).pack(side="left", fill="y")
        title_box = tk.Frame(hdr, bg=BG_CARD)
        title_box.pack(side="left", padx=18, pady=12)
        tk.Label(
            title_box, text=f"{APP_NAME}  v{APP_VERSION}",
            bg=BG_CARD, fg=TXT, font=("Segoe UI", 16, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            title_box, text="100% Offline AI Watermark Remover  •  Windows Setup",
            bg=BG_CARD, fg=TXT_MUTED, font=("Segoe UI", 9), anchor="w",
        ).pack(anchor="w")

        # Body
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=18)

        tk.Label(
            body, text=f"Install location:  {INSTALL_DIR}",
            bg=BG, fg=TXT_MUTED, font=("Segoe UI", 9), anchor="w",
        ).pack(fill="x", pady=(0, 8))

        self.status_var = tk.StringVar(value="Preparing installation...")
        tk.Label(
            body, textvariable=self.status_var,
            bg=BG, fg=TXT, font=("Segoe UI", 10, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 8))

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Amber.Horizontal.TProgressbar",
            troughcolor="#26272e",
            background=ACCENT,
            bordercolor="#26272e",
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=14,
        )
        self.progress = ttk.Progressbar(
            body, style="Amber.Horizontal.TProgressbar",
            orient="horizontal", mode="determinate", maximum=100,
        )
        self.progress.pack(fill="x", pady=(0, 8))

        self.detail_var = tk.StringVar(value="Desktop icon & Start Menu shortcut will be created automatically.")
        tk.Label(
            body, textvariable=self.detail_var,
            bg=BG, fg=TXT_MUTED, font=("Segoe UI", 8), anchor="w",
        ).pack(fill="x", pady=(0, 14))

        self.btn_row = tk.Frame(body, bg=BG)
        self.btn_row.pack(fill="x")
        self.desktop_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            self.btn_row, text="Desktop shortcut", variable=self.desktop_var,
            bg=BG, fg=TXT_MUTED, selectcolor=BG_CARD, activebackground=BG,
            activeforeground=TXT, font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 12))
        tk.Checkbutton(
            self.btn_row, text="Launch after setup", variable=self.launch_var,
            bg=BG, fg=TXT_MUTED, selectcolor=BG_CARD, activebackground=BG,
            activeforeground=TXT, font=("Segoe UI", 9),
        ).pack(side="left")

        self.after(250, self._start_install)

    def _update_ui(self, pct: float, status: str, detail: str = "") -> None:
        self.progress["value"] = pct
        self.status_var.set(status)
        if detail:
            self.detail_var.set(detail)

    def _start_install(self) -> None:
        threading.Thread(target=self._run_install, daemon=True).start()

    def _run_install(self) -> None:
        try:
            payload = resource_path("payload.zip")
            if not payload.exists():
                raise FileNotFoundError("Bundled payload.zip is missing.")

            self.after(0, lambda: self._update_ui(2, "Closing any running instance..."))
            subprocess.run(
                ["taskkill", "/F", "/IM", EXE_NAME],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

            INSTALL_DIR.mkdir(parents=True, exist_ok=True)
            self.after(0, lambda: self._update_ui(5, "Installing Watermark Studio files..."))

            with zipfile.ZipFile(payload, "r") as zf:
                members = zf.infolist()
                total = max(1, len(members))
                for idx, member in enumerate(members, start=1):
                    target = INSTALL_DIR / member.filename
                    if member.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(member, "r") as src, open(target, "wb") as dst:
                            shutil.copyfileobj(src, dst, length=1024 * 256)
                    if idx % 20 == 0 or idx == total:
                        pct = 5 + (idx / total) * 85
                        fname = Path(member.filename).name
                        self.after(
                            0,
                            lambda p=pct, f=fname, i=idx, t=total: self._update_ui(
                                p, f"Extracting ({i}/{t})...", f
                            ),
                        )

            exe_path = INSTALL_DIR / EXE_NAME
            icon_src = resource_path(ICON_NAME)
            icon_dst = INSTALL_DIR / ICON_NAME
            if icon_src.exists():
                shutil.copy2(icon_src, icon_dst)

            self.after(0, lambda: self._update_ui(93, "Creating shortcuts..."))
            desktop_dir = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
            if not desktop_dir.exists():
                desktop_dir = Path.home() / "Desktop"
            desktop_lnk = desktop_dir / f"{APP_NAME}.lnk"

            start_dir = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            start_dir.mkdir(parents=True, exist_ok=True)
            start_lnk = start_dir / f"{APP_NAME}.lnk"

            if self.desktop_var.get():
                create_shortcut(exe_path, desktop_lnk, INSTALL_DIR, icon_dst)
            create_shortcut(exe_path, start_lnk, INSTALL_DIR, icon_dst)

            uninstall_bat = write_uninstaller(INSTALL_DIR, desktop_lnk, start_lnk)
            register_uninstall(INSTALL_DIR, icon_dst, uninstall_bat)

            self.after(0, lambda: self._update_ui(100, "Installation complete!", "Launching Watermark Studio..."))

            if self.launch_var.get() and exe_path.exists():
                subprocess.Popen([str(exe_path)], cwd=str(INSTALL_DIR))

            self.after(1200, self.destroy)
        except Exception as exc:
            self.after(0, lambda e=exc: self._on_error(e))

    def _on_error(self, exc: Exception) -> None:
        self.status_var.set("Installation failed")
        self.detail_var.set(str(exc))
        messagebox.showerror(f"{APP_NAME} Setup Error", str(exc))
        self.destroy()


if __name__ == "__main__":
    app = SetupWindow()
    app.mainloop()
