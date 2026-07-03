import streamlit as st
import pandas as pd
from datetime import date
import io
from PIL import Image
import psycopg2
import os
import re
from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
import tempfile
from utils.dual_db import get_connection, db_manager, backup_now, get_backup_status, test_server_connection

# ------------------ DB CONNECTION ------------------
load_dotenv()

# Page config
st.set_page_config(
    page_title="Delivery Challan Generator", 
    page_icon="📋", 
    layout="wide"
)

# Add backup status at the top (from PO code)
col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
with col1:
    st.title("📋 Delivery Challan Generator")
with col2:
    if st.button("💾 Manual Backup"):
        with st.spinner("Creating backup..."):
            backup_now()
        st.success("✅ Backup completed!")
        st.rerun()
with col3:
    if st.button("📊 Backup Status"):
        status = get_backup_status()
        st.info(f"Desktop: {status['desktop_files']} files\nServer: {status['server_files']} files\nStatus: {status['server_status']}")
with col4:
    if st.button("🔗 Test Server"):
        if test_server_connection():
            st.success("✅ Server OK")
        else:
            st.error("❌ Server Error")

# Initialize DB connection
conn = get_connection()
if conn:
    cursor = conn.cursor()
    st.sidebar.success("✅ Connected to Database")
else:
    st.sidebar.error("❌ DB Connection Failed")
    st.stop()

# ------------------ DB HELPERS ------------------
def get_projects():
    try:
        cursor.execute("SELECT id, name FROM projects ORDER BY id DESC")
        return cursor.fetchall()
    except Exception as e:
        st.error(f"Error fetching projects: {e}")
        return []

def get_boq_items(project_id):
    try:
        cursor.execute("""
            SELECT boq_ref, description, make, model, unit, balance_to_deliver
            FROM boq_items
            WHERE project_id = %s
        """, (project_id,))
        return cursor.fetchall()
    except Exception as e:
        st.error(f"Error fetching BOQ items: {e}")
        return []

def update_boq_item(project_id, boq_ref, description, make, model, unit, balance_qty):
    try:
        cursor.execute("""
            UPDATE boq_items
            SET description = %s, make = %s, model = %s, unit = %s, balance_to_deliver = %s
            WHERE project_id = %s AND boq_ref = %s
        """, (description, make, model, unit, balance_qty, project_id, boq_ref))
        conn.commit()
        
        # BACKUP AFTER UPDATE (from PO code)
        db_manager.backup_table('boq_items')
        
        return True
    except Exception as e:
        st.error(f"Error updating BOQ item: {e}")
        return False

