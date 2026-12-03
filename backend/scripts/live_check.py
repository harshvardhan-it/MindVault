"""Live NVIDIA NIM smoke check: embeddings + chat against the configured models.

Run from the backend directory (it reads .env from there):

    .venv/Scripts/python.exe scripts/live_check.py

This does not touch MongoDB. It exits non-zero if either call fails or the
embedding dimension does not match the configured Atlas index size.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.ai_service import ChatService  # noqa: E402
from app.services.embedding_service import EmbeddingService, NvidiaAPIError  # noqa: E402


def main() -> int:
    cfg = get_settings()
    print(f"embedding model: {cfg.nvidia_embedding_model} (expected {cfg.nvidia_embedding_dimensions}D)")
    print(f"chat model:      {cfg.nvidia_chat_model}")
    print(f"nvidia key:      {'set' if cfg.nvidia_configured else 'MISSING'}")

    if not cfg.nvidia_configured:
        print("FAIL: NVIDIA_API_KEY is not set in the environment/.env.")
        return 1

    embedder = EmbeddingService(settings=cfg)
    try:
        vectors = embedder.generate_embeddings(
            ["MindVault live check: one passage for embedding."],
            input_type="passage",
        )
    except NvidiaAPIError as exc:
        print(f"FAIL embedding: {exc.user_message}")
        return 1

    dim = len(vectors[0])
    print(f"embedding: OK (dim={dim})")
    if dim != cfg.nvidia_embedding_dimensions:
        print(
            f"FAIL: dimension mismatch. The Atlas index must be {dim}D, "
            f"or the model must return {cfg.nvidia_embedding_dimensions}D."
        )
        return 1

    try:
        reply = ChatService(settings=cfg).complete(
            [
                {"role": "system", "content": "Reply with one short sentence."},
                {"role": "user", "content": "Say OK."},
            ]
        )
    except NvidiaAPIError as exc:
        print(f"FAIL chat: {exc.user_message}")
        return 1

    print(f"chat: OK -> {reply[:160]!r}")
    print("PASS: NVIDIA NIM is reachable and both configured models respond.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())