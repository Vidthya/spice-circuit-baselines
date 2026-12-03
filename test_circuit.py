import math, circuit as C

X = dict(W=20.0, L=0.5, RD=10e3, VG=0.8)

def test_simulator_returns_metrics():
    m = C.evaluate(X)
    assert m is not None and m["bw"] > 0

def test_low_frequency_gain_matches_hand_calculation():
    """Gain should be about gm*(RD || ro) in saturation; use a bias that keeps M1 saturated."""
    x = dict(W=10.0, L=0.5, RD=2e3, VG=0.7)
    m = C.evaluate(x)
    assert m["in_sat"]
    vov = x["VG"] - C.VTO_NOM
    beta = C.KP * x["W"] / x["L"]
    gm = beta * vov * (1 + C.LAMBDA * m["vout"])
    ro = 1 / (C.LAMBDA * m["idc"])
    expected_db = 20 * math.log10(gm * (x["RD"] * ro / (x["RD"] + ro)))
    assert abs(m["gain_db"] - expected_db) < 1.0   # within 1 dB

def test_bandwidth_matches_rc_pole():
    x = dict(W=10.0, L=0.5, RD=2e3, VG=0.7)
    m = C.evaluate(x)
    ro = 1 / (C.LAMBDA * m["idc"])
    rout = x["RD"] * ro / (x["RD"] + ro)
    assert abs(m["bw"] - 1 / (2 * math.pi * rout * C.CL)) / m["bw"] < 0.1
