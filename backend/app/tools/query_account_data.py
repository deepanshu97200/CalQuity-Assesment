import json
from langchain_core.tools import Tool
from app.models.context import ToolContext
from app.db.sqlite_db import get_connection
from app.db.session_store import add_tool_call

ALLOWED_FILTERS = {"order_id", "status", "ticket_id", "carrier_fault"}
ALLOWED_ENTITIES = {"order", "ticket", "account"}

def make_query_account_data_tool(ctx: ToolContext) -> Tool:
    """Factory function that returns the query_account_data Tool bound to the specific ToolContext."""
    
    def query_account_data(query_json: str) -> str:
        """
        Query structured data (orders, tickets, account details).
        Input must be a valid JSON string with 'entity' (one of: order, ticket, account) and an optional 'filters' dictionary.
        Example: {"entity": "order", "filters": {"order_id": "ORD-1001"}}
        """
        add_tool_call(ctx.session_id, "query_account_data")
        
        try:
            req = json.loads(query_json)
        except json.JSONDecodeError:
            return "ERROR: Input is not valid JSON. Please provide a JSON string."
            
        entity = req.get("entity")
        if entity not in ALLOWED_ENTITIES:
            return f"ERROR: Invalid entity '{entity}'. Allowed entities are: {ALLOWED_ENTITIES}"
            
        filters = req.get("filters", {})
        if not isinstance(filters, dict):
            return "ERROR: 'filters' must be a JSON object (dictionary)."
            
        conn = get_connection()
        cursor = conn.cursor()
        
        # Base query depends on entity
        table_name = f"{entity}s" # order -> orders, ticket -> tickets, account -> accounts
        query_parts = [f"SELECT * FROM {table_name} WHERE account_id = :account_id"]
        params = {"account_id": ctx.account_ctx.account_id}
        
        # Safely add filters
        for key, value in filters.items():
            if key in ALLOWED_FILTERS:
                # Use parameter binding to prevent SQL injection
                query_parts.append(f"AND {key} = :{key}")
                params[key] = value
                
        sql = " ".join(query_parts)
        
        try:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            if not rows:
                return "No matching records found for your account."
                
            # Get column names
            columns = [description[0] for description in cursor.description]
            
            # Format results
            results = []
            for row in rows:
                row_dict = dict(zip(columns, row))
                results.append(row_dict)
                
            return json.dumps(results, indent=2)
            
        except Exception as e:
            return f"ERROR: Failed to execute query. {str(e)}"
            
    return Tool(
        name="query_account_data",
        func=query_account_data,
        description="Query structured data for orders, tickets, and account details. Input MUST be a valid JSON string with 'entity' (order, ticket, or account) and optional 'filters'."
    )
