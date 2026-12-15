# LDmicro for Virtual Labs + MCP Server (v5.4.1.1 Parity Fork)

This repository is a **public parity fork of [LDmicro](https://github.com/LDmicro/LDmicro) exact release `5.4.1.1`** (commit `5b058e05103d85a93c9b91807307b1bd44ee0925`) that reproduces NURE's **LDmicro for Virtual Labs** Named Pipes integration and adds a cross-platform **Model Context Protocol (MCP) server** (`mcp-server/`) for AI-assisted ladder diagram authoring, validation, compilation, and Windows GUI/simulation automation.

---

## Key Capabilities

1. **100% Named Pipes Parity with NURE `LDmicro for Virtual Labs` (`ldmicro.exe`)**
   - Connects as a Windows Named Pipes client during Real-Time / Single-Cycle Simulation (`SimulateOneCycle`) to `Conveyor_Simulator.exe`:
     - **`\\.\pipe\myNamedPipe3`** (write): LDmicro streams `X*` and `Y*` bit states as `%s=%d;` (`300`-byte frame window, `1500`-byte watchdog reconnect, sent every 11th cycle).
     - **`\\.\pipe\myNamedPipe4`** (read): LDmicro reads `X*` digital inputs (`Xkey_g=1;`, `XS_sens1=0;`, etc.), `A*` analog inputs (`AC_R=255;`, `ADC_v1=512;`), and `~;` cycle acknowledgements from `Conveyor_Simulator.exe` on a background Win32 thread.
   - Implemented cleanly in [`ldmicro/iolist.cpp`](ldmicro/iolist.cpp), [`ldmicro/simulate.cpp`](ldmicro/simulate.cpp), [`ldmicro/ldmicro.h`](ldmicro/ldmicro.h), and [`ldmicro/ldmicro.cpp`](ldmicro/ldmicro.cpp).

2. **STDIO MCP Server (`mcp-server/`)**
   - Built on the official Python `mcp` SDK (`MCPServer`, STDIO transport, JSON-RPC 2.0, `ToolAnnotations`, `structuredContent`, and PNG `ImageContent`).
   - **Authoring & Validation (macOS, Linux, Windows):** Parse `.ld` files (`LDmicro0.1` / `LDmicro0.2`), generate `.ld` files with automatic `IO LIST` & NTech PLC206-D pin assignment, and validate against all **7 Virtual Labs stands** (`traffic_light`, `conveyor`, `stamping_machine`, `discrete_input`, `plc`, `dozator`, `adc`).
   - **Windows `ldmicro.exe` Automation:** Launch `ldmicro.exe`, inspect running status, toggle Simulation Mode (`0x60`), start (`0x61`) / stop (`0x62`) / single-step (`0x63`), batch-compile (`/c`), export ASCII ladder text (`/t`), and capture PNG window screenshots.

---

## Repository Structure

```text
LDmicro-VirtualLabs-MCP/
├── ldmicro/                 # LDmicro 5.4.1.1 C++ source + Named Pipes IPC parity patch
│   ├── iolist.cpp           # SyncNamedPipes(), CloseNamedPipes(), ReadFromPipeThread()
│   ├── simulate.cpp         # Calls SyncNamedPipes() at end of SimulateOneCycle()
│   ├── ldmicro.h            # Win32 MNU_* IDs + Named Pipes declarations
│   └── ldmicro.cpp          # Clean pipe teardown on WinMain exit
├── mcp-server/              # Python STDIO MCP server + pytest suite
│   ├── pyproject.toml
│   ├── src/ldmicro_mcp/
│   │   ├── schemas.py       # 7 Virtual Labs stand schemas, PLC206-D pinout, MNU_* IDs
│   │   ├── ld_format.py     # .ld parser, generator, validator, ASCII summary renderer
│   │   ├── win32_bridge.py  # Win32 WM_COMMAND, CLI /c /t, PrintWindow->PNG encoder
│   │   └── server.py        # MCPServer tools & resources
│   └── tests/               # Unit tests (runnable on macOS/Linux/Windows)
├── AGENTS.md                # AI agent guide (schemas, quirks, conventions)
├── MCP.md                   # Complete MCP tools, resources & client config reference
└── README.md                # This file
```

---

## Building LDmicro on Windows

This fork preserves LDmicro `5.4.1.1`'s original CMake and MSVC build files.

### Prerequisites (Windows)
- Visual Studio 2019 / 2022 (MSVC C++14+) or MSYS2 MinGW-w64
- CMake `>= 3.11`
- Strawberry Perl / Perl in `PATH` (required by `ldmicro/CMakeLists.txt` for language table generation)

### CMake + Visual Studio Build
```powershell
cd ldmicro
mkdir build
cd build
cmake -G "Visual Studio 17 2022" -A Win32 ..
cmake --build . --config Release
```
*(If Perl is installed via Git for Windows or Strawberry Perl and CMake does not auto-detect it, pass `-DPERL_EXECUTABLE="C:/Strawberry/perl/bin/perl.exe"`.)*

The compiled binary will be output to `ldmicro/build/bin/Release/ldmicro.exe`.

### Legacy `nmake` / `make.bat` Build
From a **x86 Native Tools Command Prompt for VS**:
```bat
cd ldmicro
make.bat
```

---

## Quick Start: MCP Server

Requires **Python >= 3.10**.

```bash
cd mcp-server
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -v
```

Run the STDIO MCP server:
```bash
ldmicro-mcp
# or: python -m ldmicro_mcp.server
```

### Connect an MCP Client (Windows Example)
Add to your MCP client config (T3 Code, Claude Desktop, Cursor, etc.):
```json
{
  "mcpServers": {
    "ldmicro": {
      "command": "C:/PATH/TO/LDmicro-VirtualLabs-MCP/mcp-server/.venv/Scripts/python.exe",
      "args": ["-m", "ldmicro_mcp.server"],
      "env": {
        "LDMICRO_EXE_PATH": "C:/PATH/TO/LDmicro-VirtualLabs-MCP/ldmicro/build/bin/Release/ldmicro.exe"
      }
    }
  }
}
```

### End-to-End Startup Order (with `Conveyor-Simulator-MCP`)
1. Launch `Conveyor_Simulator.exe` first (starts the loopback bridge on `http://127.0.0.1:18741/`).
2. Via `conveyor-simulator` MCP: call `select_stand(...)` and `set_connection(action="connect", protocol="NamedPipes")` (creates `\\.\pipe\myNamedPipe3` and `\\.\pipe\myNamedPipe4`).
3. Via `ldmicro` MCP: author/validate your `.ld` file (`generate_ld` / `validate_ld_program`), launch `ldmicro_launch(ld_file=...)`, and call `ldmicro_simulation_control(action="start")`.
4. Before closing `Conveyor_Simulator.exe`, always stop simulation in LDmicro (`ldmicro_simulation_control(action="stop")` or `"toggle_mode"`).

See [MCP.md](MCP.md) for all tools, resources, and client configuration details, and [AGENTS.md](AGENTS.md) for AI agent rules and stand quirks.

---

## Upstream LDmicro Attribution

- Original LDmicro by Jonathan Westhues & contributors: [LDmicro/LDmicro](https://github.com/LDmicro/LDmicro)
- Official LDmicro Home Page: <http://cq.cx/ladder.pl>
- Official Manual: [ldmicro/manual.txt](ldmicro/manual.txt)
- Licensed under the GNU General Public License v3.0 (see [LICENSE.txt](LICENSE.txt)).
