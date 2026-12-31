"""Texts turned into vectors, for the search in the help articles."""

import os

# onnxruntime reports its use to its maker unless this is set before it is loaded.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
