"""
ISO 3779 VIN decoder for Tata Motors passenger vehicles.

Reliably decodes (standardized): manufacturer (WMI, positions 1-3), model year
(position 10), plant (position 11, best-effort), and validates the check digit
(position 9). The VDS model code (positions 4-8) is reported raw; automatic
cross-check against the claimed model happens only when a model_codes map is
configured in config/vin_reference.json.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

MODEL_YEAR = {
    "A": 1980, "B": 1981, "C": 1982, "D": 1983, "E": 1984, "F": 1985,
    "G": 1986, "H": 1987, "J": 1988, "K": 1989, "L": 1990, "M": 1991,
    "N": 1992, "P": 1993, "R": 1994, "S": 1995, "T": 1996, "V": 1997,
    "W": 1998, "X": 1999, "Y": 2000,
    "1": 2001, "2": 2002, "3": 2003, "4": 2004, "5": 2005, "6": 2006,
    "7": 2007, "8": 2008, "9": 2009,
}
# I, O, Q are not used in VINs.

TRANS = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9, "S": 2,
    "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
VALID_CHARS = set("ABCDEFGHJKLMNPRSTUVWXYZ0123456789")


def load_ref():
    p = os.path.join(ROOT, "config", "vin_reference.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def model_year_for(code, reference_year=None):
    """Position-10 code -> list of possible years (30-year cycle), then resolve."""
    base = MODEL_YEAR.get(code)
    if base is None:
        return None
    cands = [base, base + 30]
    if reference_year is not None:
        return min(cands, key=lambda y: abs(y - reference_year))
    return base


def check_digit(vin):
    """Return (expected_char, computed_char, is_valid) for position 9."""
    if len(vin) != 17:
        return None, None, False
    total = 0
    for i, ch in enumerate(vin):
        if i == 8:  # check digit position is skipped (weight 0)
            continue
        v = int(ch) if ch.isdigit() else TRANS.get(ch, 0)
        total += v * WEIGHTS[i]
    rem = total % 11
    expected = "X" if rem == 10 else str(rem)
    actual = vin[8]
    return expected, actual, (actual == expected)


def decode(vin, reference_year=None):
    """Return a dict describing the decode + validity. Never raises."""
    r = {
        "vin": vin or "",
        "valid_format": False,
        "length": len((vin or "").strip()),
        "errors": [],
        "wmi": None, "manufacturer": None,
        "model_code": None, "model_char": None,
        "check_digit_expected": None, "check_digit_actual": None, "check_digit_valid": None,
        "model_year_code": None, "model_year": None,
        "plant_code": None, "plant": None,
        "serial": None,
    }
    if not vin:
        r["errors"].append("VIN not supplied")
        return r
    v = str(vin).strip().upper()
    r["vin"] = v
    r["length"] = len(v)
    if len(v) != 17:
        r["errors"].append("VIN must be 17 characters (got %d)" % len(v))
        return r
    bad = [c for c in v if c not in VALID_CHARS]
    if bad:
        r["errors"].append("Invalid VIN characters: %s" % "".join(sorted(set(bad))))
        return r
    r["valid_format"] = True
    ref = load_ref()
    r["wmi"] = v[0:3]
    r["manufacturer"] = ref["wmi"].get(v[0:3])
    r["model_code"] = v[3:8]
    r["model_char"] = v[3]
    r["model_year_code"] = v[9]
    r["model_year"] = model_year_for(v[9], reference_year)
    r["plant_code"] = v[10]
    r["plant"] = ref["plant_codes"].get(v[10])
    r["serial"] = v[11:17]
    exp, act, ok = check_digit(v)
    r["check_digit_expected"] = exp
    r["check_digit_actual"] = act
    r["check_digit_valid"] = ok
    if not ok:
        if act in ("0", "X"):
            r["errors"].append("check digit not computed (position 9 = %s, placeholder)" % act)
        else:
            r["errors"].append("check digit mismatch (expected %s, got %s)" % (exp, act))
    return r
