from pydantic import BaseModel
from typing import Optional, List

class ChatRequest(BaseModel):
    message: str
    session_id: str

class PendingAction(BaseModel):
    action_id: str
    type: str
    summary: str

class ChatResponse(BaseModel):
    answer: str
    tool_calls: List[str]
    show_confirmation_card: bool
    pending_action: Optional[PendingAction]
