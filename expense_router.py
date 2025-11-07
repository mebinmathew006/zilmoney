from fastapi import APIRouter
from schemes import UserCreate, UserOut, ExpenseCreate, ExpenseOut
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from models import User, Expense
from dependencies import get_db
from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import Query
from sqlalchemy import func
router = APIRouter()



@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    # Check if username already exists
    result = await db.execute(select(User).where(User.username == user_data.username))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = User(username=user_data.username, salary=user_data.salary or 0.0)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return new_user

@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(expense_data: ExpenseCreate, db: AsyncSession = Depends(get_db)):
    # Check if user exists
    user_result = await db.execute(select(User).where(User.user_id == expense_data.user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Create new expense
    new_expense = Expense(
        user_id=expense_data.user_id,
        name=expense_data.name,
        amount=expense_data.amount,
        category=expense_data.category,
    )

    db.add(new_expense)
    await db.commit()
    await db.refresh(new_expense)

    return new_expense


@router.get("/expenses/{user_id}", response_model=List[ExpenseOut])
async def get_user_expenses(
    user_id: int,
    day: Optional[str] = Query(None, description="Format: YYYY-MM-DD"),
    week: Optional[int] = Query(None, ge=1, le=53, description="Week number (1–53)"),
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch user's expenses with optional filters:
    - ?day=YYYY-MM-DD
    - ?week=WW&year=YYYY
    - ?month=MM&year=YYYY
    - ?category=Food
    """

    # ✅ Check if user exists
    user_result = await db.execute(select(User).where(User.user_id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # ✅ Base query
    query = select(Expense).where(Expense.user_id == user_id)

    # ✅ Apply filters
    if day:
        try:
            date_obj = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid day format (expected YYYY-MM-DD)")
        start = datetime.combine(date_obj, datetime.min.time())
        end = datetime.combine(date_obj, datetime.max.time())
        query = query.where(Expense.created_at.between(start, end))

    elif week and year:
        # ISO week to date range
        try:
            start = datetime.strptime(f"{year}-W{week - 1}-1", "%Y-W%W-%w")
            end = start + timedelta(days=7)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid week/year combination")
        query = query.where(Expense.created_at.between(start, end))

    elif month and year:
        try:
            start = datetime(year, month, 1)
            if month == 12:
                end = datetime(year + 1, 1, 1)
            else:
                end = datetime(year, month + 1, 1)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid month/year combination")
        query = query.where(Expense.created_at.between(start, end))

    elif year and not (day or week or month):
        # Filter all expenses in that year
        start = datetime(year, 1, 1)
        end = datetime(year + 1, 1, 1)
        query = query.where(Expense.created_at.between(start, end))

    if category:
        query = query.where(Expense.category == category)

    # ✅ Execute query
    result = await db.execute(query.order_by(Expense.created_at.desc()))
    expenses = result.scalars().all()

    return expenses

@router.get("/totals/{user_id}")
async def get_budget_summary(user_id: int, db: AsyncSession = Depends(get_db)):
    """
    Returns a user's budget summary:
    {
      "total_salary": float,
      "total_expense": float,
      "remaining_amount": float,
      "category_breakdown": {"Food": float, "Transport": float, ...}
    }
    """

    # ✅ Check if user exists
    user_result = await db.execute(select(User).where(User.user_id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # ✅ Get total expenses
    total_expense_result = await db.execute(
        select(func.coalesce(func.sum(Expense.amount), 0)).where(Expense.user_id == user_id)
    )
    total_expense = total_expense_result.scalar()

    # ✅ Get category-wise breakdown
    category_result = await db.execute(
        select(Expense.category, func.sum(Expense.amount))
        .where(Expense.user_id == user_id)
        .group_by(Expense.category)
    )

    category_breakdown = {
        category.value if hasattr(category, "value") else category: float(total)
        for category, total in category_result.all()
    }

    # ✅ Compute remaining
    total_salary = float(user.salary or 0)
    remaining_amount = total_salary - total_expense

    # ✅ Final response
    return {
        "total_salary": total_salary,
        "total_expense": total_expense,
        "remaining_amount": remaining_amount,
        "category_breakdown": category_breakdown,
    }