"""OpenAI calls: JSON answers validated with Pydantic (one repair retry), and embeddings."""

from typing import TypeVar

from pydantic import BaseModel, ValidationError

from . import config

T = TypeVar("T", bound=BaseModel)
_client = None


def enabled() -> bool:
    return bool(config.OPENAI_API_KEY)


def _get_client():
    global _client
    if not enabled():
        raise RuntimeError("Set OPENAI_API_KEY in .env to use the AI steps.")
    if _client is None:
        from openai import OpenAI

        _client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=config.LLM_TIMEOUT, max_retries=2)
    return _client


def chat_json(system: str, user: str, schema: type[T], repair_attempts: int = 1) -> T:
    """Ask for JSON and validate it. On a schema error, send the error back once for a fix."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last_error: Exception | None = None
    for _ in range(repair_attempts + 1):
        resp = _get_client().chat.completions.create(
            model=config.LLM_MODEL,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        text = resp.choices[0].message.content or ""
        try:
            return schema.model_validate_json(text)
        except ValidationError as e:
            last_error = e
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": f"The JSON does not match the schema:\n{e}\nReturn the corrected JSON only."},
            ]
    raise RuntimeError(f"AI answer did not match the schema after a retry: {last_error}")


def embed(texts: list[str]) -> list[list[float]]:
    resp = _get_client().embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
    return [d.embedding for d in resp.data]


def embed_cached(texts: list[str]) -> list[list[float]]:
    """Embeddings cached by model + text hash, so unchanged texts are never embedded twice."""
    import hashlib
    import json

    path = config.EMBED_CACHE
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    key = lambda t: hashlib.sha1(f"{config.EMBEDDING_MODEL}|{t}".encode()).hexdigest()  # noqa: E731
    missing = [t for t in dict.fromkeys(texts) if key(t) not in cache]
    for i in range(0, len(missing), 100):  # batches of 100
        batch = missing[i:i + 100]
        for t, vec in zip(batch, embed(batch)):
            cache[key(t)] = vec
    if missing:
        path.write_text(json.dumps(cache), encoding="utf-8")
    return [cache[key(t)] for t in texts]
