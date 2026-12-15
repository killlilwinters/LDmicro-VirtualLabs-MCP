"""Parser, generator, and validator for LDmicro (.ld) ladder diagram files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

from .schemas import PLC206D_DEFAULTS, VIRTUAL_LABS_STANDS

_CYCLE_RE = re.compile(
    r"^CYCLE=(\d+)(?:\s+us(?:\s+at\s+Timer(\d+))?(?:,\s*YPlcCycleDuty:(\d+))?(?:,\s*ConfigurationWord\(s\):0x([0-9A-Fa-f]+))?)?"
)
_CRYSTAL_RE = re.compile(r"^CRYSTAL=(\d+)")
_BAUD_RE = re.compile(r"^BAUD=(\d+)")
_IO_LINE_RE = re.compile(r"^(\S+)\s+at\s+(.+)$")

TIMER_OPS = {"TON", "TOF", "RTO", "RTL", "TCY", "THI", "TLO", "TIME2COUNT", "TIME2DELAY", "DELAY", "SLEEP"}
COUNTER_OPS = {"CTU", "CTD", "CTC", "CTR"}
CMP_OPS = {"EQU", "NEQ", "GRT", "GEQ", "LES", "LEQ"}
MATH_OPS = {"ADD", "SUB", "MUL", "DIV", "MOD", "AND", "OR", "XOR", "SHL", "SHR", "SR0", "ROL", "ROR"}
MOVE_OPS = {"MOVE", "BIN2BCD", "BCD2BIN", "OPPOSITE", "SWAP", "NOT", "NEG", "SET_BIT", "CLEAR_BIT", "IF_BIT_SET", "IF_BIT_CLEAR"}
ONE_SHOT_OPS = {"OSR", "OSF", "ODR", "ODF", "OSC"}


@dataclass
class LdIoEntry:
    name: str
    pin: int | str = 0
    modbus_slave: int = 0
    modbus_address: int = 0


@dataclass
class LdProgram:
    version: str = "0.1"
    micro: str = PLC206D_DEFAULTS["mcu_name"]
    cycle_us: int = PLC206D_DEFAULTS["cycle_time_us"]
    cycle_timer: int = 1
    cycle_duty: int = 0
    configuration_word: str = "0x0"
    crystal_hz: int = PLC206D_DEFAULTS["crystal_hz"]
    baud_rate: int = PLC206D_DEFAULTS["baud_rate"]
    compiled_file: str = ""
    compiler: str = ""
    pull_ups: list[str] = field(default_factory=list)
    var_list: list[str] = field(default_factory=list)
    io_list: list[LdIoEntry] = field(default_factory=list)
    rungs: list[dict[str, Any]] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        symbols = extract_symbols(self)
        return {
            "version": self.version,
            "micro": self.micro,
            "cycle_us": self.cycle_us,
            "cycle_timer": self.cycle_timer,
            "cycle_duty": self.cycle_duty,
            "configuration_word": self.configuration_word,
            "crystal_hz": self.crystal_hz,
            "baud_rate": self.baud_rate,
            "compiled_file": self.compiled_file,
            "compiler": self.compiler,
            "pull_ups": self.pull_ups,
            "var_list": self.var_list,
            "io_list": [
                {
                    "name": io.name,
                    "pin": io.pin,
                    "modbus_slave": io.modbus_slave,
                    "modbus_address": io.modbus_address,
                }
                for io in self.io_list
            ],
            "rungs": self.rungs,
            "rung_count": len(self.rungs),
            "symbols": symbols,
            "parse_errors": self.parse_errors,
        }


_UNESCAPE_MAP = {
    "x20": " ",
    "r": "\r",
    "n": "\n",
    "t": "\t",
    "\\": "\\",
}


def _unescape_ld_text(text: str) -> str:
    return re.sub(r"\\(x20|[rnt\\])", lambda m: _UNESCAPE_MAP[m.group(1)], text)


def _escape_ld_text(text: str) -> str:
    if not text:
        return "(none)"
    return (
        text.replace("\\", "\\\\")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace(" ", "\\x20")
    )


def _parse_leaf(line: str, parse_errors: list[str] | None = None) -> dict[str, Any]:
    parts = line.split()
    if not parts:
        return {"op": "EMPTY", "raw": line}
    op = parts[0]

    if op == "COMMENT":
        comment_body = line[len("COMMENT"):].lstrip(" ")
        return {"op": "COMMENT", "text": _unescape_ld_text(comment_body), "raw": line}

    if op == "CONTACTS":
        if len(parts) < 3:
            if parse_errors is not None:
                parse_errors.append(f"Malformed CONTACTS instruction (expected >= 3 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": "CONTACTS",
            "name": parts[1],
            "negated": parts[2] != "0",
            "set1": (parts[3] != "0") if len(parts) >= 4 else False,
        }

    if op == "COIL":
        if len(parts) < 5:
            if parse_errors is not None:
                parse_errors.append(f"Malformed COIL instruction (expected >= 5 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": "COIL",
            "name": parts[1],
            "negated": parts[2] != "0",
            "set_only": parts[3] != "0",
            "reset_only": parts[4] != "0",
            "ttrigger": (parts[5] != "0") if len(parts) >= 6 else False,
        }

    if op in TIMER_OPS:
        if len(parts) < 3:
            if parse_errors is not None:
                parse_errors.append(f"Malformed {op} instruction (expected >= 3 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": op,
            "name": parts[1],
            "delay_us": parts[2],
            "adjust": int(parts[3]) if len(parts) >= 4 and parts[3].lstrip("-").isdigit() else 0,
        }

    if op in COUNTER_OPS:
        if len(parts) < 3:
            if parse_errors is not None:
                parse_errors.append(f"Malformed {op} instruction (expected >= 3 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": op,
            "name": parts[1],
            "max": parts[2],
            "init": parts[3] if len(parts) >= 4 else "0",
            "input_kind": parts[4] if len(parts) >= 5 else "A",
        }

    if op == "RES":
        if len(parts) < 2:
            if parse_errors is not None:
                parse_errors.append(f"Malformed RES instruction (expected >= 2 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {"op": "RES", "name": parts[1]}

    if op in CMP_OPS:
        if len(parts) < 3:
            if parse_errors is not None:
                parse_errors.append(f"Malformed {op} instruction (expected >= 3 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {"op": op, "op1": parts[1], "op2": parts[2]}

    if op in MATH_OPS:
        if len(parts) < 4:
            if parse_errors is not None:
                parse_errors.append(f"Malformed {op} instruction (expected >= 4 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {"op": op, "dest": parts[1], "op1": parts[2], "op2": parts[3]}

    if op in MOVE_OPS:
        if len(parts) < 3:
            if parse_errors is not None:
                parse_errors.append(f"Malformed {op} instruction (expected >= 3 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {"op": op, "dest": parts[1], "src": parts[2]}

    if op == "READ_ADC":
        if len(parts) < 2:
            if parse_errors is not None:
                parse_errors.append(f"Malformed READ_ADC instruction (expected >= 2 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": "READ_ADC",
            "name": parts[1],
            "refs": int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0,
        }

    if op == "SET_PWM":
        if len(parts) < 5:
            if parse_errors is not None:
                parse_errors.append(f"Malformed SET_PWM instruction (expected >= 5 tokens): {line}")
            return {"op": op, "args": parts[1:], "raw": line}
        return {
            "op": "SET_PWM",
            "duty_cycle": parts[1],
            "target_freq": parts[2],
            "name": parts[3],
            "resolution": parts[4],
        }

    if op in ONE_SHOT_OPS or op in {"MASTER_RELAY", "SHORT", "OPEN", "PLACEHOLDER", "NPULSE_OFF", "CLRWDT", "LOCK", "RETURN"}:
        return {"op": op}

    return {"op": op, "args": parts[1:], "raw": line}


def parse_ld_text(text: str) -> LdProgram:
    """Parse raw .ld file content into a structured LdProgram."""
    prog = LdProgram(micro="")
    lines = text.splitlines()
    idx = 0
    n = len(lines)

    while idx < n:
        line = lines[idx].strip()
        idx += 1
        if not line:
            continue
        if line.startswith("LDmicro"):
            prog.version = line[len("LDmicro"):].strip() or "0.1"
        elif line.startswith("MICRO="):
            prog.micro = line[len("MICRO="):].strip()
        elif line.startswith("CYCLE="):
            m = _CYCLE_RE.match(line)
            if m:
                prog.cycle_us = int(m.group(1))
                if m.group(2):
                    prog.cycle_timer = int(m.group(2))
                if m.group(3):
                    prog.cycle_duty = int(m.group(3))
                if m.group(4):
                    prog.configuration_word = f"0x{m.group(4)}"
        elif line.startswith("CRYSTAL="):
            m = _CRYSTAL_RE.match(line)
            if m:
                prog.crystal_hz = int(m.group(1))
        elif line.startswith("BAUD="):
            m = _BAUD_RE.match(line)
            if m:
                prog.baud_rate = int(m.group(1))
        elif line.startswith("COMPILED="):
            prog.compiled_file = line[len("COMPILED="):].strip()
        elif line.startswith("COMPILER="):
            prog.compiler = line[len("COMPILER="):].strip()
        elif line == "PULL-UP LIST":
            while idx < n:
                sub = lines[idx].strip()
                idx += 1
                if sub == "END":
                    break
                if sub:
                    prog.pull_ups.append(sub)
        elif line == "VAR LIST":
            while idx < n:
                sub = lines[idx].strip()
                idx += 1
                if sub == "END":
                    break
                if sub:
                    prog.var_list.append(sub)
        elif line == "IO LIST":
            while idx < n:
                sub = lines[idx].strip()
                idx += 1
                if sub == "END":
                    break
                if not sub:
                    continue
                m = _IO_LINE_RE.match(sub)
                if m:
                    name = m.group(1)
                    rest = m.group(2).split()
                    pin: int | str = 0
                    slave = 0
                    addr = 0
                    if rest:
                        pin = int(rest[0]) if rest[0].lstrip("-").isdigit() else rest[0]
                    if len(rest) >= 2 and rest[1].lstrip("-").isdigit():
                        slave = int(rest[1])
                    if len(rest) >= 3 and rest[2].lstrip("-").isdigit():
                        addr = int(rest[2])
                    prog.io_list.append(LdIoEntry(name=name, pin=pin, modbus_slave=slave, modbus_address=addr))
                else:
                    prog.parse_errors.append(f"Malformed IO LIST line: {sub}")
        elif line == "PROGRAM":
            break

    # Parse PROGRAM rungs
    stack: list[dict[str, Any]] = []
    while idx < n:
        raw_line = lines[idx]
        line = raw_line.strip()
        idx += 1
        if not line:
            continue

        if line == "RUNG" or line.startswith("RUNG "):
            if stack:
                prog.parse_errors.append(f"Unexpected '{line}' before previous block closed with END")
            parts = line.split()
            rung_num = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else len(prog.rungs) + 1
            node: dict[str, Any] = {"type": "SERIES", "rung": rung_num, "elements": []}
            stack.append(node)
        elif line == "SERIES":
            if not stack:
                prog.parse_errors.append("SERIES encountered outside of RUNG")
                continue
            stack.append({"type": "SERIES", "elements": []})
        elif line == "PARALLEL":
            if not stack:
                prog.parse_errors.append("PARALLEL encountered outside of RUNG")
                continue
            stack.append({"type": "PARALLEL", "elements": []})
        elif line == "END":
            if not stack:
                prog.parse_errors.append("Unmatched END in PROGRAM section")
                continue
            finished = stack.pop()
            if stack:
                stack[-1]["elements"].append(finished)
            else:
                prog.rungs.append(finished)
        else:
            if not stack:
                prog.parse_errors.append(f"Instruction outside RUNG: {line}")
                continue
            stack[-1]["elements"].append(_parse_leaf(line, prog.parse_errors))

    if stack:
        prog.parse_errors.append(f"Unclosed block(s) at EOF ({len(stack)} missing END)")
        while len(stack) > 1:
            child = stack.pop()
            stack[-1]["elements"].append(child)
        prog.rungs.append(stack.pop())

    return prog


def parse_ld_file(path: str | Path) -> LdProgram:
    """Read and parse an .ld file from disk."""
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    return parse_ld_text(text)


def _walk_elements(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    leaves: list[dict[str, Any]] = []
    for elem in elements:
        etype = elem.get("type")
        if etype in {"SERIES", "PARALLEL"}:
            leaves.extend(_walk_elements(elem.get("elements", [])))
        else:
            leaves.append(elem)
    return leaves


def _is_number(token: str) -> bool:
    if not token:
        return False
    if token.startswith("0x") or token.startswith("0X"):
        try:
            int(token, 16)
            return True
        except ValueError:
            return False
    return token.lstrip("+-").isdigit()


def extract_symbols(prog: LdProgram) -> dict[str, Any]:
    """Extract all symbols grouped by role and LDmicro prefix."""
    inputs: set[str] = set()
    outputs: set[str] = set()
    relays: set[str] = set()
    timers: set[str] = set()
    counters: set[str] = set()
    analog: set[str] = set()
    variables: set[str] = set()
    negated_contacts: list[str] = []
    driven_coils: set[str] = set()
    read_contacts: set[str] = set()

    def classify(name: str) -> None:
        if not name or _is_number(name) or name.startswith("'") or name == "(none)":
            return
        prefix = name[0]
        if prefix == "X":
            inputs.add(name)
        elif prefix == "Y":
            outputs.add(name)
        elif prefix == "R":
            relays.add(name)
        elif prefix == "T":
            timers.add(name)
        elif prefix == "C":
            counters.add(name)
        elif prefix == "A":
            analog.add(name)
        else:
            variables.add(name)

    for io in prog.io_list:
        classify(io.name)

    for rung in prog.rungs:
        for leaf in _walk_elements(rung.get("elements", [])):
            op = leaf.get("op", "")
            if op == "CONTACTS":
                name = leaf.get("name", "")
                classify(name)
                read_contacts.add(name)
                if leaf.get("negated"):
                    negated_contacts.append(name)
            elif op == "COIL":
                name = leaf.get("name", "")
                classify(name)
                driven_coils.add(name)
            elif op in TIMER_OPS:
                name = leaf.get("name", "")
                timers.add(name)
            elif op in COUNTER_OPS:
                name = leaf.get("name", "")
                counters.add(name)
            elif op == "RES":
                name = leaf.get("name", "")
                classify(name)
            elif op == "READ_ADC":
                name = leaf.get("name", "")
                analog.add(name)
            elif op in CMP_OPS:
                classify(str(leaf.get("op1", "")))
                classify(str(leaf.get("op2", "")))
            elif op in MATH_OPS:
                classify(str(leaf.get("dest", "")))
                classify(str(leaf.get("op1", "")))
                classify(str(leaf.get("op2", "")))
            elif op in MOVE_OPS:
                classify(str(leaf.get("dest", "")))
                classify(str(leaf.get("src", "")))
            elif op == "SET_PWM":
                classify(str(leaf.get("name", "")))
                classify(str(leaf.get("duty_cycle", "")))

    return {
        "inputs": sorted(inputs),
        "outputs": sorted(outputs),
        "relays": sorted(relays),
        "timers": sorted(timers),
        "counters": sorted(counters),
        "analog": sorted(analog),
        "variables": sorted(variables),
        "read_contacts": sorted(read_contacts),
        "driven_coils": sorted(driven_coils),
        "negated_contacts": sorted(set(negated_contacts)),
    }


def _format_leaf(elem: dict[str, Any] | str) -> str:
    if isinstance(elem, str):
        return elem.strip()
    if "raw" in elem and elem.get("op") not in {"CONTACTS", "COIL", "COMMENT", "RES", "MOVE", "READ_ADC"} | TIMER_OPS | COUNTER_OPS | CMP_OPS | MATH_OPS:
        return str(elem["raw"]).strip()

    op = str(elem.get("op", "")).strip()
    if op == "COMMENT":
        return f"COMMENT {_escape_ld_text(str(elem.get('text', '')))}"
    if op == "CONTACTS":
        neg = 1 if elem.get("negated") else 0
        set1 = 1 if elem.get("set1") else 0
        return f"CONTACTS {elem['name']} {neg} {set1}"
    if op == "COIL":
        neg = 1 if elem.get("negated") else 0
        set_only = 1 if elem.get("set_only") else 0
        reset_only = 1 if elem.get("reset_only") else 0
        ttrig = 1 if elem.get("ttrigger") else 0
        return f"COIL {elem['name']} {neg} {set_only} {reset_only} {ttrig}"
    if op in TIMER_OPS:
        delay = elem.get("delay_us", elem.get("delay", "1000000"))
        adjust = int(elem.get("adjust", 0))
        return f"{op} {elem['name']} {delay} {adjust}"
    if op in COUNTER_OPS:
        return f"{op} {elem['name']} {elem.get('max', 1)} {elem.get('init', 0)} {elem.get('input_kind', 'A')}"
    if op == "RES":
        return f"RES {elem['name']}"
    if op in CMP_OPS:
        return f"{op} {elem['op1']} {elem['op2']}"
    if op in MATH_OPS:
        return f"{op} {elem['dest']} {elem['op1']} {elem['op2']}"
    if op in MOVE_OPS:
        return f"{op} {elem['dest']} {elem['src']}"
    if op == "READ_ADC":
        return f"READ_ADC {elem['name']} {int(elem.get('refs', 0))}"
    if op == "SET_PWM":
        return f"SET_PWM {elem['duty_cycle']} {elem['target_freq']} {elem['name']} {elem.get('resolution', '256')}"
    if op in ONE_SHOT_OPS or op in {"MASTER_RELAY", "SHORT", "OPEN", "PLACEHOLDER", "NPULSE_OFF", "CLRWDT", "LOCK", "RETURN"}:
        return op
    args = elem.get("args", [])
    return " ".join([op, *[str(a) for a in args]]).strip()


def _emit_block(lines: list[str], block: dict[str, Any] | list[Any], depth: int, version: str, rung_idx: int) -> None:
    indent = "    " * depth
    if isinstance(block, list):
        block = {"type": "SERIES", "elements": block}

    btype = block.get("type", "SERIES")
    if depth == 0:
        lines.append("RUNG" if version == "0.1" else f"RUNG {rung_idx}")
    else:
        lines.append(f"{indent}{btype}")

    child_indent = "    " * (depth + 1)
    for elem in block.get("elements", []):
        if isinstance(elem, dict) and elem.get("type") in {"SERIES", "PARALLEL"}:
            _emit_block(lines, elem, depth + 1, version, rung_idx)
        else:
            lines.append(f"{child_indent}{_format_leaf(elem)}")

    lines.append(f"{indent}END")


def generate_ld_text(
    rungs: list[dict[str, Any] | list[Any]],
    *,
    micro: str = PLC206D_DEFAULTS["mcu_name"],
    crystal_hz: int = PLC206D_DEFAULTS["crystal_hz"],
    cycle_us: int = PLC206D_DEFAULTS["cycle_time_us"],
    baud_rate: int = PLC206D_DEFAULTS["baud_rate"],
    version: str = "0.1",
    io_pins: dict[str, int] | None = None,
    apply_plc206d_pins: bool = False,
) -> str:
    """Generate a valid LDmicro .ld file from structured rung definitions."""
    # First emit rungs into a temporary program to discover all X/Y/A symbols
    body_lines: list[str] = []
    for idx, rung in enumerate(rungs, start=1):
        _emit_block(body_lines, rung, 0, version, idx)

    temp_text = "\n".join(
        [
            f"LDmicro{version}",
            f"MICRO={micro}" if micro else "",
            f"CYCLE={cycle_us} us at Timer1, YPlcCycleDuty:0, ConfigurationWord(s):0x0",
            f"CRYSTAL={crystal_hz} Hz",
            f"BAUD={baud_rate} Hz, RATE=100000 Hz, SPEED=100000 Hz",
            "",
            "IO LIST",
            "END",
            "",
            "PROGRAM",
            *body_lines,
        ]
    )
    parsed = parse_ld_text(temp_text)
    symbols = extract_symbols(parsed)
    io_names = [*symbols["inputs"], *symbols["outputs"], *symbols["analog"]]

    pin_map = dict(io_pins or {})
    if apply_plc206d_pins:
        in_pins = [item["ld_pin"] for item in PLC206D_DEFAULTS["inputs"]]
        out_pins = [item["ld_pin"] for item in PLC206D_DEFAULTS["outputs"]]
        for i, name in enumerate(symbols["inputs"]):
            if name not in pin_map and i < len(in_pins):
                pin_map[name] = in_pins[i]
        for i, name in enumerate(symbols["outputs"]):
            if name not in pin_map and i < len(out_pins):
                pin_map[name] = out_pins[i]

    out_lines: list[str] = [f"LDmicro{version}"]
    if micro:
        out_lines.append(f"MICRO={micro}")
    out_lines.append(f"CYCLE={cycle_us} us at Timer1, YPlcCycleDuty:0, ConfigurationWord(s):0x0")
    out_lines.append(f"CRYSTAL={crystal_hz} Hz")
    out_lines.append(f"BAUD={baud_rate} Hz, RATE=100000 Hz, SPEED=100000 Hz")
    out_lines.append("")

    if version != "0.1":
        out_lines.extend(["PULL-UP LIST", "END", "", "VAR LIST", "END", ""])

    out_lines.append("IO LIST")
    for name in io_names:
        pin = pin_map.get(name, 0)
        out_lines.append(f"    {name} at {pin} 0 0")
    out_lines.append("END")
    out_lines.append("")
    out_lines.append("PROGRAM")
    out_lines.extend(body_lines)
    out_lines.append("")
    return "\n".join(out_lines)


def write_ld_file(path: str | Path, content: str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def validate_ld(
    prog: LdProgram,
    *,
    stand: str | None = None,
    check_plc206d_pins: bool = False,
) -> dict[str, Any]:
    """Validate an LdProgram for LDmicro syntax, semantics, and Virtual Labs stand compatibility."""
    errors: list[str] = list(prog.parse_errors)
    warnings: list[str] = []
    symbols = extract_symbols(prog)

    if prog.cycle_us < 0:
        errors.append(f"Invalid CYCLE time ({prog.cycle_us} us); must be >= 0.")
    if prog.crystal_hz <= 0:
        errors.append(f"Invalid CRYSTAL frequency ({prog.crystal_hz} Hz); must be > 0.")
    if not prog.rungs:
        errors.append("PROGRAM contains no rungs.")

    # Check variable naming rules (LDmicro rejects '-' in variable names)
    all_names = (
        symbols["inputs"]
        + symbols["outputs"]
        + symbols["relays"]
        + symbols["timers"]
        + symbols["counters"]
        + symbols["analog"]
        + symbols["variables"]
    )
    for name in all_names:
        if "-" in name:
            errors.append(f"Variable '{name}' contains '-'; replace '-' with '_' (LDmicro requirement).")

    # Check direction mismatches
    for coil in symbols["driven_coils"]:
        if coil.startswith("X"):
            errors.append(f"Input variable '{coil}' cannot be driven by a COIL.")
        elif coil.startswith("A"):
            errors.append(f"Analog variable '{coil}' should not be driven as a single-bit COIL.")

    for out_name in symbols["outputs"]:
        if out_name not in symbols["driven_coils"]:
            warnings.append(f"Output '{out_name}' appears in IO/contacts but is never driven by a COIL.")

    # PLC206-D pin checks
    if check_plc206d_pins:
        if prog.micro != PLC206D_DEFAULTS["mcu_name"]:
            warnings.append(
                f"MCU is '{prog.micro or '(none)'}'; NTech PLC206-D uses '{PLC206D_DEFAULTS['mcu_name']}'."
            )
        valid_in_pins = {p["ld_pin"] for p in PLC206D_DEFAULTS["inputs"]}
        valid_out_pins = {p["ld_pin"] for p in PLC206D_DEFAULTS["outputs"]}
        seen_pins: dict[int | str, str] = {}
        for io in prog.io_list:
            if io.pin == 0 or io.pin == "0":
                warnings.append(f"IO '{io.name}' has unassigned pin (0) for PLC206-D hardware target.")
                continue
            if io.pin in seen_pins:
                errors.append(f"Duplicate PLC206-D pin {io.pin} assigned to '{seen_pins[io.pin]}' and '{io.name}'.")
            seen_pins[io.pin] = io.name
            if io.name.startswith("X") and io.pin not in valid_in_pins:
                warnings.append(f"Input '{io.name}' assigned to pin {io.pin}, which is not in PLC206-D inputs {sorted(valid_in_pins)}.")
            if io.name.startswith("Y") and io.pin not in valid_out_pins:
                warnings.append(f"Output '{io.name}' assigned to pin {io.pin}, which is not in PLC206-D outputs {sorted(valid_out_pins)}.")

    # Stand-specific validation
    stand_report: dict[str, Any] | None = None
    if stand is not None:
        stand_key = stand.lower().strip()
        if stand_key not in VIRTUAL_LABS_STANDS:
            errors.append(
                f"Unknown stand '{stand}'. Valid stands: {', '.join(sorted(VIRTUAL_LABS_STANDS.keys()))}."
            )
        else:
            schema = VIRTUAL_LABS_STANDS[stand_key]
            valid_inputs = {item["name"]: item for item in schema["inputs"]}
            valid_outputs = {item["name"]: item for item in schema["outputs"]}

            unknown_inputs = [x for x in symbols["inputs"] if x not in valid_inputs]
            unknown_outputs = [y for y in symbols["outputs"] if y not in valid_outputs]
            unknown_analog = [a for a in symbols["analog"] if a not in valid_inputs]

            for x in unknown_inputs:
                errors.append(f"Input '{x}' does not exist on stand '{stand_key}'. Valid inputs: {sorted(valid_inputs)}.")
            for y in unknown_outputs:
                errors.append(f"Output '{y}' does not exist on stand '{stand_key}'. Valid outputs: {sorted(valid_outputs)}.")
            for a in unknown_analog:
                errors.append(f"Analog variable '{a}' does not exist on stand '{stand_key}'.")

            # Stamping machine active-low sensor check
            if stand_key == "stamping_machine":
                for sensor in ("XS_sens1", "XS_sens2", "XS_sens3", "XS_sens4", "XS_sens5"):
                    if sensor in symbols["read_contacts"] and sensor not in symbols["negated_contacts"]:
                        warnings.append(
                            f"Stamping Machine sensor '{sensor}' is ACTIVE-LOW (0=triggered, 1=clear), "
                            "but is only used as a normal (NO) contact; verify whether negated (NC) contact is intended."
                        )
                if "YS_Tlg_L" in symbols["driven_coils"] and "YS_Tlg_R" in symbols["driven_coils"]:
                    warnings.append(
                        "Ensure YS_Tlg_L and YS_Tlg_R are mutually interlocked and stopped by XS_sens1 / XS_sens5."
                    )

            stand_report = {
                "stand": stand_key,
                "simulator_diagram": schema["simulator_diagram"],
                "matched_inputs": [x for x in symbols["inputs"] if x in valid_inputs],
                "matched_outputs": [y for y in symbols["outputs"] if y in valid_outputs],
                "matched_analog": [a for a in symbols["analog"] if a in valid_inputs],
                "unknown_inputs": unknown_inputs,
                "unknown_outputs": unknown_outputs,
                "unknown_analog": unknown_analog,
            }

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "rung_count": len(prog.rungs),
        "symbols": symbols,
        "stand_validation": stand_report,
    }


def render_ld_summary(prog: LdProgram) -> str:
    """Render a compact ASCII overview of an LdProgram (fallback when ldmicro.exe /t is unavailable)."""
    lines = [
        f"LDmicro {prog.version} | MCU: {prog.micro or '(none)'} | Cycle: {prog.cycle_us} us | Crystal: {prog.crystal_hz} Hz",
        f"I/O ({len(prog.io_list)}): " + ", ".join(f"{io.name}@{io.pin}" for io in prog.io_list),
        "",
    ]

    def fmt_elem(elem: dict[str, Any], indent: str) -> list[str]:
        etype = elem.get("type")
        if etype in {"SERIES", "PARALLEL"}:
            out = [f"{indent}{etype}:"]
            for child in elem.get("elements", []):
                out.extend(fmt_elem(child, indent + "  "))
            return out
        return [f"{indent}{_format_leaf(elem)}"]

    for idx, rung in enumerate(prog.rungs, start=1):
        lines.append(f"Rung {idx}:")
        for elem in rung.get("elements", []):
            lines.extend(fmt_elem(elem, "  "))
    return "\n".join(lines)
