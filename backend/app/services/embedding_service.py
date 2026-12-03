"""Text chunking and NVIDIA NIM embedding generation service."""

import hashlib
import logging
import math
import time
from typing import Any, Literal, Optional

import httpx

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class NvidiaAPIError(Exception):
    """Raised when NVIDIA NIM API is unconfigured, unreachable, or returns an error."""

    def __init__(self, user_message: str, status_code: int = 502) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code


def compute_content_hash(title: str, content: str) -> str:
    """Compute a deterministic hash used to avoid duplicate re-indexing."""
    normalized = f"{title.strip()}\n{content.strip()}".encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def chunk_text(text: str, max_words: int = 280, overlap_words: int = 45, max_chars: int = 1500) -> list[str]:
    """Split text into overlapping chunks safely bounded under the 512-token NVIDIA limit."""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []

    words = cleaned.split(" ")
    if len(words) <= max_words and len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = max(1, max_words - overlap_words)

    while start < len(words):
        end = min(len(words), start + max_words)
        candidate = " ".join(words[start:end])
        while len(candidate) > max_chars and end > start + 20:
            end -= 20
            candidate = " ".join(words[start:end])
        if candidate.strip():
            chunks.append(candidate.strip())
        if end >= len(words):
            break
        start += max(1, (end - start) - overlap_words)
        if start <= 0:
            start += step

    return chunks


class EmbeddingService:
    """Client wrapper for NVIDIA NIM text embeddings."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def generate_embeddings(
        self,
        texts: list[str],
        input_type: Literal["passage", "query"] = "passage",
    ) -> list[list[float]]:
        """Call NVIDIA embeddings endpoint with bounded retries and safe error handling."""
        if not texts:
            return []
        if not self.settings.nvidia_configured:
            raise NvidiaAPIError(
                "NVIDIA_API_KEY is not configured. Add a valid NVIDIA API key to generate embeddings.",
                status_code=503,
            )

        url = f"{self.settings.nvidia_base_url.rstrip('/')}/embeddings"
        headers = {
            "Authorization": f"Bearer {self.settings.nvidia_api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        all_vectors: list[list[float]] = []
        batch_size = 16
        truncated = False
        expected_dims = self.settings.nvidia_embedding_dimensions
        for idx in range(0, len(texts), batch_size):
            batch = texts[idx : idx + batch_size]
            payload: dict[str, Any] = {
                "input": batch,
                "model": self.settings.nvidia_embedding_model,
                "input_type": input_type,
                "encoding_format": "float",
                "truncate": "END",
            }
            data = self._post_with_retry(url, headers, payload)
            items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
            if len(items) != len(batch):
                raise NvidiaAPIError("NVIDIA embedding response count did not match request batch.")
            for item in items:
                vector = item.get("embedding")
                if not isinstance(vector, list) or not vector:
                    raise NvidiaAPIError("NVIDIA embedding response contained an empty vector.")
                values = [float(v) for v in vector]
                if len(values) < expected_dims:
                    raise NvidiaAPIError(
                        f"Embedding returned {len(values)} dimensions, expected at least {expected_dims}."
                    )
                if len(values) > expected_dims:
                    # Model cards for dynamic-dimension models recommend truncating
                    # to the target size and re-normalizing before cosine use.
                    truncated = True
                    values = values[:expected_dims]
                norm = math.sqrt(sum(value * value for value in values))
                if norm == 0:
                    raise NvidiaAPIError("Embedding service returned a zero vector.")
                all_vectors.append([value / norm for value in values])

        if truncated:
            logger.warning(
                "Embeddings were truncated to %d dimensions and re-normalized.",
                expected_dims,
            )

        return all_vectors

    def _post_with_retry(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        max_attempts = 3
        backoff = 1.0
        for attempt in range(1, max_attempts + 1):
            try:
                with httpx.Client(timeout=self.settings.nvidia_request_timeout_seconds) as client:
                    response = client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException as exc:
                logger.warning("NVIDIA embedding timeout on attempt %d", attempt)
                if attempt == max_attempts:
                    raise NvidiaAPIError("NVIDIA embedding service timed out. Please try again.", 504) from exc
                time.sleep(backoff)
                backoff *= 2
                continue
            except httpx.RequestError as exc:
                logger.error("NVIDIA embedding network error: %s", exc)
                raise NvidiaAPIError("Could not reach NVIDIA embedding service.", 502) from exc

            if response.status_code == 200:
                return response.json()

            if response.status_code in (429, 502, 503, 504) and attempt < max_attempts:
                logger.warning("NVIDIA embedding transient status %d; retrying.", response.status_code)
                time.sleep(backoff)
                backoff *= 2
                continue

            if response.status_code in (401, 403):
                raise NvidiaAPIError("NVIDIA API authentication failed. Verify NVIDIA_API_KEY.", 502)
            if response.status_code == 429:
                raise NvidiaAPIError("NVIDIA API rate limit reached. Please retry shortly.", 429)

            logger.error("NVIDIA embedding API returned HTTP %d: %s", response.status_code, response.text[:300])
            raise NvidiaAPIError(
                f"NVIDIA embedding service returned an error (HTTP {response.status_code}).",
                502,
            )

        raise NvidiaAPIError("NVIDIA embedding service failed after retries.", 502)
