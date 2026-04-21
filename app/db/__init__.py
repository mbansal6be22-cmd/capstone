"""
Database module for Expense Claim Validator.
Handles SQLite database operations for employees and expenses.
"""

from .database import (
    init_database,
    init_db,
    get_or_create_employee,
    save_expense,
    add_expense,
    get_total_spending_by_employee,
    get_monthly_spending,
    get_total_spent,
    check_budget
)

__all__ = [
    'init_database',
    'init_db',
    'get_or_create_employee',
    'save_expense',
    'add_expense',
    'get_total_spending_by_employee',
    'get_monthly_spending',
    'get_total_spent',
    'check_budget'
]
