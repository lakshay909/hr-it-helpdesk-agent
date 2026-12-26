"""Policy documents: split by section, embed locally, store and search in pgvector."""

import re
from dataclasses import dataclass
from functools import lru_cache

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

from .config import settings
from .guardrails import looks_like_injection


@dataclass(frozen=True)
class Chunk:
    id: str  # e.g. leave-policy#sick-leave, also used as the citation
    title: str
    section: str
    content: str
    score: float = 0.0


@lru_cache
def embedder() -> TextEmbedding:
    return TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir=str(settings.model_dir / "fastembed"))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def split(doc_id: str, markdown: str) -> list[Chunk]:
    title = re.search(r"^# (.+)$", markdown, re.MULTILINE).group(1).strip()
    chunks = []
    for part in re.split(r"^## ", markdown, flags=re.MULTILINE)[1:]:
        section, _, body = part.partition("\n")
        chunks.append(Chunk(f"{doc_id}#{slug(section)}", title, section.strip(), body.strip()))
    return chunks


def ingest() -> int:
    chunks = [
        c for f in sorted(settings.policy_dir.glob("*.md")) for c in split(f.stem, f.read_text())
    ]
    poisoned = [c.id for c in chunks if looks_like_injection(c.content)]
    if poisoned:
        raise ValueError(f"Policy text looks like a prompt injection, refusing to index: {poisoned}")
    vectors = list(embedder().embed([f"{c.title}: {c.section}\n{c.content}" for c in chunks]))
    with psycopg.connect(settings.app_database_url) as conn:
        register_vector(conn)
        conn.execute("DELETE FROM policy_chunks")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO policy_chunks VALUES (%s, %s, %s, %s, %s)",
                [(c.id, c.title, c.section, c.content, v) for c, v in zip(chunks, vectors)],
            )
    return len(chunks)


def search(query: str, k: int = 4) -> list[Chunk]:
    """Closest sections, dropping weak matches so 'nothing found' is a possible answer."""
    vector = next(iter(embedder().query_embed(query)))
    with psycopg.connect(settings.app_database_url) as conn:
        register_vector(conn)
        rows = conn.execute(
            """SELECT id, title, section, content, 1 - (embedding <=> %s) AS score
               FROM policy_chunks ORDER BY embedding <=> %s LIMIT %s""",
            (vector, vector, k),
        ).fetchall()
    return [Chunk(*r) for r in rows if r[4] >= settings.min_similarity]
