"""The multilingual E5 model (MIT licence), run on this machine's processor.

Chosen by measurement: see `evals/retrieval/report.md`.
"""

import math
from collections.abc import Sequence
from typing import Final, cast

import numpy as np
from huggingface_hub import hf_hub_download  # pyright: ignore[reportUnknownVariableType]
from numpy.typing import NDArray
from onnxruntime import InferenceSession  # pyright: ignore[reportMissingTypeStubs]
from tokenizers import Tokenizer

from resolvr.infrastructure.embeddings.text_embedder import Vector

MODEL: Final = "intfloat/multilingual-e5-small"
# A fixed revision: another file would make the stored vectors meaningless.
REVISION: Final = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
MAX_TOKENS: Final = 512


class E5Embedder:
    """Loading downloads the model once (118 MB) and takes a moment, so share one object."""

    def __init__(self) -> None:
        tokenizer_file = hf_hub_download(MODEL, "tokenizer.json", revision=REVISION)
        model_file = hf_hub_download(MODEL, "onnx/model_qint8_avx512_vnni.onnx", revision=REVISION)
        self._tokenizer = Tokenizer.from_file(tokenizer_file)
        self._tokenizer.enable_truncation(MAX_TOKENS)  # pyright: ignore[reportUnknownMemberType]
        self._session = InferenceSession(model_file, providers=["CPUExecutionProvider"])

    # The model was trained with these prefixes and needs them.
    def embed_question(self, question: str) -> Vector:
        return self._embed(f"query: {question}")

    def embed_passages(self, passages: Sequence[str]) -> list[Vector]:
        return [self._embed(f"passage: {passage}") for passage in passages]

    def _embed(self, text: str) -> Vector:
        ids = np.array([self._tokenizer.encode(text).ids], dtype=np.int64)
        inputs = {
            "input_ids": ids,
            "attention_mask": np.ones_like(ids),
            "token_type_ids": np.zeros_like(ids),
        }
        # The three libraries type their values only in part; `Vector` is what comes out.
        outputs = cast(
            "list[NDArray[np.float32]]",
            self._session.run(None, inputs),  # pyright: ignore[reportUnknownMemberType]
        )
        meaning: NDArray[np.float32] = np.mean(outputs[0][0], axis=0)
        length = math.sqrt(float(np.dot(meaning, meaning)))
        return [float(value) / length for value in meaning]
