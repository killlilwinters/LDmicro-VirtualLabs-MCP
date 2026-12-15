"""Windows Win32 automation and CLI bridge for LDmicro 5.4.1.1."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
from typing import Any, Protocol
import zlib

from .ld_format import parse_ld_file, render_ld_summary
from .schemas import WIN32_MENU_COMMANDS

WM_COMMAND = 0x0111
SRCCOPY = 0x00CC0020
PW_RENDERFULLCONTENT = 0x00000002
DIB_RGB_COLORS = 0


def encode_bgra_to_png(width: int, height: int, bgra: bytes) -> bytes:
    """Encode raw top-down BGRA pixel bytes into a valid PNG image using only stdlib."""
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image dimensions: {width}x{height}")
    expected = width * height * 4
    if len(bgra) < expected:
        raise ValueError(f"Expected at least {expected} BGRA bytes, got {len(bgra)}")

    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)  # PNG filter type 0 (None)
        row_start = y * stride
        row = bgra[row_start : row_start + stride]
        for x in range(0, stride, 4):
            b, g, r, _a = row[x], row[x + 1], row[x + 2], row[x + 3]
            raw_rows.extend((r, g, b, 255))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def parse_ldmicro_title(title: str) -> dict[str, Any]:
    """Parse LDmicro's UpdateMainWindowTitleBar() string into structured status."""
    in_sim = "Simulation (" in title
    running = "Simulation (Running)" in title
    mode = "simulation_running" if running else ("simulation_stopped" if in_sim else "editor")

    loaded_file = ""
    for marker in ("LDmicro - Simulation (Running) - ", "LDmicro - Simulation (Stopped) - ", "LDmicro - Program Editor - "):
        if title.startswith(marker):
            loaded_file = title[len(marker):].strip()
            break
    if loaded_file == "(not yet saved)":
        loaded_file = ""

    return {
        "title": title,
        "mode": mode,
        "in_simulation_mode": in_sim,
        "real_time_running": running,
        "loaded_file": loaded_file,
    }


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    pid: int


class Win32Backend(Protocol):
    def is_windows(self) -> bool: ...
    def launch_process(self, exe_path: str, args: list[str]) -> int: ...
    def run_cli(self, exe_path: str, args: list[str], timeout_s: float = 30.0) -> tuple[int, str, str]: ...
    def find_ldmicro_windows(self) -> list[WindowInfo]: ...
    def post_wm_command(self, hwnd: int, command_id: int) -> bool: ...
    def capture_window_png(self, hwnd: int) -> tuple[bytes, int, int]: ...
    def sleep(self, seconds: float) -> None: ...


