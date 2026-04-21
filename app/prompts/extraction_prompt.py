"""
LangChain prompt template for receipt data extraction.
Normalizes and cleans raw vision model output into structured JSON.
"""

import json
from typing import Dict, Any
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field, validator
import os
from dotenv import load_dotenv

load_dotenv()


# -----------------------------
# SCHEMA (FIXED & CONSISTENT)
# -----------------------------
class ReceiptData(BaseModel):
    """
    Strict schema for receipt data.
    """

    merchant: str = Field(description="Merchant or business name")
    amount: float = Field(description="Total amount as float (no currency symbols)")
    date: str = Field(description="Date in YYYY-MM-DD format")
    category: str = Field(
        description="Expense category: food, travel, accommodation, office_supplies, other"
    )

    @validator("category")
    def validate_category(cls, v):
        allowed = ["food", "travel", "accommodation", "office_supplies", "other"]
        v = v.lower().strip()
        return v if v in allowed else "other"

    @validator("amount")
    def validate_amount(cls, v):
        if v is None:
            raise ValueError("Amount cannot be null")
        if v < 0:
            raise ValueError("Amount must be positive")
        return round(v, 2)

    @validator("date")
    def validate_date_format(cls, v):
        import re
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            raise ValueError("Date must be YYYY-MM-DD")
        return v


parser = PydanticOutputParser(pydantic_object=ReceiptData)


# -----------------------------
# IMPROVED INTELLIGENT PROMPT
# -----------------------------
EXTRACTION_TEMPLATE = """
You are an expert financial receipt understanding AI used in an expense auditing system.

Your job is to extract structured information from messy OCR receipt text.

========================
INPUT
========================
{raw_output}

========================
TASK
========================

Extract:

1. merchant → real business name
2. amount → final total paid
3. date → transaction date in YYYY-MM-DD format
4. category → MOST LIKELY expense category

========================
CATEGORY INTELLIGENCE RULES
========================

You MUST infer category using semantic understanding:

FOOD:
- Restaurants, cafes, food chains, groceries
- Example: Starbucks, McDonald's, Pizza Hut

TRAVEL:
- Uber, Ola, taxi, flights, trains, fuel stations
- Example: Uber receipt, airline ticket

ACCOMMODATION:
- Hotels, stays, Airbnb, lodging
- Example: Marriott, hotel booking

OFFICE_SUPPLIES:
- Electronics, software, stationery, office tools
- Example: Dell laptop, printer ink, MS Office subscription

OTHER:
- Only if nothing clearly matches above

========================
INTELLIGENCE RULES
========================

- Use merchant name as strongest signal
- Use item descriptions as secondary signal
- Understand real-world context (NOT keywords only)
- Always choose BEST FIT category
- Avoid defaulting to "other" unless truly uncertain
- Think like a human expense auditor

========================
CRITICAL RULES
========================

- DO NOT invent values
- If merchant is not visible → null
- If amount is missing → null
- If date is missing → null
- NEVER use fake placeholders like 0.0 or 1900-01-01

========================
OUTPUT FORMAT
========================

{format_instructions}

Return ONLY valid JSON.
"""


extraction_prompt = PromptTemplate(
    template=EXTRACTION_TEMPLATE,
    input_variables=["raw_output"],
    partial_variables={"format_instructions": parser.get_format_instructions()},
)


# -----------------------------
# MAIN FUNCTION (SAFE + ROBUST)
# -----------------------------
def process_extraction(raw_output: str) -> Dict[str, Any]:
    try:
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0,
            groq_api_key=os.getenv("GROQ_API_KEY"),
        )

        chain = extraction_prompt | llm | parser
        result = chain.invoke({"raw_output": raw_output})

        return result.dict()

    except Exception as e:
        # fallback: safe JSON parsing attempt
        try:
            if "{" in raw_output and "}" in raw_output:
                start = raw_output.find("{")
                end = raw_output.rfind("}") + 1
                json_str = raw_output[start:end]
                data = json.loads(json_str)

                validated = ReceiptData(**data)
                return validated.dict()

        except Exception:
            pass

        raise ValueError(f"Extraction failed: {str(e)}")


# -----------------------------
# SIMPLE FALLBACK VERSION
# -----------------------------
def process_extraction_simple(raw_output: str) -> Dict[str, Any]:
    import re

    data = {
        "merchant": None,
        "amount": None,
        "date": None,
        "category": "other",
    }

    try:
        if "{" in raw_output and "}" in raw_output:
            start = raw_output.find("{")
            end = raw_output.rfind("}") + 1
            parsed = json.loads(raw_output[start:end])

            if parsed.get("merchant"):
                data["merchant"] = parsed["merchant"]

            if parsed.get("amount") is not None:
                try:
                    amt = str(parsed["amount"]).replace("$", "").replace(",", "")
                    data["amount"] = round(float(amt), 2)
                except:
                    data["amount"] = None

            if parsed.get("date") and re.match(r"^\d{4}-\d{2}-\d{2}$", str(parsed["date"])):
                data["date"] = parsed["date"]

            if parsed.get("category"):
                cat = parsed["category"].lower()
                allowed = ["food", "travel", "accommodation", "office_supplies", "other"]
                data["category"] = cat if cat in allowed else "other"

        validated = ReceiptData(**data)
        return validated.dict()

    except Exception as e:
        raise ValueError(f"Simple extraction failed: {str(e)}")


# -----------------------------
# TEST
# -----------------------------
if __name__ == "__main__":
    sample_raw = """
    Starbucks Coffee
    Total: $12.50
    Date: 2026-04-13
    """

    print(process_extraction_simple(sample_raw))