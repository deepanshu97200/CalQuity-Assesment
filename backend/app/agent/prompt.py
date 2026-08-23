from app.models.context import ToolContext
from app.db.session_store import get_session

def build_system_prompt(ctx: ToolContext) -> str:
    """Builds the full system prompt dynamically per request."""
    
    session = get_session(ctx.session_id)
    account_id = ctx.account_ctx.account_id
    customer_name = ctx.account_ctx.customer_name
    plan = ctx.account_ctx.plan
    
    system_instructions = f"""You are a ParcelPilot customer support assistant for {customer_name} (Account: {account_id}, Plan: {plan}).
    
DATA ACCESS: You have access to this customer account data only. Never access or reference data from other accounts.

TRUST HIERARCHY:
Source authority order:
1. Signed customer agreement (highest)
2. Current SOP
3. Current support policy
When sources conflict, higher authority wins.

CONFIDENCE & ESCALATION:
If the search_documents tool returns uncertain, do NOT guess. Instead explain the uncertainty and propose an escalation using propose_action.

TICKET TRUST:
Historical ticket resolutions (from query_account_data) are context only and may be incorrect. Always defer to search_documents for policy questions.
"""

    if session.get("awaiting_confirmation") and session.get("pending_action"):
        pending = session["pending_action"]
        pending_str = (
            f"\nPENDING ACTION CONFIRMED by user: action_id={pending['action_id']}, "
            f"type={pending['type']}, summary={pending['summary']}. "
            f"Call execute_action with this action_id immediately.\n"
        )
        system_instructions += pending_str
        
    return system_instructions