# ------------------ INPUT VALIDATION ------------------
def is_valid_gstin(gstin):
    return bool(re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", gstin))

def is_valid_mobile(mobile):
    return bool(re.match(r"^[0-9]{10}$", mobile))

def calculate_gst_and_total(approx_value, gst_rate=18):
    """Calculate GST amount and total value from approximate value"""
    try:
        clean_value = re.sub(r'[^\d.]', '', str(approx_value))
        base_value = float(clean_value) if clean_value else 0
        gst_amount = (base_value * gst_rate) / 100
        total_value = base_value + gst_amount
        return base_value, gst_amount, total_value
    except:
        return 0, 0, 0

# Helper function to clean numeric values (from PO code)
def clean_numeric(value):
    """Clean numeric values from strings with commas, spaces, etc."""
    if pd.isna(value) or value == '':
        return 0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = str(value).replace(',', '').replace(' ', '')
    match = re.search(r'[\d.]+', cleaned)
    if match:
        return float(match.group())
    return 0

# Helper function to wrap long text (from PO code)
def wrap_text(text, max_length=50):
    """Wrap text to prevent overflow"""
    if not text or len(str(text)) <= max_length:
        return str(text or '')
    
    words = str(text).split(' ')
    lines = []
    current_line = []
    current_length = 0
    
    for word in words:
        if current_length + len(word) + 1 <= max_length:
            current_line.append(word)
            current_length += len(word) + 1
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
            current_length = len(word)
    
    if current_line:
        lines.append(' '.join(current_line))
    
    return '<br/>'.join(lines)

# ------------------ UI ------------------
st.markdown("---")

# Project Selection Section
st.subheader("📁 Project Selection")
projects = get_projects()
selected_project_name = ""
selected_project_id = None

if projects:
    project_map = {name: pid for pid, name in projects}
    selected_project_name = st.selectbox("Select Project (from Database)", [""] + list(project_map.keys()))
    
    if selected_project_name and selected_project_name != "":
        selected_project_id = project_map[selected_project_name]
        
        if st.button("📥 Load Items from Project Database"):
            boq_items = get_boq_items(selected_project_id)
            if boq_items:
                st.session_state.items_data = [
                    {
                        'sr': i+1,
                        'boq': row[0] or '',
                        'description': row[1] or '',
                        'make': row[2] or '',
                        'model': row[3] or '',
                        'unit': row[4] or 'Nos.',
                        'qty': str(float(row[5])) if row[5] else '0',
                        'project_id': selected_project_id,
                        'selected': False
                    }
                    for i, row in enumerate(boq_items)
                ]
                st.success(f"✅ Loaded {len(boq_items)} items from {selected_project_name}")
                
                # BACKUP AFTER LOAD (from PO code)
                db_manager.backup_table('boq_items')
            else:
                st.warning("⚠️ No BOQ items found for this project")
else:
    st.warning("⚠️ No projects found in database. Please add projects first.")

# Initialize session state for items if not exists
if 'items_data' not in st.session_state:
    st.session_state.items_data = [
        {
            'sr': 1,
            'boq': '',
            'make': 'Protek',
            'model': 'PS0524CPSMSC',
            'description': '24V, 5 Amp. SMPS with rechargeable Circuit.and dual Battery provision Lockable MS Enclosure.',
            'qty': '5',
            'unit': 'Nos.',
            'project_id': None,
            'selected': True
        }
    ]

# Logo Upload Section
st.markdown("---")
st.subheader("🖼️ Company Logo")
uploaded_logo = st.file_uploader(
    "Upload Company Logo (PNG, JPG, JPEG)", 
    type=['png', 'jpg', 'jpeg'],
    help="Upload your company logo to include at the top of the delivery challan PDF"
)

if uploaded_logo is not None:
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
else:
    if 'logo_data' in st.session_state:
        st.info("ℹ️ Previously uploaded logo will be used in the PDF")
    else:
        st.warning("⚠️ No logo uploaded. PDF will use default layout.")

st.markdown("---")

# Basic Information
col1, col2 = st.columns(2)

with col1:
    st.subheader("📄 Basic Information")
    challan_no = st.text_input("Delivery Note No.", value="ZTPL/25-26/337")
    if not challan_no:
        st.error("❌ Delivery Note No. is required")
    
    challan_date = st.date_input("Date", value=date.today())
    project_ref = st.text_input("Our Project Ref", value=selected_project_name if selected_project_name else "SRG")
    mode_dispatch = st.selectbox("Mode of Dispatch", 
                                ["By Courier", "By Road", "By Hand", "By Transport", "By Post"], 
                                index=0)

with col2:
    st.subheader("🏢 From Company Details")
    from_company = st.text_input("From Company Name", value="Zerone Technologies Pvt Ltd")
    from_address = st.text_area("From Address", 
                               value="701-C, 7th FLOOR, PHOENIX EAST COURT, PUNE - 411014, Maharashtra",
                               height=80)
    from_gstin = st.text_input("From GSTIN No.", value="27AAACZ5805D1ZG")
    if from_gstin and not is_valid_gstin(from_gstin):
        st.error("❌ Invalid From GSTIN format")
    
    from_contact = st.text_input("From Contact Person", value="Shadab")
    from_mobile = st.text_input("From Mobile", value="8767114168")
    if from_mobile and not is_valid_mobile(from_mobile):
        st.error("❌ Invalid from mobile number (must be 10 digits)")

st.markdown("---")

# To Company Details
st.subheader("🏢 To Company Details")
col1, col2 = st.columns(2)

with col1:
    to_company = st.text_input("To Company Name", value="Customer Company")
    to_address = st.text_area("To Address", 
                             value="Mumbai, Maharashtra",
                             height=100)

with col2:
    to_gstin = st.text_input("To GSTIN No.", value="27AAACC4889L1Z4")
    if to_gstin and not is_valid_gstin(to_gstin):
        st.error("❌ Invalid To GSTIN format")
    
    to_contact = st.text_input("To Contact Person", value="Customer")
    to_mobile = st.text_input("To Mobile", value="9876543210")
    if to_mobile and not is_valid_mobile(to_mobile):
        st.error("❌ Invalid to mobile number (must be 10 digits)")

st.markdown("---")

# Items Section with Selection
st.subheader("📦 Items Details (Editable Table with Selection)")

# Selection controls
col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    st.info("💡 **Tip:** Check the 'Select' column to include items in the PDF")
with col2:
    if st.button("✅ Select All"):
        for item in st.session_state.items_data:
            item['selected'] = True
        st.rerun()
with col3:
    if st.button("❌ Deselect All"):
        for item in st.session_state.items_data:
            item['selected'] = False
        st.rerun()

# Display items as editable dataframe
if st.session_state.items_data:
    df_items = pd.DataFrame(st.session_state.items_data)
    
    display_columns = ['selected', 'sr', 'boq', 'make', 'model', 'description', 'qty', 'unit']
    df_display = df_items[display_columns].copy()
    
    edited_df = st.data_editor(
        df_display,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "selected": st.column_config.CheckboxColumn(
                "Select for PDF",
                help="Check to include this item in the PDF",
                default=False,
            ),
            "sr": st.column_config.NumberColumn("Sr. No.", min_value=1, step=1),
            "boq": st.column_config.TextColumn("BOQ No."),
            "make": st.column_config.TextColumn("Make"),
            "model": st.column_config.TextColumn("Model No."),
            "description": st.column_config.TextColumn("Description"),
            "qty": st.column_config.TextColumn("Quantity"),
            "unit": st.column_config.TextColumn("Unit")
        }
    )
    
    # Update session state with edited data
    edited_records = edited_df.to_dict("records")
    for i, record in enumerate(edited_records):
        if i < len(st.session_state.items_data):
            record['project_id'] = st.session_state.items_data[i].get('project_id')
        else:
            record['project_id'] = selected_project_id
    
    st.session_state.items_data = edited_records
    
    # Show selected items count
    selected_count = sum(1 for item in st.session_state.items_data if item.get('selected', False))
    total_count = len(st.session_state.items_data)
    
    if selected_count > 0:
        st.success(f"✅ {selected_count} out of {total_count} items selected for PDF")
    else:
        st.warning(f"⚠️ No items selected for PDF (Total available: {total_count})")

