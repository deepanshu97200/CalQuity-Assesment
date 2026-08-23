import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.config import MOCK_ACCOUNTS
from app.auth.jwt_utils import create_token
from app.db.session_store import get_session, update_session

router = APIRouter()

class LoginRequest(BaseModel):
    account_id: str

class LoginResponse(BaseModel):
    token: str
    account_id: str
    customer_name: str
    plan: str
    session_id: str

@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest):
    if request.account_id not in MOCK_ACCOUNTS:
        raise HTTPException(status_code=400, detail="Invalid account_id")
    
    account = MOCK_ACCOUNTS[request.account_id]
    customer_name = account["name"]
    plan = account["plan"]
    
    token = create_token(request.account_id, customer_name, plan)
    session_id = str(uuid.uuid4())
    
    # Initialize session in session_store with account_ctx
    update_session(session_id, account_ctx={
        "account_id": request.account_id,
        "customer_name": customer_name,
        "plan": plan
    })
    
    return LoginResponse(
        token=token,
        account_id=request.account_id,
        customer_name=customer_name,
        plan=plan,
        session_id=session_id
    )
