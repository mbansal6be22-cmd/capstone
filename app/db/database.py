"""
Database operations for expense tracking.
Uses SQLite for simplicity - includes employees and expenses tables.
"""

import sqlite3
from datetime import datetime
from typing import List, Dict

DB_FILE = "expenses.db"


def init_database():
    """
    Initialize SQLite database with required tables.
    Creates employees and expenses tables if they don't exist.
    Adds sample employees for testing.
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Employees table: stores employee information with monthly budget (FIX #1: INR-based budget)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            department TEXT,
            monthly_budget REAL DEFAULT 166000.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Expenses table: stores all expense claims
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        )
    """)
    
    # Insert sample employees for testing (FIX #1: INR-based budgets)
    cursor.execute("SELECT COUNT(*) FROM employees")
    if cursor.fetchone()[0] == 0:
        sample_employees = [
            ("John Doe", "Engineering", 166000.0),
            ("Jane Smith", "Marketing", 166000.0),
            ("Bob Wilson", "Sales", 166000.0)
        ]
        cursor.executemany(
            "INSERT INTO employees (name, department, monthly_budget) VALUES (?, ?, ?)",
            sample_employees
        )
    
    conn.commit()
    conn.close()


def get_or_create_employee(name: str) -> int:
    """
    Get employee ID by name, or create new employee if not exists.
    
    Args:
        name: Employee name
    
    Returns:
        Employee ID (integer)
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Check if employee exists
    cursor.execute("SELECT id FROM employees WHERE name = ?", (name,))
    result = cursor.fetchone()
    
    if result:
        employee_id = result[0]
    else:
        # Create new employee with default budget (FIX #1: INR-based budget ₹166000)
        cursor.execute(
            "INSERT INTO employees (name, department, monthly_budget) VALUES (?, ?, ?)",
            (name, "General", 166000.0)
        )
        employee_id = cursor.lastrowid
        conn.commit()
    
    conn.close()
    return employee_id


def save_expense(
    employee_id: int,
    amount: float,
    category: str,
    date: str,
    status: str,
    reason: str
):
    """
    Save an expense claim to the database.
    
    Args:
        employee_id: ID of the employee making the claim
        amount: Expense amount in dollars
        category: Expense category (meal, transportation, etc.)
        date: Expense date (YYYY-MM-DD)
        status: Approval status (approved/rejected)
        reason: Reason for approval/rejection
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO expenses (employee_id, amount, category, date, status, reason)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (employee_id, amount, category, date, status, reason))
    
    conn.commit()
    conn.close()


def get_total_spending_by_employee() -> List[Dict]:
    """
    Get total spending per employee (SQL query function).
    Joins employees and expenses tables to calculate totals.
    
    Returns:
        List of dictionaries with employee spending data
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            e.name,
            e.department,
            COALESCE(SUM(ex.amount), 0) as total_spending,
            COUNT(ex.id) as claim_count
        FROM employees e
        LEFT JOIN expenses ex ON e.id = ex.employee_id
        GROUP BY e.id, e.name, e.department
        ORDER BY total_spending DESC
    """)
    
    results = cursor.fetchall()
    conn.close()
    
    return [
        {
            "employee_name": row[0],
            "department": row[1],
            "total_spending": round(row[2], 2),
            "claim_count": row[3]
        }
        for row in results
    ]


def get_monthly_spending(employee_id: int) -> float:
    """
    Get current month's approved spending for an employee.
    Used to check against monthly budget limits.
    
    Args:
        employee_id: ID of the employee
    
    Returns:
        Total spending for current month (float)
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Get current month in YYYY-MM format
    current_month = datetime.now().strftime("%Y-%m")
    
    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE employee_id = ? 
        AND date LIKE ? 
        AND status = 'approved'
    """, (employee_id, f"{current_month}%"))
    
    result = cursor.fetchone()[0]
    conn.close()
    
    return result