# Action buttons for items
col1, col2, col3, col4 = st.columns(4)
with col1:
    if st.button("➕ Add Item"):
        new_item = {
            'sr': len(st.session_state.items_data) + 1,
            'boq': '',
            'make': '',
            'model': '',
            'description': '',
            'qty': '1',
            'unit': 'Nos.',
            'project_id': selected_project_id,
            'selected': False
        }
        st.session_state.items_data.append(new_item)
        st.rerun()

with col2:
    if st.button("➖ Remove Last Item") and len(st.session_state.items_data) > 1:
        st.session_state.items_data.pop()
        st.rerun()

with col3:
    if st.button("💾 Update Database"):
        if selected_project_id:
            success_count = 0
            for item in st.session_state.items_data:
                if item.get('boq') and item.get('project_id') == selected_project_id:
                    if update_boq_item(
                        selected_project_id,
                        item['boq'],
                        item['description'],
                        item['make'],
                        item['model'],
                        item['unit'],
                        float(item['qty']) if item['qty'] else 0
                    ):
                        success_count += 1
            if success_count > 0:
                st.success(f"✅ Updated {success_count} items in database")
            else:
                st.warning("⚠️ No items were updated in database")
        else:
            st.error("❌ No project selected for database update")

with col4:
    if st.button("🔄 Reset Items"):
        if st.session_state.get('items_data'):
            st.session_state.items_data.clear()
        st.rerun()

st.markdown("---")

# Additional Details
st.subheader("📋 Additional Details")
col1, col2 = st.columns(2)

with col1:
    remarks = st.text_input("Remarks", value="Delivery of Goods")
    
    # Value calculation section
    st.subheader("💰 Value Details")
    approx_value_input = st.text_input("Approx Value (in INR)", value="35000", 
                                      help="Enter the base value without GST")
    gst_rate = st.selectbox("GST Rate (%)", [0, 5, 12, 18, 28], index=3)
    
    # Calculate values
    base_value, gst_amount, total_value = calculate_gst_and_total(approx_value_input, gst_rate)
    
    # Display calculated values
    if base_value > 0:
        st.info(f"**Base Value:** ₹{base_value:,.2f}")
        st.info(f"**GST ({gst_rate}%):** ₹{gst_amount:,.2f}")
        st.info(f"**Total Value:** ₹{total_value:,.2f}")

