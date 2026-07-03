import streamlit as st
import pandas as pd
from datetime import date
import io
from PIL import Image
import re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.worksheet.page import PageMargins
from openpyxl.drawing.image import Image as ExcelImage
import tempfile
import os
import sqlite3
import bcrypt
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

st.set_page_config(page_title="Delivery Challan Generator", page_icon="📋", layout="wide")
load_dotenv()

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.username = None

def init_sqlite_db():
    engine = create_engine('sqlite:///challan_system.db', connect_args={'check_same_thread': False})
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password_hash TEXT,
                role TEXT,
                name TEXT,
                email TEXT,
                contact_number TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS consignee_companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                address TEXT,
                contact_person TEXT,
                mobile TEXT,
                gst_number TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        hashed = bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt())
        conn.execute(text("INSERT OR IGNORE INTO users (username, password_hash, role, name) VALUES (:username, :password_hash, :role, :name)"),
                     {'username': 'admin', 'password_hash': hashed, 'role': 'admin', 'name': 'Administrator'})
        conn.commit()
    return engine

db_engine = init_sqlite_db()

def login_page():
    st.title("🔒 Delivery Challan System Login")
    with st.form("login_form"):
        username = st.text_input("Username", placeholder="Enter your username")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        if st.form_submit_button("🚀 Login", use_container_width=True):
            with db_engine.connect() as conn:
                result = conn.execute(text("SELECT * FROM users WHERE username = :username"), {'username': username})
                user = result.mappings().fetchone()
                if user and bcrypt.checkpw(password.encode('utf-8'), user['password_hash']):
                    st.session_state.logged_in = True
                    st.session_state.role = user['role']
                    st.session_state.user_id = user['id']
                    st.session_state.username = user['username']
                    st.session_state.user_name = user['name']
                    st.success("✅ Logged in successfully!")
                    st.rerun()
                else:
                    st.error("❌ Invalid username or password")

def logout():
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.username = None
    st.session_state.user_name = None
    st.success("✅ Logged out successfully!")
    st.rerun()

def get_all_consignees():
    with db_engine.connect() as conn:
        result = conn.execute(text("SELECT * FROM consignee_companies ORDER BY company_name"))
        return result.mappings().fetchall()

def add_consignee(company_name, address, contact_person, mobile, gst_number):
    with db_engine.connect() as conn:
        conn.execute(text("INSERT INTO consignee_companies (company_name, address, contact_person, mobile, gst_number) VALUES (:company_name, :address, :contact_person, :mobile, :gst_number)"),
                     {'company_name': company_name, 'address': address, 'contact_person': contact_person, 'mobile': mobile, 'gst_number': gst_number})
        conn.commit()

def delete_consignee(consignee_id):
    with db_engine.connect() as conn:
        conn.execute(text("DELETE FROM consignee_companies WHERE id = :id"), {'id': consignee_id})
        conn.commit()

