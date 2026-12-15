"""Unit tests for .ld parsing, generation, and validation against all 7 Virtual Labs stands."""

from pathlib import Path
import pytest

from ldmicro_mcp.ld_format import generate_ld_text, parse_ld_file, parse_ld_text, validate_ld
from ldmicro_mcp.schemas import PLC206D_DEFAULTS, VIRTUAL_LABS_STANDS

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = REPO_ROOT / "ldmicro" / "sample"


def test_parse_existing_sample_ld_files():
    samples = ["7seg-display.ld", "MasterRelay-Test.ld", "traffic.ld"]
    for name in samples:
        path = SAMPLE_DIR / name
        if not path.exists():
            continue
        prog = parse_ld_file(path)
        assert prog.parse_errors == []
        assert prog.rung_count if hasattr(prog, "rung_count") else len(prog.rungs) > 0
        d = prog.to_dict()
        assert d["rung_count"] > 0


def test_generate_and_roundtrip_traffic_light():
    rungs = [
        [
            {"op": "COMMENT", "text": "Green button toggles red lamp"},
            {"op": "CONTACTS", "name": "Xkey_g", "negated": False},
            {"op": "COIL", "name": "Yled_r", "negated": False, "set_only": False, "reset_only": False},
        ],
        [
            {"op": "CONTACTS", "name": "Xkey_r", "negated": True},
            {"op": "TON", "name": "Tdelay", "delay_us": 2000000},
            {"op": "COIL", "name": "Yled_y", "negated": False, "set_only": False, "reset_only": False},
        ],
    ]
    ld_text = generate_ld_text(rungs, apply_plc206d_pins=True)
    prog = parse_ld_text(ld_text)
    assert prog.parse_errors == []
    assert prog.micro == PLC206D_DEFAULTS["mcu_name"]
    assert prog.crystal_hz == 16000000
    assert prog.cycle_us == 10000

    pins = {io.name: io.pin for io in prog.io_list}
    assert pins["Xkey_g"] == 28  # PC5 (I0)
    assert pins["Xkey_r"] == 27  # PC4 (I1)
    assert pins["Yled_r"] == 11  # PD5 (Q0)
    assert pins["Yled_y"] == 12  # PD6 (Q1)

    res = validate_ld(prog, stand="traffic_light", check_plc206d_pins=True)
    assert res["valid"] is True
    assert res["errors"] == []
    assert res["stand_validation"]["matched_inputs"] == ["Xkey_g", "Xkey_r"]
    assert res["stand_validation"]["matched_outputs"] == ["Yled_r", "Yled_y"]


@pytest.mark.parametrize("stand_id", sorted(VIRTUAL_LABS_STANDS.keys()))
def test_validate_all_seven_stands_valid(stand_id: str):
    schema = VIRTUAL_LABS_STANDS[stand_id]
    bit_inputs = [i["name"] for i in schema["inputs"] if i["type"] == "bit"]
    analog_inputs = [i["name"] for i in schema["inputs"] if i["type"] == "int"]
    outputs = [o["name"] for o in schema["outputs"]]

    rungs = []
    if bit_inputs and outputs:
        negated = stand_id == "stamping_machine" and bit_inputs[-1].startswith("XS_sens")
        rungs.append([
            {"op": "CONTACTS", "name": bit_inputs[0], "negated": False},
            {"op": "COIL", "name": outputs[0], "negated": False, "set_only": False, "reset_only": False},
        ])
        if negated:
            rungs.append([
                {"op": "CONTACTS", "name": bit_inputs[-1], "negated": True},
                {"op": "COIL", "name": outputs[-1], "negated": False, "set_only": False, "reset_only": False},
            ])
    elif analog_inputs and outputs:
        rungs.append([
            {"op": "READ_ADC", "name": analog_inputs[0], "refs": 0},
            {"op": "GRT", "op1": analog_inputs[0], "op2": "100"},
            {"op": "COIL", "name": outputs[0], "negated": False, "set_only": False, "reset_only": False},
        ])

    text = generate_ld_text(rungs)
    prog = parse_ld_text(text)
    res = validate_ld(prog, stand=stand_id)
    assert res["valid"] is True, f"Stand {stand_id} failed validation: {res['errors']}"


