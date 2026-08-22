from dataclasses import dataclass
from app.models.auth import AccountContext

@dataclass
class ToolContext:
    session_id: str
    account_ctx: AccountContext