class NativeWin32Backend:
    """Real Windows + subprocess backend using ctypes (user32/gdi32)."""

    def is_windows(self) -> bool:
        return sys.platform == "win32"

    def launch_process(self, exe_path: str, args: list[str]) -> int:
        if not self.is_windows():
            raise RuntimeError("Launching ldmicro.exe is only supported on Windows.")
        proc = subprocess.Popen([exe_path, *args])
        return int(proc.pid)

    def run_cli(self, exe_path: str, args: list[str], timeout_s: float = 30.0) -> tuple[int, str, str]:
        if not self.is_windows():
            raise RuntimeError("Running ldmicro.exe CLI is only supported on Windows.")
        completed = subprocess.run(
            [exe_path, *args],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        return int(completed.returncode), completed.stdout, completed.stderr

    def find_ldmicro_windows(self) -> list[WindowInfo]:
        if not self.is_windows():
            return []
        user32 = ctypes.windll.user32
        windows: list[WindowInfo] = []

        enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def callback(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if "LDmicro - " in title or title == "LDmicro":
                pid = ctypes.c_ulong(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                windows.append(WindowInfo(hwnd=int(hwnd), title=title, pid=int(pid.value)))
            return True

        user32.EnumWindows(enum_proc_type(callback), 0)
        return windows

    def post_wm_command(self, hwnd: int, command_id: int) -> bool:
        if not self.is_windows():
            raise RuntimeError("Win32 PostMessageW is only supported on Windows.")
        user32 = ctypes.windll.user32
        res = user32.PostMessageW(ctypes.c_void_p(hwnd), WM_COMMAND, ctypes.c_size_t(command_id), 0)
        return bool(res)

    def capture_window_png(self, hwnd: int) -> tuple[bytes, int, int]:
        if not self.is_windows():
            raise RuntimeError("Win32 window capture is only supported on Windows.")
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", ctypes.c_uint32),
                ("biWidth", ctypes.c_int32),
                ("biHeight", ctypes.c_int32),
                ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16),
                ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32),
                ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32),
                ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32),
            ]

        rect = RECT()
        if not user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            raise RuntimeError(f"GetWindowRect failed for hwnd={hwnd}")
        width = max(1, rect.right - rect.left)
        height = max(1, rect.bottom - rect.top)

        hwnd_dc = user32.GetWindowDC(ctypes.c_void_p(hwnd))
        mem_dc = gdi32.CreateCompatibleDC(hwnd_dc)
        hbmp = gdi32.CreateCompatibleBitmap(hwnd_dc, width, height)
        old_obj = gdi32.SelectObject(mem_dc, hbmp)

        try:
            ok = user32.PrintWindow(ctypes.c_void_p(hwnd), mem_dc, PW_RENDERFULLCONTENT)
            if not ok:
                gdi32.BitBlt(mem_dc, 0, 0, width, height, hwnd_dc, 0, 0, SRCCOPY)

            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = width
            bmi.biHeight = -height  # top-down DIB
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            bmi.biCompression = 0

            buf = ctypes.create_string_buffer(width * height * 4)
            lines = gdi32.GetDIBits(mem_dc, hbmp, 0, height, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
            if lines == 0:
                raise RuntimeError("GetDIBits failed while capturing LDmicro window.")
            png_bytes = encode_bgra_to_png(width, height, buf.raw)
            return png_bytes, width, height
        finally:
            gdi32.SelectObject(mem_dc, old_obj)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(ctypes.c_void_p(hwnd), hwnd_dc)

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


class WindowsLDmicroController:
    """High-level controller for launching, controlling, compiling, and screenshotting LDmicro."""

    def __init__(self, backend: Win32Backend | None = None) -> None:
        self.backend: Win32Backend = backend or NativeWin32Backend()

    @staticmethod
    def resolve_exe_path(exe_path: str | None = None) -> str:
        if exe_path:
            return exe_path
        env_path = os.environ.get("LDMICRO_EXE_PATH", "").strip()
        if env_path:
            return env_path
        repo_root = Path(__file__).resolve().parents[3]
        candidates = [
            repo_root / "ldmicro.exe",
            repo_root.parent / "ldmicro.exe",
            repo_root / "ldmicro" / "build" / "bin" / "Release" / "ldmicro.exe",
            repo_root / "ldmicro" / "build" / "bin" / "Debug" / "ldmicro.exe",
        ]
        for cand in candidates:
            if cand.exists():
                return str(cand)
        return "ldmicro.exe"

    def get_status(self, hwnd: int | None = None) -> dict[str, Any]:
        windows = self.backend.find_ldmicro_windows()
        if hwnd is not None:
            windows = [w for w in windows if w.hwnd == hwnd]
        parsed_windows = [
            {
                "hwnd": w.hwnd,
                "pid": w.pid,
                **parse_ldmicro_title(w.title),
            }
            for w in windows
        ]
        return {
            "platform": sys.platform,
            "is_windows": self.backend.is_windows(),
            "running": len(parsed_windows) > 0,
            "windows": parsed_windows,
        }

    def _require_window(self, hwnd: int | None = None) -> WindowInfo:
        windows = self.backend.find_ldmicro_windows()
        if hwnd is not None:
            for w in windows:
                if w.hwnd == hwnd:
                    return w
            raise RuntimeError(f"No visible LDmicro window found with hwnd={hwnd}.")
        if not windows:
            raise RuntimeError("No running LDmicro window found. Launch ldmicro.exe first.")
        return windows[0]

    def launch(self, exe_path: str | None = None, ld_file: str | None = None, wait_s: float = 0.8) -> dict[str, Any]:
        resolved = self.resolve_exe_path(exe_path)
        args = [ld_file] if ld_file else []
        pid = self.backend.launch_process(resolved, args)
        if wait_s > 0:
            self.backend.sleep(wait_s)
        windows = [
            {"hwnd": w.hwnd, "pid": w.pid, **parse_ldmicro_title(w.title)}
            for w in self.backend.find_ldmicro_windows()
        ]
        return {
            "launched": True,
            "exe_path": resolved,
            "ld_file": ld_file,
            "pid": pid,
            "windows": windows,
        }

    def simulation_control(self, action: str, hwnd: int | None = None) -> dict[str, Any]:
        act = action.lower().strip()
        win = self._require_window(hwnd)
        before = parse_ldmicro_title(win.title)
        commands_sent: list[dict[str, Any]] = []

        def post(cmd_name: str) -> None:
            cmd_id = WIN32_MENU_COMMANDS[cmd_name]
            if not self.backend.post_wm_command(win.hwnd, cmd_id):
                raise RuntimeError(f"PostMessageW failed for {cmd_name} (0x{cmd_id:x}) on hwnd={win.hwnd}")
            commands_sent.append({"name": cmd_name, "id": cmd_id, "hex": f"0x{cmd_id:x}"})

        if act == "toggle_mode":
            post("MNU_SIMULATION_MODE")
        elif act == "start":
            if not before["in_simulation_mode"]:
                post("MNU_SIMULATION_MODE")
                self.backend.sleep(0.1)
            if not before["real_time_running"]:
                post("MNU_START_SIMULATION")
        elif act == "stop":
            if before["real_time_running"]:
                post("MNU_STOP_SIMULATION")
        elif act == "single_cycle":
            if not before["in_simulation_mode"]:
                post("MNU_SIMULATION_MODE")
                self.backend.sleep(0.1)
            if before["real_time_running"]:
                post("MNU_STOP_SIMULATION")
                self.backend.sleep(0.05)
            post("MNU_SINGLE_CYCLE")
        else:
            raise ValueError(
                f"Unknown simulation action '{action}'. Expected one of: toggle_mode, start, stop, single_cycle."
            )

        self.backend.sleep(0.1)
        after_windows = [w for w in self.backend.find_ldmicro_windows() if w.hwnd == win.hwnd]
        after = parse_ldmicro_title(after_windows[0].title) if after_windows else before
        return {
            "hwnd": win.hwnd,
            "action": act,
            "commands_sent": commands_sent,
            "before": before,
            "after": after,
        }

    def compile_ld(
        self,
        ld_file: str,
        output_file: str,
        *,
        exe_path: str | None = None,
        mode: str = "batch",
        compiler_command: str = "MNU_COMPILE",
        hwnd: int | None = None,
    ) -> dict[str, Any]:
        if mode == "gui":
            win = self._require_window(hwnd)
            if compiler_command not in WIN32_MENU_COMMANDS:
                raise ValueError(f"Unknown menu command '{compiler_command}'.")
            cmd_id = WIN32_MENU_COMMANDS[compiler_command]
            ok = self.backend.post_wm_command(win.hwnd, cmd_id)
            if not ok:
                raise RuntimeError(f"PostMessageW failed for {compiler_command} (0x{cmd_id:x}).")
            return {
                "mode": "gui",
                "hwnd": win.hwnd,
                "command": compiler_command,
                "command_id": cmd_id,
                "posted": True,
            }

        resolved = self.resolve_exe_path(exe_path)
        rc, stdout, stderr = self.backend.run_cli(resolved, ["/c", ld_file, output_file])
        out_path = Path(output_file)
        return {
            "mode": "batch",
            "exe_path": resolved,
            "ld_file": ld_file,
            "output_file": output_file,
            "returncode": rc,
            "success": rc == 0,
            "output_exists": out_path.exists(),
            "stdout": stdout,
            "stderr": stderr,
        }

    def export_text(
        self,
        ld_file: str,
        output_txt: str | None = None,
        *,
        exe_path: str | None = None,
        prefer_native_cli: bool = True,
    ) -> dict[str, Any]:
        target_txt = output_txt or str(Path(ld_file).with_suffix(".txt"))
        if prefer_native_cli and self.backend.is_windows():
            resolved = self.resolve_exe_path(exe_path)
            rc, stdout, stderr = self.backend.run_cli(resolved, ["/t", ld_file, target_txt])
            text = Path(target_txt).read_text(encoding="utf-8", errors="replace") if Path(target_txt).exists() else ""
            return {
                "method": "ldmicro_cli",
                "returncode": rc,
                "output_file": target_txt,
                "text": text,
                "stdout": stdout,
                "stderr": stderr,
            }

        prog = parse_ld_file(ld_file)
        summary = render_ld_summary(prog)
        if output_txt:
            Path(target_txt).write_text(summary, encoding="utf-8")
        return {
            "method": "python_summary",
            "returncode": 0,
            "output_file": target_txt if output_txt else None,
            "text": summary,
        }

    def capture_screenshot(self, hwnd: int | None = None, output_path: str | None = None) -> dict[str, Any]:
        win = self._require_window(hwnd)
        png_bytes, width, height = self.backend.capture_window_png(win.hwnd)
        saved_to: str | None = None
        if output_path:
            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(png_bytes)
            saved_to = str(out)
        return {
            "hwnd": win.hwnd,
            "title": win.title,
            "width": width,
            "height": height,
            "png_bytes": png_bytes,
            "saved_to": saved_to,
        }
