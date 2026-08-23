import asyncio
from fastapi import APIRouter, Depends, HTTPException
from app.models.chat import ChatRequest, ChatResponse
from app.auth.middleware import get_account_ctx
from app.models.auth import AccountContext
from app.agent.runner import run_agent

router = APIRouter()

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, account_ctx: AccountContext = Depends(get_account_ctx)):
    try:
        # Run agent with a timeout of 60 seconds
        result = await asyncio.wait_for(
            run_agent(request.session_id, request.message, account_ctx),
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
        # Log the exception for internal debugging but return generic 500
        print(f"Agent error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
