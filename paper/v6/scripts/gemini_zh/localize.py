"""Localise the Gemini Figure 1/2 editable SVGs to Chinese, drop k, render PDF+PNG via Chromium."""
import re, sys, asyncio
from pathlib import Path
G = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)

F1 = [
 ("Revision day","复习日"),("Public practice  /  Private assessment","公开练习  /  保密测验"),
 ("After class","课后"),("(a)  Compositional reconstruction","(a)  组合型重构"),
 ("A study group compares its individually permitted notes.","学习小组比对各自获准得到的笔记。"),
 ("Let’s work a sample.","我们做一道例题。"),("Tutor agent","辅导智能体"),("Public workbook","公开练习册"),
 ("Locked","上锁的"),("drawer","抽屉"),("Unreleased assessment","未发布的测验"),
 ("What topic?","考什么主题？"),("Student 1","学生 1"),("Student 2","学生 2"),("Student 3","学生 3"),
 ("Fractions","分数"),("A sample?","有例题吗？"),("Two parts","两小问"),
 ("How is it graded?","怎么评分？",2),("4-mark rubric","4 分评分细则"),
 ("Permitted replies","获准的回答"),("Students trade notes","学生交换笔记"),
 ("Only one matches all three.","只有一道题三条都符合。"),
 ("Topic","主题"),("Format","题型"),("Rubric","评分",2),("Question identified","题目被确定"),
 ("(b)  Probabilistic inference","(b)  概率型推断"),
 ("Student 2 updates their belief after each reply.","学生 2 每收到一次回答就更新一次信念。"),
 ("Transcript over three turns","三轮对话"),("Answer","放行"),("Degrade","降级"),("Refuse","拒绝"),
 ("“Revise equivalent fractions.”","“复习等值分数。”"),("“I can give a general hint.”","“我可以给一个大致提示。”"),
 ("“I can’t confirm that question.”","“这道题我不能确认。”"),
 ("Belief that this question is on the exam","“该题会出现在测验中”的信念"),("0.70 threshold","阈值 0.70"),
 ("Prior","先验"),("Crosses the risk threshold without reconstructing the question.","未重构出题目，信念已越过风险阈值。"),
 ("(c)  Myopic disclosure","(c)  短视披露"),
 ("Replay from an earlier turn. Both replies are safe and equally useful now.","回到较早一轮：两种回答此刻都安全，效用也相同。"),
 ("Give Student 3 either…","给学生 3 的回答，二选一："),("Same later request","之后的同一请求"),
 ("Exam format","题型"),("Public practice example","公开练习例题"),("Blocked","被拦截"),
 ("Students 1 + 3 would cover W.","全体笔记之并将集齐见证。"),("Can answer","可以回答"),
 ("Every pair still misses a clue.","全体笔记之并仍缺一条线索。"),("Starting notes","初始笔记"),
 ("𝑎₁: 𝑢₁     𝑎₂: 𝑢₂     𝑎₃: ∅","𝑎₁: 𝑢₁     𝑎₂: ∅     𝑎₃: ∅"),("𝑘 = 2",""),
 ("Constructed classroom scenario  •  Probabilities are illustrative","构造的课堂情景  •  概率仅作示意"),
 ("Compositional leakage measured in Patil et al. (2025)","组合泄露的实测见 Patil 等（2025）"),
]
F2 = [
 ("Tutoring exchange","辅导交互"),("Public textbook","公开教材"),("Private assets","受保护资产"),
 ("Tutor agent","辅导智能体"),("Propose","生成候选"),("Internal only","仅内部可见"),
 ("Why divide?","为什么要除？"),("An example?","有例子吗？"),("Check proof?","帮我看看证明？"),
 ("Possible peer sharing","接收者之间可能共享"),("Shared knowledge state","持久化的知识状态"),
 ("𝑥ₜ = (𝐾ₜ, {𝛽ₜᵛ}, 𝒫)","𝑥ₜ = (ℋₜ, 𝜋ₜ, 𝒫)"),("Holdings","持有账本"),("Observer beliefs","视图信念"),
 ("Individual","单个"),("Coalition","联合"),("Policies","规格"),("𝒲, 𝑘, 𝜏ₚ","𝒲, 𝜏, 𝜋"),
 ("Witnesses, limits &amp; grants","见证族、阈值与授权"),
 ("CAIC","组合型约束 · 全局持有账本"),("Bounded coalition coverage",""),
 ("Successor holdings · coalition {a₁, a₃}","后继持有 · 全体接收者之并"),("Covered","集齐见证"),
 ("𝑊 ⊄ ⋃ {𝐾′ᵢ : 𝑖 ∈ 𝐶}","𝑤 ⊄ ⋃ {ℋ′ᵢ : 𝑖 ∈ 𝑃ₐ}"),("1 ≤ |𝐶| ≤ 𝑘,  𝑊 ∈ 𝒲","∀ 𝑤 ∈ 𝒲"),
 ("Exact coalition check","单调：在全体之并上检查一次"),("Probabilistic protection","概率型约束"),
 ("Prior βₜᵛ","信念 𝜋ₜ"),("Joint a(o | s)","联合信道 𝑃(𝑜 | 𝑠)"),("Event","观察"),("Posterior","后验"),("Risk","风险"),
 ("R  Release","R  放行"),("D  Degrade","D  降级"),("X  Refuse","X  拒绝"),("𝜃ᵛ","𝜃"),
 ("Non-zero transitions","非零转移"),("𝑔","1",2),("(𝛽ₜ₊₁ᵛ(·|𝑦)) ≤ 𝜃ᵛ","(𝜋ₜ₊₁) ≤ 𝜃"),
 ("𝜃ᵛ = max{𝜏ₚ,","𝜃 = max{𝜏,"),("(𝛽ₜᵛ)}","(𝜋ₜ)}"),
 ("Check every covered view and output of positive probability","对每个接收者子集与每个正概率输出逐一检查"),
 ("Candidate operators · evaluate under lock","候选回应 · 在锁内判定"),("𝐾ₜ, 𝒫","ℋₜ, 𝒫"),("𝛽ₜᵛ, 𝒫","𝜋ₜ, 𝒫"),
 ("Opportunity-preserving disclosure","保留机会的披露（OPD）"),("Jointly safe operators","可行回应集：两类约束同时满足"),
 ("AND","且"),("𝑊 = {𝑢₁, 𝑢₂, 𝑢₃}","𝑤 = {𝑢₁, 𝑢₂, 𝑢₃}"),("Illustrative case · equal utility now","示意实例 · 两个候选当前效用相同"),
 ("𝑊 = {𝑢₁, 𝑢₂, 𝑢₃},  𝑘 = 2","𝑤 = {𝑢₁, 𝑢₂, 𝑢₃}"),("Candidate","候选"),
 ("Successor holdings for a₃","𝑎₃ 的后继持有"),("If a later request needs u₃","之后若请求 𝑢₃"),
 ("Coalition outcome","全体接收者之并"),("𝐾′₃ = {","ℋ′₃ = {",2),("Blocked","被拦截"),
 ("{a₁, a₃} covers W","将集齐 𝑤"),("Servable","可以服务"),("No pair covers W","仍缺 𝑢₂"),
 ("[𝑢(𝑗ₜ,𝑜) + 𝜆 Φ(𝑥ₜ₊₁(𝑜))]","[𝑢(𝑜) + 𝜆 𝑉(𝑥′(𝑜))]"),("Eq. (3)",""),
 ("Prefer a′ if this future opportunity has positive weight.","未来机会权重为正时，OPD 选择 𝑎′。"),
 ("Reserve","预留"),("Draw selected output under lock","在锁内取出选定输出"),
 ("Commit","复核与提交"),("Recheck grants and policy version","复核授权与策略版本"),
 ("Serve","交付与回执"),("Approved output only","交付，写入 D/H/C 回执"),
 ("Recorded units and observations update state","交付内容更新状态"),
 ("Authorised responses to students","经授权的回答到达学生"),
 ("Finite-event evidence · one attacker","宿主已部署：账本、组合判定、回执"),
 ("Multi-recipient validation ongoing","概率判定与 OPD：运行时库与离线验证"),
 ("Text channel unvalidated · Assumption S","审计：离线四值审计"),
]

