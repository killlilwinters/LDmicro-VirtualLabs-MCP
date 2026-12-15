# AGENTS.md — Guide for AI Agents Working on `LDmicro-VirtualLabs-MCP`

This file gives AI coding agents everything needed to author valid LDmicro `.ld` programs for NURE Virtual Labs, work on the C++ Named Pipes parity fork, and operate the `ldmicro-virtuallabs` MCP server without trial-and-error.

---

## 1. Repository Architecture

- **Base version:** Upstream `LDmicro/LDmicro` exact tag `5.4.1.1` (`5b058e05103d85a93c9b91807307b1bd44ee0925`). Do **not** rewrite or remove the `5.4.1.1` tag.
- **C++ Named Pipes parity (`ldmicro/`):**
  - `ldmicro/iolist.cpp`: `SyncNamedPipes()`, `CloseNamedPipes()`, `WriteToNamedPipe()`, `ReadFromPipeThread()`, `ProcessPipeToken()`.
  - `ldmicro/simulate.cpp`: `SetSimulationBit()`, `GetSimulationBit()`, and `SyncNamedPipes()` invoked at the end of `SimulateOneCycle()`.
  - `ldmicro/ldmicro.h`: Declarations for pipe bridge + `SetSimulationBit`/`GetSimulationBit`.
  - `ldmicro/ldmicro.cpp`: `CloseNamedPipes()` called on clean `WinMain` exit.
- **MCP Server (`mcp-server/`):**
  - `src/ldmicro_mcp/schemas.py`: Canonical source of truth for all 7 stands, NTech PLC206-D pinout, Named Pipes protocol constants, and Win32 `MNU_*` IDs.
  - `src/ldmicro_mcp/ld_format.py`: `.ld` parser, generator, validator, and ASCII summary renderer.
  - `src/ldmicro_mcp/win32_bridge.py`: Windows `ctypes` `WM_COMMAND` + `PrintWindow`/PNG screenshot + `/c` & `/t` CLI wrapper.
  - `src/ldmicro_mcp/server.py`: `MCPServer("ldmicro-virtuallabs")` registering 11 tools and 4 resources.

---

## 2. Named Pipes IPC Parity Specification

Matching `Conveyor_Simulator_decompiled/Conveyor_Simulator/NamedPipeServer.cs` and `Form1.cs`:

- **Outbound pipe (LDmicro -> Simulator):** `\\.\pipe\myNamedPipe3` (`GENERIC_WRITE | FILE_FLAG_OVERLAPPED`)
  - Every **11th** `SimulateOneCycle()` call (`g_pipeSkipCounter` starts at `10`, decrements to `0`, resets to `10`), LDmicro iterates `Prog.io.assignment[0..count-1]`.
  - For every variable whose name begins with `'X'` or `'Y'`, LDmicro sends `"<name>=<0|1>;"`.
  - Total unacknowledged bytes are tracked (`g_pipeBytesSent`): writes are gated under `300` bytes; if unacknowledged bytes reach `1500` without `~;`, handles are closed and reopened on the next cycle.
- **Inbound pipe (Simulator -> LDmicro):** `\\.\pipe\myNamedPipe4` (`GENERIC_READ | FILE_FLAG_OVERLAPPED`)
  - `ReadFromPipeThread` reads up to 299 bytes per read and splits tokens on `';'`:
    - `X<name>=<0|1>` -> `SetSimulationBit(name, val != 0)`
    - `A<name>=<int>` -> `SetSimulationVariable(name, val)` and `SetAdcShadow(name, val)`
    - `~` -> resets `g_pipeBytesSent = 0`
    - `Reset` -> ignored while keeping pipe open (sent by `Conveyor_Simulator.exe` `timer1_Tick` when LDmicro pauses); broken pipe triggers clean reconnect.

---

## 3. Exact Win32 `WM_COMMAND` IDs (`ldmicro/ldmicro.h`)

