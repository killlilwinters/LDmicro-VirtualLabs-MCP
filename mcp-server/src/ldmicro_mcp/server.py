"""STDIO MCP server for LDmicro 5.4.1.1 Virtual Labs parity fork."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import TextContent, ToolAnnotations

from .ld_format import (
    generate_ld_text,
    parse_ld_file,
    parse_ld_text,
    validate_ld,
    write_ld_file,
)
from .schemas import (
    LD_FORMAT_GUIDE,
    NAMED_PIPE_PROTOCOL,
    PLC206D_DEFAULTS,
    VIRTUAL_LABS_STANDS,
    WIN32_MENU_COMMANDS,
)
from .win32_bridge import WindowsLDmicroController

READ_ONLY_IDEMPOTENT = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

MUTATING_IDEMPOTENT = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

MUTATING_ACTION = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=False,
)


def create_server(controller: WindowsLDmicroController | None = None) -> MCPServer:
    """Create and configure the LDmicro Virtual Labs MCPServer instance."""
    ctrl = controller or WindowsLDmicroController()

    mcp = MCPServer(
        name="ldmicro-virtuallabs",
        title="LDmicro Virtual Labs MCP",
        version="5.4.1.1",
        description=(
            "MCP server for authoring, validating, compiling, and automating LDmicro 5.4.1.1 "
            "ladder diagrams with NURE Virtual Labs Named Pipes parity."
        ),
        instructions=(
            "Use parse_ld, generate_ld, and validate_ld for .ld authoring on macOS or Windows. "
            "Read ldmicro://stands and ldmicro://format/ld before authoring programs for any "
            "Virtual Labs stand (remember Stamping Machine XS_sens1..5 are active-low!). "
            "Use ldmicro_* tools on Windows to launch, simulate, compile, and capture screenshots."
        ),
    )

    # -------------------------------------------------------------------------
    # MCP Resources
    # -------------------------------------------------------------------------

    @mcp.resource(
        "ldmicro://stands",
        name="virtual_labs_stands",
        title="Virtual Labs Stand I/O Schemas",
        description="Complete I/O variable schemas, Modbus IDs, polarities, and quirks for all 7 Conveyor_Simulator stands.",
        mime_type="application/json",
    )
    def resource_stands() -> str:
        return json.dumps(
            {
                "named_pipes_protocol": NAMED_PIPE_PROTOCOL,
                "stands": VIRTUAL_LABS_STANDS,
            },
            indent=2,
            ensure_ascii=False,
        )

    @mcp.resource(
        "ldmicro://stands/{stand_id}",
        name="virtual_labs_stand_by_id",
        title="Single Virtual Labs Stand Schema",
        description="I/O schema and quirks for a specific stand (traffic_light, conveyor, stamping_machine, discrete_input, plc, dozator, adc).",
        mime_type="application/json",
    )
    def resource_stand_by_id(stand_id: str) -> str:
        key = stand_id.lower().strip()
        if key not in VIRTUAL_LABS_STANDS:
            raise ResourceError(
                f"Unknown stand_id '{stand_id}'. Valid values: {', '.join(sorted(VIRTUAL_LABS_STANDS))}."
            )
        return json.dumps(VIRTUAL_LABS_STANDS[key], indent=2, ensure_ascii=False)

    @mcp.resource(
        "ldmicro://plc206d/pinout",
        name="plc206d_pinout",
        title="NTech PLC206-D / ATmega168 Pinout",
        description="Hardware MCU settings and ATmega168 28-PDIP pin assignments for NTech PLC206-D.",
        mime_type="application/json",
    )
    def resource_plc206d_pinout() -> str:
        return json.dumps(PLC206D_DEFAULTS, indent=2, ensure_ascii=False)

    @mcp.resource(
        "ldmicro://format/ld",
        name="ld_format_guide",
        title="LDmicro .ld Syntax Guide",
        description="Authoritative guide to LDmicro .ld file syntax, variable prefixes, ladder instructions, and PLC206-D defaults.",
        mime_type="text/markdown",
    )
    def resource_ld_format() -> str:
        return LD_FORMAT_GUIDE

    # -------------------------------------------------------------------------
    # .ld Authoring, Parsing & Validation Tools
    # -------------------------------------------------------------------------

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=True)
    def parse_ld(file_path: str | None = None, content: str | None = None) -> dict[str, Any]:
        """Parse an LDmicro .ld file (by path or raw text) into MCU settings, I/O list, symbols, and rungs."""
        if not file_path and content is None:
            raise ToolError("Provide either 'file_path' or 'content'.")
        try:
            prog = parse_ld_file(file_path) if file_path else parse_ld_text(content or "")
        except (ValueError, OSError) as exc:
            raise ToolError(str(exc)) from exc
        result = prog.to_dict()
        if file_path:
            result["file_path"] = str(Path(file_path))
        return result

    @mcp.tool(annotations=MUTATING_IDEMPOTENT, structured_output=True)
    def generate_ld(
        rungs: list[dict[str, Any] | list[Any]],
        output_path: str | None = None,
        micro: str = PLC206D_DEFAULTS["mcu_name"],
        crystal_hz: int = PLC206D_DEFAULTS["crystal_hz"],
        cycle_us: int = PLC206D_DEFAULTS["cycle_time_us"],
        baud_rate: int = PLC206D_DEFAULTS["baud_rate"],
        version: str = "0.1",
        io_pins: dict[str, int] | None = None,
        apply_plc206d_pins: bool = False,
        stand: str | None = None,
    ) -> dict[str, Any]:
        """Generate a valid LDmicro .ld ladder file from structured rungs, auto-populating IO LIST and validating."""
        try:
            ld_text = generate_ld_text(
                rungs,
                micro=micro,
                crystal_hz=crystal_hz,
                cycle_us=cycle_us,
                baud_rate=baud_rate,
                version=version,
                io_pins=io_pins,
                apply_plc206d_pins=apply_plc206d_pins,
            )
            parsed = parse_ld_text(ld_text)
            validation = validate_ld(parsed, stand=stand, check_plc206d_pins=apply_plc206d_pins)

            written_path: str | None = None
            if output_path:
                written = write_ld_file(output_path, ld_text)
                written_path = str(written)
        except (ValueError, OSError) as exc:
            raise ToolError(str(exc)) from exc

        return {
            "written_path": written_path,
            "content": ld_text,
            "validation": validation,
        }

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=True)
    def validate_ld_program(
        file_path: str | None = None,
        content: str | None = None,
        stand: str | None = None,
        check_plc206d_pins: bool = False,
    ) -> dict[str, Any]:
        """Validate an .ld file or raw .ld content for syntax, naming rules, and optional Virtual Labs stand compatibility."""
        if not file_path and content is None:
            raise ToolError("Provide either 'file_path' or 'content'.")
        try:
            prog = parse_ld_file(file_path) if file_path else parse_ld_text(content or "")
            return validate_ld(prog, stand=stand, check_plc206d_pins=check_plc206d_pins)
        except (ValueError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=True)
    def list_stands(stand_id: str | None = None) -> dict[str, Any]:
        """List all 7 Virtual Labs stands (or inspect one stand_id) with exact X*/Y*/A* variables and quirks."""
        if stand_id is not None:
            key = stand_id.lower().strip()
            if key not in VIRTUAL_LABS_STANDS:
                raise ToolError(
                    f"Unknown stand_id '{stand_id}'. Valid values: {', '.join(sorted(VIRTUAL_LABS_STANDS))}."
                )
            return {
                "stand": VIRTUAL_LABS_STANDS[key],
                "named_pipes_protocol": NAMED_PIPE_PROTOCOL,
            }
        return {
            "stand_ids": sorted(VIRTUAL_LABS_STANDS.keys()),
            "stands": VIRTUAL_LABS_STANDS,
            "named_pipes_protocol": NAMED_PIPE_PROTOCOL,
        }

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=True)
    def get_plc206d_pinout() -> dict[str, Any]:
        """Return NTech PLC206-D (ATmega168 28-PDIP) MCU settings, pinout table, and Win32 MNU_* command IDs."""
        return {
            "plc206d": PLC206D_DEFAULTS,
            "win32_menu_commands": {k: {"decimal": v, "hex": f"0x{v:x}"} for k, v in WIN32_MENU_COMMANDS.items()},
        }

    # -------------------------------------------------------------------------
    # Windows ldmicro.exe Automation Tools
    # -------------------------------------------------------------------------

    @mcp.tool(annotations=MUTATING_ACTION, structured_output=True)
    def ldmicro_launch(
        exe_path: str | None = None,
        ld_file: str | None = None,
        wait_s: float = 0.8,
    ) -> dict[str, Any]:
        """Launch ldmicro.exe on Windows, optionally opening a specific .ld file."""
        try:
            return ctrl.launch(exe_path=exe_path, ld_file=ld_file, wait_s=wait_s)
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=True)
    def ldmicro_status(hwnd: int | None = None) -> dict[str, Any]:
        """Inspect running ldmicro.exe Windows GUI instance(s), mode (editor / simulation), and loaded file."""
        try:
            return ctrl.get_status(hwnd=hwnd)
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=MUTATING_ACTION, structured_output=True)
    def ldmicro_simulation_control(
        action: str,
        hwnd: int | None = None,
    ) -> dict[str, Any]:
        """Control LDmicro simulation via Win32 WM_COMMAND: action in {'toggle_mode', 'start', 'stop', 'single_cycle'}."""
        try:
            return ctrl.simulation_control(action=action, hwnd=hwnd)
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=MUTATING_IDEMPOTENT, structured_output=True)
    def ldmicro_compile(
        ld_file: str,
        output_file: str,
        exe_path: str | None = None,
        mode: str = "batch",
        compiler_command: str = "MNU_COMPILE",
        hwnd: int | None = None,
    ) -> dict[str, Any]:
        """Compile an .ld file via headless 'ldmicro.exe /c src.ld dest.ext' (mode='batch') or GUI WM_COMMAND (mode='gui')."""
        try:
            return ctrl.compile_ld(
                ld_file=ld_file,
                output_file=output_file,
                exe_path=exe_path,
                mode=mode,
                compiler_command=compiler_command,
                hwnd=hwnd,
            )
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=MUTATING_IDEMPOTENT, structured_output=True)
    def ldmicro_export_text(
        ld_file: str,
        output_txt: str | None = None,
        exe_path: str | None = None,
        prefer_native_cli: bool = True,
    ) -> dict[str, Any]:
        """Export an ASCII ladder diagram via 'ldmicro.exe /t' on Windows (or Python summary fallback)."""
        try:
            return ctrl.export_text(
                ld_file=ld_file,
                output_txt=output_txt,
                exe_path=exe_path,
                prefer_native_cli=prefer_native_cli,
            )
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(annotations=READ_ONLY_IDEMPOTENT, structured_output=False)
    def ldmicro_screenshot(
        hwnd: int | None = None,
        output_path: str | None = None,
    ) -> list[Any]:
        """Capture a PNG screenshot of the running ldmicro.exe window via Win32 PrintWindow/BitBlt."""
        try:
            res = ctrl.capture_screenshot(hwnd=hwnd, output_path=output_path)
        except (ValueError, RuntimeError, OSError) as exc:
            raise ToolError(str(exc)) from exc
        meta = {
            "hwnd": res["hwnd"],
            "title": res["title"],
            "width": res["width"],
            "height": res["height"],
            "saved_to": res["saved_to"],
        }
        return [
            TextContent(type="text", text=json.dumps(meta)),
            Image(data=res["png_bytes"], format="png").to_image_content(),
        ]

    return mcp


def main() -> None:
    """Entry point for the STDIO MCP server."""
    server = create_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
