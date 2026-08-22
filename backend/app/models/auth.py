from pydantic import BaseModel

class AccountContext(BaseModel):
    account_id: str
    customer_name: str
    plan: str
