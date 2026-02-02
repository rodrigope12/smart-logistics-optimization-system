
import pandas as pd
import zipfile
import re
import os

def inspect_xlsx(path):
    print(f"--- Inspecting {path} ---")
    try:
        xl = pd.ExcelFile(path)
        print("Sheet names:", xl.sheet_names)
        for sheet in xl.sheet_names:
            print(f"\nSheet: {sheet}")
            df = xl.parse(sheet)
            print("Columns:", df.columns.tolist())
            print("First 5 rows:")
            print(df.head())
    except Exception as e:
        print(f"Error reading {path}: {e}")

def inspect_docx(path):
    print(f"\n--- Inspecting {path} ---")
    try:
        with zipfile.ZipFile(path) as docx:
            xml_content = docx.read('word/document.xml').decode('utf-8')
            # Very simple XML to text
            text = re.sub('<[^>]+>', '', xml_content)
            print("Extracted Text (first 1000 chars):")
            print(text[:1000] + "...")
    except Exception as e:
        print(f"Error reading {path}: {e}")

if __name__ == "__main__":
    base_dir = "/Users/rodrigoperezcordero/Documents/TRABAJO/app_completa"
    inspect_xlsx(os.path.join(base_dir, "b.xlsx"))
    inspect_docx(os.path.join(base_dir, "a.docx"))
