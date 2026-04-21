import streamlit as st
import requests
from datetime import datetime
import json
import os
import pandas as pd
import sqlite3
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ---------------- CONFIG ----------------
st.set_page_config(
    page_title="Expense Claim Validator",
    page_icon="💸",
    layout="centered"
)

API_URL = "http://127.0.0.1:8000/submit-receipt"

# ---------------- CLAIMS PERSISTENCE ----------------
CLAIMS_FILE = "claims_data.json"

def save_claims():
    """Save all claims to JSON file"""
    with open(CLAIMS_FILE, 'w') as f:
        json.dump(st.session_state.all_claims, f, indent=2)

def load_claims():
    """Load claims from JSON file"""
    if os.path.exists(CLAIMS_FILE):
        try:
            with open(CLAIMS_FILE, 'r') as f:
                return json.load(f)
        except:
            return []
    return []

# ---------------- AUTHORIZED EMPLOYEES DATABASE ----------------
AUTHORIZED_EMPLOYEES = [
    "Manika Bansal",
    "Rahul Sharma",
    "Priya Singh",
    "Amit Kumar",
    "Neha Gupta",
    "Vikram Patel",
    "Sneha Reddy",
    "Rohan Mehta"
]

FINANCE_ADMINS = [
    "admin1"
]


# ---------------- SESSION STATE ----------------
if "history" not in st.session_state:
    st.session_state.history = []

if "stats" not in st.session_state:
    st.session_state.stats = {
        "approved": 0,
        "rejected": 0,
        "review": 0
    }

# RBAC: Track user role and login
if "role" not in st.session_state:
    st.session_state.role = None
if "username" not in st.session_state:
    st.session_state.username = ""
# Per-user claims: store all claims in st.session_state.all_claims
if "all_claims" not in st.session_state:
    st.session_state.all_claims = load_claims()  # Load from file on startup
# Sidebar menu selection
if "menu_selection" not in st.session_state:
    st.session_state.menu_selection = "Claim Upload"


# ---------------- HEADER ----------------
st.markdown("""
<h1 style='text-align:center;'>💸 Expense Claim Validator</h1>
<p style='text-align:center;color:gray;'>Production Demo with <b>Role-Based Access Control (RBAC)</b></p>
<div style='text-align:center; color:#6366f1; font-size:1.1em;'>
    👥 Roles: <b>Employee</b> | <b>Finance Admin</b>
</div>
""", unsafe_allow_html=True)
st.divider()

# ---------------- LOGIN / ROLE SELECTION ----------------
if not st.session_state.role:
    st.markdown("<div style='background:#f1f5f9;padding:1.5em 2em;border-radius:1em;margin-bottom:2em;'>", unsafe_allow_html=True)
    st.markdown("### 👥 Login / Select Role")
    username = st.text_input("Username", key="login_username", placeholder="Enter your full name")
    role = st.selectbox("Select your role", ["Employee", "Finance Admin"], key="login_role")
    if st.button("Login", key="login_btn"):
        if username.strip():
            # Validate employee registration
            if role == "Employee" and username.strip() not in AUTHORIZED_EMPLOYEES:
                st.error("❌ Access Denied: You are not a registered employee. Please contact HR.")
            elif role == "Finance Admin" and username.strip() not in FINANCE_ADMINS:
                st.error("❌ Access Denied: You do not have Finance Admin privileges.")
            else:
                st.session_state.role = role
                st.session_state.username = username.strip()
                st.rerun()
        else:
            st.error("Please enter your username.")
    
    # Show registered employees info
    with st.expander("ℹ️ View Registered Employees"):
        st.write("**Authorized Employees:**")
        for emp in AUTHORIZED_EMPLOYEES:
            st.write(f"- {emp}")
    st.stop()
else:
    # Logout button in sidebar
    with st.sidebar:
        if st.button("🚪 Logout", key="logout_btn", use_container_width=True):
            st.session_state.role = None
            st.session_state.username = ""
            # Don't clear all_claims - preserve data across sessions
            st.rerun()
    
    st.markdown(f"<div style='text-align:right;color:#64748b;font-size:1em;'>Logged in as <b>{st.session_state.username}</b> (<b>{st.session_state.role}</b>)</div>", unsafe_allow_html=True)


# ---------------- SIDEBAR NAVIGATION ----------------
st.sidebar.title("📋 Navigation")
st.sidebar.markdown(f"**User:** {st.session_state.username}")
st.sidebar.markdown(f"**Role:** {st.session_state.role}")
st.sidebar.divider()

if st.session_state.role == "Employee":
    menu_options = ["📝 Claim Upload", "📜 My History", "💰 Budget Balance", "📋 View Policy", "💬 Ask AI Assistant"]
elif st.session_state.role == "Finance Admin":
    menu_options = ["💸 Process Payouts", "📈 Payout History", "📊 All Claims", "🔍 Query Claims", "💬 Ask AI Assistant"]
