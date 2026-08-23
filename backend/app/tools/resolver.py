from typing import TypedDict, Optional, List, Dict, Any
from datetime import datetime
from app.config import SNAPSHOT_TIME

class ResolverResult(TypedDict):
    confidence: str # 'confident' or 'uncertain'
    chunks: List[str]
    source_hierarchy: List[str]
    reason: Optional[str]

def _step1_filter_status(raw_chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drops deprecated and internal/ops document chunks."""
    filtered = []
    for chunk in raw_chunks:
        meta = chunk.get("metadata", {})
        if meta.get("status") == "deprecated":
            continue
        if meta.get("doc_type") == "ops_guide":
            continue
        filtered.append(chunk)
    return filtered

def _step2_filter_temporal(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drops chunks whose effective_date is after SNAPSHOT_TIME or which are superseded."""
    filtered = []
    superseding_docs = set()
    
    # Pass 1: find superseding docs present in chunks
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        doc_id = meta.get("doc_id")
        if doc_id:
            superseding_docs.add(doc_id)
            
    # Pass 2: filter
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        
        # Temporal check
        effective_date_str = meta.get("effective_date")
        if effective_date_str:
            try:
                # Handle YYYY-MM-DD
                eff_date = datetime.strptime(effective_date_str, "%Y-%m-%d")
                if eff_date > SNAPSHOT_TIME:
                    continue
            except ValueError:
                pass
                
        # Supersede check
        supersedes = meta.get("supersedes")
        if supersedes and supersedes in superseding_docs:
            pass # this chunk supersedes another, so this chunk is fine
            
        # Is this chunk being superseded?
        is_superseded = False
        doc_id = meta.get("doc_id")
        if doc_id:
            for other in chunks:
                if other.get("metadata", {}).get("supersedes") == doc_id:
                    is_superseded = True
                    break
                
        if is_superseded:
            continue
            
        filtered.append(chunk)
        
    return filtered

def _step3_account_override(chunks: List[Dict[str, Any]], account_id: str) -> List[Dict[str, Any]]:
    """Promotes agreement chunks matching caller's account_id over general policy chunks."""
    valid_chunks = []
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        chunk_acct = meta.get("account_id", "")
        # Drop chunks belonging to other accounts
        if chunk_acct and chunk_acct != account_id:
            continue
        chunk["agreement_override"] = (chunk_acct == account_id)
        valid_chunks.append(chunk)
        
    # Sort chunks: agreement_override=True first, then source_priority ascending
    valid_chunks.sort(key=lambda c: (not c.get("agreement_override"), c.get("metadata", {}).get("source_priority", 99)))
    
    # Find override topics
    override_topics = set()
    for chunk in valid_chunks:
        if chunk.get("agreement_override"):
            tags = chunk.get("metadata", {}).get("topic_tags", "")
            if tags:
                for tag in tags.split(","):
                    tag = tag.strip()
                    if tag:
                        override_topics.add(tag)
                        
    # Filter out general policy chunks that share a topic with an override chunk
    final_chunks = []
    for chunk in valid_chunks:
        if chunk.get("agreement_override"):
            final_chunks.append(chunk)
        else:
            tags = chunk.get("metadata", {}).get("topic_tags", "")
            chunk_topics = {t.strip() for t in tags.split(",") if t.strip()}
            
            # If any topic overlaps with override topics, drop this generic chunk
            if chunk_topics.intersection(override_topics):
                continue
            final_chunks.append(chunk)
            
    return final_chunks

def _step4_detect_conflicts(chunks: List[Dict[str, Any]]) -> tuple[str, Optional[str]]:
    """Detects contradicting chunks on same topic with no clear override. Returns (confidence, reason)."""
    if not chunks:
        return "uncertain", "no valid source found"
        
    # Simplification: if multiple non-agreement chunks on same topic remain, return uncertain
    general_topics = set()
    for chunk in chunks:
        if not chunk.get("agreement_override"):
            tags = chunk.get("metadata", {}).get("topic_tags", "")
            chunk_topics = {t.strip() for t in tags.split(",") if t.strip()}
            for topic in chunk_topics:
                if topic in general_topics:
                    return "uncertain", "conflicting general policies found on same topic"
                general_topics.add(topic)
                
    return "confident", None

def _step5_package_result(chunks: List[Dict[str, Any]], confidence: str, reason: Optional[str]) -> ResolverResult:
    """Builds the ResolverResult with source hierarchy list."""
    if confidence == "uncertain":
        return {
            "confidence": "uncertain",
            "chunks": [],
            "source_hierarchy": [],
            "reason": reason
        }
        
    final_texts = []
    source_hierarchy = []
    
    for chunk in chunks:
        text = chunk.get("text", "") # text content
        meta = chunk.get("metadata", {})
        doc_type = meta.get("doc_type", "document")
        doc_id = meta.get("doc_id", "unknown")
        section = meta.get("section", "unknown section")
        
        # Format hierarchy string
        # mapping agreement_override doc_type to proper names if needed, but doc_type itself is good.
        hierarchy_str = f"{doc_type}: {doc_id} §{section}"
        if hierarchy_str not in source_hierarchy:
            source_hierarchy.append(hierarchy_str)
            
        final_texts.append(text)
        
    return {
        "confidence": "confident",
        "chunks": final_texts,
        "source_hierarchy": source_hierarchy,
        "reason": None
    }

def resolve(raw_chunks: List[Dict[str, Any]], account_id: str) -> ResolverResult:
    """Main entrypoint for the deterministic resolver."""
    chunks = _step1_filter_status(raw_chunks)
    chunks = _step2_filter_temporal(chunks)
    chunks = _step3_account_override(chunks, account_id)
    confidence, reason = _step4_detect_conflicts(chunks)
    return _step5_package_result(chunks, confidence, reason)
