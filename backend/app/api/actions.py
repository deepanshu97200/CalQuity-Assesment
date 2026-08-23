import asyncio
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.models.chat import ChatResponse
from app.auth.middleware import get_account_ctx
from app.models.auth import AccountContext
from app.db.session_store import get_session, clear_pending_action
from app.agent.runner import run_agent
from app.db.sqlite_db import get_connection

router = APIRouter()

class ActionRequest(BaseModel):
    session_id: str

@router.post("/{action_id}/confirm", response_model=ChatResponse)
async def confirm_action(action_id: str, request: ActionRequest, account_ctx: AccountContext = Depends(get_account_ctx)):
    session = get_session(request.session_id)
    pending_action = session.get("pending_action")
    
    if not pending_action or pending_action.get("action_id") != action_id:
        raise HTTPException(status_code=400, detail="No matching pending action")
        
    if session.get("account_ctx", {}).get("account_id") != account_ctx.account_id:
        raise HTTPException(status_code=403, detail="Not authorized to confirm this action")
        
    try:
        # Re-run agent with a synthetic message indicating confirmation
        synthetic_message = f"I confirm the action {action_id}"
        result = await asyncio.wait_for(
            run_agent(request.session_id, synthetic_message, account_ctx),
            timeout=60.0
        )
        return ChatResponse(
            answer=result["answer"],
            tool_calls=result["tool_calls"],
            show_confirmation_card=result["show_confirmation_card"],
            pending_action=result["pending_action"]
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Request timed out")
    except Exception as e:
        print(f"Agent error on confirm: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

class CancelResponse(BaseModel):
    message: str
    action_id: str

@router.post("/{action_id}/cancel", response_model=CancelResponse)
def cancel_action(action_id: str, request: ActionRequest, account_ctx: AccountContext = Depends(get_account_ctx)):
    session = get_session(request.session_id)
    pending_action = session.get("pending_action")
    
    if not pending_action or pending_action.get("action_id") != action_id:
        raise HTTPException(status_code=400, detail="No matching pending action")
        
    if session.get("account_ctx", {}).get("account_id") != account_ctx.account_id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this action")
        
    # Update SQLite actions table status to cancelled
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE actions SET status = ? WHERE action_id = ?",
            ("cancelled", action_id)
        )
        conn.commit()
    finally:
        conn.close()
        
    clear_pending_action(request.session_id)
    
    return CancelResponse(
        message="Action cancelled.",
        action_id=action_id
    )
