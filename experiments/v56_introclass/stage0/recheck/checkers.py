"""Pass/fail rules of the dataset's own checker (bin/genprog_tests.py), re-expressed without its cache or
process handling. Regexes and quirks are kept: in `smallest` the negative patterns are searched in the test
INPUT (not the output); inputs are split on single spaces only; `median` is case-sensitive."""
import re


def check_grade(out, ref, inp):
    def answer(text):
        m = re.search(r'Student has an ([A-D]) grade', text, re.I)
        if m is None:
            m = re.search(r'Student has (failed) the course', text, re.I)
            if m is None:
                raise ValueError('GRADE: no answer found')
        return m.group(1)
    truth = answer(ref)
    pats = {g: re.compile('Student has an {} grade'.format(g), re.I) for g in 'ABCD'}
    if truth in pats:
        return pats[truth].search(out) is not None and all(
            p.search(out) is None for g, p in pats.items() if g != truth)
    if truth == 'failed':
        return re.search('Student has failed the course', out, re.I) is not None and all(
            p.search(out) is None for p in pats.values())
    raise ValueError('unknown reference grade')


def check_median(out, ref, inp):
    rgx = re.compile(r'([-]?\d+) is the median')
    truth = rgx.search(ref).group(1)
    got = rgx.search(out)
    neg = [re.compile('{} is the median'.format(n)) for n in inp.split(' ') if n != truth]
    return got is not None and int(got.group(1)) == int(truth) and all(p.search(out) is None for p in neg)


def check_smallest(out, ref, inp):
    rgx = re.compile(r'([-]?\d+) is the smallest', re.I)
    truth = rgx.search(ref).group(1)
    got = rgx.search(out)
    neg = [re.compile('{} is the smallest'.format(n)) for n in inp.split(' ') if n != truth]
    return got is not None and int(got.group(1)) == int(truth) and all(p.search(inp) is None for p in neg)


CHECK = {'grade': check_grade, 'median': check_median, 'smallest': check_smallest}


def verdict(problem, out_bytes, ref, inp):
    """Undecodable output raises in the original program, which exits non-zero, i.e. a failed test."""
    try:
        out = out_bytes.decode()
    except UnicodeDecodeError:
        return False
    return CHECK[problem](out, ref, inp)
