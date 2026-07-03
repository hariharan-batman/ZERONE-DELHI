# File: merged_app.py
import streamlit as st
import pandas as pd
from utils.dual_db import get_connection, db_manager, backup_now, get_backup_status, test_server_connection
import datetime
# REMOVED: openpyxl imports - replaced with reportlab
from reportlab.lib.pagesizes import A4, letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
import io
from io import BytesIO
import os
from decimal import Decimal
from dotenv import load_dotenv
from PIL import Image
from num2words import num2words
import re

# Set page configuration
st.set_page_config(page_title="BOQ & PO Management System", layout="wide")

# Add backup status at the top
col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
with col1:
    st.title("📦 BOQ & Purchase Order Management System")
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

# Load environment variables
load_dotenv()

# Get DB connection
conn = get_connection()
cursor = conn.cursor()

# Create suppliers table if not exists
def create_suppliers_table():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            address TEXT,
            gst_number VARCHAR(50),
            contact_person VARCHAR(255),
            contact_number VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

# Create bill_to_companies table if not exists
def create_bill_to_table():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bill_to_companies (
            id SERIAL PRIMARY KEY,
            company_name VARCHAR(255) NOT NULL,
            address TEXT,
            gst_number VARCHAR(50),
            contact_person VARCHAR(255),
            contact_number VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

# Create ship_to_addresses table if not exists
def create_ship_to_table():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ship_to_addresses (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            address TEXT,
            gst_number VARCHAR(50),
            contact_person VARCHAR(255),
            contact_number VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

# Create locations table for PO number generation
def create_locations_table():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS locations (
            id SERIAL PRIMARY KEY,
            location_code VARCHAR(10) NOT NULL UNIQUE,
            location_name VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

# Create po_counters table for tracking serial numbers
def create_po_counters_table():
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS po_counters (
            id SERIAL PRIMARY KEY,
            location_code VARCHAR(10) NOT NULL,
            last_serial_number INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(location_code)
        )
    """)
    conn.commit()

# Initialize suppliers database with predefined data
def initialize_suppliers():
    # Check if suppliers already exist
    cursor.execute("SELECT COUNT(*) FROM suppliers")
    count = cursor.fetchone()[0]
    
    if count == 0:  # Only insert if table is empty
        suppliers_data = [
            (
                "SRK Trading Company",
                "2nd Floor, Front Side, Gali No- 23, 357/A, Khasra No- 643/2, Pandit Muhalla, Mandawali",
                "",
                "Mr. Rajkumar, Anuj",
                "91-9560114107, 91-9810529008"
            ),
            (
                "4 Squares Corporation",
                "15TH MAIN, HBR LAYOUT BANGALORE, Karnataka - 560043",
                "29AAAFZ7997B1ZL",
                "Mr. Tijo George, Anuj Kumar",
                "91-9560114107, 9-97420 02555"
            ),
            (
                "Wave Enterprise",
                "222, GALA HUB, Near Honest Restaurant, Gala Gymkhana Road, South Bopal, Ahmedabad - 380058",
                "24ECSPM2013M1ZD",
                "Anuj Kumar",
                "91-9560114107, 91-7874063796"
            ),
            (
                "SPARK TECHNOLOGIES PRIVATE LIMITED",
                "56 Nehru Place, 308-309, Eros Apartment NEW DELHI Delhi - 110019",
                "07AAACS4609L1Z8",
                "Mr. Virat, Anuj Kumar",
                "91-9560114107, 91 98182 28701"
            ),
            (
                "SUPERTRON ELECTRONICS PRIVATE LIMITED",
                "SUPERTRON HOUSE, 2 COOPER LANE, COOPER LANE, Kolkata, West Bengal, 700001",
                "07AADCS5971L1ZU",
                "Mr. Jagdish, Mr. Anuj Kumar",
                "91-9560114107, 91-9891289203"
            ),
            (
                "SS INFOTECH",
                "First Floor Bajaj House 106A, 97 Nehru Place Flyover, Sona Sweets, New Delhi- 110019",
                "07GXPPS8415D1ZY",
                "Mr. Sahil, Mr. Anuj Kumar",
                "91-9560114107"
            )
        ]
        
        for supplier in suppliers_data:
            cursor.execute("""
                INSERT INTO suppliers (name, address, gst_number, contact_person, contact_number)
                VALUES (%s, %s, %s, %s, %s)
            """, supplier)
        conn.commit()
        
        # BACKUP AFTER INITIALIZATION
        db_manager.backup_table('suppliers')
        st.success("✅ Supplier database initialized with 6 predefined suppliers!")

# Initialize bill_to_companies database with predefined data
def initialize_bill_to_companies():
    # Check if bill_to_companies already exist
    cursor.execute("SELECT COUNT(*) FROM bill_to_companies")
    count = cursor.fetchone()[0]
    
    if count == 0:  # Only insert if table is empty
        bill_to_data = [
            (
                "Zerone Technologies Pvt Ltd",
                "R/O No-350,Rajpur Khurd Extension,Near Zara Farm House Chhatapur, New Delhi 110074",
                "07AAACZ5805D1ZI",
                "",
                ""
            ),
            (
                "QuantumInnovation Pvt Ltd",
                "123 Innovation Road, Pondicherry",
                "29ABCDE1234F2Z5",
                "",
                ""
            )
        ]
        
        for company in bill_to_data:
            cursor.execute("""
                INSERT INTO bill_to_companies (company_name, address, gst_number, contact_person, contact_number)
                VALUES (%s, %s, %s, %s, %s)
            """, company)
        conn.commit()
        
        # BACKUP AFTER INITIALIZATION
        db_manager.backup_table('bill_to_companies')
        st.success("✅ Bill To companies database initialized!")

# Initialize ship_to_addresses database with predefined data
def initialize_ship_to_addresses():
    # Check if ship_to_addresses already exist
    cursor.execute("SELECT COUNT(*) FROM ship_to_addresses")
    count = cursor.fetchone()[0]
    
    if count == 0:  # Only insert if table is empty
        ship_to_data = [
            (
                "Zerone Technologies Pvt Ltd",
                "Tata Projects Limited_ANANT UNIV.ANANT NATIONAL UNIVERSITYSANSKARDHAM CAMPUS, BOPAL-GUMASANAND ROAD AHMEDABAD Gujarat - 382115",
                "24AAACT4119L1Z",
                "",
                "91 89745 15576"
            ),
            (
                "Mr. Dinesh",
                "45 Delivery Lane, Bangalore",
                "33XYZ7890K2",
                "Mr. Dinesh",
                "+91-9123456789"
            )
        ]
        
        for address in ship_to_data:
            cursor.execute("""
                INSERT INTO ship_to_addresses (name, address, gst_number, contact_person, contact_number)
                VALUES (%s, %s, %s, %s, %s)
            """, address)
        conn.commit()
        
        # BACKUP AFTER INITIALIZATION
        db_manager.backup_table('ship_to_addresses')
        st.success("✅ Ship To addresses database initialized!")

# Initialize locations database with predefined data
def initialize_locations():
    # Check if locations already exist
    cursor.execute("SELECT COUNT(*) FROM locations")
    count = cursor.fetchone()[0]
    
    if count == 0:  # Only insert if table is empty
        locations_data = [
            ("HR", "Haryana"),
            ("DL", "Delhi"),
            ("PN", "Pune")
        ]
        
        for location_code, location_name in locations_data:
            cursor.execute("""
                INSERT INTO locations (location_code, location_name)
                VALUES (%s, %s)
            """, (location_code, location_name))
        conn.commit()
        
        # BACKUP AFTER INITIALIZATION
        db_manager.backup_table('locations')
        st.success("✅ Locations database initialized with HR, DL, PN!")

# Initialize PO counters for existing locations
def initialize_po_counters():
    # Get all existing locations
    cursor.execute("SELECT location_code FROM locations")
    locations = cursor.fetchall()
    
    for (location_code,) in locations:
        # Check if counter exists for this location
        cursor.execute("SELECT COUNT(*) FROM po_counters WHERE location_code = %s", (location_code,))
        exists = cursor.fetchone()[0]
        
        if exists == 0:
            # Initialize counter to 0
            cursor.execute("""
                INSERT INTO po_counters (location_code, last_serial_number)
                VALUES (%s, %s)
            """, (location_code, 0))
    
    conn.commit()
    # BACKUP AFTER INITIALIZATION
    db_manager.backup_table('po_counters')

# Create and initialize tables
create_suppliers_table()
initialize_suppliers()
create_bill_to_table()
initialize_bill_to_companies()
create_ship_to_table()
initialize_ship_to_addresses()
create_locations_table()
initialize_locations()
create_po_counters_table()
initialize_po_counters()

# Helper function to get all suppliers
def get_all_suppliers():
    cursor.execute("SELECT id, name, address, gst_number, contact_person, contact_number FROM suppliers ORDER BY name")
    return cursor.fetchall()

# Helper function to get all bill_to_companies
def get_all_bill_to_companies():
    cursor.execute("SELECT id, company_name, address, gst_number, contact_person, contact_number FROM bill_to_companies ORDER BY company_name")
    return cursor.fetchall()

# Helper function to get all ship_to_addresses
def get_all_ship_to_addresses():
    cursor.execute("SELECT id, name, address, gst_number, contact_person, contact_number FROM ship_to_addresses ORDER BY name")
    return cursor.fetchall()

# Helper function to get all locations
def get_all_locations():
    cursor.execute("SELECT location_code, location_name FROM locations ORDER BY location_name")
    return cursor.fetchall()

# Helper function to get current Indian Financial Year
def get_current_financial_year():
    """Get current Indian Financial Year in 2K25-2K26 format"""
    from datetime import datetime
    today = datetime.now()
    
    # Indian FY runs from April to March
    if today.month >= 4:  # April to December
        fy_start = today.year
        fy_end = today.year + 1
    else:  # January to March
        fy_start = today.year - 1
        fy_end = today.year
    
    return f"2K{str(fy_start)[-2:]}-2K{str(fy_end)[-2:]}"

# Helper function to generate next PO number
def generate_po_number(location_code):
    """Generate next PO number for given location"""
    # Get current financial year
    fy_year = get_current_financial_year()
    
    # Get and increment counter for this location
    cursor.execute("SELECT last_serial_number FROM po_counters WHERE location_code = %s", (location_code,))
    result = cursor.fetchone()
    
    if result:
        current_serial = result[0]
        next_serial = current_serial + 1
        
        # Update the counter
        cursor.execute("""
            UPDATE po_counters 
            SET last_serial_number = %s, updated_at = CURRENT_TIMESTAMP 
            WHERE location_code = %s
        """, (next_serial, location_code))
        conn.commit()
        
        # BACKUP AFTER PO COUNTER UPDATE
        db_manager.backup_table('po_counters')
    else:
        # If location doesn't exist in counters, create it
        next_serial = 1
        cursor.execute("""
            INSERT INTO po_counters (location_code, last_serial_number)
            VALUES (%s, %s)
        """, (location_code, next_serial))
        conn.commit()
        
        # BACKUP AFTER PO COUNTER UPDATE
        db_manager.backup_table('po_counters')
    
    # Format: ZTPL-HR/2K25-2K26-001
    po_number = f"ZTPL-{location_code}/{fy_year}-{next_serial:03d}"
    return po_number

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
# NEW: Updated PDF Generation Function using ReportLab with improved layout
# NEW: Updated PDF Generation Function with improved text wrapping and spacing
# NEW: Updated PDF Generation Function with improved layout and full-width totals
def create_po_pdf(po_data, logo_file=None, sign_file=None):
    """Generate Purchase Order PDF using ReportLab with improved layout and full-width totals"""
    buffer = BytesIO()
    
    # Create PDF document with A4 page size and better margins
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=12*mm,
        leftMargin=12*mm,
        topMargin=12*mm,
        bottomMargin=12*mm
    )
    
    # Get page dimensions for layout calculations
    page_width = A4[0] - 24*mm  # Subtract left + right margins
    page_height = A4[1] - 24*mm  # Subtract top + bottom margins
    
    # Define styles
    styles = getSampleStyleSheet()
    
    # Custom styles with better formatting
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=15,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName='Helvetica-Bold'
    )
    
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=3,
        textColor=colors.black,
        wordWrap='LTR'
    )
    
    bold_style = ParagraphStyle(
        'BoldStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.black,
        fontName='Helvetica-Bold'
    )
    
    normal_style = ParagraphStyle(
        'NormalStyle',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.black,
        alignment=TA_LEFT,
        wordWrap='LTR'
    )
    
    # Story will hold all the content
    story = []
    
    # Add logo if provided
    if logo_file:
        try:
            # Convert uploaded file to PIL Image
            img = Image.open(logo_file)
            img.thumbnail((400, 120))
            
            # Save to bytes for ReportLab
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            
            # Create ReportLab image with better sizing
            logo_width = min(200, page_width * 0.4)  # Max 40% of page width
            logo_height = 60
            logo = RLImage(img_buffer, width=logo_width, height=logo_height)
            story.append(logo)
            story.append(Spacer(1, 15))
        except Exception as e:
            # If logo fails, add a text header instead
            story.append(Paragraph("COMPANY LOGO", title_style))
            story.append(Spacer(1, 12))
    
    # Purchase Order Title
    story.append(Paragraph("PURCHASE ORDER", title_style))
    story.append(Spacer(1, 25))
    
    # Helper function to wrap long text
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
    
    # Create header information table with improved spacing and text wrapping
    # Calculate better column widths based on content
    col1_width = 50    # Label column
    col2_width = 200   # Supplier data column
    col3_width = 45    # Label column
    col4_width = page_width - col1_width - col2_width - col3_width - 10  # Remaining width for Bill To data
    
    # Prepare wrapped content for header table
    supplier_name_wrapped = wrap_text(po_data['supplier_name'], 35)
    supplier_address_wrapped = wrap_text(po_data['supplier_address'], 35)
    bill_to_company_wrapped = wrap_text(po_data['bill_to_company'], 30)
    bill_to_address_wrapped = wrap_text(po_data['bill_to_address'], 30)
    ship_to_name_wrapped = wrap_text(f"{po_data['ship_to_name']} - {po_data['ship_to_contact']}", 35)
    ship_to_address_wrapped = wrap_text(po_data['ship_to_address'], 35)
    
    # Create header data with Paragraph objects for better text handling
    header_data = [
        [
            Paragraph('<b>Supplier:</b>', bold_style), 
            Paragraph(supplier_name_wrapped, normal_style), 
            Paragraph('<b>Bill To:</b>', bold_style), 
            Paragraph(bill_to_company_wrapped, normal_style)
        ],
        [
            Paragraph('<b>ADD:</b>', bold_style), 
            Paragraph(supplier_address_wrapped, normal_style), 
            Paragraph('', normal_style), 
            Paragraph(bill_to_address_wrapped, normal_style)
        ],
        [
            Paragraph('<b>GSTIN:</b>', bold_style), 
            Paragraph(str(po_data['supplier_gst'] or ''), normal_style), 
            Paragraph('<b>GST#:</b>', bold_style), 
            Paragraph(str(po_data['bill_to_gst'] or ''), normal_style)
        ],
        [
            Paragraph('<b>Contact:</b>', bold_style), 
            Paragraph(f"{po_data['supplier_person']} - {po_data['supplier_contact']}", normal_style), 
            Paragraph('<b>PO#:</b>', bold_style), 
            Paragraph(str(po_data['po_number']), normal_style)
        ],
        [
            Paragraph('<b>Ship To:</b>', bold_style), 
            Paragraph(ship_to_name_wrapped, normal_style), 
            Paragraph('<b>Date:</b>', bold_style), 
            Paragraph(str(po_data['po_date']), normal_style)
        ],
        [
            Paragraph('', normal_style), 
            Paragraph(ship_to_address_wrapped, normal_style), 
            Paragraph('<b>Ref:</b>', bold_style), 
            Paragraph(str(po_data['po_reference']), normal_style)
        ]
    ]
    
    # Create header table with calculated widths
    header_table = Table(header_data, colWidths=[col1_width, col2_width, col3_width, col4_width])
    header_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('BACKGROUND', (2, 0), (2, -1), colors.lightgrey),
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    story.append(header_table)
    story.append(Spacer(1, 25))
    
    # Items table with improved column widths
    items_header = [['S.No', 'Description', 'Make', 'Model', 'Unit', 'Qty', 'Rate', 'Amount']]
    
    # Calculate better column widths for items table
    sno_width = 25
    desc_width = 180
    make_width = 55
    model_width = 55
    unit_width = 30
    qty_width = 35
    rate_width = 60
    amount_width = page_width - sno_width - desc_width - make_width - model_width - unit_width - qty_width - rate_width - 10
    
    # Items data with text wrapping
    items_data = items_header.copy()
    for idx, item in enumerate(po_data['items'], 1):
        # Wrap description text
        desc_wrapped = wrap_text(item['description'], 30)
        
        items_data.append([
            Paragraph(str(idx), normal_style),
            Paragraph(desc_wrapped, normal_style),
            Paragraph(str(item['make']), normal_style),
            Paragraph(str(item['model']), normal_style),
            Paragraph(str(item['unit']), normal_style),
            Paragraph(f"{item['quantity']:.1f}", normal_style),
            Paragraph(f"₹{item['unit_price']:.2f}", normal_style),
            Paragraph(f"₹{item['total']:.2f}", normal_style)
        ])
    
    # Create items table with improved widths
    items_table = Table(items_data, colWidths=[sno_width, desc_width, make_width, model_width, unit_width, qty_width, rate_width, amount_width])
    items_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Description left-aligned
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    
    story.append(items_table)
    story.append(Spacer(1, 20))
    
    # RESTORED: Full-width totals section with Sub Total, CGST, SGST, and TOTAL
    subtotal = po_data['subtotal']
    gst_amount = po_data['gst_amount']
    grand_total = po_data['grand_total']
    
    # Create full-width totals table spanning entire page width with connected borders
    totals_data = [
        ['', '', 'Sub Total:', f"₹{subtotal:,.2f}"],
        ['', '', f"CGST ({po_data['gst_percent']/2}%):", f"₹{gst_amount/2:,.2f}"],
        ['', '', f"SGST ({po_data['gst_percent']/2}%):", f"₹{gst_amount/2:,.2f}"],
        ['', '', 'TOTAL:', f"₹{grand_total:,.2f}"]
    ]
    
    # Use same column widths as items table for perfect alignment
    totals_table = Table(totals_data, colWidths=[sno_width + desc_width + make_width + model_width, 
                                                unit_width + qty_width, 
                                                rate_width, 
                                                amount_width])
    totals_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),  # Bold for TOTAL row
        ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),  # Right align labels and amounts
        ('ALIGN', (0, 0), (1, -1), 'CENTER'),  # Center align empty columns
        ('BACKGROUND', (0, -1), (-1, -1), colors.yellow),  # Highlight total row
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),   # Outer border around entire table
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),  # Grid for all cells
        ('LINEABOVE', (0, -1), (-1, -1), 2, colors.black),  # Heavy line above total
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    
    story.append(totals_table)
    story.append(Spacer(1, 25))
    
    # Amount in Words section with connected outer margins matching items table
    amount_words_wrapped = wrap_text(po_data['grand_total_words'], 80)
    
    # Create amount words table using same column structure as items table for connected borders
    amount_words_data = [
        [Paragraph(f"<b>Amount in Words:</b> {amount_words_wrapped}", 
                  ParagraphStyle('AmountWords', parent=normal_style, fontSize=10, alignment=TA_LEFT)), 
         '', '', '']  # Span across all columns
    ]
    
    amount_words_table = Table(amount_words_data, colWidths=[sno_width, desc_width, make_width + model_width + unit_width + qty_width + rate_width, amount_width])
    amount_words_table.setStyle(TableStyle([
        ('SPAN', (0, 0), (2, 0)),  # Span amount in words across first 3 columns
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),  # Connected outer border
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),  # Internal grid
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    
    story.append(amount_words_table)
    story.append(Spacer(1, 25))
    
    # Terms and Conditions section with connected outer margins
    terms_title = Paragraph("<b>TERMS &amp; CONDITIONS:</b>", 
                           ParagraphStyle('TermsTitle', parent=bold_style, fontSize=12, alignment=TA_LEFT))
    
    # Create terms content
    terms_content = """
    • Payment: 30 days from invoice date
    • Delivery: Subject to stock availability  
    • Warranty: As per manufacturer terms
    • All disputes subject to local jurisdiction
    • Goods once sold will not be taken back
    • Our responsibility ceases once the goods leave our premises
    """
    
    terms_para = Paragraph(terms_content, 
                          ParagraphStyle('TermsContent', parent=normal_style, fontSize=9, 
                                       alignment=TA_LEFT, leftIndent=10, bulletIndent=20))
    
    # Create terms table using same column structure as items table for connected borders
    terms_data = [
        [terms_title, '', '', ''],  # Header row
        [terms_para, '', '', '']   # Content row
    ]
    
    terms_table = Table(terms_data, colWidths=[sno_width, desc_width, make_width + model_width + unit_width + qty_width + rate_width, amount_width])
    terms_table.setStyle(TableStyle([
        ('SPAN', (0, 0), (2, 0)),  # Span header across first 3 columns
        ('SPAN', (0, 1), (2, 1)),  # Span content across first 3 columns
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),  # Connected outer border
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),  # Internal grid
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),  # Header background
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    
    story.append(terms_table)
    story.append(Spacer(1, 30))
    
    # Signature section with connected outer margins matching items table structure
    signature_data = [
        [
            Paragraph('<b>Prepared By</b>', bold_style),
            Paragraph('<b>Authorized By</b>', bold_style),
            Paragraph('<b>Approved By</b>', bold_style),
            Paragraph('<b>Vendor Sign</b>', bold_style)
        ],
        ['', '', '', ''],  # Space for signatures
        ['', '', '', '']   # Space for names/dates
    ]
    
    # Use same column structure as items table for perfect border alignment
    signature_table = Table(signature_data, 
                          colWidths=[sno_width + desc_width, make_width + model_width, unit_width + qty_width, rate_width + amount_width], 
                          rowHeights=[25, 60, 25])
    signature_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
        ('VALIGN', (0, 1), (-1, -1), 'BOTTOM'),
        ('BOX', (0, 0), (-1, -1), 1.2, colors.black),  # Connected outer border
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),  # Internal grid for alignment
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    
    story.append(signature_table)
    
    # Add signature image under "Prepared By" column if provided
    if sign_file:
        try:
            sign_img = Image.open(sign_file)
            sign_img.thumbnail((200, 80))
            
            sign_buffer = BytesIO()
            sign_img.save(sign_buffer, format='PNG')
            sign_buffer.seek(0)
            
            # Create signature image with proper sizing for new column structure
            first_col_width = sno_width + desc_width  # Width of first merged column
            signature_width = min(80, first_col_width - 10)
            signature_height = 35
            signature = RLImage(sign_buffer, width=signature_width, height=signature_height)
            
            # Move back up to overlay the signature
            story.append(Spacer(1, -75))  # Move up to overlay on signature area
            
            # Create signature positioning table with same column structure
            sig_data = [[signature, '', '', '']]
            sig_table = Table(sig_data, 
                            colWidths=[sno_width + desc_width, make_width + model_width, unit_width + qty_width, rate_width + amount_width], 
                            rowHeights=[40])
            sig_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (0, 0), 'CENTER'),
                ('VALIGN', (0, 0), (0, 0), 'MIDDLE'),
            ]))
            
            story.append(sig_table)
            story.append(Spacer(1, 60))  # Add space after signature
            
        except Exception as e:
            story.append(Spacer(1, 60))  # Add space if signature fails
    else:
        story.append(Spacer(1, 60))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    return buffer
# Create tabs for different functionalities
tab1, tab2, tab3, tab4 = st.tabs(["📤 BOQ Management", "📋 View BOQ Items", "📄 Generate Purchase Order", "👥 Manage Companies"])

# TAB 1: BOQ Management (Upload and Create Projects) - UNCHANGED
with tab1:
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
                
                st.info(f"📊 Reading data from sheet: *{target_sheet}*")
            
            st.write("📊 *File columns detected:*")
            for i, col in enumerate(df.columns):
                st.write(f"  {i+1}. '{col}' (type: {type(col).__name__})")
            
            # Map actual column names to expected names - improved mapping
            column_mapping = {
                # Direct matches for your Excel file
                'BOQ Ref': 'boq_ref',
                'Description': 'description',
                'Make': 'make',
                'Model': 'model',
                'Unit': 'unit',
                'BOQ Qty.': 'boq_qty',
                'Rate': 'rate',
                'Amount': 'amount',
                'Delivered Qty-1\r\nDC/PO#': 'delivered_qty_1',
                'Delivered Qty-2': 'delivered_qty_2',
                'Delivered Qty-3': 'delivered_qty_3',
                'Delivered Qty-4': 'delivered_qty_4',
                'Delivered Qty-5': 'delivered_qty_5',
                'Delivered Qty-6': 'delivered_qty_6',
                'Delivered Qty-7': 'delivered_qty_7',
                'Delivered Qty-8': 'delivered_qty_8',
                'Delivered Qty-9': 'delivered_qty_9',
                'Delivered Qty-10': 'delivered_qty_10',
                'Total delivered Qty': 'total_delivery_qty',
                'Balance to Deliver': 'balance_to_deliver',
                # Alternative mappings
                'boq ref': 'boq_ref',
                'boq_ref': 'boq_ref',
                'description': 'description',
                'make': 'make',
                'model': 'model',
                'unit': 'unit',
                'BOQ Qty': 'boq_qty',
                'boq qty': 'boq_qty',
                'boq_qty': 'boq_qty',
                '.qty': 'boq_qty',
                ' Rate ': 'rate',
                'rate': 'rate',
                ' Amount ': 'amount',
                'amount': 'amount',
                'Delivered Qty-1': 'delivered_qty_1',
                'delivered_qty_1': 'delivered_qty_1',
                'total_delivery_qty': 'total_delivery_qty',
                'balance_to_deliver': 'balance_to_deliver'
            }
            
            # Find matching columns with exact matches first
            matched_columns = {}
            
            # Debug: Show what columns we're trying to match
            st.write("🔍 *Attempting to match columns:*")
            
            # First try exact matches
            for actual_col in df.columns:
                actual_col_str = str(actual_col).strip()
                if actual_col_str in column_mapping:
                    matched_columns[actual_col] = column_mapping[actual_col_str]
                    st.write(f"  ✅ '{actual_col}' → '{column_mapping[actual_col_str]}'")
            
            # Manual mapping for the specific columns we know exist
            manual_mapping = {
                'BOQ Ref': 'boq_ref',
                'Description': 'description', 
                'Make': 'make',
                'Model': 'model',
                'Unit': 'unit',
                'BOQ Qty.': 'boq_qty',
                'Rate': 'rate',
                'Amount': 'amount'
            }
            
            # Apply manual mapping
            for actual_col in df.columns:
                actual_col_str = str(actual_col).strip()
                if actual_col_str in manual_mapping and actual_col not in matched_columns:
                    matched_columns[actual_col] = manual_mapping[actual_col_str]
                    st.write(f"  ✅ MANUAL: '{actual_col}' → '{manual_mapping[actual_col_str]}'")
            
            # Handle delivery quantity columns
            for actual_col in df.columns:
                actual_col_str = str(actual_col).strip()
                if 'Delivered Qty-' in actual_col_str:
                    # Extract the number
                    import re
                    match = re.search(r'Delivered Qty-(\d+)', actual_col_str)
                    if match:
                        num = match.group(1)
                        target_col = f'delivered_qty_{num}'
                        if actual_col not in matched_columns:
                            matched_columns[actual_col] = target_col
                            st.write(f"  ✅ DELIVERY: '{actual_col}' → '{target_col}'")
            
            # Handle remaining columns
            remaining_mappings = {
                'Total delivered Qty': 'total_delivery_qty',
                'Balance to Deliver': 'balance_to_deliver'
            }
            
            for actual_col in df.columns:
                actual_col_str = str(actual_col).strip()
                if actual_col_str in remaining_mappings and actual_col not in matched_columns:
                    matched_columns[actual_col] = remaining_mappings[actual_col_str]
                    st.write(f"  ✅ REMAINING: '{actual_col}' → '{remaining_mappings[actual_col_str]}'")
            
            st.write("🔗 *Final column mapping:*", matched_columns)
            
            # Rename columns
            df = df.rename(columns=matched_columns)
            
            # Check if we have minimum required columns
            minimum_required = ['boq_ref', 'description', 'unit', 'boq_qty', 'rate']
            missing_cols = [col for col in minimum_required if col not in df.columns]
            
            if missing_cols:
                st.error(f"❌ Missing required columns: {missing_cols}")
                st.write("Available columns:", list(df.columns))
            else:
                # Fill missing columns with defaults
                for col in ['make', 'model']:
                    if col not in df.columns:
                        df[col] = 'N/A'
                
                # Create delivery quantity columns if they don't exist
                for i in range(1, 11):
                    col_name = f'delivered_qty_{i}'
                    if col_name not in df.columns:
                        df[col_name] = 0
                
                # Clean and convert numeric columns
                df['boq_qty'] = df['boq_qty'].apply(clean_numeric)
                df['rate'] = df['rate'].apply(clean_numeric)
                
                # Calculate amount if not present or clean existing amount
                if 'amount' not in df.columns:
                    df['amount'] = df['boq_qty'] * df['rate']
                else:
                    df['amount'] = df['amount'].apply(clean_numeric)
                
                # Clean delivery quantities
                for i in range(1, 11):
                    col_name = f'delivered_qty_{i}'
                    df[col_name] = df[col_name].apply(clean_numeric)
                
                # Calculate totals
                df['total_delivery_qty'] = df[[f'delivered_qty_{i}' for i in range(1, 11)]].sum(axis=1)
                df['balance_to_deliver'] = df['boq_qty'] - df['total_delivery_qty']
                
                # Fill any remaining NaN values
                df = df.fillna(0)
                
                # Insert project
                cursor.execute("INSERT INTO projects (name) VALUES (%s) RETURNING id", (project_name,))
                project_id = cursor.fetchone()[0]
                
                # Insert BOQ items
                success_count = 0
                error_count = 0
                
                for idx, row in df.iterrows():
                    try:
                        cursor.execute("""
                            INSERT INTO boq_items (
                                project_id, boq_ref, description, make, model, unit, boq_qty, rate, amount,
                                delivered_qty_1, delivered_qty_2, delivered_qty_3, delivered_qty_4, delivered_qty_5,
                                delivered_qty_6, delivered_qty_7, delivered_qty_8, delivered_qty_9, delivered_qty_10,
                                total_delivery_qty, balance_to_deliver
                            ) VALUES (
                                %s, %s, %s, %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                                %s, %s
                            )
                        """, (
                            project_id,
                            str(row['boq_ref']), str(row['description']), str(row['make']), str(row['model']), str(row['unit']),
                            float(row['boq_qty']), float(row['rate']), float(row['amount']),
                            float(row['delivered_qty_1']), float(row['delivered_qty_2']), float(row['delivered_qty_3']),
                            float(row['delivered_qty_4']), float(row['delivered_qty_5']), float(row['delivered_qty_6']),
                            float(row['delivered_qty_7']), float(row['delivered_qty_8']), float(row['delivered_qty_9']),
                            float(row['delivered_qty_10']), float(row['total_delivery_qty']), float(row['balance_to_deliver'])
                        ))
                        success_count += 1
                    except Exception as e:
                        error_count += 1
                        st.write(f"Error in row {idx}: {str(e)}")
                
                conn.commit()
                
                # ✅ BACKUP AFTER BOQ UPLOAD
                db_manager.backup_table('projects')
                db_manager.backup_table('boq_items')
                
                st.success(f"✅ BOQ uploaded successfully! {success_count} items inserted, {error_count} errors.")
                
                # Show preview of processed data
                st.subheader("📋 Preview of Processed Data")
                st.dataframe(df.head(10))
                
        except Exception as e:
            st.error(f"❌ Error while uploading BOQ: {str(e)}")
            st.write("Please check your file format and try again.")

# TAB 2: View BOQ Items - UNCHANGED
with tab2:
    st.subheader("📋 View BOQ Items for Existing Project")
    cursor.execute("SELECT id, name FROM projects ORDER BY id DESC")
    projects = cursor.fetchall()

    if projects:
        project_options = {name: pid for pid, name in projects}
        selected_project = st.selectbox("Select a Project to View BOQ", list(project_options.keys()))

        if selected_project:
            project_id = project_options[selected_project]
            
            col1, col2 = st.columns([3, 1])
            with col2:
                if st.button("🗑 Delete This Project"):
                    cursor.execute("DELETE FROM projects WHERE id = %s", (project_id,))
                    conn.commit()
                    
                    # Backup after project delete
                    db_manager.backup_table('projects')
                    db_manager.backup_table('boq_items')
                    
                    st.success("✅ Project and its BOQ items deleted.")
                    st.rerun()
            
            cursor.execute("SELECT * FROM boq_items WHERE project_id = %s", (project_id,))
            records = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

            boq_df = pd.DataFrame(records, columns=columns)

            if not boq_df.empty:
                st.subheader("🔍 Search in BOQ Table")
                search_term = st.text_input("Search by Description, Make, or Model")
                if search_term:
                    mask = boq_df["description"].astype(str).str.contains(search_term, case=False) | \
                           boq_df["make"].astype(str).str.contains(search_term, case=False) | \
                           boq_df["model"].astype(str).str.contains(search_term, case=False)
                    filtered_df = boq_df[mask]
                    st.dataframe(filtered_df, use_container_width=True)
                else:
                    st.dataframe(boq_df, use_container_width=True)
            else:
                st.warning("⚠ No BOQ items found for this project.")
    else:
        st.warning("⚠ No projects found. Please create a project first in the BOQ Management tab.")

# TAB 4: Manage Companies (Suppliers, Bill To, Ship To, Locations, Backup Center) - UNCHANGED
with tab4:
    st.subheader("👥 Company Management")
    
    # Create sub-tabs for different company types and backup center
    subtab1, subtab2, subtab3, subtab4, subtab5 = st.tabs(["🏢 Suppliers", "📋 Bill To Companies", "🚚 Ship To Addresses", "📍 Locations", "💾 Backup Center"])
    
    # SUPPLIERS MANAGEMENT
    with subtab1:
        st.header("🏢 Supplier Management")
        
        # Create two columns for supplier management
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.subheader("➕ Add New Supplier")
            
            with st.form("add_supplier_form"):
                new_supplier_name = st.text_input("Supplier Name*")
                new_supplier_address = st.text_area("Supplier Address")
                new_supplier_gst = st.text_input("GST Number")
                new_supplier_person = st.text_input("Contact Person")
                new_supplier_contact = st.text_input("Contact Number")
                
                submit_supplier = st.form_submit_button("💾 Add Supplier")
                
                if submit_supplier:
                    if new_supplier_name.strip():
                        try:
                            cursor.execute("""
                                INSERT INTO suppliers (name, address, gst_number, contact_person, contact_number)
                                VALUES (%s, %s, %s, %s, %s)
                            """, (
                                new_supplier_name.strip(),
                                new_supplier_address.strip(),
                                new_supplier_gst.strip(),
                                new_supplier_person.strip(),
                                new_supplier_contact.strip()
                            ))
                            conn.commit()
                            
                            # BACKUP AFTER SUPPLIER ADD
                            db_manager.backup_table('suppliers')
                            
                            st.success(f"✅ Supplier '{new_supplier_name}' added successfully!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Error adding supplier: {str(e)}")
                    else:
                        st.error("❌ Supplier name is required!")
        
        with col2:
            st.subheader("📋 Existing Suppliers")
            
            # Get all suppliers and display
            suppliers = get_all_suppliers()
            
            if suppliers:
                # Create a dataframe for better display
                suppliers_df = pd.DataFrame(suppliers, columns=[
                    'ID', 'Name', 'Address', 'GST Number', 'Contact Person', 'Contact Number'
                ])
                
                # Display suppliers with search
                search_supplier = st.text_input("🔍 Search Suppliers", key="search_supplier")
                
                if search_supplier:
                    mask = suppliers_df['Name'].str.contains(search_supplier, case=False, na=False) | \
                           suppliers_df['Address'].str.contains(search_supplier, case=False, na=False)
                    filtered_suppliers = suppliers_df[mask]
                else:
                    filtered_suppliers = suppliers_df
                
                # Show suppliers in an interactive format
                for idx, supplier in filtered_suppliers.iterrows():
                    with st.expander(f"🏢 {supplier['Name']}", expanded=False):
                        st.write(f"*Address:* {supplier['Address']}")
                        st.write(f"*GST:* {supplier['GST Number']}")
                        st.write(f"*Contact Person:* {supplier['Contact Person']}")
                        st.write(f"*Contact:* {supplier['Contact Number']}")
                        
                        # Add delete button
                        if st.button(f"🗑 Delete", key=f"delete_supplier_{supplier['ID']}"):
                            try:
                                cursor.execute("DELETE FROM suppliers WHERE id = %s", (supplier['ID'],))
                                conn.commit()
                                
                                # BACKUP AFTER SUPPLIER DELETE
                                db_manager.backup_table('suppliers')
                                
                                st.success(f"✅ Supplier '{supplier['Name']}' deleted!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error deleting supplier: {str(e)}")
            else:
                st.info("ℹ No suppliers found. Add some suppliers to get started!")
        
        # Display supplier summary
        st.subheader("📊 Supplier Summary")
        total_suppliers = len(suppliers) if suppliers else 0
        suppliers_with_gst = len([s for s in suppliers if s[3]]) if suppliers else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Suppliers", total_suppliers)
        with col2:
            st.metric("Suppliers with GST", suppliers_with_gst)
        with col3:
            st.metric("Missing GST", total_suppliers - suppliers_with_gst)
    
    # BILL TO COMPANIES MANAGEMENT
    with subtab2:
        st.header("📋 Bill To Companies Management")
        
        # Create two columns for bill to management
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.subheader("➕ Add New Bill To Company")
            
            with st.form("add_bill_to_form"):
                new_company_name = st.text_input("Company Name*")
                new_company_address = st.text_area("Company Address")
                new_company_gst = st.text_input("GST Number")
                new_company_person = st.text_input("Contact Person")
                new_company_contact = st.text_input("Contact Number")
                
                submit_bill_to = st.form_submit_button("💾 Add Bill To Company")
                
                if submit_bill_to:
                    if new_company_name.strip():
                        try:
                            cursor.execute("""
                                INSERT INTO bill_to_companies (company_name, address, gst_number, contact_person, contact_number)
                                VALUES (%s, %s, %s, %s, %s)
                            """, (
                                new_company_name.strip(),
                                new_company_address.strip(),
                                new_company_gst.strip(),
                                new_company_person.strip(),
                                new_company_contact.strip()
                            ))
                            conn.commit()
                            
                            # BACKUP AFTER BILL TO ADD
                            db_manager.backup_table('bill_to_companies')
                            
                            st.success(f"✅ Bill To company '{new_company_name}' added successfully!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Error adding Bill To company: {str(e)}")
                    else:
                        st.error("❌ Company name is required!")
        
        with col2:
            st.subheader("📋 Existing Bill To Companies")
            
            # Get all bill to companies and display
            bill_to_companies = get_all_bill_to_companies()
            
            if bill_to_companies:
                # Create a dataframe for better display
                bill_to_df = pd.DataFrame(bill_to_companies, columns=[
                    'ID', 'Company Name', 'Address', 'GST Number', 'Contact Person', 'Contact Number'
                ])
                
                # Display bill to companies with search
                search_bill_to = st.text_input("🔍 Search Bill To Companies", key="search_bill_to")
                
                if search_bill_to:
                    mask = bill_to_df['Company Name'].str.contains(search_bill_to, case=False, na=False) | \
                           bill_to_df['Address'].str.contains(search_bill_to, case=False, na=False)
                    filtered_bill_to = bill_to_df[mask]
                else:
                    filtered_bill_to = bill_to_df
                
                # Show bill to companies in an interactive format
                for idx, company in filtered_bill_to.iterrows():
                    with st.expander(f"🏢 {company['Company Name']}", expanded=False):
                        st.write(f"*Address:* {company['Address']}")
                        st.write(f"*GST:* {company['GST Number']}")
                        st.write(f"*Contact Person:* {company['Contact Person']}")
                        st.write(f"*Contact:* {company['Contact Number']}")
                        
                        # Add delete button
                        if st.button(f"🗑 Delete", key=f"delete_bill_to_{company['ID']}"):
                            try:
                                cursor.execute("DELETE FROM bill_to_companies WHERE id = %s", (company['ID'],))
                                conn.commit()
                                
                                # BACKUP AFTER BILL TO DELETE
                                db_manager.backup_table('bill_to_companies')
                                
                                st.success(f"✅ Bill To company '{company['Company Name']}' deleted!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error deleting Bill To company: {str(e)}")
            else:
                st.info("ℹ No Bill To companies found. Add some companies to get started!")
        
        # Display bill to summary
        st.subheader("📊 Bill To Companies Summary")
        total_bill_to = len(bill_to_companies) if bill_to_companies else 0
        bill_to_with_gst = len([c for c in bill_to_companies if c[3]]) if bill_to_companies else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Bill To Companies", total_bill_to)
        with col2:
            st.metric("Companies with GST", bill_to_with_gst)
        with col3:
            st.metric("Missing GST", total_bill_to - bill_to_with_gst)
    
    # SHIP TO ADDRESSES MANAGEMENT
    with subtab3:
        st.header("🚚 Ship To Addresses Management")
        
        # Create two columns for ship to management
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.subheader("➕ Add New Ship To Address")
            
            with st.form("add_ship_to_form"):
                new_ship_name = st.text_input("Ship To Name*")
                new_ship_address = st.text_area("Ship To Address")
                new_ship_gst = st.text_input("GST Number")
                new_ship_person = st.text_input("Contact Person")
                new_ship_contact = st.text_input("Contact Number")
                
                submit_ship_to = st.form_submit_button("💾 Add Ship To Address")
                
                if submit_ship_to:
                    if new_ship_name.strip():
                        try:
                            cursor.execute("""
                                INSERT INTO ship_to_addresses (name, address, gst_number, contact_person, contact_number)
                                VALUES (%s, %s, %s, %s, %s)
                            """, (
                                new_ship_name.strip(),
                                new_ship_address.strip(),
                                new_ship_gst.strip(),
                                new_ship_person.strip(),
                                new_ship_contact.strip()
                            ))
                            conn.commit()
                            
                            # BACKUP AFTER SHIP TO ADD
                            db_manager.backup_table('ship_to_addresses')
                            
                            st.success(f"✅ Ship To address '{new_ship_name}' added successfully!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Error adding Ship To address: {str(e)}")
                    else:
                        st.error("❌ Ship To name is required!")
        
        with col2:
            st.subheader("📋 Existing Ship To Addresses")
            
            # Get all ship to addresses and display
            ship_to_addresses = get_all_ship_to_addresses()
            
            if ship_to_addresses:
                # Create a dataframe for better display
                ship_to_df = pd.DataFrame(ship_to_addresses, columns=[
                    'ID', 'Name', 'Address', 'GST Number', 'Contact Person', 'Contact Number'
                ])
                
                # Display ship to addresses with search
                search_ship_to = st.text_input("🔍 Search Ship To Addresses", key="search_ship_to")
                
                if search_ship_to:
                    mask = ship_to_df['Name'].str.contains(search_ship_to, case=False, na=False) | \
                           ship_to_df['Address'].str.contains(search_ship_to, case=False, na=False)
                    filtered_ship_to = ship_to_df[mask]
                else:
                    filtered_ship_to = ship_to_df
                
                # Show ship to addresses in an interactive format
                for idx, address in filtered_ship_to.iterrows():
                    with st.expander(f"🚚 {address['Name']}", expanded=False):
                        st.write(f"*Address:* {address['Address']}")
                        st.write(f"*GST:* {address['GST Number']}")
                        st.write(f"*Contact Person:* {address['Contact Person']}")
                        st.write(f"*Contact:* {address['Contact Number']}")
                        
                        # Add delete button
                        if st.button(f"🗑 Delete", key=f"delete_ship_to_{address['ID']}"):
                            try:
                                cursor.execute("DELETE FROM ship_to_addresses WHERE id = %s", (address['ID'],))
                                conn.commit()
                                
                                # BACKUP AFTER SHIP TO DELETE
                                db_manager.backup_table('ship_to_addresses')
                                
                                st.success(f"✅ Ship To address '{address['Name']}' deleted!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error deleting Ship To address: {str(e)}")
            else:
                st.info("ℹ No Ship To addresses found. Add some addresses to get started!")
        
        # Display ship to summary
        st.subheader("📊 Ship To Addresses Summary")
        total_ship_to = len(ship_to_addresses) if ship_to_addresses else 0
        ship_to_with_gst = len([a for a in ship_to_addresses if a[3]]) if ship_to_addresses else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Ship To Addresses", total_ship_to)
        with col2:
            st.metric("Addresses with GST", ship_to_with_gst)
        with col3:
            st.metric("Missing GST", total_ship_to - ship_to_with_gst)
    
    # LOCATIONS MANAGEMENT
    with subtab4:
        st.header("📍 Location Management")
        
        # Create two columns for location management
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.subheader("➕ Add New Location")
            
            with st.form("add_location_form"):
                new_location_code = st.text_input("Location Code* (e.g., MH, KL, TN)", max_chars=10).upper()
                new_location_name = st.text_input("Location Name* (e.g., Maharashtra, Kerala)")
                
                submit_location = st.form_submit_button("💾 Add Location")
                
                if submit_location:
                    if new_location_code.strip() and new_location_name.strip():
                        try:
                            # Insert into locations table
                            cursor.execute("""
                                INSERT INTO locations (location_code, location_name)
                                VALUES (%s, %s)
                            """, (new_location_code.strip(), new_location_name.strip()))
                            
                            # Initialize counter for new location
                            cursor.execute("""
                                INSERT INTO po_counters (location_code, last_serial_number)
                                VALUES (%s, %s)
                            """, (new_location_code.strip(), 0))
                            
                            conn.commit()
                            
                            # BACKUP AFTER LOCATION ADD
                            db_manager.backup_table('locations')
                            db_manager.backup_table('po_counters')
                            
                            st.success(f"✅ Location '{new_location_code} - {new_location_name}' added successfully!")
                            st.rerun()
                        except Exception as e:
                            if "duplicate key value" in str(e).lower():
                                st.error(f"❌ Location code '{new_location_code}' already exists!")
                            else:
                                st.error(f"❌ Error adding location: {str(e)}")
                    else:
                        st.error("❌ Both location code and name are required!")
        
        with col2:
            st.subheader("📋 Existing Locations")
            
            # Get all locations and display
            locations = get_all_locations()
            
            if locations:
                # Create a dataframe for better display
                locations_df = pd.DataFrame(locations, columns=['Code', 'Name'])
                
                # Get PO counter info for each location
                location_counters = {}
                for loc_code, loc_name in locations:
                    cursor.execute("SELECT last_serial_number FROM po_counters WHERE location_code = %s", (loc_code,))
                    result = cursor.fetchone()
                    location_counters[loc_code] = result[0] if result else 0
                
                # Display locations with PO counts
                st.subheader("📊 Location Statistics")
                current_fy = get_current_financial_year()
                
                for loc_code, loc_name in locations:
                    with st.expander(f"📍 {loc_name} ({loc_code})", expanded=False):
                        counter = location_counters[loc_code]
                        st.write(f"**Location Code:** {loc_code}")
                        st.write(f"**Location Name:** {loc_name}")
                        st.write(f"**Total POs Generated:** {counter}")
                        st.write(f"**Next PO Number:** ZTPL-{loc_code}/{current_fy}-{counter+1:03d}")
                        
                        # Add delete button (with warning)
                        st.warning("⚠️ Deleting a location will affect PO number generation!")
                        if st.button(f"🗑️ Delete Location", key=f"delete_location_{loc_code}"):
                            try:
                                # Delete from both tables
                                cursor.execute("DELETE FROM po_counters WHERE location_code = %s", (loc_code,))
                                cursor.execute("DELETE FROM locations WHERE location_code = %s", (loc_code,))
                                conn.commit()
                                
                                # BACKUP AFTER LOCATION DELETE
                                db_manager.backup_table('locations')
                                db_manager.backup_table('po_counters')
                                
                                st.success(f"✅ Location '{loc_code} - {loc_name}' deleted!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error deleting location: {str(e)}")
            else:
                st.info("ℹ️ No locations found. Add some locations to get started!")
        
        # Display location summary
        st.subheader("📊 Location Summary")
        total_locations = len(locations) if locations else 0
        total_pos_generated = sum(location_counters.values()) if locations else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Locations", total_locations)
        with col2:
            st.metric("Total POs Generated", total_pos_generated)
        with col3:
            current_fy = get_current_financial_year()
            st.metric("Current Financial Year", current_fy)
    
    # BACKUP CENTER
    with subtab5:
        st.header("💾 Backup Center")
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.subheader("🎯 Manual Backup Operations")
            
            if st.button("📦 Backup All Tables", use_container_width=True):
                with st.spinner("Creating complete backup..."):
                    backup_now()
                st.success("✅ Complete backup finished!")
            
            st.subheader("📋 Individual Table Backups")
            
            backup_buttons = [
                ("🏗 Projects", "projects"),
                ("📋 BOQ Items", "boq_items"),
                ("🏢 Suppliers", "suppliers"),
                ("📄 Bill To Companies", "bill_to_companies"),
                ("🚚 Ship To Addresses", "ship_to_addresses"),
                ("📍 Locations", "locations"),
                ("🔢 PO Counters", "po_counters")
            ]
            
            for label, table in backup_buttons:
                if st.button(f"Backup {label}", key=f"backup_{table}"):
                    with st.spinner(f"Backing up {table}..."):
                        db_manager.backup_table(table)
                    st.success(f"✅ {label} backed up!")
        
        with col2:
            st.subheader("📊 Backup Status")
            
            status = get_backup_status()
            
            # Status metrics
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Desktop Files", status['desktop_files'])
            with col2:
                st.metric("Server Files", status['server_files'])
            
            # Server connectivity
            if "✅" in status['server_status']:
                st.success(f"Server Status: {status['server_status']}")
            else:
                st.error(f"Server Status: {status['server_status']}")
            
            st.info(f"Last Check: {status['last_backup']}")
            
            # Test connections
            st.subheader("🔧 Connection Tests")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Test Server Connection"):
                    if test_server_connection():
                        st.success("✅ Server connection successful!")
                    else:
                        st.error("❌ Server connection failed!")
            
            with col2:
                if st.button("Test Database Connection"):
                    try:
                        test_conn = get_connection()
                        test_conn.close()
                        st.success("✅ Database connection successful!")
                    except Exception as e:
                        st.error(f"❌ Database connection failed: {e}")
            
            # Backup paths info
            st.subheader("📁 Backup Locations")
            st.info(f"*Desktop:* {db_manager.desktop_path}")
            st.info(f"*Server:* {db_manager.server_path}")

# TAB 3: Generate Purchase Order - MODIFIED FOR PDF OUTPUT
with tab3:
    st.subheader("📄 Generate Purchase Order")
    
    # Get projects for PO generation
    cursor.execute("SELECT id, name FROM projects ORDER BY id DESC")
    projects = cursor.fetchall()
    
    if projects:
        project_options = {name: pid for pid, name in projects}
        
        # Create two columns for PO configuration
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.header("📌 PO Configuration")
            po_project = st.selectbox("Select Project for PO", list(project_options.keys()), key="po_project")
            po_project_id = project_options[po_project]
            
            # Location selection for PO number generation
            st.subheader("📍 Location & PO Details")
            locations = get_all_locations()
            location_options = {f"{loc[1]} ({loc[0]})": loc[0] for loc in locations}
            
            selected_location_display = st.selectbox("🔽 Select Location for PO", list(location_options.keys()))
            selected_location_code = location_options[selected_location_display]
            
            # Auto-generate PO number
            if st.button("🔄 Generate New PO Number"):
                auto_po_number = generate_po_number(selected_location_code)
                st.session_state['generated_po_number'] = auto_po_number
                st.success(f"✅ Generated PO Number: *{auto_po_number}*")
            
            # Display current/generated PO number
            if 'generated_po_number' in st.session_state:
                current_po = st.session_state['generated_po_number']
            else:
                # Show preview of what the next PO number would be
                preview_fy = get_current_financial_year()
                cursor.execute("SELECT last_serial_number FROM po_counters WHERE location_code = %s", (selected_location_code,))
                result = cursor.fetchone()
                next_serial = (result[0] + 1) if result else 1
                current_po = f"ZTPL-{selected_location_code}/{preview_fy}-{next_serial:03d}"
                st.info(f"📋 Next PO Number will be: *{current_po}*")
            
            # PO Details
            po_number = st.text_input("PO Number", value=current_po)
            po_date = st.date_input("PO Date", datetime.date.today())
            
            # Auto-generate Reference based on location and project
            auto_reference = f"Ref#{selected_location_code}-PROJ-{po_project_id:02d}"
            po_reference = st.text_input("Reference", value=auto_reference)
            st.info(f"🔗 Reference auto-generated based on location: *{selected_location_code}*")
            
            # Display current financial year info
            current_fy = get_current_financial_year()
            st.info(f"📅 Current Financial Year: *{current_fy}* (Indian FY: April-March)")
            
            # Delivery slot selection
            selected_slot = st.selectbox("Select Delivery Slot", [f"delivered_qty_{i}" for i in range(1, 11)])
            
        with col2:
            st.header("📌 Company Details")
            
            # Supplier Details with Auto-fill
            st.subheader("🏢 Supplier Details")
            suppliers = get_all_suppliers()
            supplier_names = ["-- Select Supplier --"] + [supplier[1] for supplier in suppliers]
            
            selected_supplier_name = st.selectbox("🔽 Select Supplier", supplier_names)
            
            # Initialize supplier details
            supplier_name = ""
            supplier_address = ""
            supplier_gst = ""
            supplier_contact = ""
            supplier_person = ""
            
            # Auto-fill supplier details if selected
            if selected_supplier_name != "-- Select Supplier --":
                selected_supplier = next((s for s in suppliers if s[1] == selected_supplier_name), None)
                if selected_supplier:
                    supplier_name = selected_supplier[1]
                    supplier_address = selected_supplier[2] or ""
                    supplier_gst = selected_supplier[3] or ""
                    supplier_person = selected_supplier[4] or ""
                    supplier_contact = selected_supplier[5] or ""
                    
                    st.success(f"✅ Auto-filled details for: *{supplier_name}*")
            
            # Editable supplier fields (auto-filled or manual entry)
            supplier_name = st.text_input("Supplier Name", value=supplier_name, key="supplier_name_input")
            supplier_address = st.text_area("Supplier Address", value=supplier_address, key="supplier_address_input")
            supplier_gst = st.text_input("Supplier GST No.", value=supplier_gst, key="supplier_gst_input")
            supplier_contact = st.text_input("Supplier Contact No.", value=supplier_contact, key="supplier_contact_input")
            supplier_person = st.text_input("Contact Person", value=supplier_person, key="supplier_person_input")
            
            # Bill To Details with Auto-fill - NO DEFAULT VALUES
            st.subheader("📋 Bill To Details")
            bill_to_companies = get_all_bill_to_companies()
            bill_to_names = ["-- Select Bill To Company --"] + [company[1] for company in bill_to_companies]
            
            selected_bill_to_name = st.selectbox("🔽 Select Bill To Company", bill_to_names)
            
            # Initialize bill to details - NO DEFAULTS
            bill_to_company = ""
            bill_to_address = ""
            bill_to_gst = ""
            
            # Auto-fill bill to details if selected
            if selected_bill_to_name != "-- Select Bill To Company --":
                selected_bill_to = next((c for c in bill_to_companies if c[1] == selected_bill_to_name), None)
                if selected_bill_to:
                    bill_to_company = selected_bill_to[1]
                    bill_to_address = selected_bill_to[2] or ""
                    bill_to_gst = selected_bill_to[3] or ""
                    
                    st.success(f"✅ Auto-filled Bill To details for: *{bill_to_company}*")
            
            # Editable bill to fields (auto-filled or manual entry) - START EMPTY
            bill_to_company = st.text_input("Bill To: Company Name", value=bill_to_company, key="bill_to_company_input")
            bill_to_address = st.text_area("Bill To: Address", value=bill_to_address, key="bill_to_address_input")
            bill_to_gst = st.text_input("Bill To: GST No.", value=bill_to_gst, key="bill_to_gst_input")
            
            # Ship To Details with Auto-fill - NO DEFAULT VALUES
            st.subheader("🚚 Ship To Details")
            ship_to_addresses = get_all_ship_to_addresses()
            ship_to_names = ["-- Select Ship To Address --"] + [address[1] for address in ship_to_addresses]
            
            selected_ship_to_name = st.selectbox("🔽 Select Ship To Address", ship_to_names)
            
            # Initialize ship to details - NO DEFAULTS
            ship_to_name = ""
            ship_to_address = ""
            ship_to_gst = ""
            ship_to_contact = ""
            
            # Auto-fill ship to details if selected
            if selected_ship_to_name != "-- Select Ship To Address --":
                selected_ship_to = next((a for a in ship_to_addresses if a[1] == selected_ship_to_name), None)
                if selected_ship_to:
                    ship_to_name = selected_ship_to[1]
                    ship_to_address = selected_ship_to[2] or ""
                    ship_to_gst = selected_ship_to[3] or ""
                    ship_to_contact = selected_ship_to[5] or ""
                    
                    st.success(f"✅ Auto-filled Ship To details for: *{ship_to_name}*")
            
            # Editable ship to fields (auto-filled or manual entry) - START EMPTY
            ship_to_name = st.text_input("Ship To: Name", value=ship_to_name, key="ship_to_name_input")
            ship_to_address = st.text_area("Ship To: Address", value=ship_to_address, key="ship_to_address_input")
            ship_to_gst = st.text_input("Ship To: GST No.", value=ship_to_gst, key="ship_to_gst_input")
            ship_to_contact = st.text_input("Ship To: Contact No.", value=ship_to_contact, key="ship_to_contact_input")
        
        # Logo and signature uploads
        st.subheader("📎 Upload Files")
        col3, col4 = st.columns(2)
        with col3:
            logo_file = st.file_uploader("Upload Company Logo", type=["png", "jpg", "jpeg"])
        with col4:
            sign_file = st.file_uploader("Upload Prepared By Signature", type=["png", "jpg", "jpeg"])
        
        # Get BOQ items for selected project
        cursor.execute("SELECT boq_ref, description, make, model, unit, CAST(rate as FLOAT) as rate, CAST(balance_to_deliver as FLOAT) as balance_to_deliver FROM boq_items WHERE project_id = %s", (po_project_id,))
        po_items = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
        
        if po_items:
            po_df = pd.DataFrame(po_items, columns=columns)
            po_df["Quantity"] = 0.0
            # Convert rate to float to avoid Decimal issues
            po_df["Unit Price"] = po_df["rate"].astype(float)  # Pre-fill with BOQ rate
            po_df["Delivery Slot"] = selected_slot
            
            st.subheader("📝 Edit Purchase Order Items")
            updated_df = st.data_editor(po_df, use_container_width=True, num_rows="dynamic", key="po_editor")
            # Ensure both columns are float before multiplication
            updated_df["Quantity"] = pd.to_numeric(updated_df["Quantity"], errors='coerce').fillna(0.0)
            updated_df["Unit Price"] = pd.to_numeric(updated_df["Unit Price"], errors='coerce').fillna(0.0)
            updated_df["Total"] = updated_df["Quantity"] * updated_df["Unit Price"]
            
            # Calculate totals
            subtotal = updated_df["Total"].sum()
            gst_percent = st.number_input("Enter GST %", min_value=0.0, value=18.0)
            gst_amount = (subtotal * gst_percent) / 100
            grand_total = subtotal + gst_amount
            
            # Handle num2words for large numbers
            try:
                grand_total_words = f"{num2words(int(grand_total), lang='en_IN').title()} Rupees Only"
            except:
                grand_total_words = f"{num2words(int(grand_total)).title()} Rupees Only"
            
            # Display totals
            st.markdown(f"*Subtotal:* ₹ {subtotal:,.2f}")
            st.markdown(f"*GST ({gst_percent}%):* ₹ {gst_amount:,.2f}")
            st.markdown(f"*Grand Total:* ₹ {grand_total:,.2f}")
            st.markdown(f"*In Words:* {grand_total_words}")
            
            # Terms and Conditions
            st.subheader("📄 Terms & Conditions")
            terms = st.text_area("Enter Terms & Conditions", height=150, value="""1. Payment due within 30 days.
2. Items are covered under manufacturer warranty.
3. Delivery subject to stock availability.
4. All disputes subject to Chennai jurisdiction.""")
            
            # Generate PO Button - MODIFIED FOR PDF
            if st.button("💾 Generate Purchase Order PDF"):
                # Validation for supplier details
                if not supplier_name.strip():
                    st.error("❌ Please select a supplier or enter supplier name manually!")
                elif not supplier_address.strip():
                    st.error("❌ Supplier address is required!")
                # Validation for Bill To details
                elif not bill_to_company.strip():
                    st.error("❌ Please select a Bill To company or enter company name manually!")
                elif not bill_to_address.strip():
                    st.error("❌ Bill To address is required!")
                # Validation for Ship To details
                elif not ship_to_name.strip():
                    st.error("❌ Please select a Ship To address or enter ship to name manually!")
                elif not ship_to_address.strip():
                    st.error("❌ Ship To address is required!")
                else:
                    # Validation for BOQ items
                    validation_failed = False
                    error_rows = []
                    
                    for _, row in updated_df.iterrows():
                        boq_ref = row["boq_ref"]
                        quantity = float(row["Quantity"])
                        unit_price = float(row["Unit Price"])
                        # Convert Decimal to float if needed
                        balance = float(row["balance_to_deliver"]) if hasattr(row["balance_to_deliver"], 'quantize') else float(row["balance_to_deliver"])
                        rate = float(row["rate"]) if hasattr(row["rate"], 'quantize') else float(row["rate"])
                        
                        if quantity > 0:
                            if quantity > balance:
                                validation_failed = True
                                error_rows.append(f"{boq_ref} (Balance: {balance}, Tried: {quantity})")
                            elif unit_price > rate * 1.10:
                                validation_failed = True
                                error_rows.append(f"{boq_ref} (Allowed Rate: ₹{rate * 1.10:.2f}, Entered: ₹{unit_price:.2f})")
                    
                    if validation_failed:
                        st.error("❌ Cannot proceed. Issues in the following items:\n" + "\n".join(error_rows))
                    else:
                        # Update database with delivered quantities
                        for _, row in updated_df.iterrows():
                            if float(row["Quantity"]) > 0:
                                boq_ref = row["boq_ref"]
                                quantity = float(row["Quantity"])
                                
                                cursor.execute(f"""
                                    SELECT id, boq_qty, total_delivery_qty, balance_to_deliver,
                                        delivered_qty_1, delivered_qty_2, delivered_qty_3, delivered_qty_4, delivered_qty_5,
                                        delivered_qty_6, delivered_qty_7, delivered_qty_8, delivered_qty_9, delivered_qty_10
                                    FROM boq_items
                                    WHERE project_id = %s AND boq_ref = %s
                                """, (po_project_id, boq_ref))
                                result = cursor.fetchone()
                                
                                if result:
                                    item_id = result[0]
                                    boq_qty = result[1]
                                    delivered_list = list(result[4:])
                                    slot_index = int(selected_slot.split("_")[-1]) - 1
                                    
                                    delivered_list[slot_index] += Decimal(str(quantity))
                                    total_delivered = sum(delivered_list)
                                    new_balance = boq_qty - total_delivered
                                    
                                    cursor.execute(f"""
                                        UPDATE boq_items SET
                                            delivered_qty_1 = %s, delivered_qty_2 = %s, delivered_qty_3 = %s,
                                            delivered_qty_4 = %s, delivered_qty_5 = %s, delivered_qty_6 = %s,
                                            delivered_qty_7 = %s, delivered_qty_8 = %s, delivered_qty_9 = %s,
                                            delivered_qty_10 = %s, total_delivery_qty = %s, balance_to_deliver = %s
                                        WHERE id = %s
                                    """, (*delivered_list, total_delivered, new_balance, item_id))
                        
                        conn.commit()
                        
                        # Backup after PO generation
                        db_manager.backup_table('boq_items')
                        
                        # Create PO summary for Excel backup (keeping this for backup purposes)
                        po_summary = [{
                            'PO_Number': po_number,
                            'Date': str(po_date),
                            'Project': po_project,
                            'Supplier': supplier_name,
                            'Bill_To': bill_to_company,
                            'Ship_To': ship_to_name,
                            'Subtotal': subtotal,
                            'GST_Percent': gst_percent,
                            'GST_Amount': gst_amount,
                            'Grand_Total': grand_total,
                            'Items_Count': len(updated_df[updated_df["Quantity"] > 0]),
                            'Created_At': datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        }]
                        
                        db_manager.save_to_excel('purchase_orders', po_summary)
                        
                        # GENERATE PDF USING REPORTLAB
                        try:
                            with st.spinner("🔄 Generating PDF..."):
                                # Prepare items data for PDF
                                filtered_items = updated_df[updated_df["Quantity"] > 0]
                                items_for_pdf = []
                                
                                for _, item in filtered_items.iterrows():
                                    items_for_pdf.append({
                                        'description': item["description"],
                                        'make': item["make"],
                                        'model': item["model"],
                                        'unit': item["unit"],
                                        'quantity': float(item["Quantity"]),
                                        'unit_price': float(item["Unit Price"]),
                                        'total': float(item["Total"])
                                    })
                                
                                # Prepare PO data for PDF generation
                                po_data = {
                                    'po_number': po_number,
                                    'po_date': po_date.strftime("%d/%m/%Y"),
                                    'po_reference': po_reference,
                                    'supplier_name': supplier_name,
                                    'supplier_address': supplier_address,
                                    'supplier_gst': supplier_gst,
                                    'supplier_person': supplier_person,
                                    'supplier_contact': supplier_contact,
                                    'bill_to_company': bill_to_company,
                                    'bill_to_address': bill_to_address,
                                    'bill_to_gst': bill_to_gst,
                                    'ship_to_name': ship_to_name,
                                    'ship_to_address': ship_to_address,
                                    'ship_to_gst': ship_to_gst,
                                    'ship_to_contact': ship_to_contact,
                                    'items': items_for_pdf,
                                    'subtotal': subtotal,
                                    'gst_percent': gst_percent,
                                    'gst_amount': gst_amount,
                                    'grand_total': grand_total,
                                    'grand_total_words': grand_total_words
                                }
                                
                                # Generate PDF
                                pdf_buffer = create_po_pdf(po_data, logo_file, sign_file)
                                
                                st.success("✅ Purchase Order PDF generated and backed up successfully!")
                                
                                # Provide download button
                                st.download_button(
                                    "📥 Download Purchase Order PDF",
                                    data=pdf_buffer.getvalue(),
                                    file_name=f"Purchase_Order_{po_number.replace('/', '_')}.pdf",
                                    mime="application/pdf"
                                )
                                
                        except Exception as e:
                            st.error(f"❌ Error generating PDF: {str(e)}")
                            st.write("Please check your data and try again.")
        else:
            st.warning("⚠ No BOQ items found for this project.")
    else:
        st.warning("⚠ No projects found. Please create a project first in the BOQ Management tab.")

# Close DB connection
cursor.close()
conn.close()