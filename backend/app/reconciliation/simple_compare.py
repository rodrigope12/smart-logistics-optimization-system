import pandas as pd
import pdfplumber
import pytesseract
from pdf2image import convert_from_path
import re
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, validator
from datetime import datetime
import logging
from pathlib import Path
import dateutil.parser

# --- Configuration & Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AppConfig:
    """Centralized configuration for heuristics and patterns."""
    TRANSFER_KEYWORDS = ['TRANSFER', 'ONLINE TRANSFER', 'INTERNAL TRANSFER', 'TRASPASO']
    DATE_FORMATS = ['%m/%d/%Y', '%m/%d/%y', '%Y-%m-%d', '%d-%m-%Y']
    CURRENCY_REGEX = r'[\$\-\+]?[\d,]+\.\d{2}'
    
    # IRS Form Patterns
    IRS_FORMS = {
        "1120": "U.S. Corporation Income Tax Return",
        "1120S": "U.S. Income Tax Return for an S Corporation",
        "1065": "U.S. Return of Partnership Income",
        "Schedule C": "Profit or Loss From Business"
    }

# --- Data Models (Pydantic) ---

class Transaction(BaseModel):
    """Represents a single bank transaction."""
    date: datetime
    description: str
    amount: float
    type: str = Field(..., pattern="^(DEPOSIT|WITHDRAWAL)$")
    is_transfer: bool = False

    @validator('description')
    def clean_description(cls, v):
        return v.strip()

class BankStatement(BaseModel):
    """Represents a parsed bank statement."""
    account_name: str
    account_number_last4: str
    transactions: List[Transaction] = Field(default_factory=list)
    year: int

class TaxReturn(BaseModel):
    """Represents a parsed tax return."""
    year: int
    form_type: str
    gross_receipts: float
    total_deductions: float
    expenses: Dict[str, float] = Field(default_factory=dict)

# --- Core Logic ---

class DocumentParser:
    """Handles the complexity of parsing PDF documents (Text & OCR)."""

    @staticmethod
    def extract_text_from_pdf(file_path: str, password: Optional[str] = None) -> str:
        """
        Extracts text from a PDF. Falls back to OCR if text extraction yields little content.
        """
        text = ""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        try:
            # 1. Try Native Text Extraction
            with pdfplumber.open(file_path, password=password) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            # 2. Heuristic: If text is too short, assume scanned and use OCR
            if len(text.strip()) < 50:
                logger.info(f"Low text content detected in {path.name}. Attempting OCR...")
                images = convert_from_path(file_path)
                text = ""
                for img in images:
                    text += pytesseract.image_to_string(img) + "\n"
                    
        except Exception as e:
            logger.error(f"Failed to parse PDF {file_path}: {e}")
            raise

        return text

    @staticmethod
    def parse_money(value: str) -> Optional[float]:
        """Robustly parses currency strings."""
        try:
            # Remove currency symbols, commas, and spaces
            clean = re.sub(r'[^\d\.\-]', '', str(value))
            return float(clean)
        except ValueError:
            return None

    @staticmethod
    def parse_date(value: str) -> Optional[datetime]:
        """Robustly parses date strings."""
        try:
            return dateutil.parser.parse(value, fuzzy=True)
        except (ValueError, TypeError):
            return None

class BankStatementParser(DocumentParser):
    """Specialized parser for Bank Statements."""
    
    def parse(self, file_path: str, password: Optional[str] = None) -> BankStatement:
        logger.info(f"Parsing Bank Statement: {file_path}")
        full_text = self.extract_text_from_pdf(file_path, password)
        transactions = []
        
        # Account Number Extraction
        acct_match = re.search(r"Account Number[:\s#]+.*?(\d{4})", full_text, re.IGNORECASE)
        acct_num = acct_match.group(1) if acct_match else "XXXX"
        
        # Transaction Extraction (Line-by-Line Heuristic)
        # This is the most fragile part without a specific bank template.
        # We look for lines starting with a Date.
        lines = full_text.split('\n')
        current_year = datetime.now().year # Default if not found
        
        # Try to find year in header
        year_match = re.search(r"Statement Period.*?20(\d{2})", full_text)
        if year_match:
            current_year = int("20" + year_match.group(1))

        for line in lines:
            # Heuristic: Line starts with a date-like pattern?
            # Regex: MM/DD or MM/DD/YYYY at start of line
            match = re.match(r'(\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)', line.strip())
            if match:
                date_str = match.group(1)
                tx_date = self.parse_date(date_str)
                if not tx_date:
                    continue
                
                # If year is default, try to infer? Or just use current_year
                if tx_date.year == 1900: # dateutil default
                    tx_date = tx_date.replace(year=current_year)

                # Rest of line
                rest = line[len(date_str):].strip()
                
                # Extract Amount (look for currency pattern at end or distinct columns)
                # Find all money-like tokens
                money_matches = re.findall(AppConfig.CURRENCY_REGEX, rest)
                
                if money_matches:
                    amount = self.parse_money(money_matches[-1]) # Assume last number is the amount/balance
                    # To distinguish Deposit vs Withdrawal without columns, we need heuristics
                    # or look for "Credit" / "Debit" headers. 
                    # For this generic parser, we assume:
                    # - Negative sign = Withdrawal
                    # - "Deposit" in text = Deposit
                    # - "Check" or "Payment" = Withdrawal
                    
                    description = rest # cleaned later
                    for m in money_matches:
                        description = description.replace(m, "")
                    description = description.strip()

                    tx_type = 'WITHDRAWAL' # Default
                    if amount < 0:
                        tx_type = 'WITHDRAWAL'
                        amount = abs(amount)
                    elif any(x in description.upper() for x in ['DEPOSIT', 'CREDIT', 'INTEREST']):
                        tx_type = 'DEPOSIT'
                    
                    # Check for transfers
                    is_transfer = any(kw in description.upper() for kw in AppConfig.TRANSFER_KEYWORDS)
                    
                    transactions.append(Transaction(
                        date=tx_date,
                        description=description,
                        amount=amount,
                        type=tx_type,
                        is_transfer=is_transfer
                    ))

        return BankStatement(
            account_name="Operating Account", # Placeholder/Configurable
            account_number_last4=acct_num,
            transactions=transactions,
            year=current_year
        )

