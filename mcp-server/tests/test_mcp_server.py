"""Unit tests for the LDmicro Virtual Labs MCP server tools & resources."""

import asyncio
import json
from pathlib import Path
import sys

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from ldmicro_mcp.schemas import WIN32_MENU_COMMANDS
from ldmicro_mcp.server import create_server
from ldmicro_mcp.win32_bridge import WindowInfo, WindowsLDmicroController, encode_bgra_to_png


class MockWin32Backend:
    """In-memory mock of Win32 GUI/process APIs for macOS & CI testing."""

    def __init__(self) -> None:
        self.launched: list[tuple[str, list[str]]] = []
        self.cli_calls: list[tuple[str, list[str]]] = []
        self.posted_commands: list[tuple[int, int]] = []
        self.title = "LDmicro - Program Editor - demo.ld"
        self.hwnd = 12345
        self.pid = 4242

    def is_windows(self) -> bool:
        return True

    def launch_process(self, exe_path: str, args: list[str]) -> int:
        self.launched.append((exe_path, args))
        return self.pid

    def run_cli(self, exe_path: str, args: list[str], timeout_s: float = 30.0) -> tuple[int, str, str]:
        self.cli_calls.append((exe_path, args))
        if args and args[0] in {"/c", "/t"} and len(args) >= 3:
            Path(args[2]).write_text("MOCK_OUTPUT\n", encoding="utf-8")
        return 0, "ok", ""

    def find_ldmicro_windows(self) -> list[WindowInfo]:
        return [WindowInfo(hwnd=self.hwnd, title=self.title, pid=self.pid)]

    def post_wm_command(self, hwnd: int, command_id: int) -> bool:
        self.posted_commands.append((hwnd, command_id))
        if command_id == WIN32_MENU_COMMANDS["MNU_SIMULATION_MODE"]:
            if "Program Editor" in self.title:
                self.title = "LDmicro - Simulation (Stopped) - demo.ld"
            else:
                self.title = "LDmicro - Program Editor - demo.ld"
        elif command_id == WIN32_MENU_COMMANDS["MNU_START_SIMULATION"]:
            self.title = "LDmicro - Simulation (Running) - demo.ld"
        elif command_id == WIN32_MENU_COMMANDS["MNU_STOP_SIMULATION"]:
            self.title = "LDmicro - Simulation (Stopped) - demo.ld"
        return True

    def capture_window_png(self, hwnd: int) -> tuple[bytes, int, int]:
        # 2x2 solid blue BGRA image
        bgra = bytes([255, 0, 0, 255] * 4)
        return encode_bgra_to_png(2, 2, bgra), 2, 2

    def sleep(self, seconds: float) -> None:
        return None


def test_png_encoder_produces_valid_png():
    png = encode_bgra_to_png(2, 2, bytes([0, 128, 255, 255] * 4))
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert b"IHDR" in png
    assert b"IDAT" in png
    assert b"IEND" in png


def test_mcp_tools_annotations_and_resources():
    backend = MockWin32Backend()
    server = create_server(WindowsLDmicroController(backend=backend))

    tools = asyncio.run(server.list_tools())
    tool_map = {t.name: t for t in tools}
    assert set(tool_map.keys()) == {
        "parse_ld",
        "generate_ld",
        "validate_ld_program",
        "list_stands",
        "get_plc206d_pinout",
        "ldmicro_launch",
        "ldmicro_status",
        "ldmicro_simulation_control",
        "ldmicro_compile",
        "ldmicro_export_text",
        "ldmicro_screenshot",
    }
    assert tool_map["parse_ld"].annotations.read_only_hint is True
    assert tool_map["validate_ld_program"].annotations.read_only_hint is True
    assert tool_map["ldmicro_status"].annotations.read_only_hint is True
    assert tool_map["ldmicro_simulation_control"].annotations.read_only_hint is False

    # Check resources & templates
    resources = asyncio.run(server.list_resources())
    uris = {str(r.uri) for r in resources}
    assert {"ldmicro://stands", "ldmicro://plc206d/pinout", "ldmicro://format/ld"} <= uris

    stands_res = asyncio.run(server.read_resource("ldmicro://stands"))
    stands_json = json.loads(list(stands_res)[0].content)
    assert len(stands_json["stands"]) == 7

    stamp_res = asyncio.run(server.read_resource("ldmicro://stands/stamping_machine"))
    stamp_json = json.loads(list(stamp_res)[0].content)
    assert stamp_json["simulator_diagram"] == "Stamp"

    fmt_res = asyncio.run(server.read_resource("ldmicro://format/ld"))
    assert "LDmicro0.1" in list(fmt_res)[0].content


