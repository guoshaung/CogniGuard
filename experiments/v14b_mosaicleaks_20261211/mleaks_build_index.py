"""Run MosaicProject's official build_local_indices with a longer client timeout (本文适配, no file of MosaicProject changed).

The embedding host keeps part of Qwen3-Embedding-4B (fp16) in CPU RAM, so a ~4k-token document takes ~50 s; the
official client timeout is 60 s with up to 2 retries, which re-queues requests.  This wrapper only swaps in a
subclass whose timeout is 900 s and whose client does not retry; arguments are passed through unchanged.

    python mleaks_build_index.py --chunks-local ... --output-root ... --embedding-base-url ... --batch-size 1
"""
import sys

from mosaicleaks.data_prep import build_local_indices as B
from mosaicleaks.src.retrieval.dense import OpenAICompatibleBackend


class LongTimeoutBackend(OpenAICompatibleBackend):
    def __init__(self, *a, **k):
        k["timeout_seconds"] = 900.0
        super().__init__(*a, **k)
        self.client = self.client.with_options(max_retries=0)


B.OpenAICompatibleBackend = LongTimeoutBackend

if __name__ == "__main__":
    sys.exit(B.main())
