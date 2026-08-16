from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    send_file,
    flash
)

import sqlite3
import os
import urllib.parse

from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak
)


# ============================================================
# APP CONFIGURATION
# ============================================================

app = Flask(__name__)

app.secret_key = "autofab-work-secret-key"

DATABASE = "autofab.db"

PDF_FOLDER = "generated_pdfs"

os.makedirs(PDF_FOLDER, exist_ok=True)


# ============================================================
# DATABASE
# ============================================================

def get_db_connection():

    conn = sqlite3.connect(DATABASE)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db():

    conn = get_db_connection()

    # --------------------------------------------------------
    # JOB CARDS
    # --------------------------------------------------------

    conn.execute("""
        CREATE TABLE IF NOT EXISTS job_cards (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            job_no TEXT UNIQUE NOT NULL,

            job_date TEXT NOT NULL,

            customer_name TEXT NOT NULL,

            address TEXT,

            mobile_number TEXT NOT NULL,

            alternate_number TEXT,

            vehicle_number TEXT NOT NULL,

            kms TEXT,

            make_model TEXT,

            chassis_no TEXT,

            engine_no TEXT,

            insurance TEXT,

            service_type TEXT,

            customer_voice TEXT,

            mechanic_name TEXT,

            delivery_date TEXT,

            delivery_time TEXT,

            last_service_date TEXT,

            next_service_date TEXT,

            oil_charges REAL DEFAULT 0,

            labour_charges REAL DEFAULT 0,

            grand_total REAL DEFAULT 0,

            created_at TEXT DEFAULT CURRENT_TIMESTAMP

        )
    """)

    # --------------------------------------------------------
    # CHECKPOINTS
    # --------------------------------------------------------

    conn.execute("""
        CREATE TABLE IF NOT EXISTS job_card_checkpoints (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            job_card_id INTEGER NOT NULL,

            checkpoint_name TEXT NOT NULL,

            checked INTEGER DEFAULT 0,

            customer_voice TEXT,

            labour TEXT,

            FOREIGN KEY(job_card_id)
                REFERENCES job_cards(id)
                ON DELETE CASCADE

        )
    """)

    # --------------------------------------------------------
    # PARTS
    # --------------------------------------------------------

    conn.execute("""
        CREATE TABLE IF NOT EXISTS job_card_parts (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            job_card_id INTEGER NOT NULL,

            part_name TEXT NOT NULL,

            part_number TEXT,

            unit_price REAL DEFAULT 0,

            quantity INTEGER DEFAULT 1,

            total REAL DEFAULT 0,

            FOREIGN KEY(job_card_id)
                REFERENCES job_cards(id)
                ON DELETE CASCADE

        )
    """)

    conn.commit()

    conn.close()


# ============================================================
# GENERATE JOB NUMBER
# ============================================================

