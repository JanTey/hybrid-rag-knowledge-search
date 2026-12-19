#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

load_pairs_py='
import ast
from pathlib import Path
tree = ast.parse(Path("compare.py").read_text(encoding="utf-8"))
pairs = None
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id == "PAIRS":
                pairs = ast.literal_eval(node.value)
assert pairs is not None, "PAIRS not found in compare.py"
'

python - <<PY | tee run_minilm.txt
${load_pairs_py}
from sentence_transformers import SentenceTransformer
from models import MINILM, REVISIONS
from search import COURSE_DOCS, evaluate

queries, expected = zip(*pairs)
model = SentenceTransformer(MINILM, revision=REVISIONS[MINILM], device="cpu")
evaluate(model, COURSE_DOCS, list(queries), list(expected))
PY

python - <<PY | tee run_mpnet.txt
${load_pairs_py}
from sentence_transformers import SentenceTransformer
from search import COURSE_DOCS, evaluate

queries, expected = zip(*pairs)
model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
    revision="4328cf26390c98c5e3c738b4460a05b95f4911f5",
    device="cpu",
)
evaluate(model, COURSE_DOCS, list(queries), list(expected))
PY

python - <<PY | tee run_e5.txt
${load_pairs_py}
from sentence_transformers import SentenceTransformer
from search import COURSE_DOCS, evaluate

queries, expected = zip(*pairs)
model = SentenceTransformer(
    "intfloat/multilingual-e5-base",
    revision="d128750597153bb5987e10b1c3493a34e5a4502a",
    device="cpu",
)
evaluate(model, COURSE_DOCS, list(queries), list(expected))
PY