with col2:
    signature_stamp = st.file_uploader(
        "Upload Company Signature/Stamp (PNG, JPG, JPEG)", 
        type=['png', 'jpg', 'jpeg'],
        help="Upload your company signature or stamp for the PDF"
    )
    
    if signature_stamp is not None:
        try:
            st.image(signature_stamp, caption="Signature/Stamp Preview", width=150)
            st.session_state.signature_data = signature_stamp.getvalue()
            st.success("✅ Signature/Stamp uploaded successfully!")
        except Exception as e:
            st.error(f"❌ Error processing signature/stamp: {e}")

st.markdown("---")

# Actions Section
st.subheader("🔧 Actions")
col1, col2 = st.columns(2)

with col1:
    if st.button("👁️ Preview Challan", type="secondary"):
        selected_items = [item for item in st.session_state.items_data if item.get('selected', False)]
        
        errors = []
        if not challan_no: errors.append("Delivery Note No. is required")
        if not from_company.strip(): errors.append("From Company Name is required")
        if not to_company.strip(): errors.append("To Company Name is required")
        if not is_valid_gstin(from_gstin): errors.append("Valid From GSTIN No. is required")
        if not is_valid_gstin(to_gstin): errors.append("Valid To GSTIN No. is required")
        if not is_valid_mobile(from_mobile): errors.append("Valid From Mobile number is required")
        if not is_valid_mobile(to_mobile): errors.append("Valid To Mobile number is required")
        if not selected_items: errors.append("At least one item must be selected for the PDF")
        
        for item in selected_items:
            if not all([item.get('make'), item.get('description'), item.get('qty')]):
                errors.append(f"Complete all required fields for selected Item {item.get('sr', '?')}")

        if errors:
            for error in errors:
                st.error(f"❌ {error}")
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
**Delivery Note No:** {challan_no}  
**Date:** {challan_date.strftime('%d-%m-%Y')}  
**Project Ref:** {project_ref}

**From:** {from_company}  
{from_address}  
**GSTIN:** {from_gstin}  
**Contact:** {from_contact} (+91 {from_mobile})

**To:** {to_company}  
{to_address}  
**GSTIN:** {to_gstin}  
**Contact:** {to_contact} (+91 {to_mobile})

**Mode of Dispatch:** {mode_dispatch}  
**Remarks:** {remarks}

---

