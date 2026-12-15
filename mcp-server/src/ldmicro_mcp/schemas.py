"""Virtual Labs stand schemas, NTech PLC206-D pinout, Win32 menu IDs, and .ld format reference."""

from __future__ import annotations

from typing import Any

# Exact Win32 WM_COMMAND IDs from ldmicro/ldmicro.h (LDmicro 5.4.1.1)
WIN32_MENU_COMMANDS: dict[str, int] = {
    "MNU_NEW": 0x01,
    "MNU_OPEN": 0x02,
    "MNU_SAVE": 0x03,
    "MNU_SAVE_01": 0x0301,
    "MNU_SAVE_02": 0x0302,
    "MNU_SAVE_AS": 0x04,
    "MNU_EXPORT": 0x05,
    "MNU_EXIT": 0x06,
    "MNU_MCU_SETTINGS": 0x50,
    "MNU_PULL_UP_RESISTORS": 0x51,
    "MNU_SIMULATION_MODE": 0x60,
    "MNU_START_SIMULATION": 0x61,
    "MNU_STOP_SIMULATION": 0x62,
    "MNU_SINGLE_CYCLE": 0x63,
    "MNU_COMPILE": 0x7000,
    "MNU_COMPILE_AS": 0x7010,
    "MNU_COMPILE_ANSIC": 0x7100,
    "MNU_COMPILE_HI_TECH_C": 0x7110,
    "MNU_COMPILE_CCS_PIC_C": 0x7130,
    "MNU_COMPILE_GNUC": 0x7200,
    "MNU_COMPILE_AVRGCC": 0x7210,
    "MNU_COMPILE_CODEVISIONAVR": 0x7220,
    "MNU_COMPILE_IMAGECRAFT": 0x7230,
    "MNU_COMPILE_IAR": 0x7240,
    "MNU_COMPILE_ARMGCC": 0x7300,
    "MNU_COMPILE_ARDUINO": 0x7400,
    "MNU_COMPILE_IHEX": 0x7500,
    "MNU_COMPILE_ASM": 0x7600,
    "MNU_COMPILE_PASCAL": 0x7700,
    "MNU_COMPILE_INT": 0x7800,
    "MNU_COMPILE_XINT": 0x7810,
}

# Named Pipes IPC protocol constants (NURE LDmicro 5.4.1.1 <-> Conveyor_Simulator.exe)
NAMED_PIPE_PROTOCOL: dict[str, Any] = {
    "pipe_out": r"\\.\pipe\myNamedPipe3",  # LDmicro writes X*/Y* state ("name=0;" / "name=1;")
    "pipe_in": r"\\.\pipe\myNamedPipe4",   # LDmicro reads X*/A* updates and "~;" / "Reset;"
    "buffer_size_bytes": 300,
    "watchdog_reset_bytes": 1500,
    "cycle_skip_interval": 11,  # Sends every 11th SimulateOneCycle() call
    "encoding": "ascii",
    "message_format": "<name>=<value>;",
    "ack_token": "~;",
    "reconnect_token": "Reset;",
}

# NTech PLC206-D (ATmega168 28-PDIP / ATmega328) hardware configuration & pinout
# Verified against NURE Labs Guide Table 1.1 / Table 2.1 and ldmicro/mcutable.h (AvrAtmega8IoPinInfo).
PLC206D_DEFAULTS: dict[str, Any] = {
    "mcu_name": "Atmel AVR ATmega168 28-PDIP",
    "crystal_hz": 16000000,
    "cycle_time_us": 10000,
    "baud_rate": 9600,
    "inputs": [
        {"channel": "I0", "port": "PC5", "ld_pin": 28, "adc_channel": 5, "notes": "Opto-isolated digital input 0"},
        {"channel": "I1", "port": "PC4", "ld_pin": 27, "adc_channel": 4, "notes": "Opto-isolated digital input 1"},
        {"channel": "I2", "port": "PC3", "ld_pin": 26, "adc_channel": 3, "notes": "Opto-isolated digital input 2"},
        {"channel": "I3", "port": "PC2", "ld_pin": 25, "adc_channel": 2, "notes": "Opto-isolated digital input 3"},
        {"channel": "I4", "port": "PC1", "ld_pin": 24, "adc_channel": 1, "notes": "Opto-isolated digital input 4"},
        {"channel": "I5", "port": "PC0", "ld_pin": 23, "adc_channel": 0, "notes": "Opto-isolated digital input 5"},
    ],
    "outputs": [
        {"channel": "Q0", "port": "PD5", "ld_pin": 11, "notes": "Transistor output 0 (D0)"},
        {"channel": "Q1", "port": "PD6", "ld_pin": 12, "notes": "Transistor output 1 (D1)"},
        {"channel": "Q2", "port": "PD7", "ld_pin": 13, "notes": "Transistor output 2 (D2)"},
        {"channel": "Q3", "port": "PB0", "ld_pin": 14, "notes": "Transistor output 3 (D3)"},
        {"channel": "Q4", "port": "PB1", "ld_pin": 15, "notes": "Transistor output 4 (D4)"},
        {"channel": "Q5", "port": "PB2", "ld_pin": 16, "notes": "Transistor output 5 (D5)"},
    ],
}