def is_valid_gstin(gstin):
    return bool(re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", gstin))

def is_valid_mobile(mobile):
    return bool(re.match(r"^[0-9]{10}$", mobile))

def main_app():
    col1, col2 = st.columns([4, 1])
    with col1:
        st.title("📋 Delivery Challan Generator")
        st.caption(f"Welcome, {st.session_state.get('user_name', st.session_state['username'])} ({st.session_state['role']})")
    with col2:
        if st.button("🚪 Logout"): logout()
    
    tabs = st.tabs(["📋 Generate Challan", "🏢 Manage Consignees", "👤 User Management"] if st.session_state['role'] == 'admin' else ["📋 Generate Challan"])

    with tabs[0]:
        st.markdown("---")
        st.subheader("🖼️ Company Logo")
        uploaded_logo = st.file_uploader("Upload Company Logo (PNG, JPG, JPEG)", type=['png', 'jpg', 'jpeg'])
        if uploaded_logo:
            col1, col2, col3 = st.columns([1, 2, 1])
            with col2:
                try:
                    logo_image = Image.open(uploaded_logo)
                    st.image(logo_image, caption="Logo Preview", width=200)
                    st.session_state.logo_data = uploaded_logo.getvalue()
                    st.session_state.logo_name = uploaded_logo.name
                    st.success("✅ Logo uploaded successfully!")
                except Exception as e:
                    st.error(f"❌ Error processing logo: {e}")
        elif 'logo_data' in st.session_state:
            st.info("ℹ️ Previously uploaded logo will be used in the Excel")
        else:
            st.warning("⚠️ No logo uploaded. Excel will use default text header instead.")
        
        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("📄 Basic Information")
            challan_no = st.text_input("Delivery Note No.", value="DELN25-28741", key="challan_no")
            if not challan_no: st.error("❌ Delivery Note No. is required")
            challan_date = st.date_input("Date", value=date(2025, 6, 28))
            gstin_no = st.text_input("GSTIN No.", value="07AAACZ5805D1ZV")
            if gstin_no and not is_valid_gstin(gstin_no): st.error("❌ Invalid GSTIN format")
            mode_dispatch = st.selectbox("Mode of Dispatch", ["By Courier", "By Hand", "By Transport", "By Post"], index=0)

        with col2:
            st.subheader("🏢 Consignee Details")
            consignees = get_all_consignees()
            consignee_names = ["-- Manual Entry --"] + [consignee['company_name'] for consignee in consignees]
            selected_consignee_name = st.selectbox("🔽 Select Consignee or Manual Entry", consignee_names)
            consignee_name = contact_person = mobile = gst_no = ""
            if selected_consignee_name != "-- Manual Entry --":
                selected_consignee = next((c for c in consignees if c['company_name'] == selected_consignee_name), None)
                if selected_consignee:
                    consignee_name, contact_person, mobile, gst_no = selected_consignee['address'] or "", selected_consignee['contact_person'] or "", selected_consignee['mobile'] or "", selected_consignee['gst_number'] or ""
                    st.success(f"✅ Auto-filled details for: *{selected_consignee_name}*")
            consignee_name = st.text_area("Company Name & Address", value=consignee_name or "PETRONET LNG LIMITED NBCC,\nWORLD TRADE CENTER,\nNAUROJI NAGAR TOWER I (4TH, 5TH, 6TH FLOOR),\nDELHI DL 110029 INDIA State: Delhi", height=100, key="consignee_name_input")
            if not consignee_name.strip(): st.error("❌ Company Name is required")
            contact_person = st.text_input("Contact Person", value=contact_person or "Musthafa", key="contact_person_input")
            if not contact_person.strip(): st.error("❌ Contact Person is required")
            mobile = st.text_input("Mobile", value=mobile or "8447370873", key="mobile_input")
            if mobile and not is_valid_mobile(mobile): st.error("❌ Invalid mobile number (must be 10 digits)")
            gst_no = st.text_input("GST No.", value=gst_no or "07AAACZ1339D1ZV", key="gst_no_input")
            if gst_no and not is_valid_gstin(gst_no): st.error("❌ Invalid Consignee GST No. format")

        st.markdown("---")
        st.subheader("📦 Items Details")
        if 'items_data' not in st.session_state:
            st.session_state.items_data = [
                {'sr': 1, 'boq': '14.01', 'description': 'Supply Installation Testing and Commissioning of FL285 4MP IP Vandal Proof Dome M/V Camera, 2.8mm, 30M, Micro SD, DC12V/PoE,IP67/IK10, Basic I/VA, Smart IR up to the tender specifications.', 'make': 'TYCO', 'model': 'ISE-V04F28M-N • ISMNCFB01', 'hs_code': '', 'unit': 'No.', 'qty': 49},
                {'sr': 2, 'boq': '12.01', 'description': '65-inch Display', 'make': 'Samsung', 'model': 'QM65 C', 'hs_code': '', 'unit': 'No.', 'qty': 6}
            ]

        for i, item in enumerate(st.session_state.items_data):
            with st.expander(f"Item {item['sr']}", expanded=True):
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    item['boq'] = st.text_input(f"BOQ", value=item['boq'], key=f"boq_{i}")
                    item['make'] = st.text_input(f"Make", value=item['make'], key=f"make_{i}")
                with col2:
                    item['model'] = st.text_input(f"Model", value=item['model'], key=f"model_{i}")
                    item['hs_code'] = st.text_input(f"HS Code", value=item['hs_code'], key=f"hs_{i}")
                with col3:
                    item['unit'] = st.text_input(f"Unit", value=item['unit'], key=f"unit_{i}")
                    item['qty'] = st.number_input(f"Quantity", value=item['qty'], min_value=0, key=f"qty_{i}")
                with col4:
                    item['description'] = st.text_area(f"Description", value=item['description'], height=100, key=f"desc_{i}")
                if not all([item['boq'], item['make'], item['model'], item['unit'], item['qty'] > 0]):
                    st.warning(f"⚠️ Please fill all required fields for Item {item['sr']}")

        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("➕ Add Item"):
                st.session_state.items_data.append({'sr': len(st.session_state.items_data) + 1, 'boq': '', 'description': '', 'make': '', 'model': '', 'hs_code': '', 'unit': 'No.', 'qty': 0})
                st.rerun()
        with col2:
            if st.button("➖ Remove Last Item") and len(st.session_state.items_data) > 1:
                st.session_state.items_data.pop()
                st.rerun()
        with col3:
            if st.button("🔄 Reset Form"):
                st.session_state.clear()
                st.rerun()

        st.markdown("---")
        st.subheader("💰 Totals")
        col1, col2, col3 = st.columns(3)
        with col1:
            approx_value = st.number_input("Approx Value (₹)", value=7655175.00, step=0.01, format="%.2f", min_value=0.0)
            if approx_value <= 0: st.error("❌ Approx Value must be greater than 0")
        with col2:
            tax_rate = st.number_input("Tax Rate (%)", value=18.0, step=0.1, min_value=0.0)
            tax_value = approx_value * (tax_rate / 100)
            st.write(f"Tax Amount: ₹{tax_value:,.2f}")
        with col3:
            total_value = approx_value + tax_value
            st.write(f"**Total: ₹{total_value:,.2f}**")

        st.markdown("---")
        st.subheader("🔍 Actions")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("👁️ Preview Challan", type="secondary"):
                errors = []
                if not challan_no: errors.append("Delivery Note No. is required")
                if not consignee_name.strip(): errors.append("Company Name is required")
                if not contact_person.strip(): errors.append("Contact Person is required")
                if not is_valid_gstin(gstin_no): errors.append("Valid GSTIN No. is required")
                if not is_valid_gstin(gst_no): errors.append("Valid Consignee GST No. is required")
                if not is_valid_mobile(mobile): errors.append("Valid Mobile number is required")
                if approx_value <= 0: errors.append("Approx Value must be greater than 0")
                for item in st.session_state.items_data:
                    if not all([item['boq'], item['make'], item['model'], item['unit'], item['qty'] > 0]):
                        errors.append(f"Complete all required fields for Item {item['sr']}")
                if errors:
                    for error in errors: st.error(f"❌ {error}")
                else:
                    st.markdown("### 📋 DELIVERY CHALLAN PREVIEW")
                    if 'logo_data' in st.session_state:
                        col_logo, col_info = st.columns([1, 3])
                        with col_logo:
                            try:
                                logo_image = Image.open(io.BytesIO(st.session_state.logo_data))
                                st.image(logo_image, width=100)
                            except Exception as e:
                                st.warning(f"⚠️ Could not display logo preview: {e}")
                    preview_data = f"""
**GSTIN NO:** {gstin_no}
**Delivery Note No:** {challan_no}  
**Date:** {challan_date.strftime('%d-%m-%Y')}  
**Delivery of goods Under SITC**

---

**Consignee:**  
TO: {consignee_name}

**Contact Person:** {contact_person}  
**Mobile:** {mobile}  
**GST No:** {gst_no}

**Mode of Dispatch:** ({mode_dispatch})

---

**Items:**
                    """
                    st.markdown(preview_data)
                    items_df = pd.DataFrame([{'Sr.': item['sr'], 'BOQ': item['boq'], 'Description': item['description'][:50] + "..." if len(item['description']) > 50 else item['description'], 'Make': item['make'], 'Model': item['model'], 'HS Code': item['hs_code'], 'Unit': item['unit'], 'Qty': item['qty']} for item in st.session_state.items_data])
                    st.dataframe(items_df, use_container_width=True)
                    st.markdown(f"""
---
**Approx Value:** ₹{approx_value:,.2f}  
**Tax @ {tax_rate}%:** ₹{tax_value:,.2f}  
**Total:** ₹{total_value:,.2f}

---
**Kindly acknowledge receipt**  
**For Zerone Technologies Pvt. Ltd.**
                    """)

        with col2:
            if st.button("📊 Generate Excel", type="primary"):
                errors = []
                if not challan_no: errors.append("Delivery Note No. is required")
                if not consignee_name.strip(): errors.append("Company Name is required")
                if not contact_person.strip(): errors.append("Contact Person is required")
                if not is_valid_gstin(gstin_no): errors.append("Valid GSTIN No. is required")
                if not is_valid_gstin(gst_no): errors.append("Valid Consignee GST No. is required")
                if not is_valid_mobile(mobile): errors.append("Valid Mobile number is required")
                if approx_value <= 0: errors.append("Approx Value must be greater than 0")
                for item in st.session_state.items_data:
                    if not all([item['boq'], item['make'], item['model'], item['unit'], item['qty'] > 0]):
                        errors.append(f"Complete all required fields for Item {item['sr']}")
                if errors:
                    for error in errors: st.error(f"❌ {error}")
                else:
                    try:
                        def create_excel_with_logo():
                            buffer = io.BytesIO()
                            wb = Workbook()
                            ws = wb.active
                            ws.title = "Delivery Challan"
                            ws.page_setup.paperSize = ws.PAPERSIZE_A4
                            ws.page_setup.orientation = ws.ORIENTATION_PORTRAIT
                            ws.page_margins = PageMargins(left=1.78 * 0.393701, right=1.78 * 0.393701, top=1.91 * 0.393701, bottom=1.91 * 0.393701, header=0.76 * 0.393701, footer=0.76 * 0.393701)
                            ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
                            header_font = Font(bold=True, size=10, name='Arial')
                            normal_font = Font(size=9, name='Arial')
                            small_font = Font(size=8, name='Arial')
                            thick_border = Border(left=Side(border_style='thick'), right=Side(border_style='thick'), top=Side(border_style='thick'), bottom=Side(border_style='thick'))
                            thin_border = Border(left=Side(border_style='thin'), right=Side(border_style='thin'), top=Side(border_style='thin'), bottom=Side(border_style='thin'))
                            light_gray_fill = PatternFill(start_color='E8E8E8', end_color='E8E8E8', fill_type='solid')
                            white_fill = PatternFill(start_color='FFFFFF', end_color='FFFFFF', fill_type='solid')
                            for row in range(1, 41):
                                for col in range(1, 12):
                                    cell = ws.cell(row=row, column=col)
                                    cell.border = Border(
                                        left=Side(border_style='thick') if col == 1 else Side(border_style='thin'),
                                        right=Side(border_style='thick') if col == 11 else Side(border_style='thin'),
                                        top=Side(border_style='thick') if row == 1 else Side(border_style='thin'),
                                        bottom=Side(border_style='thick') if row == 40 else Side(border_style='thin'))
                            temp_files = []
                            if 'logo_data' in st.session_state:
                                try:
                                    with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                                        tmp_file.write(st.session_state.logo_data)
                                        tmp_file_path = tmp_file.name
                                        temp_files.append(tmp_file_path)
                                    if not os.path.exists(tmp_file_path): raise FileNotFoundError(f"Temporary file not found: {tmp_file_path}")
                                    pil_image = Image.open(io.BytesIO(st.session_state.logo_data))
                                    pil_image.thumbnail((120, 80), Image.Resampling.LANCZOS)
                                    resized_path = tempfile.NamedTemporaryFile(delete=False, suffix='.png').name
                                    pil_image.save(resized_path, 'PNG')
                                    temp_files.append(resized_path)
                                    if not os.path.exists(resized_path): raise FileNotFoundError(f"Resized logo file not found: {resized_path}")
                                    excel_image = ExcelImage(resized_path)
                                    excel_image.anchor = 'A1'
                                    ws.add_image(excel_image)
                                    ws.row_dimensions[1].height = 80
                                    st.success("✅ Logo successfully added to Excel at the top")
                                except Exception as e:
                                    st.error(f"❌ Failed to add logo to Excel: {str(e)}")
                            else:
                                ws.merge_cells('A1:B3')
                                ws['A1'] = 'ZERONE'
                                ws['A1'].font = Font(bold=True, size=14, name='Arial', color='FF6600')
                                ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
                                ws['A1'].fill = white_fill
                            ws.merge_cells('C2:K2')
                            ws['C2'] = f'GSTIN NO.: {gstin_no or "N/A"}'
                            ws['C2'].font = header_font
                            ws['C2'].alignment = Alignment(horizontal='right', vertical='center')
                            ws['C2'].fill = light_gray_fill
                            ws.merge_cells('A4:F4')
                            ws['A4'] = f'Delivery Note No. {challan_no or "N/A"}'
                            ws['A4'].font = header_font
                            ws['A4'].fill = light_gray_fill
                            ws.merge_cells('G4:K4')
                            ws['G4'] = 'Delivery of goods Under SITC'
                            ws['G4'].font = header_font
                            ws['G4'].alignment = Alignment(horizontal='center', vertical='center')
                            ws['G4'].fill = light_gray_fill
                            ws.merge_cells('A5:F5')
                            ws['A5'] = f'Date: {challan_date.strftime("%d-%m-%Y") if challan_date else "N/A"}'
                            ws['A5'].font = normal_font
                            ws.merge_cells('G5:K5')
                            ws['G5'] = 'Contact Person'
                            ws['G5'].font = normal_font
                            ws['G5'].alignment = Alignment(horizontal='center', vertical='center')
                            ws.merge_cells('A6:F6')
                            ws['A6'] = 'Consignee'
                            ws['A6'].font = normal_font
                            ws['A6'].fill = light_gray_fill
                            ws.merge_cells('A7:F9')
                            ws['A7'] = f"TO: {consignee_name.replace(',', chr(10)) if consignee_name else 'N/A'}"
                            ws['A7'].font = small_font
                            ws['A7'].alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
                            ws.merge_cells('G7:K9')
                            ws['G7'] = f'{contact_person or "N/A"}; Mob: {mobile or "N/A"}'
                            ws['G7'].font = normal_font
                            ws['G7'].alignment = Alignment(horizontal='center', vertical='center')
                            ws.merge_cells('A10:F10')
                            ws['A10'] = f'GST No.: {gst_no or "N/A"}'
                            ws['A10'].font = normal_font
                            ws.merge_cells('A11:F11')
                            ws['A11'] = 'Mode of Dispatch'
                            ws['A11'].font = normal_font
                            ws['A11'].fill = light_gray_fill
                            ws.merge_cells('G11:J11')
                            ws['G11'] = f'({mode_dispatch})'
                            ws['G11'].font = normal_font
                            ws['G11'].alignment = Alignment(horizontal='center', vertical='center')
                            ws['G11'].fill = light_gray_fill
                            ws['K11'] = 'BOQ Qty for ref'
                            ws['K11'].font = small_font
                            ws['K11'].alignment = Alignment(horizontal='center', vertical='center')
                            ws['K11'].fill = light_gray_fill
                            headers = [('A13', 'Sr. No'), ('B13', 'BOQ Ref'), ('C13', 'Description'), ('G13', 'Make'), ('H13', 'Model'), ('I13', 'HS Code'), ('J13', 'Unit'), ('K13', 'Qty')]
                            ws.merge_cells('C13:F13')
                            for cell_ref, header_text in headers:
                                cell = ws[cell_ref]
                                cell.value = header_text
                                cell.font = header_font
                                cell.fill = light_gray_fill
                                cell.alignment = Alignment(horizontal='center', vertical='center')
                                cell.border = thin_border
                            row_num = 14
                            for item in st.session_state.items_data:
                                ws[f'A{row_num}'] = item['sr']
                                ws[f'A{row_num}'].font = normal_font
                                ws[f'A{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws[f'B{row_num}'] = item['boq'] or 'N/A'
                                ws[f'B{row_num}'].font = normal_font
                                ws[f'B{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws.merge_cells(f'C{row_num}:F{row_num}')
                                ws[f'C{row_num}'] = item['description'] or 'N/A'
                                ws[f'C{row_num}'].font = small_font
                                ws[f'C{row_num}'].alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
                                ws[f'G{row_num}'] = item['make'] or 'N/A'
                                ws[f'G{row_num}'].font = normal_font
                                ws[f'G{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws[f'H{row_num}'] = item['model'] or 'N/A'
                                ws[f'H{row_num}'].font = normal_font
                                ws[f'H{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws[f'I{row_num}'] = item['hs_code'] or 'N/A'
                                ws[f'I{row_num}'].font = normal_font
                                ws[f'I{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws[f'J{row_num}'] = item['unit'] or 'N/A'
                                ws[f'J{row_num}'].font = normal_font
                                ws[f'J{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                ws[f'K{row_num}'] = item['qty']
                                ws[f'K{row_num}'].font = normal_font
                                ws[f'K{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                                for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K']:
                                    ws[f'{col}{row_num}'].border = thin_border
                                row_num += 1
                            while row_num <= 28:
                                for col_letter in ['A', 'B', 'G', 'H', 'I', 'J', 'K']:
                                    cell = ws[f'{col_letter}{row_num}']
                                    cell.value = ''
                                    cell.font = small_font
                                    cell.alignment = Alignment(horizontal='center', vertical='center')
                                    cell.border = thin_border
                                ws.merge_cells(f'C{row_num}:F{row_num}')
                                ws[f'C{row_num}'].border = thin_border
                                row_num += 1
                            ws.merge_cells('A30:J30')
                            ws['A30'] = 'Approx Value'
                            ws['A30'].font = header_font
                            ws['A30'].alignment = Alignment(horizontal='left', vertical='center')
                            ws['K30'] = f'₹ {approx_value:,.2f}'
                            ws['K30'].font = header_font
                            ws['K30'].alignment = Alignment(horizontal='right', vertical='center')
                            ws.merge_cells('A31:J31')
                            ws['A31'] = f'Tax @ {tax_rate}%'
                            ws['A31'].font = header_font
                            ws['A31'].alignment = Alignment(horizontal='left', vertical='center')
                            ws['K31'] = f'₹ {tax_value:,.2f}'
                            ws['K31'].font = header_font
                            ws['K31'].alignment = Alignment(horizontal='right', vertical='center')
                            ws.merge_cells('A32:J32')
                            ws['A32'] = 'Total'
                            ws['A32'].font = header_font
                            ws['A32'].alignment = Alignment(horizontal='left', vertical='center')
                            ws['A32'].fill = light_gray_fill
                            ws['K32'] = f'₹ {total_value:,.2f}'
                            ws['K32'].font = header_font
                            ws['K32'].alignment = Alignment(horizontal='right', vertical='center')
                            ws['K32'].fill = light_gray_fill
                            ws.merge_cells('A34:K34')
                            ws['A34'] = 'Kindly acknowledge receipt'
                            ws['A34'].font = normal_font
                            ws['A34'].alignment = Alignment(horizontal='left', vertical='center')
                            ws.merge_cells('G36:K36')
                            ws['G36'] = 'For Zerone Technologies Pvt. Ltd.'
                            ws['G36'].font = header_font
                            ws['G36'].alignment = Alignment(horizontal='right', vertical='center')
                            ws.merge_cells('A38:E38')
                            ws['A38'] = 'Customer'
                            ws['A38'].font = normal_font
                            ws['A38'].alignment = Alignment(horizontal='left', vertical='center')
                            ws.merge_cells('G38:K38')
                            ws['G38'] = 'Authorized Signatory'
                            ws['G38'].font = normal_font
                            ws['G38'].alignment = Alignment(horizontal='right', vertical='center')
                            column_widths = [3, 4, 15, 8, 8, 8, 8, 8, 6, 6, 6]
                            for i, width in enumerate(column_widths, 1):
                                ws.column_dimensions[chr(64 + i)].width = width
                            ws.row_dimensions[1].height = 80
                            ws.row_dimensions[7].height = 40
                            for row in range(14, 33): ws.row_dimensions[row].height = 18
                            ws.print_area = 'A1:K40'
                            ws.page_setup.scale = 85
                            wb.save(buffer)
                            buffer.seek(0)
                            for temp_file in temp_files:
                                try:
                                    if os.path.exists(temp_file): os.unlink(temp_file)
                                except Exception as e:
                                    st.write(f"Debug: Failed to clean up temporary file {temp_file}: {str(e)}")
                            return buffer
                        excel_buffer = create_excel_with_logo()
                        st.download_button(
                            label="📥 Download Excel File",
                            data=excel_buffer,
                            file_name=f"Delivery_Challan_{challan_no}_{challan_date.strftime('%Y%m%d')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                        st.success("✅ Excel file generated successfully!")
                    except Exception as e:
                        st.error(f"❌ Failed to generate Excel file: {str(e)}")

    if st.session_state['role'] == 'admin' and len(tabs) > 1:
        with tabs[1]:
            st.subheader("🏢 Consignee Management")
            col1, col2 = st.columns([1, 1])
            with col1:
                st.header("➕ Add New Consignee")
                with st.form("add_consignee_form"):
                    new_company_name = st.text_input("Company Name*")
                    new_address = st.text_area("Address")
                    new_contact_person = st.text_input("Contact Person")
                    new_mobile = st.text_input("Mobile Number")
                    new_gst_number = st.text_input("GST Number")
                    if st.form_submit_button("💾 Add Consignee"):
                        if new_company_name.strip():
                            try:
                                add_consignee(new_company_name.strip(), new_address.strip(), new_contact_person.strip(), new_mobile.strip(), new_gst_number.strip())
                                st.success(f"✅ Consignee '{new_company_name}' added successfully!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error adding consignee: {str(e)}")
                        else:
                            st.error("❌ Company name is required!")
            with col2:
                st.header("📋 Existing Consignees")
                consignees = get_all_consignees()
                if consignees:
                    search_consignee = st.text_input("🔍 Search Consignees", key="search_consignee")
                    filtered_consignees = [c for c in consignees if not search_consignee or search_consignee.lower() in c['company_name'].lower() or search_consignee.lower() in (c['address'] or '').lower()]
                    for consignee in filtered_consignees:
                        with st.expander(f"🏢 {consignee['company_name']}", expanded=False):
                            st.write(f"**Address:** {consignee['address']}")
                            st.write(f"**Contact Person:** {consignee['contact_person']}")
                            st.write(f"**Mobile:** {consignee['mobile']}")
                            st.write(f"**GST Number:** {consignee['gst_number']}")
                            if st.button(f"🗑 Delete", key=f"delete_consignee_{consignee['id']}"):
                                try:
                                    delete_consignee(consignee['id'])
                                    st.success(f"✅ Consignee '{consignee['company_name']}' deleted!")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error deleting consignee: {str(e)}")
                else:
                    st.info("ℹ No consignees found. Add some consignees to get started!")
            st.subheader("📊 Consignee Summary")
            total_consignees = len(consignees) if consignees else 0
            consignees_with_gst = len([c for c in consignees if c['gst_number']]) if consignees else 0
            col1, col2, col3 = st.columns(3)
            with col1: st.metric("Total Consignees", total_consignees)
            with col2: st.metric("With GST Number", consignees_with_gst)
            with col3: st.metric("Missing GST", total_consignees - consignees_with_gst)

    if st.session_state['role'] == 'admin' and len(tabs) > 2:
        with tabs[2]:
            st.subheader("👤 User Management")
            col1, col2 = st.columns([1, 1])
            with col1:
                st.header("➕ Add New User")
                with st.form("add_user_form"):
                    new_username = st.text_input("Username*")
                    new_password = st.text_input("Password*", type="password")
                    new_role = st.selectbox("Role*", ["admin", "staff"])
                    new_name = st.text_input("Full Name")
                    new_email = st.text_input("Email")
                    new_contact = st.text_input("Contact Number")
                    if st.form_submit_button("💾 Add User"):
                        if new_username.strip() and new_password.strip():
                            try:
                                hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                                with db_engine.connect() as conn:
                                    conn.execute(text("INSERT INTO users (username, password_hash, role, name, email, contact_number) VALUES (:username, :password_hash, :role, :name, :email, :contact_number)"),
                                                 {'username': new_username.strip(), 'password_hash': hashed_password, 'role': new_role, 'name': new_name.strip(), 'email': new_email.strip(), 'contact_number': new_contact.strip()})
                                    conn.commit()
                                st.success(f"✅ User '{new_username}' added successfully!")
                                st.rerun()
                            except Exception as e:
                                if "UNIQUE constraint failed" in str(e):
                                    st.error(f"❌ Username '{new_username}' already exists!")
                                else:
                                    st.error(f"❌ Error adding user: {str(e)}")
                        else:
                            st.error("❌ Username and password are required!")
            with col2:
                st.header("📋 Existing Users")
                with db_engine.connect() as conn:
                    users_result = conn.execute(text("SELECT * FROM users ORDER BY created_at DESC"))
                    users = users_result.mappings().fetchall()
                if users:
                    for user in users:
                        with st.expander(f"👤 {user['username']} ({user['role']})", expanded=False):
                            st.write(f"**Full Name:** {user['name'] or 'Not provided'}")
                            st.write(f"**Email:** {user['email'] or 'Not provided'}")
                            st.write(f"**Contact:** {user['contact_number'] or 'Not provided'}")
                            st.write(f"**Role:** {user['role']}")
                            st.write(f"**Created:** {user['created_at']}")
                            if user['username'] != st.session_state['username']:
                                if st.button(f"🗑 Delete User", key=f"delete_user_{user['id']}"):
                                    try:
                                        with db_engine.connect() as conn:
                                            conn.execute(text("DELETE FROM users WHERE id = :id"), {'id': user['id']})
                                            conn.commit()
                                        st.success(f"✅ User '{user['username']}' deleted!")
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"❌ Error deleting user: {str(e)}")
                            else:
                                st.info("ℹ️ Cannot delete your own account")
                else:
                    st.info("ℹ No users found.")
            st.subheader("📊 User Statistics")
            total_users = len(users) if users else 0
            admin_users = len([u for u in users if u['role'] == 'admin']) if users else 0
            staff_users = len([u for u in users if u['role'] == 'staff']) if users else 0
            col1, col2, col3 = st.columns(3)
            with col1: st.metric("Total Users", total_users)
            with col2: st.metric("Admin Users", admin_users)
            with col3: st.metric("Staff Users", staff_users)

    st.markdown("---")
    st.markdown("*Generated with Enhanced Streamlit Delivery Challan Generator with Database*")

if __name__ == "__main__":
    if not st.session_state['logged_in']:
        login_page()
    else:
        try:
            main_app()
        except Exception as e:
            st.error(f"❌ Application Error: {str(e)}")
            st.info("Please refresh the page or contact the administrator.")
            st.write("**Debug Info:**")
            st.write(f"User: {st.session_state.get('username', 'Unknown')}")
            st.write(f"Role: {st.session_state.get('role', 'Unknown')}")
            st.write(f"Error: {str(e)}")