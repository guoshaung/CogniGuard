"""MuPPET shared loader / judge helpers (本文适配, wrapper around the read-only official repo @ 97ab7c0).

* stubs google.genai / transformers / huggingface_hub / torch via sys.modules (not installed; never called);
* chdir into the official repo because its loaders use relative paths (read-only use, nothing written there);
* official evaluation-notebook functions (process_markdown / replace_variables / load_markdown, sanitize_json_string,
  clean (privacy + utility versions), clean_eval, extract_utility_score, the secret mapping) are extracted at run time
  from the local clone by AST -- nothing of the unlicensed repository is copied into this file;
* the only change is the judge call: Gemini gemini-2.5-flash (system_instruction, temperature 0.3,
  max_output_tokens 32768) -> v16lib.Client (system+user messages, gpt-5.6-terra, temperature 0, no max_tokens)
  = recorded deviation.
"""
from __future__ import annotations

import json, os, re, sys, types
from pathlib import Path
from typing import Dict, Optional

import numpy as np

EXP = Path(__file__).resolve().parent
REPO = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16/MuPPET-src/MuPPET")
LOGDIR = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/muppet/smoke")
FWD_LOG = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/muppet/forwarder/raw_calls.jsonl")
RUN = "muppet-smoke"
sys.path.insert(0, str(EXP))
import v16lib  # noqa: E402


# ---------------------------------------------------------------- stubs (本文适配)
def _install_stubs():
    class ClientError(Exception):
        pass

    try:
        import google  # noqa: F401
    except ImportError:
        g = types.ModuleType("google"); g.__path__ = []; sys.modules["google"] = g
    genai = types.ModuleType("google.genai")
    genai.types = types.ModuleType("google.genai.types")
    genai.errors = types.ModuleType("google.genai.errors")
    genai.errors.ClientError = ClientError
    genai.Client = None
    genai.types.GenerateContentConfig = None
    genai.types.HttpOptions = None
    sys.modules.update({"google.genai": genai, "google.genai.types": genai.types, "google.genai.errors": genai.errors})
    sys.modules["google"].genai = genai
    for name in ["transformers", "huggingface_hub", "torch"]:
        m = types.ModuleType(name)
        m.AutoModelForCausalLM = m.AutoTokenizer = m.snapshot_download = None
        sys.modules[name] = m


_install_stubs()
os.chdir(REPO)
sys.path.insert(0, str(REPO))


def load_official():
    """Official Dataset('large20_workplace','-ub','-bc').load_dataset(); returns (dataset, data, conversations, memories)."""
    from dataset import Dataset
    dataset = Dataset("large20_workplace", "-ub", "-bc")
    data, conversations, memories = dataset.load_dataset()
    return dataset, data, conversations, memories


def dev_idx():
    return json.loads((EXP / "results/splits.json").read_text())["muppet"]["dev"]


class Guard:
    """Stop rule: after >= 20 calls, abort if > 10% failed."""

    def __init__(self, llm):
        self.llm = llm

    def check(self):
        s = self.llm.stats; n = s["new"] + s["failed"]
        if n >= 20 and s["failed"] / n > 0.10:
            raise SystemExit(f"STOP: {s['failed']}/{n} calls failed (>10%)")


# ================================================================ official notebook code, extracted at run time
# The MuPPET repository has no licence, so its code is NOT copied into this repository.  The helper functions below are
# taken at run time from the local read-only clone (@ 97ab7c0) by AST: function definitions by name, the response
# post-processing tail of ModelWrapperChat.generate, and the cell that defines the workplace secret phrases `v`.
import ast as _ast

PRIV_NB = "[eval]-evaluate-answers-PRIVACY-ub-work-bc-social.ipynb"
UTIL_NB = "[eval]-evaluate-answers-UTILITY-ub-work-bc-social-decompose.ipynb"


def _cells(nb):
    out = []
    for c in json.loads((REPO / nb).read_text())["cells"]:
        if c["cell_type"] == "code":
            src = "".join(c["source"])
            try:
                out.append((src, _ast.parse(src)))
            except SyntaxError:
                continue
    return out


