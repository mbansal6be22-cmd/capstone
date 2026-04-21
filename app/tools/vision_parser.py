import pytesseract
import os
import json
import re
import numpy as np
from typing import Dict
from PIL import Image
import cv2
import logging

from langchain_groq import ChatGroq
from dotenv import load_dotenv

# ✅ FIXED IMPORTS
from .date_utils import extract_dates, normalize_date

# ✅ Import fine-tuned model predictor
try:
    from app.finetuning.inference import get_finetuned_predictor
    FINETUNING_AVAILABLE = True
except ImportError:
    FINETUNING_AVAILABLE = False
    logging.warning("[FINETUNING] Fine-tuning module not available - using base model only")

load_dotenv()

pytesseract.pytesseract.tesseract_cmd = r'C:\Users\manikabansal\AppData\Local\Programs\Tesseract-OCR\tesseract.exe'


# ---------------- OCR ----------------
def extract_text_from_image(image: Image.Image) -> str:
    try:
        # Convert to numpy array
        img = np.array(image)
        
        # Enhanced preprocessing for clear images
        # 1. Convert to grayscale
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        else:
            gray = img
        
        # 2. Resize if too small (upscale for better OCR)
        height, width = gray.shape
        if width < 1000:
            scale = 1500 / width
            new_width = int(width * scale)
            new_height = int(height * scale)
            gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            logging.info(f"[OCR] Upscaled image to {new_width}x{new_height}")
        
        # 3. Adaptive thresholding for clear text
        binary = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11, 2
        )
        
        # 4. Denoise
        denoised = cv2.fastNlMeansDenoising(binary, None, 10, 7, 21)
        
        # Run OCR with multiple PSM modes for better accuracy
        text = ""
        for psm in [6, 4, 3]:  # Try different page segmentation modes
            temp_text = pytesseract.image_to_string(
                denoised,
                config=f'--oem 3 --psm {psm}'
            )
            if len(temp_text) > len(text):
                text = temp_text
        
        # Clean text
        text = re.sub(r'[^\x20-\x7E\n]', '', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = '\n'.join([' '.join(line.split()) for line in text.split('\n')])
        text = text.strip()
        
        logging.info(f"[OCR] Extracted {len(text)} characters")
        logging.debug(f"[OCR] Text preview: {text[:200]}")
        
        return text

    except Exception as e:
        logging.error(f"[OCR] Failed: {e}")
        import traceback
        traceback.print_exc()
        return ""


# ---------------- FALLBACK ----------------
def extract_amount_fallback(text: str) -> float:
    matches = re.findall(r'\d+[.,]?\d*', text)
    values = [float(m.replace(',', '')) for m in matches if m.replace(',', '').replace('.', '').isdigit()]
    return max(values) if values else 0.0


# ---------------- MAIN PARSER ----------------
def parse_receipt(image_path: str) -> Dict:

    image = Image.open(image_path)
    ocr_text = extract_text_from_image(image)

    if not ocr_text:
        return {
            "status": "manual_review_required",
            "confidence": 0.0
        }

    # ---------------- LLM (Smart Category Detection) ----------------
    # Let LLM intelligently determine category from context
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        groq_api_key=os.getenv("GROQ_API_KEY")
    )

    # Enhanced prompt: LLM intelligently detects category from context
    prompt = f"""
You are an expert invoice and receipt data extraction assistant for an Indian company.
You have advanced understanding of business types, merchant names, and expense categories.

Extract structured data from the OCR text below. Analyze the ENTIRE context to determine the correct category.

OCR TEXT:
{ocr_text}

EXTRACTION RULES:
1. name: Customer name or recipient name on the receipt (if present)
   - Look for: "Customer Name:", "Billed To:", "Name:", "Passenger Name:", "Guest Name:"
   - Extract the actual person's name the receipt was issued to
   - If no customer name is visible, use null
   - ONLY extract from OCR text (no assumptions)

2. merchant: Company name, business name, vendor name, or service provider
2. merchant: Company name, business name, vendor name, or service provider
   - Look at the top of the document (header, logo area, "Bill From", "From:")
   - Extract the actual business/company name
   - DO NOT use "Unknown" or placeholder values
   - ONLY extract from OCR text (no assumptions)

3. amount: Total amount to be paid in INR (₹)
3. amount: Total amount to be paid in INR (₹)
   - Search for: "TOTAL", "Total Due", "Amount Due", "Grand Total", "Balance Due", "Amount Payable"
   - Handle currency symbols (₹, Rs, INR)
   - Handle formatting: ₹1,680.00 → 1680.00
   - If multiple amounts exist, use the FINAL TOTAL amount
   - DO NOT use subtotals or item prices
   - ONLY extract from OCR text (no assumptions)

4. date: Invoice date, bill date, or transaction date
4. date: Invoice date, bill date, or transaction date
   - Look for: "Date:", "Invoice Date:", "Bill Date:", "Dated:", "Date of Issue:"
   - Convert to YYYY-MM-DD format
   - Examples: 12/07/2023 → 2023-07-12, 15 April 2026 → 2026-04-15
   - DO NOT use placeholder dates like 1900-01-01
   - ONLY extract from OCR text (no assumptions)

5. category: INTELLIGENTLY determine expense type by analyzing ALL context clues
   
   ANALYZE THESE SIGNALS:
   - Merchant/business name (e.g., "Pizza Hut" → food, "Uber" → travel, "Hilton Hotel" → accommodation)
   - Items listed (e.g., "2x Burger, Fries" → food, "Flight Ticket" → travel, "Laptop" → office_supplies)
   - Service type (e.g., "Restaurant Bill" → food, "Taxi Fare" → travel, "Room Charges" → accommodation)
   - Invoice type (e.g., "Food Delivery", "Cab Service", "Hotel Invoice")
   - Business description in header/footer
   
   CATEGORIES:
   
   → food: 
     * Restaurants (any cuisine), cafes, coffee shops, food delivery
     * Fast food chains (McDonald's, KFC, Subway, Domino's, Pizza Hut, Burger King)
     * Dining, catering, bakery, sweet shops
     * Grocery stores when food items are listed
     * Any business serving/selling food or beverages
     * Examples: "Restaurant Bill", "Food Delivery", "Cafe Receipt", items like pizza, burger, pasta, biryani
   
   → travel:
     * Airlines, flight bookings, airport services
     * Taxis, cabs, rideshares (Uber, Ola, auto-rickshaw)
     * Trains, buses, metro tickets
     * Car rentals, fuel/petrol, parking fees
     * Travel agencies, tour operators
     * Examples: "Taxi Receipt", "Fuel Bill", "Flight Ticket", "Uber Trip"
   
   → accommodation:
     * Hotels, motels, resorts, guest houses
     * Vacation rentals, Airbnb, homestays
     * Room charges, lodging services
     * Examples: "Hotel Bill", "Room Charges", "Accommodation Invoice"
   
   → office_supplies:
     * Office stores (Staples, Office Depot), stationery shops
     * Electronics stores (for work equipment: laptop, monitor, printer, keyboard)
     * Software purchases, subscriptions, licenses
     * Printing services, photocopying
     * Office furniture, supplies
     * Amazon/online orders when office items are listed
     * Examples: "Laptop", "Printer", "Office Stationery", "Software License"
   
   → other:
     * Utilities (electricity, water, gas bills)
     * Phone bills, internet services
     * Medical expenses, pharmacy
     * Entertainment, subscriptions
     * Anything that doesn't fit above categories
     * Examples: "Electricity Bill", "Phone Recharge", "Medical Invoice"

   IMPORTANT FOR CATEGORY DETECTION:
   - Use BOTH merchant name AND items/description to determine category
   - If items are food-related (pizza, burger, biryani, pasta, etc.) → ALWAYS "food"
   - If merchant is a known restaurant/cafe chain → ALWAYS "food"
   - If it's clearly a taxi/ride service → ALWAYS "travel"
   - If it's a hotel or room booking → ALWAYS "accommodation"
   - If it's office equipment or supplies → "office_supplies"
   - When in doubt between categories, choose the most specific one
   - DO NOT default to "other" if clear signals exist

5. confidence: Your confidence in the extraction (0.0 to 1.0)
   - 0.9-1.0: All fields clearly visible and extracted accurately
   - 0.7-0.9: Most fields clear, minor ambiguity
   - 0.5-0.7: Some fields unclear or missing
   - Below 0.5: Poor quality, many fields unclear

CRITICAL POLICY LIMITS (for reference only, DO NOT enforce):
- Meal limit: ₹4,150
- Transport limit: ₹8,300
- Accommodation limit: ₹16,600
- Office Supplies limit: ₹8,300
- Monthly limit: ₹1,66,000

IMPORTANT:
- Extract ACTUAL values from the OCR text ONLY
- DO NOT make assumptions or hallucinate data
- DO NOT assume "no itemized receipt" unless explicitly stated
- If a field is truly not found in OCR text, use null (not "Unknown", 0, or fake dates)
- Use your intelligence to determine the correct category - analyze ALL context
- Be confident in category detection when clear signals exist
- Return ONLY valid JSON, no explanations or markdown
- Be precise and accurate

Return JSON in this EXACT format:
{{
  "name": "Customer Name or null",
  "merchant": "Actual Company Name or null",
  "amount": 1234.56,
  "date": "2023-12-07 or null",
  "category": "food",
  "confidence": 0.85
}}
"""

    response = llm.invoke(prompt)
    content = response.content.strip()
    
    # Log raw LLM response for debugging
    logging.info(f"[parse_receipt] Raw LLM response: {content[:500]}")
    
    # Clean markdown
    content = content.replace("```json", "").replace("```", "").strip()
    
    # Try to parse JSON with error handling
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as e:
        logging.error(f"[parse_receipt] JSON parse error: {e}. Content was: {content[:200]}")
        # Return manual review required
        return {
            "merchant": None,
            "amount": None,
            "date": None,
            "category": "other",
            "confidence": 0.0,
            "status": "manual_review_required",
            "ocr_text": ocr_text[:300]
        }

    # ---------------- AMOUNT ----------------
    amount = None
    amount_val = parsed.get("amount")
    if amount_val is not None and str(amount_val).lower() not in ["null", "none", ""]:
        try:
            # Clean amount string (FIX #1: Handle INR currency symbols)
            amount_str = str(amount_val).replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("INR", "").replace("₹", "").replace("Rs", "").replace("rs", "").strip()
            amount = float(amount_str)
            logging.info(f"[parse_receipt] Extracted amount from LLM: ₹{amount}")
        except Exception as e:
            logging.warning(f"[parse_receipt] Failed to parse amount from LLM: {e}")
            amount = extract_amount_fallback(ocr_text)
            if amount > 0:
                logging.info(f"[parse_receipt] Used fallback amount: {amount}")
    else:
        amount = extract_amount_fallback(ocr_text)
        if amount > 0:
            logging.info(f"[parse_receipt] Used fallback amount: {amount}")

    # ---------------- DATE (FIXED) ----------------
    date = None

    # 1. Try LLM date first (usually more accurate)
    llm_date = parsed.get("date")
    if llm_date and str(llm_date).lower() not in ["null", "none", ""]:
        date = normalize_date(str(llm_date))
        if date:
            logging.info(f"[parse_receipt] Extracted date from LLM: {date} (from '{llm_date}')")

    # 2. Fallback: Try OCR regex extraction
    if not date:
        candidates = extract_dates(ocr_text)
        logging.debug(f"[parse_receipt] Date candidates from OCR: {candidates}")
        for c in candidates:
            norm = normalize_date(c)
            if norm:
                date = norm
                logging.info(f"[parse_receipt] Extracted date from OCR regex: {date} (from '{c}')")
                break
    
    if not date:
        logging.warning("[parse_receipt] No date found in LLM or OCR text")

    # ---------------- MERCHANT ----------------
    merchant = parsed.get("merchant")
    if merchant and str(merchant).lower() not in ["null", "none", "unknown", ""]:
        merchant = str(merchant).strip()
        logging.info(f"[parse_receipt] Extracted merchant: {merchant}")
    else:
        merchant = None
        logging.warning("[parse_receipt] No merchant found")

    # ---------------- CATEGORY (Smart Detection with Fine-tuning) ----------------
    # Try fine-tuned model first if available, otherwise use Groq LLM
    category = "other"
    model_used = "base_llm"
    
    if FINETUNING_AVAILABLE:
        try:
            predictor = get_finetuned_predictor()
            if predictor and predictor.is_available():
                # Use fine-tuned model for category prediction
                merchant_str = merchant if merchant else "Unknown"
                amount_val = amount if amount else 0
                description = ocr_text[:200]  # First 200 chars as description
                
                category = predictor.classify_category(merchant_str, amount_val, description)
                model_used = "fine_tuned"
                logging.info(f"[FINETUNING] ✅ Used fine-tuned model → Category: {category}")
            else:
                # Fallback to LLM if predictor not available
                category = parsed.get("category", "other")
                logging.info(f"[LLM] Fine-tuned model not ready, using base LLM → Category: {category}")
        except Exception as e:
            # Error in fine-tuning, fallback to LLM
            category = parsed.get("category", "other")
            logging.warning(f"[FINETUNING] Error using fine-tuned model: {e}, fallback to LLM → Category: {category}")
    else:
        # Fine-tuning not available, use LLM category
        category = parsed.get("category", "other")
        logging.info(f"[LLM] Using base LLM category detection → Category: {category}")
    
    # Validate category
    valid_categories = ["food", "travel", "accommodation", "office_supplies", "other"]
    # Map variations to valid categories
    category_mapping = {
        "Food": "food",
        "Travel": "travel",
        "Hotel": "accommodation",
        "Other": "other"
    }
    category = category_mapping.get(category, category.lower())
    
    if category not in valid_categories:
        category = "other"
    
    logging.info(f"[CATEGORY] Final category: {category} (model: {model_used})")

    # ---------------- CONFIDENCE ----------------
    try:
        confidence = float(parsed.get("confidence", 0.5))
    except:
        confidence = 0.5
    logging.info(f"[parse_receipt] Confidence: {confidence:.2f}")

    # ---------------- RESULT ----------------
    result = {
        "merchant": merchant,
        "amount": amount if amount and amount > 0 else None,
        "date": date,
        "category": category,
        "confidence": confidence,
        "status": "success",
        "ocr_text": ocr_text[:500],
        "model_used": model_used  # Track which model was used
    }

    # ---------------- VALIDATION ----------------
    missing_fields = []
    if not result["merchant"]:
        missing_fields.append("merchant")
    if not result["date"]:
        missing_fields.append("date")
    if not result["amount"]:
        missing_fields.append("amount")

    if missing_fields:
        result["status"] = "manual_review_required"
        logging.warning(f"[parse_receipt] Missing fields: {missing_fields} → manual review required")
    
    # Log final result
    logging.info(f"[parse_receipt] FINAL: merchant={result['merchant']}, amount={result['amount']}, date={result['date']}, category={result['category']}, status={result['status']}")

    return result