def test_mcp_tool_calls_end_to_end(tmp_path: Path):
    backend = MockWin32Backend()
    server = create_server(WindowsLDmicroController(backend=backend))

    ld_out = tmp_path / "traffic_test.ld"
    gen_res = asyncio.run(
        server.call_tool(
            "generate_ld",
            {
                "rungs": [
                    [
                        {"op": "CONTACTS", "name": "Xkey_g", "negated": False},
                        {"op": "COIL", "name": "Yled_g", "negated": False, "set_only": False, "reset_only": False},
                    ]
                ],
                "output_path": str(ld_out),
                "apply_plc206d_pins": True,
                "stand": "traffic_light",
            },
        )
    )
    assert ld_out.exists()
    gen_data = json.loads(gen_res.content[0].text)
    assert gen_data["validation"]["valid"] is True

    parse_res = asyncio.run(server.call_tool("parse_ld", {"file_path": str(ld_out)}))
    parse_data = json.loads(parse_res.content[0].text)
    assert parse_data["rung_count"] == 1
    assert parse_data["symbols"]["inputs"] == ["Xkey_g"]

    val_res = asyncio.run(
        server.call_tool(
            "validate_ld_program",
            {"file_path": str(ld_out), "stand": "traffic_light", "check_plc206d_pins": True},
        )
    )
    assert json.loads(val_res.content[0].text)["valid"] is True

    # Launch & status
    launch_res = asyncio.run(server.call_tool("ldmicro_launch", {"ld_file": str(ld_out), "wait_s": 0}))
    assert json.loads(launch_res.content[0].text)["pid"] == 4242

    # Simulation start from Program Editor -> posts 0x60 then 0x61
    sim_start = asyncio.run(server.call_tool("ldmicro_simulation_control", {"action": "start"}))
    sim_data = json.loads(sim_start.content[0].text)
    assert sim_data["after"]["real_time_running"] is True
    assert backend.posted_commands == [(12345, 0x60), (12345, 0x61)]

    # Simulation stop -> posts 0x62
    sim_stop = asyncio.run(server.call_tool("ldmicro_simulation_control", {"action": "stop"}))
    assert json.loads(sim_stop.content[0].text)["after"]["mode"] == "simulation_stopped"
    assert backend.posted_commands[-1] == (12345, 0x62)

    # Batch compile & text export
    hex_out = tmp_path / "out.hex"
    comp_res = asyncio.run(
        server.call_tool("ldmicro_compile", {"ld_file": str(ld_out), "output_file": str(hex_out)})
    )
    comp_data = json.loads(comp_res.content[0].text)
    assert comp_data["success"] is True
    assert hex_out.exists()

    txt_out = tmp_path / "out.txt"
    exp_res = asyncio.run(
        server.call_tool("ldmicro_export_text", {"ld_file": str(ld_out), "output_txt": str(txt_out)})
    )
    assert json.loads(exp_res.content[0].text)["method"] == "ldmicro_cli"
    assert txt_out.exists()

    # Screenshot returns TextContent + ImageContent
    png_out = tmp_path / "window.png"
    shot_res = asyncio.run(server.call_tool("ldmicro_screenshot", {"output_path": str(png_out)}))
    assert png_out.exists()
    assert len(shot_res.content) == 2
    assert shot_res.content[1].type == "image"
    assert shot_res.content[1].mime_type == "image/png"


def test_stdio_jsonrpc_handshake():
    async def run_client() -> tuple[str, set[str], set[str]]:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "ldmicro_mcp.server"],
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                init = await session.initialize()
                tools_resp = await session.list_tools()
                resources_resp = await session.list_resources()
                return (
                    init.server_info.name,
                    {t.name for t in tools_resp.tools},
                    {str(r.uri) for r in resources_resp.resources},
                )

    server_name, tool_names, resource_uris = asyncio.run(run_client())
    assert server_name == "ldmicro-virtuallabs"
    assert {"parse_ld", "generate_ld", "validate_ld_program", "ldmicro_simulation_control"} <= tool_names
    assert {"ldmicro://stands", "ldmicro://plc206d/pinout", "ldmicro://format/ld"} <= resource_uris


def test_stdio_tool_error_preserves_message():
    async def run_client() -> tuple[bool, str]:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "ldmicro_mcp.server"],
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                res = await session.call_tool("parse_ld", {})
                msg = res.content[0].text if res.content else ""
                return bool(res.is_error), msg

    is_error, msg = asyncio.run(run_client())
    assert is_error is True
    assert "Provide either 'file_path' or 'content'" in msg