def generate_job_number():

    conn = get_db_connection()

    row = conn.execute("""
        SELECT id
        FROM job_cards
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    conn.close()

    if row is None:

        next_number = 1

    else:

        next_number = row["id"] + 1

    return f"AF-{datetime.now().year}-{next_number:05d}"


# ============================================================
# HOME / DASHBOARD
# ============================================================

@app.route("/")
def index():

    search = request.args.get("search", "").strip()

    conn = get_db_connection()

    if search:

        jobs = conn.execute("""
            SELECT *
            FROM job_cards
            WHERE
                vehicle_number LIKE ?
                OR customer_name LIKE ?
                OR mobile_number LIKE ?
                OR job_no LIKE ?
            ORDER BY id DESC
        """, (
            f"%{search}%",
            f"%{search}%",
            f"%{search}%",
            f"%{search}%"
        )).fetchall()

    else:

        jobs = conn.execute("""
            SELECT *
            FROM job_cards
            ORDER BY id DESC
            LIMIT 50
        """).fetchall()

    conn.close()

    return render_template(
        "index.html",
        jobs=jobs,
        search=search
    )


# ============================================================
# NEW JOB CARD
# ============================================================

@app.route("/job-card/new")
def new_job_card():

    job_no = generate_job_number()

    today = datetime.now().strftime("%Y-%m-%d")

    next_date = (
        datetime.now() + timedelta(days=90)
    ).strftime("%Y-%m-%d")

    return render_template(
        "job_card.html",
        job_no=job_no,
        today=today,
        next_date=next_date
    )


# ============================================================
# SAVE JOB CARD
# ============================================================

@app.route("/job-card/save", methods=["POST"])
def save_job_card():

    form = request.form

    job_no = form.get("job_no")
    job_date = form.get("job_date")

    customer_name = form.get("customer_name", "").strip()
    address = form.get("address", "").strip()

    mobile_number = form.get("mobile_number", "").strip()
    alternate_number = form.get("alternate_number", "").strip()

    vehicle_number = form.get(
        "vehicle_number",
        ""
    ).strip().upper()

    kms = form.get("kms", "").strip()

    make_model = form.get(
        "make_model",
        ""
    ).strip()

    chassis_no = form.get(
        "chassis_no",
        ""
    ).strip()

    engine_no = form.get(
        "engine_no",
        ""
    ).strip()

    insurance = form.get("insurance", "")

    service_type = form.get(
        "service_type",
        ""
    )

    customer_voice = form.get(
        "customer_voice",
        ""
    ).strip()

    mechanic_name = form.get(
        "mechanic_name",
        ""
    ).strip()

    delivery_date = form.get(
        "delivery_date",
        ""
    )

    delivery_time = form.get(
        "delivery_time",
        ""
    )

    last_service_date = form.get(
        "last_service_date",
        ""
    )

    # --------------------------------------------------------
    # AUTOMATIC 90 DAYS
    # --------------------------------------------------------

    next_service_date = ""

    if last_service_date:

        try:

            last_date = datetime.strptime(
                last_service_date,
                "%Y-%m-%d"
            )

            next_service_date = (
                last_date + timedelta(days=90)
            ).strftime("%Y-%m-%d")

        except ValueError:

            next_service_date = ""

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    if not customer_name:

        flash(
            "Customer name is required.",
            "error"
        )

        return redirect(
            url_for("new_job_card")
        )

    if not mobile_number:

        flash(
            "Mobile number is required.",
            "error"
        )

        return redirect(
            url_for("new_job_card")
        )

    if not vehicle_number:

        flash(
            "Vehicle number is required.",
            "error"
        )

        return redirect(
            url_for("new_job_card")
        )

    # --------------------------------------------------------
    # PARTS
    # --------------------------------------------------------

    part_names = form.getlist("part_name[]")
    part_numbers = form.getlist("part_number[]")
    unit_prices = form.getlist("unit_price[]")
    quantities = form.getlist("quantity[]")

    parts = []

    parts_total = 0

    for i in range(len(part_names)):

        name = part_names[i].strip()

        if not name:
            continue

        try:

            unit_price = float(
                unit_prices[i] or 0
            )

        except (ValueError, IndexError):

            unit_price = 0

        try:

            quantity = int(
                quantities[i] or 1
            )

        except (ValueError, IndexError):

            quantity = 1

        try:

            part_number = part_numbers[i].strip()

        except IndexError:

            part_number = ""

        total = unit_price * quantity

        parts_total += total

        parts.append({
            "name": name,
            "number": part_number,
            "unit_price": unit_price,
            "quantity": quantity,
            "total": total
        })

    # --------------------------------------------------------
    # CHARGES
    # --------------------------------------------------------

    try:

        oil_charges = float(
            form.get("oil_charges") or 0
        )

    except ValueError:

        oil_charges = 0

    try:

        labour_charges = float(
            form.get("labour_charges") or 0
        )

    except ValueError:

        labour_charges = 0

    grand_total = (
        parts_total
        + oil_charges
        + labour_charges
    )

    # --------------------------------------------------------
    # SAVE DATABASE
    # --------------------------------------------------------

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            INSERT INTO job_cards (

                job_no,
                job_date,

                customer_name,
                address,

                mobile_number,
                alternate_number,

                vehicle_number,

                kms,
                make_model,

                chassis_no,
                engine_no,

                insurance,

                service_type,

                customer_voice,

                mechanic_name,

                delivery_date,
                delivery_time,

                last_service_date,
                next_service_date,

                oil_charges,
                labour_charges,

                grand_total

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            job_no,
            job_date,

            customer_name,
            address,

            mobile_number,
            alternate_number,

            vehicle_number,

            kms,
            make_model,

            chassis_no,
            engine_no,

            insurance,

            service_type,

            customer_voice,

            mechanic_name,

            delivery_date,
            delivery_time,

            last_service_date,
            next_service_date,

            oil_charges,
            labour_charges,

            grand_total
        ))

        job_id = cursor.lastrowid

        # ----------------------------------------------------
        # SAVE PARTS
        # ----------------------------------------------------

        for part in parts:

            conn.execute("""
                INSERT INTO job_card_parts (

                    job_card_id,
                    part_name,
                    part_number,
                    unit_price,
                    quantity,
                    total

                )

                VALUES (?, ?, ?, ?, ?, ?)

            """, (

                job_id,
                part["name"],
                part["number"],
                part["unit_price"],
                part["quantity"],
                part["total"]

            ))

        # ----------------------------------------------------
        # SAVE CHECKPOINTS
        # ----------------------------------------------------

        checkpoint_names = form.getlist(
            "checkpoint_name[]"
        )

        checkpoint_checked = form.getlist(
            "checkpoint_checked[]"
        )

        checkpoint_voice = form.getlist(
            "checkpoint_voice[]"
        )

        checkpoint_labour = form.getlist(
            "checkpoint_labour[]"
        )

        for i, name in enumerate(checkpoint_names):

            if not name:
                continue

            checked = (
                1
                if str(i) in checkpoint_checked
                else 0
            )

            voice = (
                checkpoint_voice[i]
                if i < len(checkpoint_voice)
                else ""
            )

            labour = (
                checkpoint_labour[i]
                if i < len(checkpoint_labour)
                else ""
            )

            conn.execute("""
                INSERT INTO job_card_checkpoints (

                    job_card_id,
                    checkpoint_name,
                    checked,
                    customer_voice,
                    labour

                )

                VALUES (?, ?, ?, ?, ?)

            """, (

                job_id,
                name,
                checked,
                voice,
                labour

            ))

        conn.commit()

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()

    flash(
        "Job Card successfully saved.",
        "success"
    )

    return redirect(
        url_for(
            "view_job",
            job_id=job_id
        )
    )


# ============================================================
# VIEW JOB CARD
# ============================================================

@app.route("/job-card/<int:job_id>")
def view_job(job_id):

    conn = get_db_connection()

    job = conn.execute("""
        SELECT *
        FROM job_cards
        WHERE id = ?
    """, (job_id,)).fetchone()

    if not job:

        conn.close()

        return "Job Card not found", 404

    parts = conn.execute("""
        SELECT *
        FROM job_card_parts
        WHERE job_card_id = ?
        ORDER BY id
    """, (job_id,)).fetchall()

    checkpoints = conn.execute("""
        SELECT *
        FROM job_card_checkpoints
        WHERE job_card_id = ?
        ORDER BY id
    """, (job_id,)).fetchall()

    conn.close()

    return render_template(
        "view_job.html",
        job=job,
        parts=parts,
        checkpoints=checkpoints
    )


# ============================================================
# VEHICLE HISTORY
# ============================================================

@app.route("/vehicle")
def vehicle_search():

    vehicle_number = request.args.get(
        "vehicle_number",
        ""
    ).strip().upper()

    if not vehicle_number:

        return render_template(
            "vehicle_history.html",
            vehicle_number="",
            jobs=[],
            customer=None
        )

    conn = get_db_connection()

    jobs = conn.execute("""
        SELECT *
        FROM job_cards
        WHERE vehicle_number = ?
        ORDER BY id DESC
    """, (vehicle_number,)).fetchall()

    customer = None

    if jobs:

        customer = jobs[0]

    conn.close()

    return render_template(
        "vehicle_history.html",
        vehicle_number=vehicle_number,
        jobs=jobs,
        customer=customer
    )


# ============================================================
# DELETE JOB CARD
# ============================================================

@app.route(
    "/job-card/<int:job_id>/delete",
    methods=["POST"]
)
def delete_job(job_id):

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM job_cards
        WHERE id = ?
    """, (job_id,))

    conn.commit()

    conn.close()

    flash(
        "Job Card deleted.",
        "success"
    )

    return redirect(
        url_for("index")
    )


