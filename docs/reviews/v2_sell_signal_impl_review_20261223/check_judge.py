"""Reviewer's check 3: judge_sell against an oracle written with fractions from design 4.2 / 4.3 (never with Decimal
contexts), at and around every threshold, and under hostile Decimal contexts of the caller.
usage: check_judge.py <tested tree>"""
import datetime as dt, decimal, itertools, math, os, random, sys
from decimal import Decimal
from fractions import Fraction as F
sys.path.insert(0, sys.argv[1])
import v2_position as P
DEF = "close_split_adjusted_not_dividend_adjusted"
AT = dt.datetime(2026, 12, 14, 7, 12, tzinfo=dt.timezone(dt.timedelta(hours=9)))

def oracle(price, basis, rounding, c):
    b = F(price)
    k = len(price.split(".")[1]) if "." in price else 0
    u = F(1, 10 ** k)
    w = u / 2 if rounding == "half_up" else u
    f = F(1) if basis == "fee_included" else F("1.00495")
    if c < F("0.02") * b or c > 50 * b:
        return "UNREADABLE", None, None
    state = "MET" if F("1.2") * (b + w) * f <= c else ("NOT_MET" if F("1.2") * (b - w) > c else "BOUNDARY")
    ratio = math.floor(c / b * 1000)
    target = math.ceil(F("1.2") * b * 100)
    return state, "%d.%03d" % divmod(ratio, 1000), "%d.%02d" % divmod(target, 100)

def judge(price, basis, rounding, close):
    pos = P.Position(P.HOLD, record_id="r", price=price, cost_basis=basis, rounding=rounding, observed_at=AT)
    return P.judge_sell("2026-12-14", close, DEF, pos)

random.seed(20261223)
prices = ["25.40", "25.59", "40.00", "25", "25.4", "25.401", "25.4012", "0.5", "1", "9999999", "0.0001", "187.3350", "7.07"]
prices += ["%.*f" % (k, random.uniform(0.5, 400)) for k in (0, 1, 2, 3, 4) for _ in range(60)]
n = bad = 0
states = {}
for price, basis, rounding in itertools.product(prices, ("fee_included", "fee_unknown"), ("half_up", "unknown")):
    b = F(price); k = len(price.split(".")[1]) if "." in price else 0; u = F(1, 10 ** k)
    w = u / 2 if rounding == "half_up" else u
    f = F(1) if basis == "fee_included" else F("1.00495")
    hi, lo = F("1.2") * (b + w) * f, F("1.2") * (b - w)
    points = [hi, lo, F("0.02") * b, 50 * b, F("1.2") * b]
    closes = []
    for p in points:
        if p <= 0:
            continue
        d = Decimal(p.numerator) / Decimal(p.denominator)        # exact here: every point is a finite decimal
        assert F(d) == p
        closes += [d, d + Decimal("1e-15"), d - Decimal("1e-15"), d + Decimal("0.01"), d - Decimal("0.01")]
        closes += [float(d), math.nextafter(float(d), math.inf), math.nextafter(float(d), 0.0)]
    closes += [random.uniform(float(lo) * 0.9, float(hi) * 1.1) for _ in range(6)]
    for close in closes:
        if isinstance(close, Decimal) and close <= 0:
            continue
        c = F(close) if isinstance(close, Decimal) else F(str(close))    # the text of the float, as the design says
        want = oracle(price, basis, rounding, c)
        for prec, rnd in ((28, decimal.ROUND_HALF_EVEN), (3, decimal.ROUND_UP), (6, decimal.ROUND_DOWN)):
            with decimal.localcontext() as ctx:
                ctx.prec, ctx.rounding = prec, rnd
                got = judge(price, basis, rounding, close)
            n += 1
            have = (got.state, got.ratio, got.target) if got.state != "UNREADABLE" else ("UNREADABLE", None, None)
            states[got.state] = states.get(got.state, 0) + 1
            if have != want or (got.state != "UNREADABLE" and got.price != price):
                bad += 1
                if bad < 6: print("DIFF", price, basis, rounding, repr(close), have, want)
            if got.state == "MET":                              # a shown ratio below 1.200 never goes with MET
                assert Decimal(got.ratio) >= Decimal("1.2"), (price, close, got.ratio)
print("judged", n, "differences", bad, states)

# the meaning (design 4.2): MET / NOT_MET hold for every true cost that the screen value can stand for
m = 0
for _ in range(40000):
    k = random.choice((0, 1, 2, 3, 4)); u = F(1, 10 ** k)
    true = F(random.randrange(5 * 10 ** 6, 4000 * 10 ** 6), 10 ** 6)               # the true cost per share before the fee
    mode = random.choice(("half_up", "floor", "ceil"))
    q = true / u
    shown = {"half_up": math.floor(q + F(1, 2)), "floor": math.floor(q), "ceil": math.ceil(q)}[mode] * u
    if shown <= 0: continue
    price = "%.*f" % (k, float(shown)) if k else str(int(shown))
    assert F(price) == shown
    fee_in = random.random() < 0.5
    g = F(1) if fee_in else F(random.randrange(0, 496), 100000) + 1                 # the true fee rate: 0 .. 0.495%
    cost = true * g                                                                # the true cost with the fee
    rounding = "half_up" if (mode == "half_up" and random.random() < 0.5) else "unknown"
    c = float(cost * F(12, 10) * F(random.randrange(990000, 1010001), 10 ** 6))
    got = judge(price, "fee_included" if fee_in and random.random() < 0.5 else ("fee_included" if fee_in else "fee_unknown"), rounding, c)
    if fee_in is False:
        pass
    really = F(str(c)) >= F(12, 10) * cost
    m += 1
    assert not (got.state == "MET" and not really), ("false MET", price, mode, rounding, c)
    assert not (got.state == "NOT_MET" and really), ("false NOT_MET", price, mode, rounding, c)
print("meaning checked", m, "no false MET, no false NOT_MET")

# values that must not be judged
for close, definition in ((None, DEF), (30.71, None), (30.71, "adj_close_total_return"), (float("nan"), DEF), (float("inf"), DEF),
                          (0.0, DEF), (-1.0, DEF), (True, DEF), ("30.71", DEF), (Decimal("NaN"), DEF)):
    pos = P.Position(P.HOLD, record_id="r", price="25.40", cost_basis="fee_unknown", rounding="unknown", observed_at=AT)
    r = P.judge_sell("2026-12-14", close, definition, pos)
    assert r.state == "NOT_JUDGED" and r.price is None, (close, definition, r.state)
print("not judged: ok;  repr hides the price:", repr(judge("25.40", "fee_unknown", "unknown", 30.71)), repr(P.Position(P.HOLD, price="25.40")))
# design examples
for price, basis, rounding, close, want in (("25.40", "fee_unknown", "unknown", 30.71, "MET"), ("25.59", "fee_unknown", "unknown", 30.71, "BOUNDARY"),
                                            ("40.00", "fee_unknown", "unknown", 30.71, "NOT_MET"), ("25.59", "fee_included", "unknown", 30.714, "BOUNDARY")):
    r = judge(price, basis, rounding, close); print("  ", price, basis, rounding, close, r.state, r.ratio, r.target, r.close); assert r.state == want
