"""V60: the same exact arithmetic with less call overhead.  Python's Fraction operators pass through a generic wrapper with
several isinstance checks; here the case Fraction-with-Fraction is handled first, with CPython's own formulas (reduced result),
and every other case falls back to the original operator.  Values, types, hashes and reprs are unchanged.  Cyclic garbage
collection is switched off inside a unit (reference counting still frees memory)."""
from fractions import Fraction
from math import gcd

_new = object.__new__
_old = {k: getattr(Fraction, k) for k in ("__add__", "__sub__", "__mul__", "__lt__", "__gt__", "__le__", "__ge__", "__eq__", "__bool__")}


def _mk(n, d):
    r = _new(Fraction)
    r._numerator = n
    r._denominator = d
    return r


def _sum(a, b, sign, fb):
    if type(b) is not Fraction:
        return fb(a, b)
    na, da, nb, db = a._numerator, a._denominator, sign * b._numerator, b._denominator
    if da == db:
        t = na + nb
        g = gcd(t, da)
        return _mk(t, da) if g == 1 else _mk(t // g, da // g)
    g = gcd(da, db)
    if g == 1:
        return _mk(na * db + da * nb, da * db)
    s = da // g
    t = na * (db // g) + nb * s
    g2 = gcd(t, g)
    return _mk(t, s * db) if g2 == 1 else _mk(t // g2, s * (db // g2))


def add(a, b):
    return _sum(a, b, 1, _old["__add__"])


def sub(a, b):
    return _sum(a, b, -1, _old["__sub__"])


def mul(a, b):
    if type(b) is not Fraction:
        return _old["__mul__"](a, b)
    na, da, nb, db = a._numerator, a._denominator, b._numerator, b._denominator
    g = gcd(na, db)
    if g > 1:
        na //= g
        db //= g
    g = gcd(nb, da)
    if g > 1:
        nb //= g
        da //= g
    return _mk(na * nb, da * db)


def _cmp(name, f):
    old = _old[name]

    def g(a, b):
        return f(a._numerator * b._denominator, b._numerator * a._denominator) if type(b) is Fraction else old(a, b)
    return g


def install():
    Fraction.__add__, Fraction.__sub__, Fraction.__mul__ = add, sub, mul
    Fraction.__lt__, Fraction.__gt__ = _cmp("__lt__", lambda x, y: x < y), _cmp("__gt__", lambda x, y: x > y)
    Fraction.__le__, Fraction.__ge__ = _cmp("__le__", lambda x, y: x <= y), _cmp("__ge__", lambda x, y: x >= y)


def selftest(n=200000):
    import random
    rng = random.Random(0)
    ops = (("__add__", add), ("__sub__", sub), ("__mul__", mul), ("__lt__", Fraction.__lt__), ("__ge__", Fraction.__ge__))
    bad = 0
    for _ in range(n):
        m = 10 ** rng.choice((1, 3, 9, 30))
        a, b = (Fraction(rng.randint(-m, m), rng.randint(1, m)) for _ in "ab")
        b = rng.choice((b, a, -a, Fraction(rng.randint(-9, 9), a.denominator), 0, 1, rng.randint(-5, 5)))
        for k, f in ops:
            x, y = _old[k](a, b), f(a, b)
            bad += type(x) is not type(y) or x != y or repr(x) != repr(y) or hash(x) != hash(y)
    return bad


if __name__ == "__main__":
    install()
    print("differences from the standard operators:", selftest())
