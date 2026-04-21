"""
Expense Claim Validator - FastAPI Application
Main entry point for the expense claim validation system.
"""

import os
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Import modules
from app.db import init_database, get_total_spending_by_employee, add_expense
import logging
from app.agents.expense_agents import ExpenseValidationSystem
from app.tools import validate_image_format

# Load environment variables from .env file
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="Expense Claim Validator",
    description="AI-powered expense claim validation system with multi-agent architecture",
    version="2.0.0"
)


# Initialize Multi-Agent Validation System
validation_system = None


@app.on_event("startup")
async def startup_event():
    """
    Run on application startup.
    Initialize database and multi-agent validation system.
    """
    global validation_system
    
    # Initialize database
    init_database()
    print("✓ Database initialized")

    # Initialize multi-agent system
    global validation_system
    validation_system = ExpenseValidationSystem("policy.txt")
    print("✓ Multi-agent validation system ready")


@app.get("/")
async def root():
    """
    Root endpoint - API health check and info.
    
    Returns:
        JSON with API information
    """
    return {
        "message": "Expense Claim Validator API",
        "version": "2.0.0",
        "status": "running",
        "architecture": "Multi-Agent System (Parser Agent + Auditor Agent)",
        "endpoints": {
            "submit_receipt": "POST /submit-receipt",
            "spending_report": "GET /spending-report"
        }
    }


@app.post("/submit-receipt")
async def submit_receipt(
    employee_name: str = Form(..., description="Name of the employee"),
    receipt: UploadFile = File(..., description="Receipt image file")
):
    """
    Submit an expense receipt for validation.
    
    Multi-Agent Workflow:
    1. Parser Agent extracts structured data from receipt image
    2. Auditor Agent validates against policy (RAG) and budget (SQL)
    3. Returns APPROVED or FLAGGED decision
    
    Args:
        employee_name: Name of employee submitting the claim
        receipt: Receipt image file (JPEG, PNG, etc.)
    
    Returns:
        JSON response with status, reason, and detailed data
    """
    try:
        # Validate image format
        if not validate_image_format(receipt.filename):
            raise HTTPException(
                status_code=400,
                detail="Invalid file format. Please upload an image file."
            )

        # Read image bytes
        image_bytes = await receipt.read()

        # Execute multi-agent validation workflow
        result = validation_system.validate_expense_claim_bytes(
            image_bytes,
            employee_name
        )

        # Always propagate request_id for observability
        request_id = result.get('request_id')

        # If validation failed or manual review required, do not save to DB
        # Return 200 status with decision info (let Streamlit handle the UI)
        if not result['success'] or result['decision'] == 'MANUAL_REVIEW':
            logging.warning(f"[request_id={request_id}] Validation failed or manual review required: {result.get('reason')}")
            return JSONResponse(
                status_code=200,  # Changed from 422 to 200
                content={
                    "status": result.get('decision', 'ERROR'),
                    "reason": result.get('reason', 'Validation failed'),
                    "data": {
                        "employee_name": employee_name,
                        "receipt": result.get('receipt_data', {}),
                        "details": result.get('details', {})
                    },
                    "request_id": request_id
                }
            )

        # Save to database only if validation and audit passed
        decision = result['decision']
        receipt_data = result['receipt_data']

        add_expense(
            employee_name=employee_name,
            amount=receipt_data['amount'],
            category=receipt_data['category'],
            date=receipt_data['date'],
            status='approved' if decision == 'APPROVED' else 'flagged',
            reason=result['reason']
        )

        # Return response in requested format
        response = {
            "status": decision,
            "reason": result['reason'],
            "data": {
                "employee_name": employee_name,
                "receipt": receipt_data,
                "details": result['details']
            },
            "request_id": request_id
        }

        return JSONResponse(content=response)

    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing receipt: {str(e)}"
        )


@app.get("/spending-report")
async def spending_report():
    """
    Get total spending per employee.
    SQL query function that aggregates expenses by employee.
    
    Returns:
        JSON with spending data for all employees
    """
    try:
        report = get_total_spending_by_employee()
        return JSONResponse(content={
            "success": True,
            "report": report,
            "total_employees": len(report)
        })
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating report: {str(e)}"
        )


# Run the application
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Expense Claim Validator...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
