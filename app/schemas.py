
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Common configuration for all schemas
class APIModel(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )


# ==========================================
# 1. ACCOUNT SCHEMAS
# ==========================================
class AccountCreate(APIModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    type: Literal["project", "buyer"]


    # @field_validator("id")
    # @classmethod
    # def validate_account_id(cls, value):
    #     if value.upper().startswith("SYS-"):
    #         raise ValueError("Account IDs starting with SYS- are reserved")
    #     return value

    # @field_validator("name")
    # @classmethod
    # def validate_name(cls, value):
    #     if not value:
    #         raise ValueError("Name cannot be empty")
    #     return value


class AccountResponse(APIModel):
    id: str
    name: str
    type: Literal["project", "buyer", "system"]

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 2. BATCH SCHEMAS
# ==========================================

class BatchCreate(APIModel):
    id: str = Field(min_length=1, max_length=100)
    project_account_id: str = Field(min_length=1, max_length=100)
    vintage: int = Field(gt=0, strict=True)
    quantity: int = Field(ge=1, le=1_000_000, strict=True)


class BatchResponse(APIModel):
    id: str
    project_account_id: str
    vintage: int
    quantity_issued: int

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 3. TRANSFER SCHEMAS
# ==========================================

class TransferCreate(APIModel):
    batch_id: str = Field(min_length=1, max_length=100)
    from_account_id: str = Field(min_length=1, max_length=100)
    to_account_id: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=1, le=1_000_000, strict=True)

    # @model_validator(mode="after")
    # def validate_accounts(self):
    #     if self.from_account_id == self.to_account_id:
    #         raise ValueError("Sender and receiver must be different")
    #     return self


# ==========================================
# 4. RETIREMENT SCHEMAS
# ==========================================

class RetirementCreate(APIModel):
    batch_id: str = Field(min_length=1, max_length=100)
    account_id: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=1, le=1_000_000, strict=True)
    beneficiary: str | None = Field(default=None, max_length=200)


# ==========================================
# 5. TRANSACTION RESPONSE SCHEMA
# ==========================================

class TransactionResponse(APIModel):
    id: str
    type: Literal["issue", "transfer", "retire"]
    batch_id: str
    from_account_id: str
    to_account_id: str
    quantity: int
    beneficiary: str | None
    created_at: datetime
    prev_hash: str
    hash: str

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 6. BALANCE RESPONSE SCHEMAS
# ==========================================

class BatchBalance(APIModel):
    batch_id: str
    balance: int


class BalanceResponse(APIModel):
    account_id: str
    balances: list[BatchBalance]


# ==========================================
# 7. STATEMENT RESPONSE SCHEMAS
# ==========================================

class StatementEntry(APIModel):
    transaction_id: str
    batch_id: str
    delta: int
    created_at: datetime
    running_balance: int


class StatementResponse(APIModel):
    account_id: str
    entries: list[StatementEntry]
    next_cursor: str | None = None


# ==========================================
# 8. AUDIT RESPONSE SCHEMA
# ==========================================

class AuditResponse(APIModel):
    ok: bool
    transactions: int
    chain_valid: bool
    first_broken_tx: str | None
    balances_match: bool
    no_negative_balances: bool
    batches_balanced: bool


# ==========================================
# 9. ERROR RESPONSE SCHEMA
# ==========================================

class ErrorResponse(APIModel):
    error: str
    message: str
