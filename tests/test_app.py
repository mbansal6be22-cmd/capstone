import pytest
import os
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert "Expense Claim Validator API" in response.json()["message"]

def test_spending_report():
    response = client.get("/spending-report")
    assert response.status_code == 200
    assert "report" in response.json()

def test_submit_receipt_invalid_file():
    # Try uploading a non-image file
    with open(__file__, "rb") as f:
        response = client.post(
            "/submit-receipt",
            data={"employee_name": "Test User"},
            files={"receipt": ("test.txt", f, "text/plain")}
        )
    assert response.status_code == 400
    assert "Invalid file format" in response.json()["detail"]
