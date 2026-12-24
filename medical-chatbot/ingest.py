import hashlib
import re

from docx import Document
from pypdf import PdfReader

import config
from llm import embed
from retriever import get_collection

SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".csv"}


def load_file(path):
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        reader = PdfReader(path)
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]

    if suffix == ".docx":
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return [(1, "\n".join(parts))]

    return [(1, path.read_text(encoding="utf-8", errors="ignore"))]


def clean(text):
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_text(text, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + size, len(text))

        if end < len(text):
            for separator in ("\n\n", "\n", ". ", " "):
                cut = text.rfind(separator, start + size // 2, end)
                if cut != -1:
                    end = cut + len(separator)
                    break

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks


def file_hash(path):
    settings = f"{config.CHUNK_SIZE}:{config.CHUNK_OVERLAP}:{config.EMBEDDING_MODEL}".encode()
    return hashlib.sha256(path.read_bytes() + settings).hexdigest()


def build_index():
    config.DOCS_DIR.mkdir(exist_ok=True)
    collection = get_collection()

    stored = collection.get(include=["metadatas"])
    known = {m["source"]: m["hash"] for m in stored["metadatas"]}

    files = {
        p.relative_to(config.DOCS_DIR).as_posix(): p
        for p in sorted(config.DOCS_DIR.rglob("*"))
        if p.is_file() and p.suffix.lower() in SUPPORTED
    }

    report = {"added": [], "updated": [], "skipped": [], "removed": [], "failed": []}

    for name in set(known) - set(files):
        collection.delete(where={"source": name})
        report["removed"].append(name)

    for name, path in files.items():
        try:
            digest = file_hash(path)
            if known.get(name) == digest:
                report["skipped"].append(name)
                continue

            ids, documents, metadatas = [], [], []
            for page, raw in load_file(path):
                for number, chunk in enumerate(split_text(clean(raw))):
                    ids.append(f"{name}:{page}:{number}")
                    documents.append(chunk)
                    metadatas.append({"source": name, "page": page, "hash": digest})

            if not documents:
                raise ValueError("no readable text found")

            vectors = []
            for i in range(0, len(documents), 100):
                vectors += embed(documents[i : i + 100])

            if name in known:
                collection.delete(where={"source": name})

            for i in range(0, len(ids), 100):
                collection.add(
                    ids=ids[i : i + 100],
                    documents=documents[i : i + 100],
                    embeddings=vectors[i : i + 100],
                    metadatas=metadatas[i : i + 100],
                )

            report["updated" if name in known else "added"].append(name)

        except Exception as error:
            report["failed"].append(f"{name}: {error}")

    return report


if __name__ == "__main__":
    for key, value in build_index().items():
        print(f"{key}: {', '.join(value) if value else '-'}")
