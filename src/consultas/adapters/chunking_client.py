"""ChunkingClient: what consultas reads of chunking (feature 060), to say what each embeddings experiment embedded.

    GET {chunking}/experiments/{id}   → {id, name, status, chunking: {chunker, tokenizer, max_tokens?, ...}, ...}

A 404 is None (the experiment was deleted); network, timeout or 5xx: ChunkingDown (503); another 4xx: Rejected (502).
"""

import httpx

from common.http import BaseHttpClient, ErrorPolicy, segment
from consultas.models import ChunkingDown, ChunkingExperiment, Rejected

from . import mappers as to

CHUNKING_ERRORS = ErrorPolicy("chunking", ChunkingDown, Rejected)


class ChunkingClient(BaseHttpClient):
    """`path`: chunking's prefix in the server (/chunking)."""

    def __init__(self, client: httpx.Client, path: str) -> None:
        super().__init__(client, path, CHUNKING_ERRORS)

    def experiment(self, id: str) -> ChunkingExperiment | None:
        found = self._get(f"/experiments/{segment(id)}")
        return None if found is None else to.chunking_experiment(found, ChunkingDown)
