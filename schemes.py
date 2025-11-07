from pydantic import BaseModel,Field,validator
from typing import Optional
from datetime import datetime
from enum import Enum

# ------------------ ENUM ------------------
class ExpenseCategory(str, Enum):
    Food = "Food"
    Transport = "Transport"
    Entertainment = "Entertainment"
    Utilities = "Utilities"
    Other = "Other"


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Username must be 3–50 characters long")
    salary: Optional[float] = Field(0.0, ge=0, description="Salary must be non-negative")

    @validator("username")
    def validate_username(cls, v):
        if not v.strip():
            raise ValueError("Username cannot be blank")
        if not v.replace("_", "").isalnum():
            raise ValueError("Username must be alphanumeric (underscores allowed)")
        return v

class UserOut(BaseModel):
    user_id: int
    username: str
    salary: float

    class Config:
        orm_mode = True

class ExpenseCategory(str, Enum):
    Food = "Food"
    Transport = "Transport"
    Entertainment = "Entertainment"
    Utilities = "Utilities"
    Other = "Other"


class ExpenseCreate(BaseModel):
    user_id: int = Field(..., gt=0, description="User ID must be a positive integer")
    name: str = Field(..., min_length=2, max_length=100, description="Expense name must be 2–100 characters long")
    amount: float = Field(..., gt=0, description="Amount must be greater than zero")
    category: ExpenseCategory

    @validator("name")
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError("Expense name cannot be empty or whitespace")
        return v


class ExpenseOut(BaseModel):
    expense_id: int
    user_id: int
    name: str
    amount: float
    category: ExpenseCategory
    created_at: datetime

    class Config:
        orm_mode = True