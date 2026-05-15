"""
MemoryService — handles all pgvector operations:
  • Store transcript chunk embeddings
  • Semantic similarity search
  • Recurring blocker detection
  • Historical context retrieval
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.models.embedding import TranscriptEmbedding, EMBEDDING_DIM
from backend.services.ai_processor import AIProcessor

if TYPE_CHECKING:
    import uuid

_CHUNK_SIZE = 800       # characters per transcript chunk
_CHUNK_OVERLAP = 100    # character overlap between chunks
_TOP_K = 5             # default number of similar results to return


def _chunk_text(text_body: str) -> list[str]:
    """Split transcript into overlapping chunks for embedding."""
    chunks = []
    start = 0
    while start < len(text_body):
        end = start + _CHUNK_SIZE
        chunks.append(text_body[start:end])
        start += _CHUNK_SIZE - _CHUNK_OVERLAP
    return chunks


class MemoryService:

    def __init__(self):
        self._ai = AIProcessor()

    # ------------------------------------------------------------------
    # Store embeddings for a meeting transcript
    # ------------------------------------------------------------------
    def store_transcript_embeddings(
        self,
        db: Session,
        meeting_id: "uuid.UUID",
        transcript: str,
    ) -> int:
        """Chunk transcript, embed each chunk, store in pgvector. Returns chunk count."""
        chunks = _chunk_text(transcript)
        for idx, chunk in enumerate(chunks):
            embedding = self._ai.embed(chunk)
            record = TranscriptEmbedding(
                meeting_id=meeting_id,
                chunk_index=idx,
                chunk_text=chunk,
                embedding=embedding,
            )
            db.add(record)
        db.commit()
        return len(chunks)

    # ------------------------------------------------------------------
    # Semantic similarity search
    # ------------------------------------------------------------------
    def search_similar(
        self,
        db: Session,
        query: str,
        top_k: int = _TOP_K,
    ) -> list[dict]:
        """
        Embed query and find the top-k most similar transcript chunks.
        Returns list of dicts with chunk_text, meeting_id, similarity.
        """
        query_vec = self._ai.embed(query)
        # pgvector cosine distance operator: <=>
        # Lower distance = more similar; similarity = 1 - distance
        sql = text("""
            SELECT
                te.id,
                te.meeting_id,
                te.chunk_index,
                te.chunk_text,
                te.topic_tag,
                m.title AS meeting_title,
                m.meeting_date,
                1 - (te.embedding <=> CAST(:query_vec AS vector)) AS similarity
            FROM transcript_embeddings te
            JOIN meetings m ON m.id = te.meeting_id
            ORDER BY te.embedding <=> CAST(:query_vec AS vector)
            LIMIT :top_k
        """)
        rows = db.execute(sql, {"query_vec": str(query_vec), "top_k": top_k}).fetchall()
        return [
            {
                "id": str(r.id),
                "meeting_id": str(r.meeting_id),
                "meeting_title": r.meeting_title,
                "meeting_date": str(r.meeting_date),
                "chunk_index": r.chunk_index,
                "chunk_text": r.chunk_text,
                "topic_tag": r.topic_tag,
                "similarity": round(float(r.similarity), 4),
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Retrieve historical context string for AI prompts
    # ------------------------------------------------------------------
    def get_historical_context(self, db: Session, query: str, top_k: int = 3) -> str:
        results = self.search_similar(db, query, top_k=top_k)
        if not results:
            return ""
        parts = []
        for r in results:
            parts.append(
                f"[Meeting: {r['meeting_title']} | Date: {r['meeting_date']} | "
                f"Similarity: {r['similarity']}]\n{r['chunk_text']}"
            )
        return "\n\n---\n\n".join(parts)

    # ------------------------------------------------------------------
    # Recurring blocker detection
    # ------------------------------------------------------------------
    def find_recurring_blockers(
        self,
        db: Session,
        blocker_description: str,
        similarity_threshold: float = 0.80,
    ) -> list[dict]:
        """Return past similar blockers above the similarity threshold."""
        results = self.search_similar(db, blocker_description, top_k=10)
        return [r for r in results if r["similarity"] >= similarity_threshold]