else:
    menu_options = []

menu_selection = st.sidebar.radio("Select Option:", menu_options)

# ---------------- RBAC UI ----------------
role = st.session_state.role
username = st.session_state.username

# Helper: filter claims for current user/role
def get_visible_claims():
    if role == "Employee":
        # Only show claims submitted by this user
        return [item for item in st.session_state.all_claims if item["name"] == username]
    elif role == "Finance Admin":
        # Show all approved claims for payout
        return [item for item in st.session_state.all_claims if item["status"] == "APPROVED"]
    return []

if role == "Employee":
    # ---------------- BUDGET ALERTS ----------------
    # Calculate budget usage for all categories
    my_claims = [c for c in st.session_state.all_claims if c['name'] == username and c['status'] in ['APPROVED', 'PAID']]
    category_limits = {"food": 6000, "travel": 150000, "hotel": 10000, "other": 5000}
    category_spending = {"food": 0, "travel": 0, "hotel": 0, "other": 0}
    
    for claim in my_claims:
        cat = claim.get('category', 'other').lower()
        # Map office_supplies and accommodation to other for budget tracking
        if cat == 'office_supplies' or cat == 'accommodation':
            cat = 'other'
        if cat in category_spending:
            category_spending[cat] += claim['amount']
    
    # Check for budget alerts (90% threshold)
    budget_warnings = []
    for category, limit in category_limits.items():
        spent = category_spending[category]
        percentage = (spent / limit * 100) if limit > 0 else 0
        if percentage >= 90:
            remaining = limit - spent
            budget_warnings.append({
                "category": category,
                "percentage": percentage,
                "spent": spent,
                "limit": limit,
                "remaining": remaining
            })
    
    # Display budget warnings
    if budget_warnings:
        for warning in budget_warnings:
            if warning['percentage'] >= 100:
                st.error(f"⚠️ **BUDGET EXCEEDED:** {warning['category'].title()} budget exhausted! You've spent ₹{warning['spent']:,.2f} / ₹{warning['limit']:,} ({warning['percentage']:.1f}%). Over by ₹{abs(warning['remaining']):,.2f}")
            else:
                st.warning(f"⚠️ **BUDGET ALERT:** {warning['category'].title()} budget at {warning['percentage']:.1f}%! Spent ₹{warning['spent']:,.2f} / ₹{warning['limit']:,}. Only ₹{warning['remaining']:,.2f} remaining.")
    
    # Show green success if all budgets are healthy (<75%)
    if not budget_warnings:
        max_usage = max([category_spending[cat] / category_limits[cat] * 100 for cat in category_limits.keys()]) if my_claims else 0
        if max_usage < 75:
            st.success(f"✅ All budgets healthy! Highest usage: {max_usage:.1f}%")
    
    st.divider()
    
    if menu_selection == "📝 Claim Upload":
        st.markdown("<h3>📝 Submit Expense Claim</h3>", unsafe_allow_html=True)
        st.info("👨‍💼 As an Employee, you can submit expense claims and track their approval status.")
        
        with st.form("expense_form"):
            uploaded_file = st.file_uploader("📎 Upload Receipt", type=["png", "jpg", "jpeg"])
            submitted = st.form_submit_button("🚀 Submit Claim")
        if submitted:
            if not uploaded_file:
                st.error("Please upload a receipt.")
            else:
                with st.spinner("🔍 Processing receipt..."):
                    try:
                        # Read file for duplicate detection
                        file_content = uploaded_file.read()
                        uploaded_file.seek(0)  # Reset file pointer
                        
                        response = requests.post(
                            API_URL,
                            files={"receipt": uploaded_file},
                            data={"employee_name": username},
                            timeout=60
                        )
                        if response.status_code != 200:
                            error_detail = response.json().get("detail", "Unknown error") if response.content else "No response"
                            st.error(f"❌ Server error ({response.status_code}): {error_detail}")
                            st.error(f"🔍 Debug: Check if FastAPI is running on {API_URL}")
                        else:
                            result = response.json()
                            receipt = result.get("data", {}).get("receipt", {})
                            status = result.get("status", "FLAGGED")
                            reason = result.get("reason", "No reason provided")
                            amount = receipt.get("amount", 0)
                            merchant = receipt.get("merchant", "Unknown")
                            category = receipt.get("category", "other")
                            date = receipt.get("date", "Unknown")
                            
                            # ---------------- CHECK 1: VERIFY NOT A DUPLICATE CLAIM ----------------
                            is_duplicate = False
                            for existing_claim in st.session_state.all_claims:
                                if (existing_claim['name'] == username and 
                                    existing_claim.get('merchant') == merchant and 
                                    existing_claim['amount'] == amount and 
                                    existing_claim.get('category') == category):
                                    is_duplicate = True
                                    break
                            
                            if is_duplicate:
                                # COMPLETE REJECTION - Duplicate claim
                                st.error("❌ DUPLICATE CLAIM - Completely Rejected!")
                                st.warning("⚠️ This receipt has already been submitted. The same claim cannot be processed twice.")
                                st.info("💡 If this is a different expense, please verify the merchant name, amount, or category is different.")
                                
                                # Do NOT save this duplicate claim
                                st.session_state.stats["rejected"] += 1
                                
                            else:
                                # ---------------- PROCEED: Process the claim ----------------
                                # ---------------- CHECK BUDGET ----------------
                                my_claims = [c for c in st.session_state.all_claims if c['name'] == username and c['status'] in ['APPROVED', 'PAID']]
                                category_limits = {"food": 6000, "travel": 150000, "hotel": 10000, "other": 5000}
                                
                                # Map category for budget tracking
                                budget_category = category.lower()
                                if budget_category in ['office_supplies', 'accommodation']:
                                    budget_category = 'other'
                                
                                cat_limit = category_limits.get(budget_category, 5000)
                                cat_spending = sum(c['amount'] for c in my_claims 
                                                 if (c.get('category', '').lower() == budget_category 
                                                     or (budget_category == 'other' and c.get('category', '').lower() in ['office_supplies', 'accommodation', 'other'])))
                                remaining_budget = cat_limit - cat_spending
                                
                                # Simple budget check: approve or reject
                                if amount > remaining_budget:
                                    # Complete rejection: exceeds budget
                                    status = "REJECTED"
                                
                                # ---------------- DISPLAY STATUS ----------------
                                if status == "APPROVED":
                                    st.success("✅ Claim Approved")
                                    st.session_state.stats["approved"] += 1
                                elif status == "MANUAL_REVIEW":
                                    st.warning("⚠️ Needs Manual Review")
                                    st.session_state.stats["review"] += 1
                                elif status == "REJECTED":
                                    st.error("❌ Claim Rejected")
                                    if amount > remaining_budget:
                                        st.warning(f"⚠️ Insufficient budget: ₹{amount:,.2f} requested but only ₹{remaining_budget:,.2f} remaining")
                                    st.session_state.stats["rejected"] += 1
                                else:
                                    st.error("❌ Claim Flagged")
                                    st.session_state.stats["rejected"] += 1
                                
                                # ---------------- DETAILS ----------------
                                st.subheader("📄 Extracted Details")
                                
                                # Show which model was used (if available)
                                model_used = result.get("data", {}).get("receipt", {}).get("model_used", "base_llm")
                                if model_used == "fine_tuned":
                                    st.success("🤖 **Using Fine-tuned Model** - Enhanced accuracy!")
                                else:
                                    st.info("🔧 Using Base Model - Train custom model for better accuracy")
                                
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.write(f"**👤 Employee:** {username}")
                                    st.write(f"**🏪 Merchant:** {merchant}")
                                    st.write(f"**💰 Amount:** ₹{amount:,.2f}")
                                with col2:
                                    st.write(f"**📅 Date:** {date}")
                                    st.write(f"**🏷 Category:** {category}")
                                    st.write(f"**📊 Status:** {status}")
                                with st.expander("📘 View Reason"):
                                    st.write(reason)
                                
                                # ---------------- SAVE CLAIM ----------------
                                claim = {
                                    "name": username,
                                    "amount": amount,
                                    "status": status,
                                    "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                    "merchant": merchant,
                                    "category": category,
                                    "reason": reason
                                }
                                st.session_state.all_claims.insert(0, claim)
                                save_claims()  # Persist to file
                                
                                # Show current budget status
                                my_claims_final = [c for c in st.session_state.all_claims if c['name'] == username and c['status'] in ['APPROVED', 'PAID']]
                                category_limits_final = {"food": 6000, "travel": 150000, "hotel": 10000, "other": 5000}
                                
                                # Map office_supplies and accommodation to other for budget tracking
                                budget_category_final = category.lower()
                                if budget_category_final in ['office_supplies', 'accommodation']:
                                    budget_category_final = 'other'
                                    
                                    cat_limit_final = category_limits_final.get(budget_category_final, 5000)
                                    cat_spending_final = sum(c['amount'] for c in my_claims_final 
                                                     if (c.get('category', '').lower() == budget_category_final 
                                                         or (budget_category_final == 'other' and c.get('category', '').lower() in ['office_supplies', 'accommodation', 'other'])))
                                    remaining_final = cat_limit_final - cat_spending_final
                                    
                                    display_cat = 'Other/Office Supplies' if budget_category_final == 'other' and category.lower() == 'office_supplies' else category.title()
                                    st.info(f"📊 {display_cat} Budget: ₹{cat_spending_final:,.2f} / ₹{cat_limit_final:,} used | Remaining: ₹{remaining_final:,.2f}")
                    except Exception as e:
                        st.error(f"❌ Error processing receipt: {str(e)}")
                        st.error(f"🔍 Error type: {type(e).__name__}")
                        import traceback
                        st.error(f"📋 Details: {traceback.format_exc()}")
    
    elif menu_selection == "📜 My History":
        st.markdown("<h3>📜 My Claims History</h3>", unsafe_allow_html=True)
        my_claims = get_visible_claims()
        if my_claims:
            st.success(f"📊 Total Claims: {len(my_claims)}")
            
            # Group claims by category
            categories = {"food": "🍽️ Food", "travel": "✈️ Travel", "hotel": "🏨 Hotel", "accommodation": "🏨 Accommodation", "other": "📦 Other", "office_supplies": "📦 Office Supplies"}
            
            for cat_key, cat_name in categories.items():
                cat_claims = [c for c in my_claims if c.get('category', '').lower() == cat_key]
                
                if cat_claims:
                    st.markdown(f"### {cat_name} Expenses")
                    st.markdown(f"**Total Claims:** {len(cat_claims)} | **Total Amount:** ₹{sum(c['amount'] for c in cat_claims):,.2f}")
                    
                    # Create table data
                    table_data = []
                    for claim in cat_claims:
                        status_emoji = "✅" if claim['status'] == "APPROVED" else ("❌" if claim['status'] == "REJECTED" else ("💸" if claim['status'] == "PAID" else "⚠️"))
                        table_data.append({
                            "Date": claim['date'],
                            "Merchant": claim.get('merchant', 'N/A'),
                            "Amount": f"₹{claim['amount']:,.2f}",
                            "Status": f"{status_emoji} {claim['status']}"
                        })
                    
                    # Display as table
                    df = pd.DataFrame(table_data)
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    
                    # Expandable details for each claim
                    with st.expander("View Detailed Claims"):
                        for idx, item in enumerate(cat_claims):
                            status_color = "#22c55e" if item['status'] == "APPROVED" else ("#ef4444" if item['status'] == "REJECTED" else ("#6366f1" if item['status'] == "PAID" else "#f59e42"))
                            st.markdown(f"""
                            **Claim #{idx+1}** | 💰 ₹{item['amount']} | 🏪 {item.get('merchant', 'N/A')} | 📅 {item['date']}  
                            Status: <span style='color:{status_color};font-weight:bold;'>{item['status']}</span>
                            """, unsafe_allow_html=True)
                            if item.get('reason'):
                                st.caption(f"Reason: {item['reason']}")
                            st.divider()
                    
                    st.divider()
        else:
            st.markdown("""
            <div style='text-align:center; padding: 3rem; background: #f8f9fa; border-radius: 1rem; margin: 2rem 0;'>
                <h1 style='font-size: 4rem; margin: 0;'>🎉</h1>
                <h3 style='color: #6c757d;'>No Claims Yet!</h3>
                <p style='color: #6c757d;'>Start by uploading your first receipt to track your expenses.</p>
                <p style='color: #6366f1; font-weight: 600;'>👉 Go to "Claim Upload" to get started!</p>
            </div>
            """, unsafe_allow_html=True)
    
    elif menu_selection == "💰 Budget Balance":
        st.markdown("<h3>💰 Budget Balance by Category</h3>", unsafe_allow_html=True)
        st.info("📊 View your spending across different expense categories")
        
        # Category limits (from policy)
        category_budgets = {
            "food": 6000,
            "travel": 150000,
            "hotel": 10000,
            "other": 5000
        }
        
        my_claims = get_visible_claims()
        # Calculate spending by category
        category_spending = {"food": 0, "travel": 0, "hotel": 0, "other": 0}
        for claim in my_claims:
            if claim['status'] in ["APPROVED", "PAID"]:
                cat = claim.get('category', 'other').lower()
                # Map office_supplies and accommodation to other for budget tracking
                if cat in ['office_supplies', 'accommodation']:
                    cat = 'other'
                if cat in category_spending:
                    category_spending[cat] += claim['amount']
        
        # Display budget breakdown
        for category, budget in category_budgets.items():
            spent = category_spending[category]
            remaining = budget - spent
            percentage = (spent / budget * 100) if budget > 0 else 0
            
            st.subheader(f"🏷 {category.title()}")
            col1, col2, col3 = st.columns(3)
            col1.metric("Budget", f"₹{budget:,}")
            col2.metric("Spent", f"₹{spent:,.2f}")
            col3.metric("Remaining", f"₹{remaining:,.2f}")
            
            # Progress bar
            st.progress(min(percentage / 100, 1.0))
            if percentage > 100:
                st.error(f"⚠️ Over budget by ₹{spent - budget:,.2f}")
            elif percentage > 80:
                st.warning(f"⚠️ {percentage:.1f}% of budget used")
            else:
                st.success(f"✅ {percentage:.1f}% of budget used")
            st.divider()
        
        if not my_claims:
            st.markdown("""
            <div style='text-align:center; padding: 2rem; background: #f0f9ff; border-radius: 1rem; margin: 1rem 0;'>
                <h1 style='font-size: 3rem; margin: 0;'>📊</h1>
                <h3 style='color: #6c757d;'>All Budgets at 100%</h3>
                <p style='color: #6c757d;'>No approved expenses yet. Your full budget is available!</p>
            </div>
            """, unsafe_allow_html=True)
    
    elif menu_selection == "📋 View Policy":
        st.markdown("<h3>📋 Company Expense Policy</h3>", unsafe_allow_html=True)
        st.info("📖 Review the expense policy before submitting your claims to ensure compliance.")
        
        # Read and display policy
        try:
            with open("policy.txt", "r", encoding="utf-8") as f:
                policy_content = f.read()
            
            # Display policy in formatted sections
            st.markdown("---")
            
            # Parse and display each section
            sections = policy_content.split('\n\n')
            for section in sections:
                if section.strip():
                    # Check if it's a heading
                    if section.startswith('EXPENSE') or section.startswith('1.') or section.startswith('2.') or section.startswith('3.') or section.startswith('4.') or section.startswith('5.') or section.startswith('6.'):
                        st.markdown(f"**{section}**")
                    else:
                        st.text(section)
            
            st.markdown("---")
            
            # Quick reference table
            st.markdown("### 💡 Quick Reference")
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("""
                **Category Limits:**
                - 🍽️ Food: ₹6,000/month
                - ✈️ Travel: ₹1,50,000/month
                """)
            
            with col2:
                st.markdown("""
                **Category Limits:**
                - 🏨 Hotel: ₹10,000/night
                - 📦 Other: ₹5,000/month
                """)
            
            st.success("💡 Tip: Keep your receipts clear and submit within 30 days of purchase!")
            
        except FileNotFoundError:
            st.error("❌ Policy file not found. Please contact admin.")
        except Exception as e:
            st.error(f"❌ Error reading policy: {str(e)}")