| Constant | Hex | Decimal | Behavior |
|---|---:|---:|---|
| `MNU_SIMULATION_MODE` | `0x60` | 96 | Toggle Editor <-> Simulation Mode |
| `MNU_START_SIMULATION` | `0x61` | 97 | Start Real-Time Simulation |
| `MNU_STOP_SIMULATION` | `0x62` | 98 | Halt Real-Time Simulation |
| `MNU_SINGLE_CYCLE` | `0x63` | 99 | Execute single PLC cycle |
| `MNU_COMPILE` | `0x7000` | 28672 | Compile (default target) |
| `MNU_COMPILE_AS` | `0x7010` | 28688 | Compile As dialog |
| `MNU_COMPILE_ANSIC` | `0x7100` | 28928 | Compile ANSI C |
| `MNU_COMPILE_AVRGCC` | `0x7210` | 29200 | Compile AVR-GCC |
| `MNU_COMPILE_ARDUINO` | `0x7400` | 29696 | Compile Arduino Sketch |
| `MNU_COMPILE_IHEX` | `0x7500` | 29952 | Compile Intel HEX |
| `MNU_COMPILE_INT` | `0x7800` | 30720 | Compile Interpreted Bytecode |
| `MNU_COMPILE_XINT` | `0x7810` | 30736 | Compile Extended Bytecode |

Window title states parsed from `UpdateMainWindowTitleBar()` (`ldmicro/maincontrols.cpp`):
- `LDmicro - Program Editor - <file>`
- `LDmicro - Simulation (Stopped) - <file>`
- `LDmicro - Simulation (Running) - <file>`

---

## 4. `.ld` Authoring Conventions & Gotchas

1. **Target Hardware (NTech PLC206-D):**
   - `MICRO=Atmel AVR ATmega168 28-PDIP`
   - `CRYSTAL=16000000 Hz`
   - `CYCLE=10000 us at Timer1, YPlcCycleDuty:0, ConfigurationWord(s):0x0`
   - Inputs: `I0=PC5 (pin 28)`, `I1=PC4 (pin 27)`, `I2=PC3 (pin 26)`, `I3=PC2 (pin 25)`, `I4=PC1 (pin 24)`, `I5=PC0 (pin 23)`
   - Outputs: `Q0=PD5 (pin 11)`, `Q1=PD6 (pin 12)`, `Q2=PD7 (pin 13)`, `Q3=PB0 (pin 14)`, `Q4=PB1 (pin 15)`, `Q5=PB2 (pin 16)`
2. **Variable Naming:**
   - Prefix determines type/direction: `X` (digital input), `Y` (digital output), `R` (internal relay), `T` (timer), `C` (counter), `A` (analog/ADC integer).
   - **Never** use hyphens (`-`) in variable names; LDmicro rejects `-` (use `_`).
3. **Critical Stand Quirks (verified against `Conveyor_Simulator` `Form1.cs`):**
   - **Stamping Machine (`Stamp`):** All 5 optical sensors (`XS_sens1`..`XS_sens5`) are **ACTIVE-LOW** (`0` = triggered/blocked, `1` = clear). Always use negated contacts (`CONTACTS XS_sensX 1 0`) to detect arrival/presence! Never set `YS_Tlg_L=1` and `YS_Tlg_R=1` simultaneously, and always stop the carriage on `XS_sens1` (left) / `XS_sens5` (right) to avoid out-of-bounds crash.
   - **Conveyor (`Conveyor`):** Sensors are `XC_sens1` and `XC_sens2` (NOT `XC_sns1`), motor is `YC_Moto` (NOT `YC_Motor`), buttons are `XC_key1`, `XC_key2`, `XC_key3` (note the lab manual has a typo `XS_key2`/`XS_key3`, whereas `Conveyor_Simulator.exe` uses `XC_key2`/`XC_key3`!). Color ADC inputs are `AC_R`, `AC_G`, `AC_B`.
   - **Traffic Light (`TraficLight`):** Note simulator's internal spelling `TraficLight`; variables are `Xkey_g`, `Xkey_r`, `Yled_r`, `Yled_y`, `Yled_g`.
   - **Dozator (`Dozator`):** Sensors use `XSP_sns1..3`, buttons `XSP_key1..3`, valves `YSPK_1..3`, LEDs `YS_R`, `YS_Y`, `YS_G`.
   - **Discrete Input (`DiscreteInput`):** Buttons `XD_key1..4`, switches `XD_SW1..8`, LEDs `Yled_1..8` and `Yled_A..D`.
   - **PLC (`PLC`):** Inputs `XDI_0..7`, outputs `YDO_0..5`.
   - **ADC (`ADC`):** Analog input `ADC_v1` (prefix `A`, not `X`), 7-segment `YLED_a..g`, `YLED_dp`, digits `YLED_1..4`, level bar `YL_1..5`.

---

## 5. Development & Verification Commands

Run all MCP server tests (macOS, Linux, or Windows):
```bash
cd mcp-server
.venv/bin/pytest -v
```

Always validate generated `.ld` files with `validate_ld_program(..., stand="<stand_id>")` before handing them to a student or running them in `ldmicro.exe`.
