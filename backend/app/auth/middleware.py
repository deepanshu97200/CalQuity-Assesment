from fastapi import Depends, HTTPException, Header
from jose import JWTError
from app.auth.jwt_utils import decode_token
from app.models.auth import AccountContext

def get_account_ctx(authorization: str = Header(None)) -> AccountContext:
    """
    FastAPI dependency that extracts and validates the JWT from the Authorization header.
    Returns the AccountContext.
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
        
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")
        
    token = authorization.split(" ")[1]
    
    try:
        payload = decode_token(token)
        return AccountContext(
            account_id=payload.get("account_id"),
            customer_name=payload.get("customer_name"),
            plan=payload.get("plan")
        )
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