class TaxReturnParser(DocumentParser):
    """Specialized parser for Tax Returns."""

    def parse(self, file_path: str) -> TaxReturn:
        logger.info(f"Parsing Tax Return: {file_path}")
        text = self.extract_text_from_pdf(file_path)
        
        # Identify Form
        form_type = "Unknown"
        for form, identifier in AppConfig.IRS_FORMS.items():
            if identifier in text or f"Form {form}" in text:
                form_type = form
                break
        
        # Regex Extraction Helper
        def extract_amount(patterns: List[str]) -> float:
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    val = self.parse_money(match.group(1))
                    if val is not None:
                        return val
            return 0.0

        # flexible regex for different forms
        # Line 1a Gross receipts
        gross_receipts = extract_amount([
            r"Gross receipts or sales.*?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)",
            r"Line 1a.*?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)"
        ])
        
        # Total Deductions
        total_deductions = extract_amount([
            r"Total deductions.*?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)",
            r"Total expenses.*?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)"
        ])

        # Year Detection
        year_match = re.search(r"\b20\d{2}\b", text)
        year = int(year_match.group(0)) if year_match else datetime.now().year

        return TaxReturn(
            year=year,
            form_type=form_type,
            gross_receipts=gross_receipts,
            total_deductions=total_deductions
        )