**Selected Items for PDF:** ({len(selected_items)} items)
            """
            
            st.markdown(preview_data)
            
            items_df = pd.DataFrame([
                {
                    'Sr.': item.get('sr', ''),
                    'BOQ No.': item.get('boq', ''),
                    'Make': item.get('make', ''),
                    'Model No': item.get('model', ''),
                    'Description': item.get('description', '')[:80] + "..." if len(item.get('description', '')) > 80 else item.get('description', ''),
                    'Qty': item.get('qty', ''),
                    'Unit': item.get('unit', 'Nos.')
                } for item in selected_items
            ])
            
            st.dataframe(items_df, use_container_width=True)
            
            if base_value > 0:
                st.markdown("**Value Breakdown:**")
                value_df = pd.DataFrame([
                    {'Description': 'Approx Value', 'Amount': f'₹{base_value:,.2f}'},
                    {'Description': f'GST ({gst_rate}%)', 'Amount': f'₹{gst_amount:,.2f}'},
                    {'Description': 'Total Value', 'Amount': f'₹{total_value:,.2f}'}
                ])
                st.dataframe(value_df, use_container_width=True)

with col2:
    if st.button("📄 Generate PDF", type="primary"):
        selected_items = [item for item in st.session_state.items_data if item.get('selected', False)]
        
        # Validation
        errors = []
        if not challan_no: errors.append("Delivery Note No. is required")
        if not from_company.strip(): errors.append("From Company Name is required")
        if not to_company.strip(): errors.append("To Company Name is required")
        if not is_valid_gstin(from_gstin): errors.append("Valid From GSTIN No. is required")
        if not is_valid_gstin(to_gstin): errors.append("Valid To GSTIN No. is required")
        if not is_valid_mobile(from_mobile): errors.append("Valid From Mobile number is required")
        if not is_valid_mobile(to_mobile): errors.append("Valid To Mobile number is required")
        if not selected_items: errors.append("At least one item must be selected for the PDF")
        
        for item in selected_items:
            if not all([item.get('make'), item.get('description'), item.get('qty')]):
                errors.append(f"Complete all required fields for selected Item {item.get('sr', '?')}")

        if errors:
            for error in errors:
                st.error(f"❌ {error}")
        else:
            try:
                def create_pdf_challan():
                    buffer = io.BytesIO()
                    doc = SimpleDocTemplate(
                        buffer,
                        pagesize=A4,
                        rightMargin=15,
                        leftMargin=15,
                        topMargin=15,
                        bottomMargin=15
                    )
                    
                    styles = getSampleStyleSheet()
                    
                    header_style = ParagraphStyle(
                        'HeaderStyle',
                        parent=styles['Normal'],
                        fontSize=14,
                        fontName='Helvetica-Bold',
                        alignment=TA_LEFT,
                        spaceAfter=0
                    )
                    
                    normal_style = ParagraphStyle(
                        'NormalStyle',
                        parent=styles['Normal'],
                        fontSize=10,
                        fontName='Helvetica',
                        alignment=TA_LEFT,
                        spaceAfter=0
                    )
                    
                    center_style = ParagraphStyle(
                        'CenterStyle',
                        parent=styles['Normal'],
                        fontSize=16,
                        fontName='Helvetica-Bold',
                        alignment=TA_CENTER,
                        spaceAfter=0
                    )
                    
                    cell_style = ParagraphStyle(
                        'CellStyle',
                        parent=styles['Normal'],
                        fontName='Helvetica',
                        fontSize=9,
                        leading=11,
                        alignment=TA_LEFT,
                        spaceAfter=0
                    )
                    
                    story = []
                    temp_files = []
                    
                    base_value, gst_amount, total_value = calculate_gst_and_total(approx_value_input, gst_rate)
                    
                    # Header with logo
                    header_data = []
                    if 'logo_data' in st.session_state:
                        try:
                            with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                                tmp_file.write(st.session_state.logo_data)
                                tmp_file_path = tmp_file.name
                                temp_files.append(tmp_file_path)
                            
                            pil_image = Image.open(io.BytesIO(st.session_state.logo_data))
                            max_width, max_height = 180, 80
                            pil_image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                            resized_path = tempfile.NamedTemporaryFile(delete=False, suffix='.png').name
                            pil_image.save(resized_path, 'PNG')
                            temp_files.append(resized_path)
                            
                            logo = RLImage(resized_path, width=max_width, height=max_height)
                            header_data.append([logo, Paragraph(f'<b>GSTIN NO.: {from_gstin}</b>', normal_style)])
                        except Exception:
                            logo_text = Paragraph(f'<b>{from_company}</b>', header_style)
                            header_data.append([logo_text, Paragraph(f'<b>GSTIN NO.: {from_gstin}</b>', normal_style)])
                    else:
                        logo_text = Paragraph(f'<b>{from_company}</b>', header_style)
                        header_data.append([logo_text, Paragraph(f'<b>GSTIN NO.: {from_gstin}</b>', normal_style)])
                    
                    header_table = Table(header_data, colWidths=[4.5*inch, 3.5*inch])
                    header_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 2, colors.black),
                        ('LINEAFTER', (0, 0), (0, 0), 1, colors.black),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ]))
                    
                    story.append(header_table)
                    
                    # Title
                    title_data = [
                        [Paragraph('<b>DELIVERY CHALLAN</b>', center_style)],
                        [Paragraph(f'<b>Delivery Note No.: {challan_no} | Date: {challan_date.strftime("%d-%m-%Y")} | Project Ref: {project_ref}</b>', normal_style)]
                    ]
                    
                    title_table = Table(title_data, colWidths=[8*inch])
                    title_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 2, colors.black),
                        ('LINEBELOW', (0, 0), (0, 0), 1, colors.black),
                        ('ALIGN', (0, 0), (0, 0), 'CENTER'),
                        ('ALIGN', (0, 1), (0, 1), 'CENTER'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ]))
                    
                    story.append(title_table)
                    
                    # Company details
                    company_data = [
                        [
                            Paragraph(f'<b>From:</b><br/><b>{from_company}</b><br/>{from_address.replace(chr(10), "<br/>")}<br/><b>Contact:</b> {from_contact} (+91 {from_mobile})', normal_style),
                            Paragraph(f'<b>To:</b><br/><b>{to_company}</b><br/>{to_address.replace(chr(10), "<br/>")}<br/><b>GSTIN:</b> {to_gstin}<br/><b>Contact:</b> {to_contact} (+91 {to_mobile})', normal_style)
                        ]
                    ]
                    
                    company_table = Table(company_data, colWidths=[4*inch, 4*inch])
                    company_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 2, colors.black),
                        ('LINEAFTER', (0, 0), (0, 0), 1, colors.black),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ]))
                    
                    story.append(company_table)
                    
                    # Dispatch and remarks
                    dispatch_data = [
                        [
                            Paragraph(f'<b>Mode of Dispatch:</b> {mode_dispatch}', normal_style),
                            Paragraph(f'<b>Remarks:</b> {remarks}', normal_style)
                        ]
                    ]
                    
                    dispatch_table = Table(dispatch_data, colWidths=[4*inch, 4*inch])
                    dispatch_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 2, colors.black),
                        ('LINEAFTER', (0, 0), (0, 0), 1, colors.black),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ]))
                    
                    story.append(dispatch_table)
                    story.append(Spacer(1, 5))
                    
                    # Items table - ONLY SELECTED ITEMS
                    items_data = [
                        ['Sr.\nNo.', 'BOQ\nNo.', 'Make', 'Model No', 'Description', 'Qty', 'Unit']
                    ]
                    
                    for item in selected_items:
                        desc_paragraph = Paragraph(item.get('description', ''), cell_style)
                        items_data.append([
                            str(item.get('sr', '')),
                            item.get('boq', ''),
                            item.get('make', ''),
                            item.get('model', ''),
                            desc_paragraph,
                            item.get('qty', ''),
                            item.get('unit', 'Nos.')
                        ])
                    
                    items_table = Table(items_data, colWidths=[0.4*inch, 0.8*inch, 0.9*inch, 1.3*inch, 3.5*inch, 0.5*inch, 0.6*inch])
                    items_table.setStyle(TableStyle([
                        ('GRID', (0, 0), (-1, -1), 2, colors.black),
                        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 9),
                        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -1), 9),
                        ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                        ('ALIGN', (1, 1), (1, -1), 'CENTER'),
                        ('ALIGN', (2, 1), (2, -1), 'CENTER'),
                        ('ALIGN', (3, 1), (3, -1), 'CENTER'),
                        ('ALIGN', (4, 1), (4, -1), 'LEFT'),
                        ('ALIGN', (5, 1), (5, -1), 'CENTER'),
                        ('ALIGN', (6, 1), (6, -1), 'CENTER'),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                        ('TOPPADDING', (0, 0), (-1, -1), 4),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ]))
                    
                    story.append(items_table)
                    story.append(Spacer(1, 10))
                    
                    # Value breakdown
                    if base_value > 0:
                        value_data = [
                            ['Approx Value (INR)', f'GST ({gst_rate}%) (INR)', 'Total Value (INR)'],
                            [f'₹{base_value:,.2f}', f'₹{gst_amount:,.2f}', f'₹{total_value:,.2f}']
                        ]
                        
                        value_table = Table(value_data, colWidths=[2.67*inch, 2.67*inch, 2.66*inch])
                        value_table.setStyle(TableStyle([
                            ('GRID', (0, 0), (-1, -1), 2, colors.black),
                            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, -1), 11),
                            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                            ('LEFTPADDING', (0, 0), (-1, -1), 6),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 8),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                        ]))
                        
                        story.append(value_table)
                        story.append(Spacer(1, 15))
                    
                    # Footer signature
                    footer_data = [
                        ['Kindly acknowledge receipt', f'For {from_company}'],
                        ['', ''],
                        ['Customer', 'Authorized Signatory']
                    ]
                    
                    # Add signature if available
                    if 'signature_data' in st.session_state:
                        try:
                            with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                                tmp_file.write(st.session_state.signature_data)
                                tmp_file_path = tmp_file.name
                                temp_files.append(tmp_file_path)
                            
                            pil_image = Image.open(io.BytesIO(st.session_state.signature_data))
                            max_width, max_height = 100, 80
                            pil_image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                            resized_path = tempfile.NamedTemporaryFile(delete=False, suffix='.png').name
                            pil_image.save(resized_path, 'PNG')
                            temp_files.append(resized_path)
                            
                            signature = RLImage(resized_path, width=max_width, height=max_height)
                            footer_data[1][1] = signature
                        except Exception:
                            pass
                    
                    footer_table = Table(footer_data, colWidths=[4*inch, 4*inch], rowHeights=[25, 80, 25])
                    footer_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 2, colors.black),
                        ('LINEAFTER', (0, 0), (0, -1), 1, colors.black),
                        ('LINEBELOW', (0, 0), (-1, 1), 1, colors.black),
                        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                        ('ALIGN', (1, 0), (1, -1), 'CENTER'),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('VALIGN', (1, 1), (1, 1), 'MIDDLE'),
                        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 0), (-1, -1), 10),
                        ('FONTNAME', (1, 0), (1, 0), 'Helvetica-Bold'),
                        ('FONTNAME', (0, 2), (-1, 2), 'Helvetica-Bold'),
                        ('FONTNAME', (1, 2), (1, 2), 'Helvetica-Bold'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ]))
                    
                    story.append(footer_table)
                    
                    # Build PDF
                    doc.build(story)
                    buffer.seek(0)
                    
                    # Clean up temp files
                    for temp_file in temp_files:
                        try:
                            if os.path.exists(temp_file):
                                os.unlink(temp_file)
                        except Exception:
                            pass
                    
                    return buffer
                
                pdf_buffer = create_pdf_challan()
                
                st.download_button(
                    label="📥 Download PDF File",
                    data=pdf_buffer,
                    file_name=f"Delivery_Challan_{challan_no.replace('/', '_')}_{challan_date.strftime('%Y%m%d')}.pdf",
                    mime="application/pdf"
                )
                
                st.success(f"✅ PDF file generated successfully with {len(selected_items)} selected items!")
                
                # BACKUP AFTER PDF GENERATION (from PO code)
                db_manager.backup_table('boq_items')
                
                # Update database option
                if selected_project_id and st.checkbox("Update database after PDF generation"):
                    update_count = 0
                    for item in selected_items:
                        if item.get('boq') and item.get('project_id') == selected_project_id:
                            try:
                                delivered_qty = float(item.get('qty', 0))
                                cursor.execute("""
                                    UPDATE boq_items 
                                    SET balance_to_deliver = GREATEST(0, balance_to_deliver - %s)
                                    WHERE project_id = %s AND boq_ref = %s
                                """, (delivered_qty, selected_project_id, item['boq']))
                                update_count += 1
                            except (ValueError, TypeError):
                                pass
                    
                    if update_count > 0:
                        conn.commit()
                        
                        # BACKUP AFTER DATABASE UPDATE (from PO code)
                        db_manager.backup_table('boq_items')
                        
                        st.info(f"📊 Updated balance quantities for {update_count} selected items in database")
                
            except Exception as e:
                st.error(f"❌ Failed to generate PDF file: {str(e)}")

# Footer
st.markdown("---")
st.markdown("### 📊 Database Statistics")
if conn:
    try:
        cursor.execute("SELECT COUNT(*) FROM projects")
        project_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM boq_items")
        boq_count = cursor.fetchone()[0]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Projects", project_count)
        with col2:
            st.metric("Total BOQ Items", boq_count)
        with col3:
            if selected_project_id:
                cursor.execute("SELECT COUNT(*) FROM boq_items WHERE project_id = %s", (selected_project_id,))
                current_project_items = cursor.fetchone()[0]
                st.metric(f"Items in {selected_project_name}", current_project_items)
            else:
                st.metric("Selected Project Items", "N/A")
    except Exception as e:
        st.error(f"Error fetching database statistics: {e}")

st.markdown("---")
st.markdown("*Enhanced Delivery Challan Generator with Database Integration & Backup System - Powered by Streamlit & PostgreSQL*")

# Close database connection
if conn:
    cursor.close()
    conn.close()