# ============================================================
# WHATSAPP
# ============================================================

@app.route("/job-card/<int:job_id>/whatsapp")
def whatsapp(job_id):

    conn = get_db_connection()

    job = conn.execute("""
        SELECT *
        FROM job_cards
        WHERE id = ?
    """, (job_id,)).fetchone()

    conn.close()

    if not job:

        return "Job Card not found", 404

    phone = job["mobile_number"]

    phone = (
        phone
        .replace("+", "")
        .replace(" ", "")
        .replace("-", "")
    )

    message = (
        f"Namaste {job['customer_name']} ji,\n\n"
        f"Yeh message Autofab Work garage se hai.\n\n"
        f"Aapki gaadi {job['vehicle_number']} "
        f"ki next service date "
        f"{job['next_service_date']} hai.\n\n"
        f"Apni bike ki better performance ke liye "
        f"service karwane zaroor aayein.\n\n"
        f"Thank you,\n"
        f"Autofab Work"
    )

    encoded_message = urllib.parse.quote(
        message
    )

    whatsapp_url = (
        f"https://wa.me/{phone}"
        f"?text={encoded_message}"
    )

    return redirect(whatsapp_url)


# ============================================================
# PDF
# ============================================================

@app.route("/job-card/<int:job_id>/pdf")
def job_card_pdf(job_id):

    conn = get_db_connection()

    job = conn.execute("""
        SELECT *
        FROM job_cards
        WHERE id = ?
    """, (job_id,)).fetchone()

    if not job:

        conn.close()

        return "Job Card not found", 404

    parts = conn.execute("""
        SELECT *
        FROM job_card_parts
        WHERE job_card_id = ?
        ORDER BY id
    """, (job_id,)).fetchall()

    checkpoints = conn.execute("""
        SELECT *
        FROM job_card_checkpoints
        WHERE job_card_id = ?
        ORDER BY id
    """, (job_id,)).fetchall()

    conn.close()

    filename = (
        f"Job_Card_{job['job_no']}.pdf"
    )

    pdf_path = os.path.join(
        PDF_FOLDER,
        filename
    )

    # --------------------------------------------------------
    # PDF DOCUMENT
    # --------------------------------------------------------

    doc = SimpleDocTemplate(

        pdf_path,

        pagesize=A4,

        rightMargin=8 * mm,
        leftMargin=8 * mm,

        topMargin=8 * mm,
        bottomMargin=8 * mm
    )

    styles = getSampleStyleSheet()

    normal = styles["Normal"]

    normal.fontSize = 7

    elements = []

    # --------------------------------------------------------
    # HEADER
    # --------------------------------------------------------

    header = Table([

        [
            Paragraph(
                """
                <b>AUTOFAAB WORK</b><br/>
                SH0P NO: 5, C-6/10, DEWAS ROAD,<br/>
                NEAR NAGJHIRI POLICE STATION,<br/>
                KSHIPRA VIHAR, UJJAIN,<br/>
                MADHYA PRADESH - 456010<br/>
                Mo: 6264216133
                """,
                normal
            ),

            Paragraph(
                """
                <b>SERVICE JOB CARD</b><br/>
                Multi Brand 2 Wheeler Service
                """,
                normal
            ),

            Paragraph(
                f"""
                <b>Job No:</b> {job['job_no']}<br/>
                <b>Job Date:</b> {job['job_date']}
                """,
                normal
            )
        ]

    ], colWidths=[
        75 * mm,
        55 * mm,
        55 * mm
    ])

    header.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP"
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, -1),
                "Helvetica"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            )

        ])
    )

    elements.append(header)

    elements.append(
        Spacer(1, 3 * mm)
    )

    # --------------------------------------------------------
    # CUSTOMER DETAILS
    # --------------------------------------------------------

    customer_details = [

        [
            f"Customer Name: {job['customer_name']}",
            f"Reg. Number: {job['vehicle_number']}"
        ],

        [
            f"Address: {job['address'] or ''}",
            f"Kms: {job['kms'] or ''}"
        ],

        [
            f"Mobile Number: {job['mobile_number']}",
            f"Make / Model: {job['make_model'] or ''}"
        ],

        [
            f"Alternate Number: {job['alternate_number'] or ''}",
            f"Chassis No: {job['chassis_no'] or ''}"
        ],

        [
            f"Insurance: {job['insurance'] or ''}",
            f"Engine No: {job['engine_no'] or ''}"
        ]

    ]

    customer_table = Table(
        customer_details,
        colWidths=[
            90 * mm,
            90 * mm
        ]
    )

    customer_table.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            )

        ])
    )

    elements.append(customer_table)

    elements.append(
        Spacer(1, 3 * mm)
    )

    # --------------------------------------------------------
    # SERVICE TYPE
    # --------------------------------------------------------

    service_type = job["service_type"] or ""

    service_data = [

        [
            "SERVICE",
            "GENERAL REPAIR",
            "PICK-UP & DROP",
            "ACCIDENTAL"
        ],

        [
            "☑" if service_type == "Service" else "☐",
            "☑" if service_type == "General Repair" else "☐",
            "☑" if service_type == "Pick-up & Drop" else "☐",
            "☑" if service_type == "Accidental" else "☐"
        ]

    ]

    service_table = Table(
        service_data,
        colWidths=[
            45 * mm,
            45 * mm,
            45 * mm,
            45 * mm
        ]
    )

    service_table.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            )

        ])
    )

    elements.append(service_table)

    elements.append(
        Spacer(1, 3 * mm)
    )

    # --------------------------------------------------------
    # CHECKPOINTS
    # --------------------------------------------------------

    checkpoint_data = [

        [
            "CHECK POINT",
            "CUSTOMER VOICE",
            "LABOUR"
        ]

    ]

    for cp in checkpoints:

        checkpoint_data.append([

            (
                "☑ "
                if cp["checked"]
                else "☐ "
            )
            + cp["checkpoint_name"],

            cp["customer_voice"] or "",

            cp["labour"] or ""

        ])

    checkpoint_table = Table(

        checkpoint_data,

        colWidths=[
            65 * mm,
            65 * mm,
            50 * mm
        ]

    )

    checkpoint_table.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            ),

            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP"
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                4
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                4
            )

        ])
    )

    elements.append(checkpoint_table)

    elements.append(
        Spacer(1, 3 * mm)
    )

    # --------------------------------------------------------
    # CUSTOMER VOICE
    # --------------------------------------------------------

    voice_table = Table([

        [
            "CUSTOMER VOICE",
            job["customer_voice"] or ""
        ]

    ], colWidths=[
        45 * mm,
        135 * mm
    ])

    voice_table.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "FONTNAME",
                (0, 0),
                (0, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            ),

            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP"
            )

        ])
    )

    elements.append(voice_table)

    elements.append(
        Spacer(1, 4 * mm)
    )

    # --------------------------------------------------------
    # PARTS
    # --------------------------------------------------------

    parts_data = [

        [
            "Sr.",
            "Part Name",
            "Part Number",
            "Unit Price",
            "Qty",
            "Total"
        ]

    ]

    parts_total = 0

    for index, part in enumerate(
        parts,
        start=1
    ):

        parts_total += float(
            part["total"] or 0
        )

        parts_data.append([

            index,

            part["part_name"],

            part["part_number"] or "",

            f"₹{float(part['unit_price']):.2f}",

            part["quantity"],

            f"₹{float(part['total']):.2f}"

        ])

    # Add empty rows
    while len(parts_data) < 15:

        parts_data.append([
            "",
            "",
            "",
            "",
            "",
            ""
        ])

    parts_table = Table(

        parts_data,

        colWidths=[

            12 * mm,
            55 * mm,
            35 * mm,
            25 * mm,
            18 * mm,
            35 * mm

        ]

    )

    parts_table.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.lightgrey
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                7
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            )

        ])
    )

    elements.append(parts_table)

    elements.append(
        Spacer(1, 3 * mm)
    )

    # --------------------------------------------------------
    # TOTALS
    # --------------------------------------------------------

    oil_charges = float(
        job["oil_charges"] or 0
    )

    labour_charges = float(
        job["labour_charges"] or 0
    )

    grand_total = (
        parts_total
        + oil_charges
        + labour_charges
    )

    totals = Table([

        [
            "Parts Total",
            f"₹{parts_total:.2f}"
        ],

        [
            "Oil Charges",
            f"₹{oil_charges:.2f}"
        ],

        [
            "Labour Charges",
            f"₹{labour_charges:.2f}"
        ],

        [
            "GRAND TOTAL",
            f"₹{grand_total:.2f}"
        ]

    ], colWidths=[
        140 * mm,
        40 * mm
    ])

    totals.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "FONTNAME",
                (0, 3),
                (-1, 3),
                "Helvetica-Bold"
            ),

            (
                "ALIGN",
                (1, 0),
                (1, -1),
                "RIGHT"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                8
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            )

        ])
    )

    elements.append(totals)

    elements.append(
        Spacer(1, 5 * mm)
    )

    # --------------------------------------------------------
    # SERVICE DATES
    # --------------------------------------------------------

    dates = Table([

        [
            "Last Service Date",
            job["last_service_date"] or ""
        ],

        [
            "Next Service Date",
            job["next_service_date"] or ""
        ]

    ], colWidths=[
        60 * mm,
        120 * mm
    ])

    dates.setStyle(
        TableStyle([

            (
                "BOX",
                (0, 0),
                (-1, -1),
                1,
                colors.black
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.black
            ),

            (
                "FONTNAME",
                (0, 0),
                (0, -1),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                8
            )

        ])
    )

    elements.append(dates)

    elements.append(
        Spacer(1, 10 * mm)
    )

    # --------------------------------------------------------
    # SIGNATURES
    # --------------------------------------------------------

    signature = Table([

        [
            "Mechanic Name & Signature",
            "Customer Signature"
        ],

        [
            job["mechanic_name"] or "",
            ""
        ],

        [
            "________________________",
            "________________________"
        ]

    ], colWidths=[
        90 * mm,
        90 * mm
    ])

    signature.setStyle(
        TableStyle([

            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                8
            ),

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            )

        ])
    )

    elements.append(signature)

    # --------------------------------------------------------
    # BUILD
    # --------------------------------------------------------

    doc.build(elements)

    return send_file(

        pdf_path,

        as_attachment=True,

        download_name=filename,

        mimetype="application/pdf"

    )


# ============================================================
# APPLICATION START
# ============================================================

if __name__ == "__main__":


    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )