import json
import uuid
import datetime
from langchain_core.tools import Tool
from app.models.context import ToolContext
from app.db.session_store import update_session, clear_pending_action, add_tool_call, get_session
from app.db.sqlite_db import get_connection

ALLOWED_ACTION_TYPES = {'escalation', 'cancellation_request', 'ticket_update', 'followup_task'}

def make_propose_action_tool(ctx: ToolContext) -> Tool:
    """Factory function that returns the propose_action Tool bound to the specific ToolContext."""
    
    def propose_action(input_json: str) -> str:
        """
        Draft an action that requires user confirmation.
        Input MUST be a JSON string with 'type', 'payload', and 'summary'.
        Allowed types: 'escalation', 'cancellation_request', 'ticket_update', 'followup_task'.
        """
        add_tool_call(ctx.session_id, "propose_action")
        
        try:
            req = json.loads(input_json)
        except json.JSONDecodeError:
            return "ERROR: Input is not valid JSON."
            
        action_type = req.get("type")
        payload = req.get("payload", {})
        summary = req.get("summary", "")
        
        if action_type not in ALLOWED_ACTION_TYPES:
            return f"ERROR: Invalid action type '{action_type}'. Allowed types are: {ALLOWED_ACTION_TYPES}"
            
        if not summary:
            return "ERROR: You must provide a human-readable 'summary' of what you are proposing."
            
        action_id = str(uuid.uuid4())
        
        # Write to session store
        pending_action = {
            "action_id": action_id,
            "type": action_type,
            "payload": payload,
            "summary": summary,
            "account_id": ctx.account_ctx.account_id
        }
        update_session(ctx.session_id, pending_action=pending_action, awaiting_confirmation=True)
        
        # Write to SQLite
        try:
            conn = get_connection()
            cursor = conn.cursor()
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
            cursor.execute(
                "INSERT INTO actions (action_id, session_id, account_id, type, payload, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (action_id, ctx.session_id, ctx.account_ctx.account_id, action_type, json.dumps(payload), "proposed", now_iso)
            )
            conn.commit()
        except Exception as e:
            return f"ERROR: Failed to write action to DB. {str(e)}"
            
        # The ACTION_PROPOSED: prefix is detected by the API layer to prompt the user
        return f"ACTION_PROPOSED:{action_id}. I have prepared the following action: {summary}. Please confirm or cancel."
        
    return Tool(
        name="propose_action",
        func=propose_action,
        description="Draft a state-changing action for user approval. MUST provide a JSON string with 'type', 'payload', and 'summary'."
    )


def make_execute_action_tool(ctx: ToolContext) -> Tool:
    """Factory function that returns the execute_action Tool bound to the specific ToolContext."""
    
    def execute_action(action_id: str) -> str:
        """
        Execute an action that has been confirmed by the user.
        Input MUST be the exact action_id that the user confirmed.
        """
        add_tool_call(ctx.session_id, "execute_action")
        
        session = get_session(ctx.session_id)
        
        if not session.get("awaiting_confirmation"):
            return "Error: No action is currently pending confirmation for this session."
            
        pending_action = session.get("pending_action")
        if not pending_action or pending_action.get("action_id") != action_id:
            return "Error: Action ID mismatch. The provided action_id does not match the pending action."
            
        # Update SQLite
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE actions SET status = ? WHERE action_id = ?",
                ("executed", action_id)
            )
            conn.commit()
        except Exception as e:
            return f"ERROR: Failed to update action in DB. {str(e)}"
            
        # Clear session state
        clear_pending_action(ctx.session_id)
        
        return f"Action {action_id} executed successfully. Reference: {action_id}"
        
    return Tool(
        name="execute_action",
        func=execute_action,
        description="Finalize and execute a proposed action. ONLY call this if the user has explicitly confirmed the action_id."
    )