class ReconciliationEngine:
    """Core logic for comparing Bank vs Tax data."""

    def generate_report(self, bank_statements: List[BankStatement], tax_returns: List[TaxReturn], output_path: str):
        logger.info("Generating Reconciliation Report...")
        
        # --- Aggregation ---
        # Global Monthly Stats
        # Structure: { Month_Int: { 'deposits': float, ... } }
        monthly_stats = {m: {'deposits': 0.0, 'withdrawals': 0.0, 'transfers_in': 0.0, 'transfers_out': 0.0} for m in range(1, 13)}
        
        # Account Summaries
        account_rows = []
        
        total_metrics = {
             'deposits': 0.0, 'withdrawals': 0.0, 
             'transfers_in': 0.0, 'transfers_out': 0.0
        }

        for bs in bank_statements:
            acc_metrics = {'deposits': 0.0, 'withdrawals': 0.0, 'transfers_in': 0.0, 'transfers_out': 0.0}
            
            for tx in bs.transactions:
                m = tx.date.month
                if tx.type == 'DEPOSIT':
                    acc_metrics['deposits'] += tx.amount
                    monthly_stats[m]['deposits'] += tx.amount
                    if tx.is_transfer:
                        acc_metrics['transfers_in'] += tx.amount
                        monthly_stats[m]['transfers_in'] += tx.amount
                elif tx.type == 'WITHDRAWAL':
                    acc_metrics['withdrawals'] += tx.amount
                    monthly_stats[m]['withdrawals'] += tx.amount
                    if tx.is_transfer:
                        acc_metrics['transfers_out'] += tx.amount
                        monthly_stats[m]['transfers_out'] += tx.amount

            # Update Globals
            for k in total_metrics:
                total_metrics[k] += acc_metrics[k]
                
            account_rows.append({
                'Account': f"{bs.account_name} ({bs.account_number_last4})",
                'Total Deposits': acc_metrics['deposits'],
                'Transfers In': acc_metrics['transfers_in'],
                'Actual Deposits': acc_metrics['deposits'] - acc_metrics['transfers_in'],
                'Total Withdrawals': acc_metrics['withdrawals'],
                'Transfers Out': acc_metrics['transfers_out'],
                'Actual Payments': acc_metrics['withdrawals'] - acc_metrics['transfers_out']
            })

        # --- Tax Aggregation ---
        # Summing multiple returns if applicable (e.g. 1120 + 1065? unlikely but robust)
        tax_gross = sum(tr.gross_receipts for tr in tax_returns)
        tax_deductions = sum(tr.total_deductions for tr in tax_returns)

        # --- DataFrame Construction ---
        
        # 1. Account Summary
        df_accounts = pd.DataFrame(account_rows)
        # Total Row
        total_row = {
            'Account': 'TOTAL ALL ACCOUNTS',
            'Total Deposits': total_metrics['deposits'],
            'Transfers In': total_metrics['transfers_in'],
            'Actual Deposits': total_metrics['deposits'] - total_metrics['transfers_in'],
            'Total Withdrawals': total_metrics['withdrawals'],
            'Transfers Out': total_metrics['transfers_out'],
            'Actual Payments': total_metrics['withdrawals'] - total_metrics['transfers_out']
        }
        df_accounts = pd.concat([df_accounts, pd.DataFrame([total_row])], ignore_index=True)

        # 2. Reconciliation Comparison
        actual_deposits = total_metrics['deposits'] - total_metrics['transfers_in']
        actual_payments = total_metrics['withdrawals'] - total_metrics['transfers_out']
        
        comparison_rows = [
            {'Metric': 'RECONCILIATION SUMMARY', 'Value': ''},
            {'Metric': 'Total Actual Deposits (Bank)', 'Value': actual_deposits},
            {'Metric': 'Gross Receipts (Tax Return)', 'Value': tax_gross},
            {'Metric': 'DIFFERENCE (Deposits - Gross)', 'Value': actual_deposits - tax_gross},
            {'Metric': '', 'Value': ''},
            {'Metric': 'Total Actual Payments (Bank)', 'Value': actual_payments},
            {'Metric': 'Total Deductions (Tax Return)', 'Value': tax_deductions},
            {'Metric': 'DIFFERENCE (Payments - Deductions)', 'Value': actual_payments - tax_deductions}
        ]
        df_comparison = pd.DataFrame(comparison_rows)

        # 3. Monthly Detail
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        monthly_rows = []
        for i, m_name in enumerate(months):
            stats = monthly_stats[i+1]
            monthly_rows.append({
                'Month': m_name,
                'Total Deposits': stats['deposits'],
                'Transfers In': stats['transfers_in'],
                'Actual Deposits': stats['deposits'] - stats['transfers_in'],
                'Total Withdrawals': stats['withdrawals'],
                'Transfers Out': stats['transfers_out'],
                'Actual Payments': stats['withdrawals'] - stats['transfers_out']
            })
        
        df_monthly = pd.DataFrame(monthly_rows)
        # Monthly Total
        df_monthly_total = pd.DataFrame([{
            'Month': 'TOTAL',
            'Total Deposits': df_monthly['Total Deposits'].sum(),
            'Transfers In': df_monthly['Transfers In'].sum(),
            'Actual Deposits': df_monthly['Actual Deposits'].sum(),
            'Total Withdrawals': df_monthly['Total Withdrawals'].sum(),
            'Transfers Out': df_monthly['Transfers Out'].sum(),
            'Actual Payments': df_monthly['Actual Payments'].sum()
        }])
        df_monthly = pd.concat([df_monthly, df_monthly_total], ignore_index=True)

        # --- Excel Output ---
        try:
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                # Format Sheets
                df_accounts.to_excel(writer, sheet_name='Summary by Account', index=False)
                df_comparison.to_excel(writer, sheet_name='Summary by Account', index=False, startrow=len(df_accounts) + 3)
                df_monthly.to_excel(writer, sheet_name='Monthly Details', index=False)
                
                # Auto-adjust column widths (Professional Polish)
                for sheet in writer.sheets.values():
                    for column in sheet.columns:
                        try:
                            max_length = 0
                            column = [cell for cell in column]
                            for cell in column:
                                try:
                                    if len(str(cell.value)) > max_length:
                                        max_length = len(str(cell.value))
                                except:
                                    pass
                            adjusted_width = (max_length + 2)
                            sheet.column_dimensions[column[0].column_letter].width = adjusted_width
                        except:
                            pass
                            
            logger.info(f"Report successfully saved to {output_path}")

        except Exception as e:
            logger.error(f"Failed to write Excel report: {e}")
            raise

# --- Facade for Easy Usage ---
class SimpleReconciler:
    """Facade class to maintain backward compatibility with the previous interface."""
    
    def __init__(self):
        self.bank_parser = BankStatementParser()
        self.tax_parser = TaxReturnParser()
        self.engine = ReconciliationEngine()
    
    def parse_bank_pdf(self, file_path: str, password: Optional[str] = None) -> BankStatement:
        return self.bank_parser.parse(file_path, password)
    
    def parse_tax_return_pdf(self, file_path: str) -> TaxReturn:
        return self.tax_parser.parse(file_path)
    
    def generate_reconciliation_report(self, bank_statements: List[BankStatement], tax_returns: List[TaxReturn], output_path: str):
        self.engine.generate_report(bank_statements, tax_returns, output_path)