# All 7 Virtual Labs stands verified against Conveyor_Simulator_decompiled/Conveyor_Simulator/Form1.cs
VIRTUAL_LABS_STANDS: dict[str, dict[str, Any]] = {
    "traffic_light": {
        "id": "traffic_light",
        "simulator_diagram": "TraficLight",
        "combo_index": 0,
        "display_name": "Traffic Light / Signal Column (Світлова колона)",
        "lab_number": 2,
        "inputs": [
            {
                "name": "Xkey_g",
                "project_name": "Key_Green",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 1,
                "description": "Green momentary push button (1 while pressed, 0 released)",
            },
            {
                "name": "Xkey_r",
                "project_name": "Key_Red",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 2,
                "description": "Red momentary push button (1 while pressed, 0 released)",
            },
        ],
        "outputs": [
            {
                "name": "Yled_r",
                "project_name": "Red",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 1,
                "description": "Red lamp on signal column",
            },
            {
                "name": "Yled_y",
                "project_name": "Yellow",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 2,
                "description": "Yellow lamp on signal column",
            },
            {
                "name": "Yled_g",
                "project_name": "Green",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 3,
                "description": "Green lamp on signal column",
            },
        ],
        "quirks": [
            "Note the spelling 'TraficLight' in Conveyor_Simulator.exe internal typeDiagram.",
            "In Conveyor_Simulator UI, user can override variable names via Setup, but defaults are Xkey_g, Xkey_r, Yled_r, Yled_y, Yled_g.",
        ],
    },
    "conveyor": {
        "id": "conveyor",
        "simulator_diagram": "Conveyor",
        "combo_index": 1,
        "display_name": "Conveyor Line (Промисловий конвеєр)",
        "lab_number": 4,
        "inputs": [
            {
                "name": "XC_key1",
                "project_name": "C_Key1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 101,
                "description": "Green momentary button 1 (Start)",
            },
            {
                "name": "XC_key2",
                "project_name": "C_Key2",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 102,
                "description": "Red momentary button 2 (Stop / Diverter 1 in Demo)",
            },
            {
                "name": "XC_key3",
                "project_name": "C_Key3",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 103,
                "description": "Red momentary button 3 (Diverter 2 in Demo)",
            },
            {
                "name": "XC_sens1",
                "project_name": "C_Sensor1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 104,
                "description": "Optical/color station sensor 1 (x=270): 1 when part passes, 0 when clear",
            },
            {
                "name": "XC_sens2",
                "project_name": "C_Sensor2",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 105,
                "description": "Endzone optical sensor 2 (x=660): 1 when part passes, 0 when clear",
            },
            {
                "name": "XC_MSt1",
                "project_name": "C_MaxStor1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 106,
                "description": "Storage bin 1 full indicator (1 when bin 1 reaches maxInSeparate_1)",
            },
            {
                "name": "XC_MSt2",
                "project_name": "C_MaxStor2",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 107,
                "description": "Storage bin 2 full indicator (1 when bin 2 reaches maxInSeparate_2)",
            },
            {
                "name": "AC_R",
                "project_name": "C_ADC_R",
                "type": "int",
                "polarity": "analog",
                "modbus_id": 108,
                "description": "Color sensor Red channel (0-255 while part is under XC_sens1)",
            },
            {
                "name": "AC_G",
                "project_name": "C_ADC_G",
                "type": "int",
                "polarity": "analog",
                "modbus_id": 109,
                "description": "Color sensor Green channel (0-255 while part is under XC_sens1)",
            },
            {
                "name": "AC_B",
                "project_name": "C_ADC_B",
                "type": "int",
                "polarity": "analog",
                "modbus_id": 110,
                "description": "Color sensor Blue channel (0-255 while part is under XC_sens1)",
            },
        ],
        "outputs": [
            {
                "name": "YC_Moto",
                "project_name": "C_Motor",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 101,
                "description": "Conveyor belt motor (1=running, 0=stopped)",
            },
            {
                "name": "YC_Sp1",
                "project_name": "C_Separator1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 102,
                "description": "Diverter gate 1 (1=divert into storage bin 11, 0=pass straight)",
            },
            {
                "name": "YC_Sp2",
                "project_name": "C_Separator2",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 103,
                "description": "Diverter gate 2 (1=divert into storage bin 9, 0=pass straight)",
            },
            {
                "name": "YC_Stor1",
                "project_name": "C_Storage1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 104,
                "description": "Part feeder piston (1 triggers feed in Single magazine mode)",
            },
            {
                "name": "YC_R",
                "project_name": "C_Red",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 105,
                "description": "Status LED Red",
            },
            {
                "name": "YC_Y",
                "project_name": "C_Yellow",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 106,
                "description": "Status LED Yellow",
            },
            {
                "name": "YC_G",
                "project_name": "C_Green",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 107,
                "description": "Status LED Green",
            },
        ],
        "quirks": [
            "Sensor variable names are XC_sens1 and XC_sens2 (NOT XC_sns1/2).",
            "Motor variable is YC_Moto (not YC_Motor).",
            "Notice the button naming discrepancy in Labs Guide vs simulator: XC_key1, XS_key2/XS_key3 in guide text vs actual XC_key1, XC_key2, XC_key3 in Conveyor_Simulator.exe Form1.cs!",
            "XC_sens1 and XC_sens2 are active-high (1 when part overlaps sensor).",
            "Overflowing bin 1 or bin 2 halts conveyor with AlertForm modal.",
        ],
    },
    "stamping_machine": {
        "id": "stamping_machine",
        "simulator_diagram": "Stamp",
        "combo_index": 2,
        "display_name": "Stamping Machine (Штампувальний автомат)",
        "lab_number": 3,
        "inputs": [
            {
                "name": "XS_key1",
                "project_name": "S_Key1",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 201,
                "description": "User momentary button 1 (NO, 1 while pressed)",
            },
            {
                "name": "XS_key2",
                "project_name": "S_Key2",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 202,
                "description": "User momentary button 2 (NO, 1 while pressed)",
            },
            {
                "name": "XS_key3",
                "project_name": "S_Key3",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 203,
                "description": "User momentary button 3 (NO, 1 while pressed)",
            },
            {
                "name": "XS_key4",
                "project_name": "S_Key4",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 204,
                "description": "User momentary button 4 (NO, 1 while pressed)",
            },
            {
                "name": "XS_sens1",
                "project_name": "S_Sensor1",
                "type": "bit",
                "polarity": "active_low",
                "modbus_id": 205,
                "description": "Left limit sensor (0 = carriage present/triggered, 1 = clear)",
            },
            {
                "name": "XS_sens2",
                "project_name": "S_Sensor2",
                "type": "bit",
                "polarity": "active_low",
                "modbus_id": 206,
                "description": "Loading zone part sensor (0 = part present, 1 = clear/no part)",
            },
            {
                "name": "XS_sens3",
                "project_name": "S_Sensor3",
                "type": "bit",
                "polarity": "active_low",
                "modbus_id": 207,
                "description": "Middle zone part sensor (0 = part present, 1 = clear/no part)",
            },
            {
                "name": "XS_sens4",
                "project_name": "S_Sensor4",
                "type": "bit",
                "polarity": "active_low",
                "modbus_id": 208,
                "description": "Stamping zone part sensor (0 = part present, 1 = clear/no part)",
            },
            {
                "name": "XS_sens5",
                "project_name": "S_Sensor5",
                "type": "bit",
                "polarity": "active_low",
                "modbus_id": 209,
                "description": "Right limit sensor (0 = carriage present/triggered, 1 = clear)",
            },
        ],
        "outputs": [
            {
                "name": "YS_Stamp",
                "project_name": "S_Stamp",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 201,
                "description": "Stamp press trigger (1 initiates stamp cycle)",
            },
            {
                "name": "YS_Tlg_L",
                "project_name": "S_TelegkaLeft",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 202,
                "description": "Carriage motor move left (must NOT be 1 simultaneously with YS_Tlg_R)",
            },
            {
                "name": "YS_Tlg_R",
                "project_name": "S_TelegkaRight",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 203,
                "description": "Carriage motor move right (must NOT be 1 simultaneously with YS_Tlg_L)",
            },
            {
                "name": "YS_R",
                "project_name": "S_Red",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 204,
                "description": "Status LED Red",
            },
            {
                "name": "YS_Y",
                "project_name": "S_Yellow",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 205,
                "description": "Status LED Yellow",
            },
            {
                "name": "YS_G",
                "project_name": "S_Green",
                "type": "bit",
                "polarity": "active_high",
                "modbus_id": 206,
                "description": "Status LED Green",
            },
        ],
        "quirks": [
            "CRITICAL: All 5 sensors (XS_sens1..XS_sens5) are ACTIVE-LOW (closed light beam): 0 when triggered/blocked (Red in UI), 1 when clear (Lime in UI)! Use negated contacts (CONTACTS XS_sensX 1 0) to detect trigger.",
            "Carriage has NO physical end stops: failing to stop YS_Tlg_L at XS_sens1 or YS_Tlg_R at XS_sens5 causes an out-of-bounds crash until Reset.",
            "Setting both YS_Tlg_L=1 and YS_Tlg_R=1 simultaneously is undefined and pauses carriage motion.",
        ],
    },
    "discrete_input": {
        "id": "discrete_input",
        "simulator_diagram": "DiscreteInput",
        "combo_index": 3,
        "display_name": "Discrete Input / LED Matrix Stand (Модуль дискретних сигналів)",
        "lab_number": None,
        "inputs": [
            {"name": f"XD_key{i}", "project_name": f"D_Key{i}", "type": "bit", "polarity": "active_high", "modbus_id": 300 + i, "description": f"Momentary button {i}"}
            for i in range(1, 5)
        ] + [
            {"name": f"XD_SW{i}", "project_name": f"D_SW{i}", "type": "bit", "polarity": "active_high", "modbus_id": 304 + i, "description": f"Toggle switch {i}"}
            for i in range(1, 9)
        ],
        "outputs": [
            {"name": f"Yled_{i}", "project_name": f"D_Yled{i}", "type": "bit", "polarity": "active_high", "modbus_id": 300 + i, "description": f"Discrete LED {i}"}
            for i in range(1, 9)
        ] + [
            {"name": f"Yled_{ch}", "project_name": f"D_Yled_{ch}", "type": "bit", "polarity": "active_high", "modbus_id": 309 + idx, "description": f"Indicator LED {ch}"}
            for idx, ch in enumerate(["A", "B", "C", "D"])
        ],
        "quirks": [
            "Note lowercase 'Yled_1..8' vs uppercase 'Yled_A..D'.",
        ],
    },
    "plc": {
        "id": "plc",
        "simulator_diagram": "PLC",
        "combo_index": 4,
        "display_name": "NTech PLC206-D + EDS-8 Virtual Bench",
        "lab_number": 1,
        "inputs": [
            {"name": f"XDI_{i}", "project_name": f"DI_{i}", "type": "bit", "polarity": "active_high", "modbus_id": 401 + i, "description": f"PLC digital input DI_{i} (EDS-8 switch)"}
            for i in range(8)
        ],
        "outputs": [
            {"name": f"YDO_{i}", "project_name": f"DO_{i}", "type": "bit", "polarity": "active_high", "modbus_id": 401 + i, "description": f"PLC digital output DO_{i}"}
            for i in range(6)
        ],
        "quirks": [
            "Virtual bench exposes 8 inputs (XDI_0..7) and 6 outputs (YDO_0..5), whereas physical NTech PLC206-D has 6 inputs (I0..I5) and 6 outputs (Q0..Q5).",
        ],
    },
    "dozator": {
        "id": "dozator",
        "simulator_diagram": "Dozator",
        "combo_index": 5,
        "display_name": "Liquid Dispenser / Dozator (Дозатор рідини)",
        "lab_number": None,
        "inputs": [
            {"name": f"XSP_key{i}", "project_name": f"SP_key{i}", "type": "bit", "polarity": "active_high", "modbus_id": 500 + i, "description": f"Dispenser push button {i}"}
            for i in range(1, 4)
        ] + [
            {"name": f"XSP_sns{i}", "project_name": f"SP_Sensor{i}", "type": "bit", "polarity": "active_high", "modbus_id": 503 + i, "description": f"Liquid level sensor {i} (1 when liquid >= level {i})"}
            for i in range(1, 4)
        ],
        "outputs": [
            {"name": f"YSPK_{i}", "project_name": f"SPK_{i}", "type": "bit", "polarity": "active_high", "modbus_id": 500 + i, "description": f"Valve {i} (1=open, 0=closed)"}
            for i in range(1, 4)
        ] + [
            {"name": "YS_R", "project_name": "S_Red", "type": "bit", "polarity": "active_high", "modbus_id": 504, "description": "Status LED Red"},
            {"name": "YS_Y", "project_name": "S_Yellow", "type": "bit", "polarity": "active_high", "modbus_id": 505, "description": "Status LED Yellow"},
            {"name": "YS_G", "project_name": "S_Green", "type": "bit", "polarity": "active_high", "modbus_id": 506, "description": "Status LED Green"},
        ],
        "quirks": [
            "Sensor names use 'XSP_sns1..3' (not 'sens').",
            "Exceeding max_SP_Liquid_Level triggers 'Maximum fluid level exceeded!' modal.",
        ],
    },
    "adc": {
        "id": "adc",
        "simulator_diagram": "ADC",
        "combo_index": 6,
        "display_name": "ADC + 7-Segment Multiplexed Display Bench",
        "lab_number": None,
        "inputs": [
            {"name": "ADC_v1", "project_name": "ADC_v1", "type": "int", "polarity": "analog", "modbus_id": 601, "description": "Analog input value (0..255 / 0..1023 / 0..4095)"},
        ],
        "outputs": [
            {"name": f"YLED_{seg}", "project_name": f"LED_{seg}", "type": "bit", "polarity": "active_high", "modbus_id": idx, "description": f"7-segment segment '{seg}'"}
            for idx, seg in enumerate(["a", "b", "c", "d", "e", "f", "g", "dp"])
        ] + [
            {"name": f"YLED_{d}", "project_name": f"LED_{d}", "type": "bit", "polarity": "active_high", "modbus_id": d - 1, "description": f"7-segment digit {d} enable"}
            for d in range(1, 5)
        ] + [
            {"name": f"YL_{lvl}", "project_name": f"Level_{lvl}", "type": "bit", "polarity": "active_high", "modbus_id": lvl - 1, "description": f"Bar graph level LED {lvl}"}
            for lvl in range(1, 6)
        ],
        "quirks": [
            "ADC_v1 starts with 'A' (analog integer), NOT 'X'.",
            "7-segment common-cathode vs common-anode polarity is selectable in Conveyor_Simulator UI.",
        ],
    },
}