def test_stamping_machine_active_low_warning_and_conveyor_typo_error():
    stamp_bad_contact = generate_ld_text([
        [
            {"op": "CONTACTS", "name": "XS_sens1", "negated": False},
            {"op": "COIL", "name": "YS_Tlg_L", "negated": False, "set_only": True, "reset_only": False},
        ]
    ])
    res_stamp = validate_ld(parse_ld_text(stamp_bad_contact), stand="stamping_machine")
    assert res_stamp["valid"] is True
    assert any("ACTIVE-LOW" in w for w in res_stamp["warnings"])

    conveyor_typo = generate_ld_text([
        [
            {"op": "CONTACTS", "name": "XC_sns1", "negated": False},
            {"op": "COIL", "name": "YC_Moto", "negated": False, "set_only": False, "reset_only": False},
        ]
    ])
    res_conv = validate_ld(parse_ld_text(conveyor_typo), stand="conveyor")
    assert res_conv["valid"] is False
    assert any("XC_sns1" in e for e in res_conv["errors"])


def test_validate_rejects_hyphen_and_input_coil():
    bad_ld = """LDmicro0.1
MICRO=Atmel AVR ATmega168 28-PDIP
CYCLE=10000 us at Timer1, YPlcCycleDuty:0, ConfigurationWord(s):0x0
CRYSTAL=16000000 Hz

IO LIST
    Xmy-btn at 28 0 0
END

PROGRAM
RUNG
    CONTACTS Xmy-btn 0 0
    COIL Xkey_g 0 0 0 0
END
"""
    res = validate_ld(parse_ld_text(bad_ld))
    assert res["valid"] is False
    assert any("'-'" in e for e in res["errors"])
    assert any("cannot be driven by a COIL" in e for e in res["errors"])


def test_validate_detects_duplicate_plc206d_pins():
    text = generate_ld_text(
        [
            [
                {"op": "CONTACTS", "name": "Xkey_g", "negated": False},
                {"op": "COIL", "name": "Yled_r", "negated": False, "set_only": False, "reset_only": False},
            ]
        ],
        io_pins={"Xkey_g": 28, "Yled_r": 28},
    )
    res = validate_ld(parse_ld_text(text), check_plc206d_pins=True)
    assert res["valid"] is False
    assert any("Duplicate PLC206-D pin 28" in e for e in res["errors"])


def test_comment_backslash_escape_roundtrip():
    text = generate_ld_text(
        [[{"op": "COMMENT", "text": r"Path C:\new\tab\test"}]],
    )
    parsed = parse_ld_text(text)
    comment = parsed.rungs[0]["elements"][0]
    assert comment["op"] == "COMMENT"
    assert comment["text"] == r"Path C:\new\tab\test"


def test_malformed_known_opcode_records_parse_error():
    bad_ld = "LDmicro0.1\nCYCLE=10000\nCRYSTAL=16000000\nPROGRAM\nRUNG\n  COIL Yled_r 0\nEND\n"
    parsed = parse_ld_text(bad_ld)
    assert any("Malformed COIL" in e for e in parsed.parse_errors)
    res = validate_ld(parsed)
    assert res["valid"] is False


def test_cycle_zero_is_valid():
    ld = "LDmicro0.1\nCYCLE=0\nCRYSTAL=16000000\nPROGRAM\nRUNG\n  CONTACTS Xkey_g 0 0\n  COIL Yled_r 0 0 0 0\nEND\n"
    res = validate_ld(parse_ld_text(ld))
    assert res["valid"] is True
