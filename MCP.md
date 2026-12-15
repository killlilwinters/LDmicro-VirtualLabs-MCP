# MCP.md — `ldmicro-virtuallabs` MCP Server Reference

The `ldmicro-virtuallabs` MCP server exposes LDmicro `5.4.1.1` `.ld` authoring, validation against all 7 NURE Virtual Labs stands, and Windows `ldmicro.exe` simulation/build automation over **STDIO (JSON-RPC 2.0)**.

---

## 1. Installation & Startup

### Requirements
- Python `>= 3.10`
- Official MCP Python SDK (`mcp >= 2.0.0`)

### Install
```bash
cd mcp-server
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Run (STDIO transport)
```bash
ldmicro-mcp
# or:
python -m ldmicro_mcp.server
```

Optional environment variable on Windows:
- `LDMICRO_EXE_PATH`: Default path to `ldmicro.exe` when `exe_path` is omitted from tool calls.

---

## 2. Client Configuration Examples

### T3 Code / Claude Desktop / Cursor (`mcpServers`)

#### Windows (Full authoring + `ldmicro.exe` GUI/simulation control)
```json
{
  "mcpServers": {
    "ldmicro-virtuallabs": {
      "command": "C:\\path\\to\\LDmicro-VirtualLabs-MCP\\mcp-server\\.venv\\Scripts\\python.exe",
      "args": ["-m", "ldmicro_mcp.server"],
      "env": {
        "LDMICRO_EXE_PATH": "C:\\path\\to\\ldmicro.exe"
      }
    }
  }
}
```

#### macOS / Linux (`.ld` authoring, parsing, validation, and stand resources)
```json
{
  "mcpServers": {
    "ldmicro-virtuallabs": {
      "command": "/path/to/LDmicro-VirtualLabs-MCP/mcp-server/.venv/bin/python",
      "args": ["-m", "ldmicro_mcp.server"]
    }
  }
}
```

---

## 3. MCP Resources

| URI | MIME Type | Description |
|---|---|---|
| `ldmicro://stands` | `application/json` | Named Pipes protocol spec + all 7 Virtual Labs stand schemas (`inputs`, `outputs`, `modbus_id`, `polarity`, `quirks`). |
| `ldmicro://stands/{stand_id}` | `application/json` | Single stand schema. `stand_id` in `{traffic_light, conveyor, stamping_machine, discrete_input, plc, dozator, adc}`. |
| `ldmicro://plc206d/pinout` | `application/json` | NTech PLC206-D hardware defaults (`Atmel AVR ATmega168 28-PDIP`, `16 MHz`, `10 ms` cycle) and `I0..I5` / `Q0..Q5` pin table. |
| `ldmicro://format/ld` | `text/markdown` | Authoritative `.ld` syntax guide (`LDmicro0.1` / `LDmicro0.2`, instructions, variable prefixes, pinout). |

---

## 4. MCP Tools

