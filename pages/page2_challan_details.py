# BOQ UPLOAD AND PROCESSING CODE - EXTRACTED FOR MODIFICATION

import streamlit as st
import pandas as pd
import re

# Helper function to clean numeric values
def clean_numeric(value):
    """Clean numeric values from strings with commas, spaces, etc."""
    if pd.isna(value) or value == '':
        return 0
    if isinstance(value, (int, float)):
        return float(value)
    # Convert to string and remove commas, spaces, and other non-numeric characters
    cleaned = str(value).replace(',', '').replace(' ', '')
    # Extract numeric part using regex
    match = re.search(r'[\d.]+', cleaned)
    if match:
        return float(match.group())
    return 0

# TAB 1: BOQ Management (Upload and Create Projects)
st.subheader("📤 Upload BOQ Excel/CSV & Create Project")

project_name = st.text_input("Enter New Project Name")
uploaded_file = st.file_uploader("Upload BOQ File", type=["xlsx", "xlsm", "csv"])

if project_name and uploaded_file and st.button("🚀 Upload & Save BOQ"):
    try:
        # Read file based on extension
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        else:
            # For Excel files, try to read from the sheet that contains the actual data
            # First, try to read all sheets to find the right one
            excel_sheets = pd.read_excel(uploaded_file, sheet_name=None)
            
            # Look for the sheet with BOQ data (has BOQ Ref column)
            target_sheet = None
            for sheet_name, sheet_df in excel_sheets.items():
                if not sheet_df.empty and 'BOQ Ref' in sheet_df.columns:
                    target_sheet = sheet_name
                    df = sheet_df
                    break
            
            # If no sheet found with BOQ Ref, try the sheet with project name
            if target_sheet is None:
                for sheet_name, sheet_df in excel_sheets.items():
                    if 'PROJECT' in sheet_name.upper() or 'BOQ' in sheet_name.upper():
                        target_sheet = sheet_name
                        df = sheet_df
                        break
            
            # If still no sheet found, use the first sheet
            if target_sheet is None:
                target_sheet = list(excel_sheets.keys())[0]
                df = excel_sheets[target_sheet]
            
            st.info(f"📊 Reading data from sheet: **{target_sheet}**")
        
        st.write("📊 **File columns detected:**")
        for i, col in enumerate(df.columns):
            st.write(f"  {i+1}. '{col}' (type: {type(col).__name__})")
        
        # Map actual column names to expected names - NEW STRUCTURE
        column_mapping = {
            # NEW Column Structure (A to O)
            'BOQ Ref': 'boq_ref',
            'BOQ Description': 'description',
            'Make': 'make',
            'Model Number': 'model',
            'Unit': 'unit',
            'BOQ Qty': 'boq_qty',
            'Supply Rate': 'supply_rate',
            'Supply Amount': 'supply_amount',
            'ITC Rate': 'itc_rate',
            'ITC Amount': 'itc_amount',
            'PO Issued Qty': 'po_issued_qty',
            'Qty Received from Supplier': 'qty_received_from_supplier',
            'Qty Delivered to Client': 'qty_delivered_to_client',
            'Balance Qty to be ordered': 'balance_qty_to_be_ordered',
            'Balance Qty to be Delivered': 'balance_qty_to_be_delivered',
            
            # Alternative naming patterns (case-insensitive matches)
            'boq ref': 'boq_ref',
            'boq_ref': 'boq_ref',
            'boq description': 'description',
            'description': 'description',
            'make': 'make',
            'model number': 'model',
            'model': 'model',
            'unit': 'unit',
            'boq qty': 'boq_qty',
            'boq_qty': 'boq_qty',
            'supply rate': 'supply_rate',
            'supply_rate': 'supply_rate',
            'supply amount': 'supply_amount',
            'supply_amount': 'supply_amount',
            'itc rate': 'itc_rate',
            'itc_rate': 'itc_rate',
            'itc amount': 'itc_amount',
            'itc_amount': 'itc_amount',
            'po issued qty': 'po_issued_qty',
            'po_issued_qty': 'po_issued_qty',
            'qty received from supplier': 'qty_received_from_supplier',
            'qty_received_from_supplier': 'qty_received_from_supplier',
            'qty delivered to client': 'qty_delivered_to_client',
            'qty_delivered_to_client': 'qty_delivered_to_client',
            'balance qty to be ordered': 'balance_qty_to_be_ordered',
            'balance_qty_to_be_ordered': 'balance_qty_to_be_ordered',
            'balance qty to be delivered': 'balance_qty_to_be_delivered',
            'balance_qty_to_be_delivered': 'balance_qty_to_be_delivered'
        }
        
        # Find matching columns with exact matches first
        matched_columns = {}
        
        # Debug: Show what columns we're trying to match
        st.write("🔍 **Attempting to match columns:**")
        
        # First try exact matches
        for actual_col in df.columns:
            actual_col_str = str(actual_col).strip()
            if actual_col_str in column_mapping:
                matched_columns[actual_col] = column_mapping[actual_col_str]
                st.write(f"  ✅ '{actual_col}' → '{column_mapping[actual_col_str]}'")
        
        # Manual mapping for the NEW specific columns
        manual_mapping = {
            'BOQ Ref': 'boq_ref',
            'BOQ Description': 'description', 
            'Make': 'make',
            'Model Number': 'model',
            'Unit': 'unit',
            'BOQ Qty': 'boq_qty',
            'Supply Rate': 'supply_rate',
            'Supply Amount': 'supply_amount',
            'ITC Rate': 'itc_rate',
            'ITC Amount': 'itc_amount',
            'PO Issued Qty': 'po_issued_qty',
            'Qty Received from Supplier': 'qty_received_from_supplier',
            'Qty Delivered to Client': 'qty_delivered_to_client',
            'Balance Qty to be ordered': 'balance_qty_to_be_ordered',
            'Balance Qty to be Delivered': 'balance_qty_to_be_delivered'
        }
        
        # Apply manual mapping
        for actual_col in df.columns:
            actual_col_str = str(actual_col).strip()
            if actual_col_str in manual_mapping and actual_col not in matched_columns:
                matched_columns[actual_col] = manual_mapping[actual_col_str]
                st.write(f"  ✅ MANUAL: '{actual_col}' → '{manual_mapping[actual_col_str]}'")
        
        # Handle delivery quantity columns - REMOVED (old structure)
        # Not needed for new structure
        
        # Handle remaining columns - NEW STRUCTURE
        remaining_mappings = {
            'PO Issued Qty': 'po_issued_qty',
            'Qty Received from Supplier': 'qty_received_from_supplier',
            'Qty Delivered to Client': 'qty_delivered_to_client',
            'Balance Qty to be ordered': 'balance_qty_to_be_ordered',
            'Balance Qty to be Delivered': 'balance_qty_to_be_delivered'
        }
        
        for actual_col in df.columns:
            actual_col_str = str(actual_col).strip()
            if actual_col_str in remaining_mappings and actual_col not in matched_columns:
                matched_columns[actual_col] = remaining_mappings[actual_col_str]
                st.write(f"  ✅ REMAINING: '{actual_col}' → '{remaining_mappings[actual_col_str]}'")
        
        st.write("🔗 **Final column mapping:**", matched_columns)
        
        # Rename columns
        df = df.rename(columns=matched_columns)
        
        # Check if we have minimum required columns - NEW STRUCTURE
        minimum_required = ['boq_ref', 'description', 'unit', 'boq_qty', 'supply_rate']
        missing_cols = [col for col in minimum_required if col not in df.columns]
        
        if missing_cols:
            st.error(f"❌ Missing required columns: {missing_cols}")
            st.write("Available columns:", list(df.columns))
        else:
            # Fill missing columns with defaults
            for col in ['make', 'model']:
                if col not in df.columns:
                    df[col] = 'N/A'
            
            # Create quantity tracking columns if they don't exist
            for col in ['po_issued_qty', 'qty_received_from_supplier', 'qty_delivered_to_client', 
                       'balance_qty_to_be_ordered', 'balance_qty_to_be_delivered']:
                if col not in df.columns:
                    df[col] = 0
            
            # Create ITC columns if they don't exist
            for col in ['itc_rate', 'itc_amount']:
                if col not in df.columns:
                    df[col] = 0
            
            # Clean and convert numeric columns
            df['boq_qty'] = df['boq_qty'].apply(clean_numeric)
            df['supply_rate'] = df['supply_rate'].apply(clean_numeric)
            
            # Calculate supply_amount if not present or clean existing
            if 'supply_amount' not in df.columns:
                df['supply_amount'] = df['boq_qty'] * df['supply_rate']
            else:
                df['supply_amount'] = df['supply_amount'].apply(clean_numeric)
            
            # Clean ITC columns
            df['itc_rate'] = df['itc_rate'].apply(clean_numeric)
            df['itc_amount'] = df['itc_amount'].apply(clean_numeric)
            
            # Clean quantity tracking columns
            df['po_issued_qty'] = df['po_issued_qty'].apply(clean_numeric)
            df['qty_received_from_supplier'] = df['qty_received_from_supplier'].apply(clean_numeric)
            df['qty_delivered_to_client'] = df['qty_delivered_to_client'].apply(clean_numeric)
            
            # Calculate balance columns
            df['balance_qty_to_be_ordered'] = df['boq_qty'] - df['po_issued_qty']
            df['balance_qty_to_be_delivered'] = df['qty_received_from_supplier'] - df['qty_delivered_to_client']
            
            # Fill any remaining NaN values
            df = df.fillna(0)
            
            # NOTE: Database insertion code removed - add your connection here
            # cursor.execute("INSERT INTO projects (name) VALUES (%s) RETURNING id", (project_name,))
            # project_id = cursor.fetchone()[0]
            
            st.success("✅ BOQ data processed successfully!")
            
            # Show preview of processed data
            st.subheader("📋 Preview of Processed Data")
            st.dataframe(df.head(10))
            
            # Show final structure
            st.write("**Final DataFrame Structure:**")
            st.write(f"Total Rows: {len(df)}")
            st.write(f"Columns: {list(df.columns)}")
            
    except Exception as e:
        st.error(f"❌ Error while uploading BOQ: {str(e)}")
        st.write("Please check your file format and try again.")
        st.exception(e)  # Show full error traceback