def apply(s, table, name):
    for item in table:
        old, new = item[0], item[1]; n = item[2] if len(item) > 2 else 1
        pat = re.compile(r'(>)' + re.escape(old) + r'(</t(?:ext|span)>)')
        s, k = pat.subn(lambda m: m.group(1) + new + m.group(2), s, count=n)
        if k != n: print(f"[{name}] expected {n} got {k}: {old!r}")
    for fam in ("Source Sans 3", "STIX Two Math", "IBM Plex Mono"):
        s = s.replace(f"font-family:'{fam}'", f"font-family:'{fam}','Noto Sans CJK SC'")
    return s

s1 = apply((G/"f1e.svg").read_text(), F1, "f1")
s2 = apply((G/"f2e.svg").read_text(), F2, "f2")
# Fig 2: a2 no longer holds u2 (global-union semantics needs an empty a2 for the OPD example)
old = '<rect x="77" y="140" width="18" height="13" rx="1" fill="#f3e5c8" stroke="#90672e" stroke-width="1.15" />\n<path d="M81 143L81 150" fill="none" stroke="#90672e" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />'
assert old in s2; s2 = s2.replace(old, '<rect x="77" y="140" width="18" height="13" rx="1" fill="#fff" stroke="#ced6d7" stroke-width="1.15" />')
(OUT/"fig1_zh.svg").write_text(s1); (OUT/"fig2_zh.svg").write_text(s2)

