import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.extracted_data import ReferenceChunk, ReferenceDocument
from app.services.document_service import parse_document_file

TOKEN_RE = re.compile(r"[a-z0-9]{2,}", re.IGNORECASE)
CLAUSE_RE = re.compile(r"(?:clause|section|table|para)\s+([0-9]+(?:\.[0-9]+)*)", re.IGNORECASE)


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def _index_reference_chunks(db: Session, ref_doc: ReferenceDocument, parsed: Dict[str, Any]) -> int:
    db.query(ReferenceChunk).filter(ReferenceChunk.reference_document_id == ref_doc.id).delete()
    chunks_created = 0
    for page in parsed["pages"]:
        text = (page.get("text_content") or "").strip()
        if not text:
            continue
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        if not paragraphs:
            paragraphs = [text]

        for para in paragraphs:
            clause_match = CLAUSE_RE.search(para)
            clause_id = clause_match.group(0) if clause_match else None
            tokens = list(dict.fromkeys(_tokenize(para)))[:40]
            chunk = ReferenceChunk(
                reference_document_id=ref_doc.id,
                section=page.get("section_title") or f"Page {page['page_number']}",
                clause_id=clause_id,
                page_number=page["page_number"],
                content=para[:2000],
                keywords_json=tokens,
            )
            db.add(chunk)
            chunks_created += 1
    return chunks_created


def ingest_reference_document(
    db: Session,
    file_path: Path,
    file_ext: str,
    title: str,
    issuing_organization: str,
    document_code: str,
    version_date: str,
    original_filename: str,
    file_hash: str = "",
    is_authorized: bool = True,
) -> ReferenceDocument:
    """Parse an authorized technical reference document and index its chunks for grounded RAG."""
    if file_hash:
        dup = db.query(ReferenceDocument).filter(ReferenceDocument.file_hash == file_hash).first()
        if dup:
            raise ValueError(f"Duplicate reference document: matches existing '{dup.document_code} — {dup.title}'.")

    parsed = parse_document_file(file_path, file_ext)
    ref_doc = ReferenceDocument(
        title=title,
        issuing_organization=issuing_organization,
        document_code=document_code,
        version_date=version_date,
        filename=original_filename,
        file_hash=file_hash,
        storage_path=str(file_path),
        page_count=parsed["page_count"],
        is_authorized=is_authorized,
        chunks_count=0,
    )
    db.add(ref_doc)
    db.flush()

    ref_doc.chunks_count = _index_reference_chunks(db, ref_doc, parsed)
    db.commit()
    db.refresh(ref_doc)
    return ref_doc


def update_and_reindex_reference(
    db: Session,
    ref_doc: ReferenceDocument,
    title: Optional[str] = None,
    issuing_organization: Optional[str] = None,
    document_code: Optional[str] = None,
    version_date: Optional[str] = None,
    is_authorized: Optional[bool] = None,
    new_file_path: Optional[Path] = None,
    new_file_ext: Optional[str] = None,
    new_filename: Optional[str] = None,
    new_hash: Optional[str] = None,
) -> ReferenceDocument:
    """Update reference metadata or replace file and re-index chunks."""
    if title is not None:
        ref_doc.title = title
    if issuing_organization is not None:
        ref_doc.issuing_organization = issuing_organization
    if document_code is not None:
        ref_doc.document_code = document_code
    if version_date is not None:
        ref_doc.version_date = version_date
    if is_authorized is not None:
        ref_doc.is_authorized = is_authorized

    if new_file_path and new_file_ext:
        parsed = parse_document_file(new_file_path, new_file_ext)
        ref_doc.storage_path = str(new_file_path)
        ref_doc.filename = new_filename or new_file_path.name
        ref_doc.file_hash = new_hash or ""
        ref_doc.page_count = parsed["page_count"]
        ref_doc.chunks_count = _index_reference_chunks(db, ref_doc, parsed)

    db.commit()
    db.refresh(ref_doc)
    return ref_doc


def search_reference_chunks(
    db: Session,
    query: str,
    top_k: int = 3,
    min_score: float = 0.12,
) -> List[Dict[str, Any]]:
    """
    Smooth TF-IDF cosine similarity search over uploaded authorized ReferenceChunks.
    Filters strictly to is_authorized=True and returns [] below min_score — never fabricates citations.
    """
    ref_docs = {
        r.id: r
        for r in db.query(ReferenceDocument).filter(ReferenceDocument.is_authorized.is_(True)).all()
    }
    if not ref_docs:
        return []

    chunks = (
        db.query(ReferenceChunk)
        .filter(ReferenceChunk.reference_document_id.in_(list(ref_docs.keys())))
        .all()
    )
    if not chunks:
        return []

    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    num_docs = len(chunks)
    df: Counter[str] = Counter()
    chunk_tokens_list: List[List[str]] = []
    for ch in chunks:
        toks = _tokenize(ch.content + " " + (ch.section or "") + " " + (ch.clause_id or ""))
        chunk_tokens_list.append(toks)
        for t in set(toks):
            df[t] += 1

    q_tf = Counter(q_tokens)
    q_vec = {
        t: (1.0 + math.log(c)) * (1.0 + math.log((num_docs + 1) / (df.get(t, 0) + 1)))
        for t, c in q_tf.items()
    }
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: List[Dict[str, Any]] = []
    for ch, toks in zip(chunks, chunk_tokens_list):
        if ch.reference_document_id not in ref_docs or not toks:
            continue
        c_tf = Counter(toks)
        dot = 0.0
        c_norm_sq = 0.0
        for t, c in c_tf.items():
            w = (1.0 + math.log(c)) * (1.0 + math.log((num_docs + 1) / (df.get(t, 0) + 1)))
            c_norm_sq += w * w
            if t in q_vec:
                dot += w * q_vec[t]
        c_norm = math.sqrt(c_norm_sq) or 1.0
        score = dot / (q_norm * c_norm)
        if score >= min_score:
            ref_doc = ref_docs[ch.reference_document_id]
            scored.append({
                "reference_title": ref_doc.title,
                "document_code": ref_doc.document_code,
                "issuing_organization": ref_doc.issuing_organization,
                "section": ch.section or f"Page {ch.page_number}",
                "clause_id": ch.clause_id,
                "page_number": ch.page_number,
                "excerpt": ch.content[:450],
                "source": ref_doc.filename,
                "score": round(score, 3),
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
