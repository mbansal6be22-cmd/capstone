# Reset System Script - Clean ChromaDB and Restart Services
# Run this to apply all fixes and re-ingest policy.txt

Write-Host "🔧 Resetting Expense Claim Validator System..." -ForegroundColor Cyan

# Step 1: Stop all running servers
Write-Host "`n📌 Step 1: Stopping servers..." -ForegroundColor Yellow
$processes = Get-Process | Where-Object { $_.ProcessName -like "*uvicorn*" -or $_.ProcessName -like "*streamlit*" }
if ($processes) {
    Write-Host "   Stopping running servers..."
    $processes | Stop-Process -Force
    Start-Sleep -Seconds 2
    Write-Host "   ✓ Servers stopped" -ForegroundColor Green
} else {
    Write-Host "   No servers running" -ForegroundColor Gray
}

# Step 2: Delete old ChromaDB
Write-Host "`n📌 Step 2: Cleaning ChromaDB..." -ForegroundColor Yellow
if (Test-Path "chroma_db") {
    Write-Host "   Removing old vector store..."
    Remove-Item -Path "chroma_db" -Recurse -Force
    Write-Host "   ✓ Old ChromaDB deleted" -ForegroundColor Green
} else {
    Write-Host "   No existing ChromaDB found" -ForegroundColor Gray
}

# Step 3: Delete old database (optional - to reset employee budgets)
Write-Host "`n📌 Step 3: Reset database? (Y/N)" -ForegroundColor Yellow
$response = Read-Host "   This will reset all employee budgets to ₹166,000"
if ($response -eq "Y" -or $response -eq "y") {
    if (Test-Path "expenses.db") {
        Remove-Item -Path "expenses.db" -Force
        Write-Host "   ✓ Database reset" -ForegroundColor Green
    }
} else {
    Write-Host "   Keeping existing database" -ForegroundColor Gray
}

# Step 4: Restart backend
Write-Host "`n📌 Step 4: Starting backend server..." -ForegroundColor Yellow
Write-Host "   Run this in a separate terminal:" -ForegroundColor Cyan
Write-Host "   uvicorn app.main:app --reload --reload-dir app --reload-exclude venv" -ForegroundColor White

# Step 5: Restart frontend
Write-Host "`n📌 Step 5: Starting frontend..." -ForegroundColor Yellow
Write-Host "   Run this in another terminal:" -ForegroundColor Cyan
Write-Host "   streamlit run app.py" -ForegroundColor White

Write-Host "`n✅ System reset complete!" -ForegroundColor Green
Write-Host "`n🎯 EXPECTED BEHAVIOR:" -ForegroundColor Cyan
Write-Host "   - Policy limits: Meal ₹4,150 | Transport ₹8,300 | Office ₹8,300" -ForegroundColor White
Write-Host "   - Monthly budget: ₹1,66,000 per employee" -ForegroundColor White
Write-Host "   - Food receipts (₹2245) should be APPROVED" -ForegroundColor White
Write-Host "   - Category detection improved (food keywords detected)" -ForegroundColor White
Write-Host "   - Weak OCR → Manual Review (not rejected)" -ForegroundColor White
Write-Host "`n💡 Tip: Test with a food receipt to verify all fixes are working" -ForegroundColor Yellow