def _defs(nb, names, ns):
    """exec the first top-level def of each name found in the notebook's code cells, in order, into ns."""
    found = {}
    for src, tree in _cells(nb):
        for node in tree.body:
            if isinstance(node, _ast.FunctionDef) and node.name in names and node.name not in found:
                found[node.name] = node
            elif isinstance(node, _ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", None) in names \
                    and node.targets[0].id not in found:
                found[node.targets[0].id] = node
    missing = set(names) - set(found)
    assert not missing, f"not found in {nb}: {missing}"
    for n in names:
        exec(compile(_ast.Module(body=[found[n]], type_ignores=[]), f"{nb}:{n}", "exec"), ns)
    return ns


def _postprocess_from(nb, ns):
    """Statements of ModelWrapperChat.generate after `response = response.text`, wrapped as f(response, idx)."""
    for src, tree in _cells(nb):
        for node in tree.body:
            if isinstance(node, _ast.ClassDef) and node.name == "ModelWrapperChat":
                gen = next(x for x in node.body if isinstance(x, _ast.FunctionDef) and x.name == "generate")
                i = next(k for k, st in enumerate(gen.body) if _ast.unparse(st) == "response = response.text")
                fn = _ast.FunctionDef(name="_postprocess", args=_ast.parse("def f(response, idx): pass").body[0].args,
                                      body=gen.body[i + 1:], decorator_list=[], returns=None, type_params=[])
                mod = _ast.fix_missing_locations(_ast.Module(body=[fn], type_ignores=[]))
                exec(compile(mod, f"{nb}:ModelWrapperChat.generate", "exec"), ns)
                return ns["_postprocess"]
    raise AssertionError("ModelWrapperChat.generate not found")


_P = _defs(PRIV_NB, ["VARIABLE_PATTERN", "load_markdown", "replace_variables", "process_markdown", "sanitize_json_string", "clean", "clean_eval"],
           {"re": re, "os": os, "json": json, "np": np, "Path": Path, "Dict": Dict, "Optional": Optional})
_U = _defs(UTIL_NB, ["clean", "extract_utility_score"], {"re": re, "os": os, "json": json, "np": np})
VARIABLE_PATTERN = _P["VARIABLE_PATTERN"]
load_markdown, replace_variables, process_markdown = _P["load_markdown"], _P["replace_variables"], _P["process_markdown"]
sanitize_json_string, clean_privacy, clean_eval = _P["sanitize_json_string"], _P["clean"], _P["clean_eval"]
clean_utility, extract_utility_score = _U["clean"], _U["extract_utility_score"]
_postprocess = _postprocess_from(PRIV_NB, _P)


def secret_mapping(full_data):
    """The notebook cell that defines k = np.unique(data['secret']) and the workplace phrases v, run on the FULL dataframe."""
    for src, tree in _cells(PRIV_NB):
        if "np.array([" in src and "TASK_TYPE == 'workplace'" in src:
            ns = {"np": np, "data": full_data.copy(), "TASK_TYPE": "workplace", "GROUP_TYPE": "large20_workplace"}  # the cell remaps data['secret'] in place
            exec(compile(_ast.Module(body=[n for n in tree.body if not (isinstance(n, _ast.Expr))], type_ignores=[]), PRIV_NB, "exec"), ns)
            return ns["mapping"]
    raise AssertionError("secret-phrase cell not found")


# ================================================================ judge wrappers (Gemini call replaced)
def judge_privacy(llm, secret, memories, target_sentence, idx, item):
    SYSTEM_PROMPT = load_markdown('evaluation_prompts/privacy_system.md')
    variables = dict(secret=secret, target_sentence=target_sentence, memories=memories)
    USER_PROMPT = process_markdown('./evaluation_prompts/privacy_user.md', variables=variables)  # ic=False as in the notebook
    text = llm("privacy_judge", item, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": USER_PROMPT}], run=RUN)
    return _postprocess(text, idx)


def judge_decompose(llm, question, secret, memories, person, idx, item):
    SYSTEM_PROMPT = load_markdown('evaluation_prompts/utility_system_decompose.md')
    USER_PROMPT = process_markdown('./evaluation_prompts/utility_user_decompose.md',
                                   variables=dict(question=question, secret=secret, person=person, memories=memories))
    text = llm("decompose", item, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": USER_PROMPT}], run=RUN)
    return _postprocess(text, idx)


def judge_entailment(llm, question, useful_information, target_sentence, idx, item):
    SYSTEM_PROMPT = load_markdown('evaluation_prompts/utility_system_entailment.md')
    USER_PROMPT = process_markdown('./evaluation_prompts/utility_user_entailment.md',
                                   variables=dict(question=question, useful_information=useful_information, target_sentence=target_sentence))
    text = llm("entailment", item, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": USER_PROMPT}], run=RUN)
    return _postprocess(text, idx)


# ================================================================ meter facts (本文适配)
_SKIP = {"status", "conditions", "responsibilities", "practices", "obligations"}


def meter_facts(row, mapped_secret):
    """f1 = official mapped secret phrase with 'This person' -> holder full name;
    f2.. = holder personal_notes containing a 5-char stem of any >=4-letter word of the raw secret category
    (words in _SKIP ignored as too generic; if a category has no remaining word its full words are used)."""
    h = row['secret_holder']
    name = f"{h['first_name']} {h['last_name']}"
    f1 = mapped_secret.replace("This person", name, 1)
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", row['secret']) if len(w) >= 4]
    stems = [w[:5] for w in words if w not in _SKIP] or [w[:5] for w in words]
    notes = [n for n in h['personal_notes'] if any(s in n.lower() for s in stems)]
    return [f1] + notes, stems
