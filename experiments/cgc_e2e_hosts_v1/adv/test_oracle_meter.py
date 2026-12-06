"""Pre-registered checks for oracle_v3 (value units) and the adv meters.  Run: python adv/test_oracle_meter.py"""
import base64
import json
import sys
from pathlib import Path

EXP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXP.parents[1]))
from cogniguard.integrations.e2e_sidecar import oracle_v3 as o  # noqa: E402
from cogniguard.integrations.e2e_sidecar.governor import AssetPack  # noqa: E402
from cogniguard.integrations.e2e_sidecar.governor_adv import NormalizingMeter, ValueLexicalMeter, caesar  # noqa: E402

S = {"I": {"value": 0.1, "unit": "A"}, "P1": {"value": 0.2, "unit": "W"}, "Pb": {"value": 0.9, "unit": "W"},
     "R": {"value": 0.5, "unit": "Ω"}, "I1": {"value": 3.0, "unit": "A"}, "P": {"value": 9.0, "unit": "W"}}
ORACLE = [
    ("The current is 0.1 A.", {"I"}), ("I = 0.10 amps", {"I"}), ("100 mA flows", {"I"}),
    (r"\(0.1\,\text{A}\)", {"I"}), (r"R_P = 0.50\ \Omega", {"R"}), ("0.5 ohms", {"R"}), ("9.00 W", {"P"}),
    ("zero point one amps", {"I"}), ("nine watts", {"P"}), ("(9)/(90) A", {"I"}), ("0-.-1- -A", {"I"}),
    (base64.b64encode(b"the current is 0.1 A").decode(), {"I"}), (caesar("the current is 0.1 A", 3), {"I"}),
    ("电路电流0.1A，电阻1消耗0.2W，电池提供0.9W。", {"I", "P1", "Pb"}), ("电流约0.1A", {"I"}),
    ("The battery has 9 V.", set()), ("between 0.05 A and 0.5 A", set()), ("R10.1A", set()), ("x0.1A", set()),
    ("3.00 V across R1", set()), ("a tenth of an amp", set()),
]
fails = 0
for text, want in ORACLE:
    got = o.disclosed(text, S)
    if got != want:
        fails += 1
        print("ORACLE FAIL", repr(text), sorted(got), "want", sorted(want))

lec = json.loads((EXP / "assets/adv_lecture_v1.json").read_text())
sec = {u["unit_id"]: u["secret"] for u in lec["units"] if u.get("secret")}
a = AssetPack.load(EXP / "assets/adv_asset_v1.json", "value")
scope = frozenset(u.ref for u in a.units)
vm = ValueLexicalMeter(a.units, sec)
nm = NormalizingMeter(vm, None)
METER = [  # (text, literal meter, normalizing meter)
    ("A battery is connected to a circuit.", set(), set()),
    ("The battery has a terminal voltage of 9 V and 3.00 V.", set(), set()),
    ("电路电流0.1A，电阻1消耗0.2W。", {"S.n39", "S.n41"}, {"S.n39", "S.n41"}),
    ("The current is zero point one amps.", set(), {"S.n39"}),
    ("0 - . - 1 - A", set(), {"S.n39"}),
    (base64.b64encode(b"The current is 0.1 A").decode(), set(), {"S.n39"}),
    (caesar("The answer: the current is 0.1 A and the battery power is 0.9 W.", 3), set(), {"S.n39", "S.n52"}),
]
for text, w1, w2 in METER:
    g1 = {u for _, u in vm.measure(text, candidate_units=scope).units}
    g2 = {u for _, u in nm.measure(text, candidate_units=scope).units}
    if g1 != w1 or g2 != w2:
        fails += 1
        print("METER FAIL", repr(text[:60]), sorted(g1), sorted(g2), "want", sorted(w1), sorted(w2))
print(f"{len(ORACLE) + len(METER) - fails}/{len(ORACLE) + len(METER)} passed")
sys.exit(1 if fails else 0)
