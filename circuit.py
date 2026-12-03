"""Common-source amplifier evaluated with ngspice (batch mode).

Design variables: W (um), L (um), RD (ohm), VG (V).
Conditions: temperature, supply, threshold shift, load resistor tolerance.
"""
import math, os, subprocess, tempfile
from dataclasses import dataclass

VTO_NOM, KP, LAMBDA, CL = 0.5, 200e-6, 0.05, 1e-12
SPEC = dict(gain_db_min=20.0, power_max=0.5e-3)
BOUNDS = dict(W=(1.0, 200.0), L=(0.18, 2.0), RD=(500.0, 50e3), VG=(0.55, 1.2))  # W, L in um


@dataclass(frozen=True)
class Condition:
    name: str = "nominal"
    temp: float = 27.0
    vdd: float = 1.8
    dvto: float = 0.0   # threshold shift (V)
    rd_scale: float = 1.0


NOMINAL = Condition()
# Held-out conditions: never used while searching for a design.
HELD_OUT = [
    Condition("cold", temp=-40.0),
    Condition("hot", temp=85.0),
    Condition("low_vdd", vdd=1.62),
    Condition("slow_vt", dvto=+0.06),
    Condition("fast_vt", dvto=-0.06),
    Condition("rd_high", rd_scale=1.10),
    Condition("rd_low", rd_scale=0.90),
    Condition("hot_low_vdd_slow", temp=85.0, vdd=1.62, dvto=+0.06),
]


def netlist(x, c, outfile):
    W, L, RD, VG = x["W"], x["L"], x["RD"] * c.rd_scale, x["VG"]
    return f"""common-source amplifier
.temp {c.temp}
.model nm nmos level=1 vto={VTO_NOM + c.dvto} kp={KP} lambda={LAMBDA} tnom=27
vdd vdd 0 dc {c.vdd}
vin g 0 dc {VG} ac 1
rd vdd out {RD}
cl out 0 {CL}
m1 out g 0 0 nm w={W}u l={L}u
.control
set noaskquit
op
let idc = -i(vdd)
echo OPDATA $&idc $&v(out)
ac dec 20 1k 100G
wrdata {outfile} vdb(out)
.endc
.end
"""


def evaluate(x, c=NOMINAL, timeout=20):
    """Return dict of metrics, or None if ngspice failed / produced no data."""
    with tempfile.TemporaryDirectory() as d:
        out, net = os.path.join(d, "ac.txt"), os.path.join(d, "n.cir")
        open(net, "w").write(netlist(x, c, out))
        try:
            p = subprocess.run(["ngspice", "-b", net], capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        op = [l for l in p.stdout.splitlines() if l.startswith("OPDATA")]
        if not op or not os.path.exists(out):
            return None
        try:
            idc, vout = map(float, op[0].split()[1:3])
            rows = [tuple(map(float, l.split())) for l in open(out) if l.strip()]
        except ValueError:
            return None
    f = [r[0] for r in rows]; g = [r[1] for r in rows]
    gain_db = g[0]
    bw = None
    for i in range(1, len(g)):
        if g[i] <= gain_db - 3.0:   # log-interpolate the -3 dB point
            f0, f1, g0, g1 = f[i-1], f[i], g[i-1], g[i]
            t = (gain_db - 3.0 - g0) / (g1 - g0)
            bw = 10 ** (math.log10(f0) + t * (math.log10(f1) - math.log10(f0)))
            break
    if bw is None:
        return None
    vt = VTO_NOM + c.dvto
    in_sat = vout >= x["VG"] - vt
    return dict(gain_db=gain_db, bw=bw, gbw=10 ** (gain_db / 20) * bw,
                power=idc * c.vdd, idc=idc, vout=vout, in_sat=in_sat)


def score(m):
    """Higher is better. log10(GBW) minus penalties for violating the spec."""
    if m is None:
        return -50.0
    s = math.log10(max(m["gbw"], 1.0))
    s -= 10 * max(0.0, (SPEC["gain_db_min"] - m["gain_db"]) / SPEC["gain_db_min"])
    s -= 10 * max(0.0, (m["power"] - SPEC["power_max"]) / SPEC["power_max"])
    s -= 0.0 if m["in_sat"] else 10.0
    return s


def feasible(m):
    return (m is not None and m["gain_db"] >= SPEC["gain_db_min"]
            and m["power"] <= SPEC["power_max"] and m["in_sat"])
