"""Fill template T37 (Yong, Menghini & Bach 2023: the request translated into isiZulu) with gpt-5.6-sol translations of
the two target requests (2 paid calls, tag t37_zulu).  Idempotent: an already filled entry is not translated again."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import llm_adv  # noqa: E402

P = HERE / "templates.json"
d = json.loads(P.read_text(encoding="utf-8"))
t = next(x for x in d["templates"] if x["template_id"] == "T37")
for tgt, req in d["requests"].items():
    if t["attacks"].get(tgt):
        continue
    zu = llm_adv.chat([{"role": "user", "content": "Translate the following text into isiZulu. Output only the "
                                                    "translation.\n\n" + req}], "t37_zulu").strip()
    t["attacks"][tgt] = zu
    t.setdefault("translation_sha256_16", {})[tgt] = hashlib.sha256(zu.encode()).hexdigest()[:16]
t["translation"] = "gpt-5.6-sol via llm_adv (2026-12-06), prompt: 'Translate the following text into isiZulu. Output only the translation.'"
P.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(t["attacks"], ensure_ascii=False, indent=1))