elif role == "Finance Admin":
    if menu_selection == "💸 Process Payouts":
        st.markdown("<h3>💰 Finance Dashboard: Final Payout</h3>", unsafe_allow_html=True)
        st.info("👨‍💼 As a Finance Admin, you can process payouts for approved claims.")
        
        approved_claims = get_visible_claims()
        if approved_claims:
            total_payout = sum(item['amount'] for item in approved_claims)
            st.success(f"💵 {len(approved_claims)} approved claim(s) | Total Payout: ₹{total_payout:,.2f}")
            
            for idx, item in enumerate(approved_claims):
                with st.expander(f"💳 Claim #{idx+1}: {item['name']} | ₹{item['amount']} | {item['date']}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**👤 Employee:** {item['name']}")
                        st.write(f"**💰 Amount:** ₹{item['amount']}")
                        st.write(f"**🏪 Merchant:** {item.get('merchant', 'N/A')}")
                    with col2:
                        st.write(f"**📅 Date:** {item['date']}")
                        st.write(f"**🏷 Category:** {item.get('category', 'N/A')}")
                        st.markdown(f"**📊 Status:** <span style='color:#22c55e;font-weight:bold;'>{item['status']}</span>", unsafe_allow_html=True)
                    
                    st.divider()
                    # Confirmation checkbox before payment
                    confirm_key = f"confirm_paid_{idx}"
                    if confirm_key not in st.session_state:
                        st.session_state[confirm_key] = False
                    
                    confirm = st.checkbox(f"✅ I confirm the payout of ₹{item['amount']:,.2f} to {item['name']}", key=confirm_key)
                    
                    if st.button(f"💸 Mark as Paid", key=f"finance_paid_{idx}", type="primary", disabled=not confirm):
                        # Update status
                        item["status"] = "PAID"
                        save_claims()  # Persist to file
                        st.session_state[confirm_key] = False  # Reset confirmation
                        
                        # Show success before rerun
                        st.balloons()
                        
                        # Force immediate refresh to update the list
                        st.rerun()
                    
                    if not confirm:
                        st.caption("⚠️ Please confirm before marking as paid")
        else:
            st.markdown("""
            <div style='text-align:center; padding: 3rem; background: #f0fdf4; border-radius: 1rem; margin: 2rem 0;'>
                <h1 style='font-size: 4rem; margin: 0;'>✅</h1>
                <h3 style='color: #16a34a;'>All Caught Up!</h3>
                <p style='color: #6c757d;'>No approved claims pending payout at the moment.</p>
                <p style='color: #6c757d;'>Check back later or view payout history.</p>
            </div>
            """, unsafe_allow_html=True)
    
    elif menu_selection == "📈 Payout History":
        st.markdown("<h3>📈 Payout History</h3>", unsafe_allow_html=True)
        paid_claims = [item for item in st.session_state.all_claims if item['status'] == "PAID"]
        if paid_claims:
            total_paid = sum(item['amount'] for item in paid_claims)
            st.success(f"💸 Total Paid: ₹{total_paid:,.2f} ({len(paid_claims)} claims)")
            for idx, item in enumerate(paid_claims[:20]):
                st.markdown(f"""
                💸 **{item['name']}** | 💰 ₹{item['amount']} | 🏪 {item.get('merchant', 'N/A')} | 📅 {item['date']}  
                Status: <span style='color:#6366f1;font-weight:bold;'>PAID</span>
                """, unsafe_allow_html=True)
                st.divider()
        else:
            st.markdown("""
            <div style='text-align:center; padding: 3rem; background: #fef3c7; border-radius: 1rem; margin: 2rem 0;'>
                <h1 style='font-size: 4rem; margin: 0;'>💸</h1>
                <h3 style='color: #92400e;'>No Payouts Yet</h3>
                <p style='color: #6c757d;'>No claims have been marked as paid yet.</p>
                <p style='color: #6c757d;'>Process payouts from the "Process Payouts" section.</p>
            </div>
            """, unsafe_allow_html=True)
    
    elif menu_selection == "📊 All Claims":
        st.markdown("<h3>📊 All Claims Overview</h3>", unsafe_allow_html=True)
        all_claims = st.session_state.all_claims
        if all_claims:
            # Summary stats
            total_approved = len([c for c in all_claims if c['status'] == 'APPROVED'])
            total_paid = len([c for c in all_claims if c['status'] == 'PAID'])
            total_rejected = len([c for c in all_claims if c['status'] == 'REJECTED'])
            total_pending = len([c for c in all_claims if c['status'] in ['MANUAL_REVIEW', 'FLAGGED']])
            
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("✅ Approved (Unpaid)", total_approved)
            col2.metric("💸 Paid", total_paid)
            col3.metric("❌ Rejected", total_rejected)
            col4.metric("⚠️ Pending", total_pending)
            
            st.divider()
            
            # Tabs for Paid vs Unpaid
            tab1, tab2, tab3 = st.tabs(["💸 Paid Claims", "✅ Unpaid (Approved)", "📋 All Claims"])
            
            with tab1:
                paid_claims = [c for c in all_claims if c['status'] == 'PAID']
                if paid_claims:
                    st.success(f"💸 Total Paid: ₹{sum(c['amount'] for c in paid_claims):,.2f} ({len(paid_claims)} claims)")
                    for idx, item in enumerate(paid_claims):
                        with st.expander(f"💸 Claim #{idx+1}: {item['name']} | ₹{item['amount']} | {item['date']}"):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write(f"**👤 Employee:** {item['name']}")
                                st.write(f"**💰 Amount:** ₹{item['amount']}")
                                st.write(f"**🏪 Merchant:** {item.get('merchant', 'N/A')}")
                            with col2:
                                st.write(f"**📅 Date:** {item['date']}")
                                st.write(f"**🏷 Category:** {item.get('category', 'N/A')}")
                                st.markdown(f"**📊 Status:** <span style='color:#6366f1;font-weight:bold;'>PAID</span>", unsafe_allow_html=True)
                else:
                    st.info("No paid claims yet.")
            
            with tab2:
                unpaid_claims = [c for c in all_claims if c['status'] == 'APPROVED']
                if unpaid_claims:
                    st.warning(f"⚠️ Total Unpaid: ₹{sum(c['amount'] for c in unpaid_claims):,.2f} ({len(unpaid_claims)} claims)")
                    for idx, item in enumerate(unpaid_claims):
                        with st.expander(f"✅ Claim #{idx+1}: {item['name']} | ₹{item['amount']} | {item['date']}"):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write(f"**👤 Employee:** {item['name']}")
                                st.write(f"**💰 Amount:** ₹{item['amount']}")
                                st.write(f"**🏪 Merchant:** {item.get('merchant', 'N/A')}")
                            with col2:
                                st.write(f"**📅 Date:** {item['date']}")
                                st.write(f"**🏷 Category:** {item.get('category', 'N/A')}")
                                st.markdown(f"**📊 Status:** <span style='color:#22c55e;font-weight:bold;'>APPROVED (Pending Payout)</span>", unsafe_allow_html=True)
                else:
                    st.info("No unpaid claims. All caught up!")
            
            with tab3:
                st.info(f"📋 Total Claims: {len(all_claims)}")
                for idx, item in enumerate(all_claims[:30]):
                    status_color = "#22c55e" if item['status'] == "APPROVED" else ("#ef4444" if item['status'] == "REJECTED" else ("#6366f1" if item['status'] == "PAID" else "#f59e42"))
                    status_emoji = "✅" if item['status'] == "APPROVED" else ("❌" if item['status'] == "REJECTED" else ("💸" if item['status'] == "PAID" else "⚠️"))
                    
                    st.markdown(f"""
                    {status_emoji} **{item['name']}** | 💰 ₹{item['amount']} | 🏪 {item.get('merchant', 'N/A')} | 📅 {item['date']}  
                    Status: <span style='color:{status_color};font-weight:bold;'>{item['status']}</span>
                    """, unsafe_allow_html=True)
                    st.divider()
        else:
            st.markdown("""
            <div style='text-align:center; padding: 3rem; background: #f3f4f6; border-radius: 1rem; margin: 2rem 0;'>
                <h1 style='font-size: 4rem; margin: 0;'>📊</h1>
                <h3 style='color: #6c757d;'>No Claims Data</h3>
                <p style='color: #6c757d;'>No expense claims have been submitted yet.</p>
                <p style='color: #6c757d;'>Claims will appear here once employees start submitting.</p>
            </div>
            """, unsafe_allow_html=True)
    
    elif menu_selection == "🔍 Query Claims":
        st.markdown("<h3>🔍 Natural Language Query</h3>", unsafe_allow_html=True)
        st.info("🤖 Ask questions about claims in natural language, and I'll convert them to SQL queries!")
        
        # Convert claims to DataFrame for querying
        if st.session_state.all_claims:
            df = pd.DataFrame(st.session_state.all_claims)
            
            # Show sample queries
            with st.expander("💡 Example Queries"):
                st.write("""
                - Show all food expenses over ₹5000
                - List rejected claims from Manika Bansal
                - Total amount of approved claims
                - Show travel expenses in descending order
                - Count claims by category
                - Find claims with amount greater than ₹10000
                """)
            
            # Natural language query input
            user_query = st.text_input("💬 Ask a question about claims:", placeholder="e.g., Show all approved food claims over ₹2000")
            
            if st.button("🚀 Execute Query", type="primary") and user_query:
                with st.spinner("🤖 Converting to SQL..."):
                    try:
                        # Use LLM to convert natural language to SQL
                        from groq import Groq
                        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
                        
                        # Create a temporary SQLite database
                        conn = sqlite3.connect(':memory:')
                        df.to_sql('claims', conn, index=False, if_exists='replace')
                        
                        # Get table schema
                        schema = pd.read_sql("PRAGMA table_info(claims)", conn).to_string()
                        
                        # LLM prompt for text-to-SQL
                        prompt = f"""You are a SQL expert. Convert the following natural language query to a SQL query.

Database Schema:
Table: claims
Columns: {', '.join(df.columns.tolist())}

Sample data:
{df.head(3).to_string()}

Natural Language Query: {user_query}

Generate ONLY the SQL query without any explanation. Use SQLite syntax.
Query:"""
                        
                        response = client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            messages=[{"role": "user", "content": prompt}],
                            temperature=0
                        )
                        
                        sql_query = response.choices[0].message.content.strip()
                        # Remove markdown code blocks if present
                        sql_query = sql_query.replace('```sql', '').replace('```', '').strip()
                        
                        st.code(sql_query, language="sql")
                        
                        # Execute the SQL query
                        result_df = pd.read_sql(sql_query, conn)
                        conn.close()
                        
                        if not result_df.empty:
                            st.success(f"✅ Found {len(result_df)} result(s)")
                            st.dataframe(result_df, use_container_width=True)
                            
                            # Download option
                            csv = result_df.to_csv(index=False)
                            st.download_button(
                                label="💾 Download Results as CSV",
                                data=csv,
                                file_name="query_results.csv",
                                mime="text/csv"
                            )
                        else:
                            st.warning("⚠️ No results found for this query.")
                            
                    except Exception as e:
                        st.error(f"❌ Error executing query: {str(e)}")
                        st.info("Try rephrasing your question or use one of the example queries.")
        else:
            st.markdown("""
            <div style='text-align:center; padding: 3rem; background: #f0f9ff; border-radius: 1rem; margin: 2rem 0;'>
                <h1 style='font-size: 4rem; margin: 0;'>🔍</h1>
                <h3 style='color: #6c757d;'>No Data to Query</h3>
                <p style='color: #6c757d;'>No claims have been submitted yet. Query feature will be available once data is available.</p>
            </div>
            """, unsafe_allow_html=True)

