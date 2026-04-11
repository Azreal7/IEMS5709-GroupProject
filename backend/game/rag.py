import json
import logging
import math
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from django.conf import settings
from openai import OpenAI


TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fff]{1,4}|[a-z0-9]+", re.IGNORECASE)
LOCAL_EMBEDDING_DIMENSION = 64
INDEX_FILENAME = "xiangqi_knowledge_index.json"
logger = logging.getLogger(__name__)


@dataclass
class KnowledgeChunk:
    id: str
    title: str
    category: str
    tags: list[str]
    content: str
    source: str
    chunk_index: int
    embedding: list[float]

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "tags": self.tags,
            "content": self.content,
            "source": self.source,
            "chunk_index": self.chunk_index,
            "embedding": self.embedding,
        }


def knowledge_dir():
    return Path(settings.RAG_KNOWLEDGE_DIR)


def index_dir():
    return Path(settings.RAG_INDEX_DIR)


def index_path():
    return index_dir() / INDEX_FILENAME


def load_documents():
    documents = []
    base = knowledge_dir()
    if not base.exists():
        return documents

    for path in sorted(base.rglob("*")):
        if path.suffix.lower() == ".json":
            documents.extend(_load_json_documents(path))
        elif path.suffix.lower() == ".md":
            documents.append(_load_markdown_document(path))
    return documents


def chunk_documents(documents):
    chunks = []
    for document in documents:
        pieces = split_content(document.get("content", ""))
        for chunk_index, content in enumerate(pieces):
            chunks.append(
                {
                    "id": document["id"],
                    "title": document["title"],
                    "category": document.get("category", "未分类"),
                    "tags": list(document.get("tags", [])),
                    "content": content,
                    "source": document.get("source", ""),
                    "chunk_index": chunk_index,
                }
            )
    return chunks


def build_index():
    documents = load_documents()
    chunks = chunk_documents(documents)
    embeddings = embed_texts([chunk["content"] for chunk in chunks])

    index_dir().mkdir(parents=True, exist_ok=True)
    payload = {
        "embedding_model": active_embedding_model_name(),
        "vector_backend": vector_backend_name(),
        "chunk_count": len(chunks),
        "document_count": len(documents),
        "chunks": [
            KnowledgeChunk(embedding=embedding, **chunk).to_dict()
            for chunk, embedding in zip(chunks, embeddings)
        ],
    }
    index_path().write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_index():
    path = index_path()
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def retrieve(query, top_k=None):
    index = load_index()
    if not index or not index.get("chunks"):
        return []

    query_vector = embed_texts([query])[0]
    scored = []
    for chunk in index["chunks"]:
        score = cosine_similarity(query_vector, chunk["embedding"])
        if score > 0:
            scored.append(
                {
                    "id": chunk["id"],
                    "title": chunk["title"],
                    "category": chunk["category"],
                    "tags": chunk.get("tags", []),
                    "content": chunk["content"],
                    "source": chunk.get("source", ""),
                    "score": score,
                }
            )
    scored.sort(key=lambda item: (item["score"], item["title"], item["id"]), reverse=True)
    return scored[: top_k or settings.RAG_TOP_K]


def render_context(chunks, max_chars=None):
    if not chunks:
        return ""

    max_chars = max_chars or settings.RAG_MAX_CONTEXT_CHARS
    parts = []
    used = 0
    for chunk in chunks:
        text = (
            f"[{chunk['title']}] 类别：{chunk['category']}；标签：{'、'.join(chunk['tags']) or '无'}；"
            f"内容：{chunk['content']}"
        )
        if used and used + len(text) > max_chars:
            break
        parts.append(text)
        used += len(text)
    return "\n".join(parts)


def reference_titles(chunks):
    seen = set()
    titles = []
    for chunk in chunks:
        if chunk["title"] not in seen:
            seen.add(chunk["title"])
            titles.append(chunk["title"])
    return titles


def split_content(content, max_length=240):
    paragraphs = [item.strip() for item in re.split(r"\n\s*\n", content) if item.strip()]
    if not paragraphs:
        return []

    chunks = []
    current = ""
    for paragraph in paragraphs:
        candidate = paragraph if not current else f"{current}\n{paragraph}"
        if current and len(candidate) > max_length:
            chunks.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def active_embedding_model_name():
    return settings.OPENAI_EMBEDDING_MODEL if settings.OPENAI_API_KEY else "local-hash-v1"


def vector_backend_name():
    return "openai" if settings.OPENAI_API_KEY else "local"


def embed_texts(texts):
    if not texts:
        return []
    if settings.OPENAI_API_KEY:
        try:
            return _embed_with_openai(texts)
        except Exception as exc:
            logger.warning("OpenAI embeddings unavailable, falling back to local hashing: %s", exc)
    return [_local_embedding(text) for text in texts]


def _embed_with_openai(texts):
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
    )
    response = client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]


def _local_embedding(text):
    vector = [0.0] * LOCAL_EMBEDDING_DIMENSION
    for token in TOKEN_PATTERN.findall(text.lower()):
        digest = sha256(token.encode("utf-8")).digest()
        index = digest[0] % LOCAL_EMBEDDING_DIMENSION
        sign = 1.0 if digest[1] % 2 == 0 else -1.0
        weight = 1.0 + (digest[2] / 255.0)
        vector[index] += sign * weight
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def cosine_similarity(left, right):
    if not left or not right or len(left) != len(right):
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def _load_json_documents(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("documents", [])
    documents = []
    for index, item in enumerate(items):
        documents.append(
            {
                "id": item.get("id") or f"{path.stem}-{index}",
                "title": item.get("title") or path.stem,
                "category": item.get("category", "未分类"),
                "tags": list(item.get("tags", [])),
                "content": item.get("content", "").strip(),
                "source": str(path.relative_to(knowledge_dir())),
            }
        )
    return [document for document in documents if document["content"]]


def _load_markdown_document(path):
    text = path.read_text(encoding="utf-8").strip()
    lines = [line.strip() for line in text.splitlines()]
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), path.stem)
    body = "\n".join(line for line in lines if not line.startswith("# ")).strip()
    return {
        "id": path.stem,
        "title": title,
        "category": "Markdown",
        "tags": [],
        "content": body,
        "source": str(path.relative_to(knowledge_dir())),
    }
