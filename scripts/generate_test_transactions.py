"""
scripts/generate_test_transactions.py — Generates a realistic mock CSV of transactions.

Run this script directly to generate a CSV file for testing the upload endpoint.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path


MERCHANTS = [
    # E-commerce & Retail
    ("AMZN Mktp US*WX123", -45.99),
    ("Amazon.com*1A2B3C", -12.99),
    ("TARGET T-1234 MINNEAPOLIS MN", -105.50),
    ("WAL-MART #5678", -210.25),
    ("APPLE.COM/BILL", -2.99),
    # Food & Dining
    ("STARBUCKS STORE 10293", -5.45),
    ("UBER EATS *PENDING", -35.20),
    ("DOORDASH*MCDONALDS", -24.99),
    ("CHIPOTLE 1234", -14.50),
    ("SWEETGREEN NEW YORK NY", -16.00),
    # Groceries
    ("WHOLEFDS SQA 111", -85.30),
    ("TRADER JOE'S #123", -64.10),
    ("KROGER #456", -112.45),
    # Transportation & Auto
    ("UBER *TRIP", -18.50),
    ("LYFT *RIDE", -22.00),
    ("EXXONMOBIL 1234", -45.00),
    ("SHELL OIL 5678", -38.50),
    # Bills & Utilities
    ("COMCAST CABLE COMM", -90.00),
    ("CON EDISON PAYMENT", -120.00),
    ("VERIZON WIRELESS", -85.00),
    # Income
    ("PAYROLL *ACME CORP", 2500.00),
    ("VENMO CASHOUT", 150.00),
    ("ZELLE TRANSFER FROM J. SMITH", 50.00),
]

def generate_csv(filename: str, num_rows: int = 100):
    filepath = Path(filename)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    end_date = date.today()
    start_date = end_date - timedelta(days=90)
    
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "description", "amount", "currency"])
        
        for _ in range(num_rows):
            # Random date within last 90 days
            random_days = random.randint(0, 90)
            txn_date = end_date - timedelta(days=random_days)
            
            # Random merchant/amount, add slight variance to amount
            merchant, base_amount = random.choice(MERCHANTS)
            variance = random.uniform(0.8, 1.2)
            amount = round(base_amount * variance, 2)
            
            # Formulate raw description with random transaction IDs
            tx_id = f"{random.randint(1000,9999)}"
            raw_desc = f"{merchant} TXN{tx_id}"
            
            writer.writerow([txn_date.isoformat(), raw_desc, amount, "USD"])
            
    print(f"✅ Generated {num_rows} transactions in {filepath.absolute()}")


if __name__ == "__main__":
    generate_csv("test_data/mock_transactions.csv", 100)