All JSON tools return `structuredContent` alongside serialized JSON text. Tool safety hints follow the MCP `ToolAnnotations` specification (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`).

### 4.1 `parse_ld`
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `file_path` (`string | null`): Path to `.ld` file on disk.
  - `content` (`string | null`): Raw `.ld` file text (used if `file_path` is omitted).
- **Returns:** `{ version, micro, cycle_us, cycle_timer, cycle_duty, configuration_word, crystal_hz, baud_rate, compiled_file, compiler, pull_ups, var_list, io_list, rungs, rung_count, symbols, parse_errors }`.

### 4.2 `generate_ld`
- **Annotations:** `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `rungs` (`array`, required): List of rungs; each rung is either a list of leaf elements or a `{"type": "SERIES"|"PARALLEL", "elements": [...]}` tree.
    - Supported leaf dicts include:
      - `{"op": "COMMENT", "text": "..."}`
      - `{"op": "CONTACTS", "name": "Xkey_g", "negated": false, "set1": false}`
      - `{"op": "COIL", "name": "Yled_r", "negated": false, "set_only": false, "reset_only": false, "ttrigger": false}`
      - `{"op": "TON"|"TOF"|"RTO"|"TCY"|..., "name": "T1", "delay_us": 1000000}`
      - `{"op": "CTU"|"CTD"|"CTC"|"CTR", "name": "C1", "max": 5, "init": 0, "input_kind": "A"}`
      - `{"op": "RES", "name": "T1"}`
      - `{"op": "EQU"|"NEQ"|"GRT"|"GEQ"|"LES"|"LEQ", "op1": "C1", "op2": "5"}`
      - `{"op": "MOVE", "dest": "a", "src": "0"}`
      - `{"op": "ADD"|"SUB"|"MUL"|"DIV", "dest": "a", "op1": "a", "op2": "1"}`
      - `{"op": "READ_ADC", "name": "ADC_v1", "refs": 0}`
      - `{"op": "OSR"|"OSF"|"OSC"|"MASTER_RELAY"}`
  - `output_path` (`string | null`): Optional file path to write the generated `.ld` file.
  - `micro` (`string`, default `"Atmel AVR ATmega168 28-PDIP"`)
  - `crystal_hz` (`int`, default `16000000`)
  - `cycle_us` (`int`, default `10000`)
  - `baud_rate` (`int`, default `9600`)
  - `version` (`string`, default `"0.1"`)
  - `io_pins` (`dict[string, int] | null`): Explicit pin overrides per I/O symbol.
  - `apply_plc206d_pins` (`bool`, default `false`): Auto-assign NTech PLC206-D `I0..I5` (`28..23`) and `Q0..Q5` (`11..16`).
  - `stand` (`string | null`): Validate generated program against a Virtual Labs stand.
- **Returns:** `{ written_path, content, validation }`.

### 4.3 `validate_ld_program`
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `file_path` (`string | null`)
  - `content` (`string | null`)
  - `stand` (`string | null`): One of `traffic_light`, `conveyor`, `stamping_machine`, `discrete_input`, `plc`, `dozator`, `adc`.
  - `check_plc206d_pins` (`bool`, default `false`)
- **Returns:** `{ valid, errors, warnings, rung_count, symbols, stand_validation }`.

### 4.4 `list_stands`
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:** `stand_id` (`string | null`)
- **Returns:** Stand schema(s) plus `named_pipes_protocol`.

### 4.5 `get_plc206d_pinout`
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:** none
- **Returns:** `{ plc206d, win32_menu_commands }`.

### 4.6 `ldmicro_launch` *(Windows)*
- **Annotations:** `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=false`
- **Parameters:**
  - `exe_path` (`string | null`): Defaults to `LDMICRO_EXE_PATH` or repo/parent `ldmicro.exe`.
  - `ld_file` (`string | null`): `.ld` file passed on command line.
  - `wait_s` (`float`, default `0.8`)
- **Returns:** `{ launched, exe_path, ld_file, pid, windows }`.

### 4.7 `ldmicro_status` *(Windows)*
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:** `hwnd` (`int | null`)
- **Returns:** `{ platform, is_windows, running, windows: [{ hwnd, pid, title, mode, in_simulation_mode, real_time_running, loaded_file }] }`.

### 4.8 `ldmicro_simulation_control` *(Windows)*
- **Annotations:** `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=false`
- **Parameters:**
  - `action` (`string`, required): `"toggle_mode"` (`0x60`), `"start"` (`0x61`, automatically enters simulation mode if in editor), `"stop"` (`0x62`), or `"single_cycle"` (`0x63`).
  - `hwnd` (`int | null`)
- **Returns:** `{ hwnd, action, commands_sent, before, after }`.

### 4.9 `ldmicro_compile` *(Windows)*
- **Annotations:** `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `ld_file` (`string`, required)
  - `output_file` (`string`, required): e.g., `out.hex`, `out.c`, `out.cpp`, `out.pas`, `out.int`, `out.xint`.
  - `exe_path` (`string | null`)
  - `mode` (`string`, default `"batch"`): `"batch"` runs `ldmicro.exe /c <ld_file> <output_file>` (paths must not contain spaces; target selection requires `LDmicro0.2` `COMPILER=...`, otherwise defaults to Intel HEX); `"gui"` posts `compiler_command` via `WM_COMMAND` (note: commands like `MNU_COMPILE_AS` open a modal Save dialog).
  - `compiler_command` (`string`, default `"MNU_COMPILE"`)
  - `hwnd` (`int | null`)
- **Returns:** `{ mode, exe_path, ld_file, output_file, returncode, success, output_exists, stdout, stderr }` (or GUI `posted` payload).

### 4.10 `ldmicro_export_text` *(Windows CLI / Cross-Platform Fallback)*
- **Annotations:** `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `ld_file` (`string`, required)
  - `output_txt` (`string | null`)
  - `exe_path` (`string | null`)
  - `prefer_native_cli` (`bool`, default `true`): Uses `ldmicro.exe /t` on Windows, or Python summary fallback otherwise.
- **Returns:** `{ method, returncode, output_file, text }` (plus `stdout`, `stderr` when `method == "ldmicro_cli"`). Note: `ldmicro.exe /t` paths must not contain spaces.

### 4.11 `ldmicro_screenshot` *(Windows)*
- **Annotations:** `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true`
- **Parameters:**
  - `hwnd` (`int | null`)
  - `output_path` (`string | null`): Optional `.png` file path to save the screenshot.
- **Returns:** Two MCP content items:
  1. `TextContent` JSON metadata (`{ hwnd, title, width, height, saved_to }`)
  2. `ImageContent` (`mimeType: "image/png"`) captured via Win32 `PrintWindow` / `BitBlt` and encoded with pure-Python stdlib PNG (`zlib` + `struct`).
