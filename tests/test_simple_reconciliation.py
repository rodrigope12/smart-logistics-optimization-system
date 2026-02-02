import sys
import os
from datetime import datetime
# Add 'backend' to sys.path so we can import 'app.reconciliation'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))

from app.reconciliation.simple_compare import SimpleReconciler, BankStatement, TaxReturn, Transaction

def test_reconciliation_logic():
    print("Testing Reconciliation Logic...")
    
    # Mock Data
    txs_1 = [
        Transaction(date=datetime(2023, 1, 15), description="Client Payment", amount=5000.0, type='DEPOSIT'),
        Transaction(date=datetime(2023, 1, 20), description="Internal Transfer", amount=1000.0, type='DEPOSIT', is_transfer=True),
        Transaction(date=datetime(2023, 2, 10), description="Office Rent", amount=2000.0, type='WITHDRAWAL'),
        Transaction(date=datetime(2023, 2, 15), description="Transfer to Savings", amount=500.0, type='WITHDRAWAL', is_transfer=True)
    ]
    
    bs1 = BankStatement(
        account_name="Operating",
        account_number_last4="1234",
        transactions=txs_1,
        year=2023
    )
    
    tax_return = TaxReturn(
        year=2023,
        form_type="1120S",
        gross_receipts=5000.0, # Matches "Client Payment"
        total_deductions=2000.0, # Matches "Office Rent"
        expenses={}
    )
    
    reconciler = SimpleReconciler()
    
    # Run Generation
    output_file = "test_reconciliation_output.xlsx"
    reconciler.generate_reconciliation_report([bs1], [tax_return], output_file)
    
    if os.path.exists(output_file):
        print("SUCCESS: Output file generated.")
        # Verify content with pandas
        import pandas as pd
        df = pd.read_excel(output_file, sheet_name='Summary by Account')
        print("Summary Data:")
        print(df)
        
        # Check specific logic
        # Actual Deposits should be 5000 (6000 total - 1000 transfer)
        # Difference vs Tax (5000) should be 0
        
    else:
        print("FAILURE: Output file not found.")

if __name__ == "__main__":
    test_reconciliation_logic()
