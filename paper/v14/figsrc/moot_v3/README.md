# CogniGuard — Figure 1, moot court (v3)

Use CogniGuard_Fig1_Moot_v3.pdf directly. The editable SVG and the PNG preview accompany it. This is a synthetic illustration, not a v33 result, a statement of law or a real competition case.

Rebuild in a fresh directory with Python 3, Inkscape, Nimbus Roman, Liberation Sans, and Poppler:
```sh
python3 v3.py
f=CogniGuard_Fig1_Moot_v3
inkscape "$f.svg" -o "$f.pdf"
pdftoppm -singlefile -scale-to 2880 -png "$f.pdf" "$f"
```

Condition on public oral argument. The hidden rubric fragment is a uniformly distributed pair: start (entry/service) and exception (court closure/incapacity). Each private reply identifies just one coordinate; the two observed replies pick service and incapacity. Other rubric content remains unknown. D's result is binary. Assume Pr(meets standard | both coordinates match D's argument) = .80 and Pr(meets standard | any mismatch) = .20. The displayed probabilities are .35, .50 and .80, not optimal guessing accuracy (.65, .50 and .80). The illustrative bound is .75. D is distinct from both recipients. No group statistics are released.