LD_FORMAT_GUIDE = """# LDmicro `.ld` File Format Reference (v5.4.1.1 / Virtual Labs)

## 1. File Header & Sections
An `.ld` file is plain ASCII text with the following structure:
```text
LDmicro0.1
MICRO=Atmel AVR ATmega168 28-PDIP
CYCLE=10000 us at Timer1, YPlcCycleDuty:0, ConfigurationWord(s):0x0
CRYSTAL=16000000 Hz
BAUD=9600 Hz, RATE=100000 Hz, SPEED=100000 Hz

IO LIST
    Xkey_g at 28 0 0
    Yled_r at 11 0 0
END

PROGRAM
RUNG
    CONTACTS Xkey_g 0 0
    COIL Yled_r 0 0 0 0
END
```
Note: `LDmicro0.2` adds optional `PULL-UP LIST` / `VAR LIST` sections and numbers rungs (`RUNG 1`). Both `LDmicro0.1` and `LDmicro0.2` are supported by LDmicro 5.4.1.1.

## 2. Variable Naming Rules (CRITICAL)
- `X...` : External digital input (e.g., `Xkey_g`, `XS_sens1`, `XC_sens2`, `XDI_0`)
- `Y...` : External digital output coil (e.g., `Yled_r`, `YS_Tlg_R`, `YC_Moto`)
- `R...` : Internal bit relay / state latch (e.g., `Rstep1`, `Rrunning`)
- `T...` : Timer variable (`TON`, `TOF`, `RTO`, `TCY`, etc.)
- `C...` : Counter variable (`CTU`, `CTD`, `CTC`, `CTR`)
- `A...` : Analog / ADC integer variable (e.g., `ADC_v1`, `AC_R`, `AC_G`, `AC_B`)
- Any other identifier (e.g. `step`, `blink_cnt`): general 16-bit signed integer variable
- NEVER use `-` in variable names (use `_` instead).

## 3. Core Ladder Instructions
- `CONTACTS <name> <negated:0|1> [set1:0|1]`
  - `negated=0`: Normally Open (NO) contact (`--[ ]--`, closes when var == 1)
  - `negated=1`: Normally Closed (NC) contact (`--[/]--`, closes when var == 0; REQUIRED for active-low `XS_sens1..5`!)
- `COIL <name> <negated:0|1> <setOnly:0|1> <resetOnly:0|1> [ttrigger:0|1]`
  - Normal coil: `COIL Yled_r 0 0 0 0`
  - Set (latch) coil `(S)`: `COIL Rrun 0 1 0 0`
  - Reset (unlatch) coil `(R)`: `COIL Rrun 0 0 1 0`
  - Toggle (T-flip-flop) coil `(T)`: `COIL Rtog 0 0 0 1`
- Timers (`delay_us` in microseconds, e.g., `1000000` = 1s, `500000` = 0.5s):
  - `TON <Tname> <delay_us> 0` : On-delay timer
  - `TOF <Tname> <delay_us> 0` : Off-delay timer
  - `RTO <Tname> <delay_us> 0` : Retentive on-delay timer (reset with `RES <Tname>`)
  - `TCY <Tname> <delay_us> 0` : Cyclic pulse timer
- Counters:
  - `CTU <Cname> <max> <init> <kind>` (e.g. `CTU Ccnt 5 0 A`)
  - `CTD <Cname> <min> <init> <kind>`
  - `CTC <Cname> <max> <init> <kind>` (circular counter 0..max)
  - `RES <name>` : Reset timer or counter
- One-shots: `OSR` (rising edge), `OSF` (falling edge)
- Data & Math: `MOVE <dest> <src>`, `ADD <dest> <op1> <op2>`, `SUB ...`, `MUL ...`, `DIV ...`
- Comparisons (act as conditional contacts): `EQU <a> <b>`, `NEQ <a> <b>`, `GRT <a> <b>`, `GEQ <a> <b>`, `LES <a> <b>`, `LEQ <a> <b>`
- ADC: `READ_ADC <Aname> <refs:0>`
- Structural blocks inside `RUNG`:
  - `PARALLEL` ... `END` containing multiple `SERIES` ... `END` branches or leaf instructions.
  - `SERIES` ... `END` containing sequential instructions.
- `COMMENT <escaped_text>` : Rung comment (`\\x20` for space, `\\r\\n` for newline in LDmicro native files; plain spaces also load in LDmicro).

## 4. NTech PLC206-D Pinout (ATmega168 28-PDIP, 16 MHz)
- Inputs: `I0=PC5 (28)`, `I1=PC4 (27)`, `I2=PC3 (26)`, `I3=PC2 (25)`, `I4=PC1 (24)`, `I5=PC0 (23)`
- Outputs: `Q0=PD5 (11)`, `Q1=PD6 (12)`, `Q2=PD7 (13)`, `Q3=PB0 (14)`, `Q4=PB1 (15)`, `Q5=PB2 (16)`
"""
