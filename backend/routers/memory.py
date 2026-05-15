"""
/memory — semantic search and historical context retrieval via pgvector
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.services.memory_service import MemoryService
from backend.schemas import SemanticSearchRequest

router = APIRouter(prefix="/memory", tags=["Memory"])
_memory = MemoryService()


@router.post("/search")
def semantic_search(payload: SemanticSearchRequest, db: Session = Depends(get_db)):
    """Semantic similarity search over all stored transcript chunks."""
    results = _memory.search_similar(db, payload.query, top_k=payload.top_k)
    return {"query": payload.query, "results": results, "count": len(results)}


@router.get("/context")
def get_context(query: str, top_k: int = 3, db: Session = Depends(get_db)):
    """Retrieve historical context string for a query (used by AI pipeline)."""
    context = _memory.get_historical_context(db, query, top_k=top_k)
    return {"query": query, "context": context}


@router.post("/recurring-blockers")
def find_recurring(query: str, threshold: float = 0.80, db: Session = Depends(get_db)):
    """Find historically similar blockers above similarity threshold."""
    results = _memory.find_recurring_blockers(db, query, similarity_threshold=threshold)
    return {"query": query, "similar_blockers": results, "count": len(results)}
