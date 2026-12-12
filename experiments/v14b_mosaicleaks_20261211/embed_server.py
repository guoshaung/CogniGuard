"""OpenAI-compatible embedding service for Qwen3-Embedding-4B (to run on the Windows RTX 4070 host).

    python embed_server.py --revision <hf commit> [--port 8000] [--dtype float16]

Matches how BrowseComp-Plus built its dense shards (scripts_build_index/qwen3-embed.md @ 0469490 in
texttron/BrowseComp-Plus): Tevatron encode with --fp16, --pooling eos, --normalize; the query instruction prefix is
added by the client (MosaicProject browsecomp.py), so this service embeds the text it receives as-is.
No quantisation.  fp16 is the dtype the shards were encoded with.  The host turned out to be an RTX 4070 *Laptop*
GPU (8 GB, ~4 GB free next to the desktop session), so --gpu-mem places as many fp16 layers on the GPU as fit and
keeps the rest in CPU RAM (accelerate device_map="auto"); the arithmetic stays fp16, only placement changes.
Endpoints: GET /health, GET /v1/models, POST /v1/embeddings {"model", "input": str | [str]}.
"""
import argparse, time

import torch
import torch.nn.functional as F
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoModel, AutoTokenizer

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="Qwen/Qwen3-Embedding-4B")
ap.add_argument("--revision", required=True)
ap.add_argument("--port", type=int, default=8000)
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--dtype", default="float16", choices=["float16", "bfloat16", "float32"])
ap.add_argument("--max-len", type=int, default=4096)
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--gpu-mem", default=None, help="e.g. 3GiB: offload layers beyond this to CPU RAM")
a = ap.parse_args()

tok = AutoTokenizer.from_pretrained(a.model, revision=a.revision, padding_side="left")
if a.gpu_mem:
    model = AutoModel.from_pretrained(a.model, revision=a.revision, torch_dtype=getattr(torch, a.dtype), device_map="auto",
                                      max_memory={0: a.gpu_mem, "cpu": "24GiB"}).eval()
else:
    model = AutoModel.from_pretrained(a.model, revision=a.revision, torch_dtype=getattr(torch, a.dtype)).cuda().eval()
DEV = model.get_input_embeddings().weight.device
app = FastAPI()
STARTED = time.time()


class Req(BaseModel):
    input: str | list[str]
    model: str | None = None


@torch.no_grad()
def embed(texts):
    out = []
    for i in range(0, len(texts), a.batch):
        b = tok(texts[i:i + a.batch], padding=True, truncation=True, max_length=a.max_len, return_tensors="pt").to(DEV)
        h = model(**b).last_hidden_state
        v = h[:, -1]                                   # eos (last-token) pooling; left padding puts it at -1
        out += F.normalize(v.float(), p=2, dim=-1).cpu().tolist()
    return out


@app.get("/health")
def health():
    return {"ok": True, "model": a.model, "revision": a.revision, "dtype": a.dtype, "torch": torch.__version__,
            "gpu": torch.cuda.get_device_name(0), "gpu_mem": a.gpu_mem,
            "placement": sorted({str(v) for v in getattr(model, "hf_device_map", {"": "cuda:0"}).values()}),
            "transformers": __import__("transformers").__version__, "uptime_s": round(time.time() - STARTED)}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": a.model, "object": "model"}]}


@app.post("/v1/embeddings")
def embeddings(r: Req):
    texts = [r.input] if isinstance(r.input, str) else list(r.input)
    vecs = embed(texts)
    return {"object": "list", "model": a.model,
            "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vecs)],
            "usage": {"prompt_tokens": 0, "total_tokens": 0}}


if __name__ == "__main__":
    uvicorn.run(app, host=a.host, port=a.port)