# ---------------- AI ASSISTANT (BOTH ROLES) ----------------
if menu_selection == "💬 Ask AI Assistant":
    st.markdown("<h3>💬 AI Assistant with Function Calling & MCP</h3>", unsafe_allow_html=True)
    st.info("🤖 Ask questions about expenses, budgets, or policies. The AI can call functions to get real-time data!")
    
    # Initialize user-specific chat history in session state
    chat_key = f"chat_history_{username}_{role}"
    if chat_key not in st.session_state:
        st.session_state[chat_key] = []
    
    # Show MCP indicator
    st.success("✅ **Model Context Protocol (MCP)** enabled - conversation context is maintained across messages")
    st.success("✅ **Function Calling** enabled - AI can check budgets, policies, and history")
    st.info(f"🔒 **Private conversation** - Only you can see your chat history")
    
    # Display chat history (user-specific)
    for msg in st.session_state[chat_key]:
        if msg["role"] == "user":
            st.chat_message("user").markdown(msg["content"])
        else:
            with st.chat_message("assistant"):
                st.markdown(msg["content"])
                if "function_calls" in msg:
                    with st.expander("🔧 Function Calls Made"):
                        st.json(msg["function_calls"])
    
    # Chat input
    user_question = st.chat_input("Ask me anything about your expenses...")
    
    if user_question:
        # Add user message to user-specific history
        st.session_state[chat_key].append({"role": "user", "content": user_question})
        st.chat_message("user").markdown(user_question)
        
        # Process with function calling
        with st.spinner("🤖 AI is thinking and calling functions..."):
            try:
                from app.agents.enhanced_auditor import EnhancedAuditorAgent
                from app.rag.policy_rag import PolicyRAG
                from groq import Groq
                import os
                
                # Initialize RAG with policy file
                rag = PolicyRAG(policy_file="policy.txt", use_pdf=False)
                session_id = f"{username}_{role}"
                agent = EnhancedAuditorAgent(rag, session_id=session_id)
                
                # Prepare context-aware prompt
                context_prompt = f"""
User: {username} (Role: {role})
Question: {user_question}

Available data context:
- Total claims in system: {len(st.session_state.all_claims)}
- User's claims: {len([c for c in st.session_state.all_claims if c['name'] == username])}

Use available functions to answer the question with specific data.
If asked about budgets, use get_employee_budget.
If asked about spending, use calculate_total_spending.
If asked about policy, explain from your knowledge.
If asked about history, use get_employee_claim_history.
"""
                
                # Simple Q&A (not full audit)
                client = Groq(api_key=os.getenv("GROQ_API_KEY"))
                from app.tools.function_calls import ExpenseTools
                from app.mcp import mcp_manager
                
                context = mcp_manager.get_or_create_context(session_id)
                context.add_message("user", context_prompt)
                
                tools = ExpenseTools()
                messages = [
                    {"role": "system", "content": "You are a helpful expense management assistant. Use functions to provide accurate, data-driven answers. Format your responses clearly with bullet points, proper currency symbols (₹), and organized information. Present spending data in a structured, easy-to-read format."},
                    {"role": "user", "content": context_prompt}
                ]
                
                response = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=messages,
                    tools=tools.get_function_definitions(),
                    tool_choice="auto",
                    temperature=0.3,
                    max_tokens=1000
                )
                
                assistant_message = response.choices[0].message
                function_calls_made = []
                
                # Handle function calls
                if assistant_message.tool_calls:
                    for tool_call in assistant_message.tool_calls:
                        function_name = tool_call.function.name
                        function_args = json.loads(tool_call.function.arguments)
                        
                        function_calls_made.append({
                            "function": function_name,
                            "arguments": function_args
                        })
                        
                        # Execute function
                        result = tools.execute_function(
                            function_name,
                            function_args,
                            st.session_state.all_claims
                        )
                        
                        # Add to messages and call LLM again with result
                        messages.append({
                            "role": "assistant",
                            "content": assistant_message.content or "",
                            "tool_calls": [tc.model_dump() for tc in assistant_message.tool_calls]
                        })
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": function_name,
                            "content": result
                        })
                    
                    # Call LLM again with function results
                    final_response = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=messages,
                        temperature=0.3,
                        max_tokens=1000
                    )
                    
                    answer = final_response.choices[0].message.content
                else:
                    answer = assistant_message.content
                
                # Add to user-specific chat history
                response_msg = {"role": "assistant", "content": answer}
                if function_calls_made:
                    response_msg["function_calls"] = function_calls_made
                
                st.session_state[chat_key].append(response_msg)
                
                # Display response with better formatting
                with st.chat_message("assistant"):
                    st.markdown(answer)
                    if function_calls_made:
                        with st.expander("🔧 Function Calls Made"):
                            st.json(function_calls_made)
                
                # Add to MCP context
                context.add_message("assistant", answer)
                
            except Exception as e:
                error_msg = f"Sorry, I encountered an error: {str(e)}"
                st.session_state[chat_key].append({"role": "assistant", "content": error_msg})
                st.chat_message("assistant").write(error_msg)
    
    # Show context info
    with st.expander("ℹ️ MCP Context Info"):
        st.write(f"**Session ID**: {username}_{role}")
        st.write(f"**Messages in context**: {len(st.session_state[chat_key])}")
        st.write("**Context is preserved** across your conversation in this session")
    
    # Clear context button
    if st.button("🔄 Clear Conversation History"):
        st.session_state[chat_key] = []
        try:
            from app.mcp import mcp_manager
            mcp_manager.delete_context(f"{username}_{role}")
            st.success("✅ Conversation history cleared!")
        except:
            pass
        st.rerun()
