from langchain_core.tools import Tool
from sentence_transformers import SentenceTransformer
from app.models.context import ToolContext
from app.db.chroma_db import get_collection
from app.db.session_store import add_tool_call
from app.tools.resolver import resolve
from app.config import EMBEDDING_MODEL, CHROMA_TOP_K

# Load the sentence transformer model once at the module level for performance
_encoder = SentenceTransformer(EMBEDDING_MODEL)

def make_search_documents_tool(ctx: ToolContext) -> Tool:
    """Factory function that returns the search_documents Tool bound to the specific ToolContext."""
    
    def search_documents(query: str) -> str:
        """
        Search ParcelPilot policy documents, SOPs, and customer agreements.
        Use this tool to find information about cancellation fees, shipping policies, and operational procedures.
        """
        # 1. Log the tool call for session tracing
        add_tool_call(ctx.session_id, "search_documents")
        
        # 2. Embed the query
        query_embedding = _encoder.encode(query).tolist()
        
        # 3. Query ChromaDB for top-K nearest chunks
        collection = get_collection()
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=CHROMA_TOP_K
        )
        
        # 4. Format Chroma results into the raw_chunks format expected by the resolver
        raw_chunks = []
        if results and results.get("ids") and len(results["ids"][0]) > 0:
            for i in range(len(results["ids"][0])):
                # Chroma uses L2 distance by default. Higher distance = less similar.
                # Threshold of 1.5 drops completely unrelated nonsense queries but keeps valid semantic matches.
                distance = results["distances"][0][i] if "distances" in results else 0
                if distance > 1.5:
                    continue
                    
                raw_chunks.append({
                    "id": results["ids"][0][i],
                    "text": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i]
                })
                
        # 5. Run the Deterministic Resolver pipeline
        resolver_result = resolve(raw_chunks, ctx.account_ctx.account_id)
        
        # 6. Format the output for the LLM
        if resolver_result["confidence"] == "uncertain":
            return f"UNCERTAIN: Could not confidently resolve policy for this account. Reason: {resolver_result['reason']}. You must escalate this to a human agent."
            
        if not resolver_result["chunks"]:
            return "UNCERTAIN: No matching documents found for this query."
            
        # Confident result: package the chunks with their source citations
        output_parts = ["CONFIDENT POLICY RESOLVED."]
        output_parts.append("Sources used:")
        for source in resolver_result["source_hierarchy"]:
            output_parts.append(f"- {source}")
            
        output_parts.append("\nPolicy Text:")
        for chunk in resolver_result["chunks"]:
            output_parts.append(chunk)
            
        return "\n".join(output_parts)
        
    return Tool(
        name="search_documents",
        func=search_documents,
        description="Search ParcelPilot policy documents, SOPs, and customer agreements. Always use this to answer policy questions."
    )