# ==================== NEW FUNCTIONS ====================

def init_db():
    """
    Initialize database - alias for init_database().
    Creates tables and sample data.
    """
    init_database()


def add_expense(
    employee_name: str,
    amount: float,
    category: str,
    date: str,
    status: str = "pending",
    reason: str = ""
) -> int:
    """
    Add a new expense to the database.
    
    Args:
        employee_name: Name of the employee
        amount: Expense amount in dollars
        category: Expense category (meal, transportation, etc.)
        date: Expense date (YYYY-MM-DD format)
        status: Approval status (default: "pending")
        reason: Reason for approval/rejection (optional)
    
    Returns:
        Expense ID (integer)
    """
    # Get or create employee
    employee_id = get_or_create_employee(employee_name)
    
    # Add expense
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO expenses (employee_id, amount, category, date, status, reason)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (employee_id, amount, category, date, status, reason))
    
    expense_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return expense_id


def get_total_spent(employee_name: str) -> float:
    """
    Get total approved expenses for an employee.
    
    Args:
        employee_name: Name of the employee
    
    Returns:
        Total approved spending (float)
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COALESCE(SUM(ex.amount), 0)
        FROM employees e
        LEFT JOIN expenses ex ON e.id = ex.employee_id
        WHERE e.name = ? AND ex.status = 'approved'
    """, (employee_name,))
    
    result = cursor.fetchone()[0]
    conn.close()
    
    return round(result, 2)


def check_budget(employee_name: str, new_expense_amount: float) -> Dict:
    """
    Check if new expense would exceed employee's monthly budget.
    
    Args:
        employee_name: Name of the employee
        new_expense_amount: Amount of new expense to check
    
    Returns:
        Dictionary with:
        - within_budget: bool (True if within budget)
        - monthly_budget: float (employee's monthly budget limit)
        - current_spent: float (current month's spending)
        - remaining: float (remaining budget)
        - new_total: float (total if new expense approved)
        - message: str (explanation)
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Get employee's monthly budget
    cursor.execute("""
        SELECT id, monthly_budget
        FROM employees
        WHERE name = ?
    """, (employee_name,))
    
    result = cursor.fetchone()
    
    if not result:
        conn.close()
        return {
            "within_budget": False,
            "monthly_budget": 0.0,
            "current_spent": 0.0,
            "remaining": 0.0,
            "new_total": new_expense_amount,
            "message": f"Employee '{employee_name}' not found in database"
        }
    
    employee_id, monthly_budget = result
    
    # Get current month's spending
    current_month = datetime.now().strftime("%Y-%m")
    
    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE employee_id = ? 
        AND date LIKE ? 
        AND status = 'approved'
    """, (employee_id, f"{current_month}%"))
    
    current_spent = cursor.fetchone()[0]
    conn.close()
    
    # FIX #6: Handle None safely to prevent NoneType errors
    try:
        current_spent = float(current_spent or 0)
    except Exception:
        current_spent = 0.0
    try:
        new_expense_amount = float(new_expense_amount or 0)
    except Exception:
        new_expense_amount = 0.0
    try:
        monthly_budget = float(monthly_budget or 0)
    except Exception:
        monthly_budget = 0.0

    # Calculate budget check (FIX #1: Use INR currency symbol)
    new_total = current_spent + new_expense_amount
    remaining = monthly_budget - current_spent
    within_budget = new_total <= monthly_budget

    if within_budget:
        message = f"Expense of ₹{new_expense_amount:.2f} is within budget. Remaining: ₹{remaining - new_expense_amount:.2f}"
    else:
        overage = new_total - monthly_budget
        message = f"Expense would exceed monthly budget by ₹{overage:.2f}"

    return {
        "within_budget": within_budget,
        "monthly_budget": round(monthly_budget, 2),
        "current_spent": round(current_spent, 2),
        "remaining": round(remaining, 2),
        "new_total": round(new_total, 2),
        "message": message
    }
