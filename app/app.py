from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
import hmac
import os
import re
import secrets
from threading import Lock
from time import monotonic, time

import click
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
import pymysql
from pymysql.constants import CLIENT
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash

from catalog_images import displayable_photo, reference_image
from demo import DEMO_PREFIX, DemoError, demo_expiry, private_schema, prune


app = Flask(__name__)
admin_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
office_db = os.environ.get("DB_NAME", "praxadon_repair_buddy")
office_user = os.environ.get("DB_USER", "repairbuddy")
demo_user = os.environ.get("DEMO_DB_USER", "")
demo_password = os.environ.get("DEMO_DB_PASSWORD", "")
demo_enabled = bool(demo_user and demo_password)
reference_db = os.environ.get("DEMO_REFERENCE_DB", "repairbuddy_reference")
secret = os.environ.get("APP_SECRET_KEY", "")
if (admin_hash or demo_enabled) and len(secret) < 32:
    raise RuntimeError("Set APP_SECRET_KEY to a random secret of at least 32 characters.")
if demo_enabled and (
    not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", reference_db)
    or office_db.lower() == reference_db
    or reference_db.startswith(DEMO_PREFIX)
    or office_db.lower().startswith(DEMO_PREFIX)
    or demo_user.lower() == office_user.lower()
):
    raise RuntimeError("Configure separate demo credentials and an independent reference database.")

app.config.update(
    SECRET_KEY=secret or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get("APP_COOKIE_SECURE", "1") == "1",
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=64 * 1024,
    MAX_FORM_MEMORY_SIZE=64 * 1024,
)
if os.environ.get("APP_TRUST_PROXY", "0") == "1":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)


class FormError(ValueError):
    pass


def database_connection(schema, *, demo=False, seed=False):
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "3306")),
        database=schema,
        user=demo_user if demo else office_user,
        password=demo_password if demo else os.environ.get("DB_PASSWORD", ""),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=seed,
        client_flag=CLIENT.MULTI_STATEMENTS if seed else 0,
        connect_timeout=4,
        read_timeout=10,
        write_timeout=10,
        init_command="SET SESSION time_zone = '+00:00'",
    )


def current_demo_schema():
    if not demo_enabled or session.get("staff") or not session.get("demo_active"):
        return None
    name = session.get("demo_schema")
    expiry = demo_expiry(name)
    if expiry and expiry > time():
        return name
    session.pop("demo_active", None)
    session.pop("demo_schema", None)
    return None


def can_edit():
    return bool(session.get("staff") or current_demo_schema())


def database():
    if "database" not in g:
        if session.get("staff") or not demo_enabled:
            g.database = database_connection(office_db)
        else:
            demo_schema = g.get("edit_demo_schema") or current_demo_schema()
            try:
                g.database = database_connection(demo_schema or reference_db, demo=True)
            except pymysql.err.OperationalError as error:
                if not demo_schema or error.args[0] != 1049:
                    raise
                session.pop("demo_active", None)
                session.pop("demo_schema", None)
                if request.method != "GET":
                    abort(400, "The demo session expired. Start a new demo to edit records.")
                flash("Your demo session expired. Start a new demo to edit records.", "error")
                g.database = database_connection(reference_db, demo=True)
    return g.database


@app.teardown_appcontext
def close_database(_):
    connection = g.pop("database", None)
    if connection:
        connection.close()


def query(sql, params=()):
    with database().cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def get_row(sql, params=()):
    with database().cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def execute(sql, params=()):
    with database().cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.lastrowid


def insert_row(table, values):
    names = ", ".join(values)
    placeholders = ", ".join("%s" for _ in values)
    return execute(f"INSERT INTO {table} ({names}) VALUES ({placeholders})", tuple(values.values()))


def commit(action):
    connection = database()
    try:
        value = action()
        connection.commit()
        return value
    except pymysql.err.IntegrityError as error:
        connection.rollback()
        if error.args[0] == 1062:
            raise FormError("That value is already in use. Check the SKU or linked record.") from error
        raise FormError("The database could not save this record. Check the related records and values.") from error
    except Exception:
        connection.rollback()
        raise


def editor_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        demo_schema = current_demo_schema()
        if not session.get("staff") and not demo_schema:
            if request.endpoint in {"intake_customers", "intake_customer_devices"}:
                return jsonify(error="Sign in or start the interactive demo to use intake."), 403
            if request.method == "GET":
                return redirect(url_for("login"))
            abort(403)
        if demo_schema:
            g.edit_demo_schema = demo_schema
        return view(*args, **kwargs)

    return wrapped


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_forms():
    if request.method == "POST":
        token = session.get("csrf_token", "")
        supplied = request.form.get("csrf_token", "")
        if not token or not supplied.isascii() or not secrets.compare_digest(token, supplied):
            abort(400, "The form expired. Reload the page and try again.")


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https: data:; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )
    if session.get("staff") or session.get("demo_active") or session.modified or request.endpoint in {"login", "logout", "start_demo", "leave_demo"}:
        response.headers["Cache-Control"] = "private, no-store"
    return response


def money(value):
    return f"${Decimal(value or 0):,.2f}"


def field(name, label, field_type="text", *, required=False, limit=None, choices=(), placeholder=""):
    return {
        "name": name, "label": label, "type": field_type, "required": required,
        "limit": limit, "choices": choices, "placeholder": placeholder,
    }


TICKET_STATUSES = (
    ("open", "Open"),
    ("in_progress", "In Progress"),
    ("waiting_for_parts", "Waiting for Parts"),
    ("ready_for_pickup", "Ready for Pickup"),
    ("completed", "Completed"),
)
STATUS_CHOICES = [(label, label) for _, label in TICKET_STATUSES]
RESOURCES = {"customers": "Customers", "devices": "Devices", "tickets": "Repairs", "inventory": "Inventory", "employees": "Team"}
RESOURCE_CONFIG = {
    "customers": {
        "table": "customers", "id": "customer_id", "singular": "customer",
        "description": "Customer records and the devices they bring in for repair.",
        "fields": [
            field("first_name", "First name", required=True, limit=100), field("last_name", "Last name", required=True, limit=100),
            field("phone", "Phone", "tel", limit=32), field("email", "Email", "email", limit=254),
            field("street_address", "Street address", limit=255), field("city", "City", limit=100),
            field("state", "State", limit=50), field("zip_code", "ZIP code", limit=12),
        ],
    },
    "devices": {
        "table": "devices", "id": "device_id", "singular": "device",
        "description": "Device ownership, identification, photos, and repair history.",
        "fields": [
            field("customer_id", "Customer", "select", required=True), field("device_type", "Device type", required=True, limit=60, placeholder="Laptop, phone, or desktop"),
            field("brand", "Brand", limit=100), field("model", "Model", limit=100), field("serial_number", "Serial number", limit=128),
        ],
    },
    "tickets": {
        "table": "repair_tickets", "id": "ticket_id", "singular": "repair ticket",
        "description": "Reported problems, technician assignments, parts, and billing.",
        "fields": [
            field("device_id", "Device", "select", required=True), field("assigned_employee_id", "Assigned technician", "select"),
            field("status", "Status", "select", required=True, choices=STATUS_CHOICES),
            field("estimated_completion_at", "Estimated completion (UTC)", "datetime-local"),
            field("labor_charge", "Labor charge", "money", required=True),
            field("reported_problem", "Reported problem", "textarea", required=True, limit=2000),
            field("repair_notes", "Repair notes", "textarea", limit=10000),
            field("is_paid", "Paid in full", "checkbox"),
        ],
    },
    "inventory": {
        "table": "inventory_items", "id": "inventory_item_id", "singular": "inventory item",
        "description": "SKUs, stock counts, suppliers, and item photos.",
        "fields": [
            field("sku", "SKU", required=True, limit=64), field("item_name", "Item name", required=True, limit=150),
            field("stock_quantity", "Stock quantity", "number", required=True), field("retail_price", "Retail price", "money", required=True),
            field("supplier_name", "Supplier", limit=150),
        ],
    },
    "employees": {
        "table": "employees", "id": "employee_id", "singular": "team member",
        "description": "The staff directory for repair assignments.",
        "fields": [
            field("first_name", "First name", required=True, limit=100), field("last_name", "Last name", required=True, limit=100),
            field("phone", "Phone", "tel", limit=32), field("work_email", "Work email", "email", required=True, limit=254),
            field("job_title", "Job title", required=True, limit=100, placeholder="Technician"), field("hire_date", "Hire date", "date", required=True),
            field("responsibilities", "Responsibilities", "textarea", limit=4000), field("is_active", "Active employee", "checkbox"),
        ],
    },
}


@app.context_processor
def shared_context():
    staff = bool(session.get("staff"))
    in_demo = bool(current_demo_schema())
    return {"staff": staff, "can_edit": staff or in_demo, "in_demo": in_demo,
            "demo_available": demo_enabled and not staff,
            "csrf_token": csrf_token, "resources": RESOURCES, "money": money}


@app.get("/healthz")
def health():
    expected_tables = {config["table"] for config in RESOURCE_CONFIG.values()} | {
        "device_images", "inventory_images", "repair_ticket_items",
    }
    try:
        databases = [(office_db, False)] + ([(reference_db, True)] if demo_enabled else [])
        for name, demo in databases:
            with database_connection(name, demo=demo) as connection, connection.cursor() as cursor:
                cursor.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
                if not expected_tables <= {row["TABLE_NAME"] for row in cursor.fetchall()}:
                    return jsonify(status="unavailable"), 503
        return jsonify(status="ok")
    except pymysql.err.MySQLError:
        app.logger.exception("Repair Buddy database readiness check failed")
    return jsonify(status="unavailable"), 503


DEVICE_LABEL = "COALESCE(NULLIF(TRIM(CONCAT_WS(' ', d.brand, d.model)), ''), d.device_type)"
TICKETS_QUERY = f"""
    SELECT t.*, CONCAT(c.first_name, ' ', c.last_name) AS customer_name, {DEVICE_LABEL} AS device_name,
        CONCAT(e.first_name, ' ', e.last_name) AS technician_name
    FROM repair_tickets AS t
    JOIN devices AS d ON d.device_id = t.device_id
    JOIN customers AS c ON c.customer_id = d.customer_id
    LEFT JOIN employees AS e ON e.employee_id = t.assigned_employee_id
"""


@app.get("/")
def dashboard():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today = now.date()
    start = today - timedelta(days=13)
    tomorrow = today + timedelta(days=1)
    opened = {row["opened_day"]: row["ticket_count"] for row in query("""
        SELECT DATE(opened_at) AS opened_day, COUNT(*) AS ticket_count
        FROM repair_tickets
        WHERE opened_at >= %s AND opened_at < %s
        GROUP BY DATE(opened_at)
    """, (start, tomorrow))}
    ticket_activity = []
    for offset in range(14):
        day = start + timedelta(days=offset)
        ticket_activity.append({"date": day.isoformat(), "label": f"{day:%b} {day.day}", "count": opened.get(day, 0)})

    keys_by_status = {label.casefold(): key for key, label in TICKET_STATUSES}
    counts = {key: 0 for key, _ in TICKET_STATUSES}
    completed_week = 0
    for row in query("""
        SELECT status, COUNT(*) AS ticket_count,
            COUNT(CASE WHEN completed_at >= %s AND completed_at <= %s THEN 1 END) AS recent_completions
        FROM repair_tickets GROUP BY status
    """, (now - timedelta(days=7), now)):
        key = keys_by_status.get(row["status"].strip().casefold(), "other")
        counts[key] = counts.get(key, 0) + row["ticket_count"]
        if key == "completed":
            completed_week += row["recent_completions"]
    total = sum(counts.values())
    categories = [*TICKET_STATUSES, ("other", "Other")] if counts.get("other") else TICKET_STATUSES
    status_breakdown = [
        {"key": key, "status": label, "label": label, "count": counts[key],
         "percent": 100 * counts[key] / total if total else 0}
        for key, label in categories
    ]
    low_stock_count = get_row("SELECT COUNT(*) AS count FROM inventory_items WHERE stock_quantity < 5")["count"]
    metrics = [
        {"key": "active", "label": "Active repairs", "value": sum(counts[key] for key in ("open", "in_progress", "waiting_for_parts")),
         "note": "Open, in progress, or awaiting parts"},
        {"key": "ready", "label": "Ready for pickup", "value": counts["ready_for_pickup"], "note": "Awaiting customer pickup"},
        {"key": "completed_week", "label": "Completed", "value": completed_week, "note": "Past seven days"},
        {"key": "low_stock", "label": "Low stock", "value": low_stock_count, "note": "Below five units"},
    ]
    return render_template(
        "dashboard.html", metrics=metrics,
        ticket_activity=ticket_activity,
        ticket_activity_max=max(1, max(opened.values(), default=0)),
        ticket_activity_total=sum(opened.values()),
        status_breakdown=status_breakdown, ticket_total_count=total,
        latest_tickets=query(TICKETS_QUERY + " ORDER BY t.opened_at DESC, t.ticket_id DESC LIMIT 5"),
        low_stock=query("""
            SELECT inventory_item_id, item_name, sku, stock_quantity, supplier_name
            FROM inventory_items WHERE stock_quantity < 5 ORDER BY stock_quantity, item_name LIMIT 5
        """),
    )


REPORTS = [
    ("overdue", "Overdue repairs", "Unfinished tickets with an estimated completion before the current time.",
     [("ticket_id", "Ticket"), ("status", "Status"), ("estimated_completion_at", "Estimated completion (UTC)")], """
        SELECT ticket_id, status, estimated_completion_at FROM repair_tickets
        WHERE completed_at IS NULL AND estimated_completion_at < CURRENT_TIMESTAMP
        ORDER BY estimated_completion_at, ticket_id
     """),
    ("technicians", "Active technicians", "Employees listed as active with the Technician job title.",
     [("employee_id", "Employee ID"), ("first_name", "First name"), ("last_name", "Last name")], """
        SELECT employee_id, first_name, last_name FROM employees
        WHERE job_title = 'Technician' AND is_active = 1 ORDER BY employee_id
     """),
    ("low-stock", "Low stock", "Inventory items below five units, grouped in ascending stock order.",
     [("inventory_item_id", "Item ID"), ("item_name", "Item"), ("stock_quantity", "On hand"), ("supplier_name", "Supplier")], """
        SELECT inventory_item_id, item_name, stock_quantity, supplier_name FROM inventory_items
        WHERE stock_quantity < 5 ORDER BY stock_quantity, inventory_item_id
     """),
    ("unpaid", "Unpaid repair labor", "Labor charges on completed repairs awaiting payment.",
     [("ticket_id", "Ticket"), ("labor_charge", "Labor charge")], """
        SELECT ticket_id, labor_charge FROM repair_tickets
        WHERE status = 'Completed' AND is_paid = 0 ORDER BY ticket_id
     """),
    ("average-labor", "Average labor by status", "Mean labor charge within each ticket status.",
     [("status", "Status"), ("average_labor_charge", "Average labor")], """
        SELECT status, AVG(labor_charge) AS average_labor_charge FROM repair_tickets
        GROUP BY status ORDER BY status
     """),
    ("missing-photos", "Devices without photos", "Devices with no photo records on file.",
     [("device_id", "Device ID"), ("brand", "Brand"), ("model", "Model")], """
        SELECT d.device_id, d.brand, d.model FROM devices AS d
        LEFT JOIN device_images AS i ON i.device_id = d.device_id
        WHERE i.device_image_id IS NULL ORDER BY d.device_id
     """),
]


@app.get("/reports")
def reports():
    return render_template("reports.html", reports=[
        {"key": key, "title": title, "description": desc, "columns": columns, "rows": query(sql)}
        for key, title, desc, columns, sql in REPORTS
    ])


def config_for(resource):
    cfg = RESOURCE_CONFIG.get(resource)
    if cfg is None:
        abort(404)
    return cfg


def match_for(text, columns):
    if not text:
        return "", ()
    pattern = "%" + text.replace("=", "==").replace("%", "=%").replace("_", "=_") + "%"
    return " WHERE " + " OR ".join(f"{column} LIKE %s ESCAPE '='" for column in columns), (pattern,) * len(columns)


@app.get("/records/<resource>")
def collection(resource):
    config = config_for(resource)
    term = request.args.get("q", "").strip()[:100]
    statements = {
        "customers": (
            "SELECT c.customer_id AS _id, CONCAT(c.first_name,' ', c.last_name) AS name, c.city, c.state FROM customers AS c",
            ["CONCAT(c.first_name,' ',c.last_name)", "c.city"], "c.last_name, c.first_name, c.customer_id",
            [("_id", "Customer ID"), ("name", "Customer"), ("city", "City"), ("state", "State")],
        ),
        "devices": (
            f"SELECT d.device_id AS _id, {DEVICE_LABEL} AS device_name, d.device_type, d.brand, d.model, CONCAT(c.first_name,' ',c.last_name) AS customer_name FROM devices AS d JOIN customers AS c ON c.customer_id=d.customer_id",
            [DEVICE_LABEL, "d.device_type", "CONCAT(c.first_name,' ',c.last_name)"], "d.device_id DESC",
            [("_id", "Device ID"), ("device_name", "Device"), ("device_type", "Type"), ("customer_name", "Customer")],
        ),
        "tickets": (
            TICKETS_QUERY, ["CAST(t.ticket_id AS CHAR)", "t.status", DEVICE_LABEL, "CONCAT(c.first_name,' ',c.last_name)"],
            "t.opened_at DESC, t.ticket_id DESC",
            [("ticket_id", "Ticket"), ("customer_name", "Customer"), ("device_name", "Device"),
             ("status", "Status"), ("technician_name", "Technician"), ("estimated_completion_at", "Estimated completion"), ("is_paid", "Paid")],
        ),
        "inventory": (
            "SELECT inventory_item_id AS _id, sku, item_name, stock_quantity, retail_price, supplier_name FROM inventory_items",
            ["sku", "item_name", "supplier_name"], "item_name, inventory_item_id",
            [("sku", "SKU"), ("item_name", "Item"), ("stock_quantity", "On hand"), ("retail_price", "Retail price"), ("supplier_name", "Supplier")],
        ),
        "employees": (
            "SELECT employee_id AS _id, CONCAT(first_name,' ',last_name) AS name, job_title, is_active, hire_date FROM employees",
            ["CONCAT(first_name,' ',last_name)", "job_title"], "last_name, first_name, employee_id",
            [("_id", "Employee ID"), ("name", "Name"), ("job_title", "Role"), ("is_active", "Active"), ("hire_date", "Hire date")],
        ),
    }
    sql, search_columns, order, columns = statements[resource]
    clause, params = match_for(term, search_columns)
    page = max(1, min(request.args.get("page", 1, type=int), 100000))
    result = query(sql + clause + " ORDER BY " + order + " LIMIT 51 OFFSET %s", (*params, (page - 1) * 50))
    rows = result[:50]
    if resource == "tickets":
        rows = [{"_id": row["ticket_id"], **{key: row[key] for key, _ in columns}} for row in rows]
    elif resource in PHOTO_TABLES and rows:
        representative_images(resource, rows)
    return render_template(
        "list.html", resource=resource, title=RESOURCES[resource], description=config["description"],
        columns=columns, rows=rows, query=term, page=page, has_more=len(result) > 50,
    )


def find_record(resource, record_id):
    config = config_for(resource)
    item = get_row(f"SELECT * FROM {config['table']} WHERE {config['id']} = %s", (record_id,))
    if item is None:
        abort(404)
    return item


PHOTO_TABLES = {
    "devices": ("device_images", "device_id", "device_image_id"),
    "inventory": ("inventory_images", "inventory_item_id", "inventory_image_id"),
}


def image_preview(resource, record, photo_url):
    fallback = url_for("static", filename=reference_image(resource, record))
    return {"_image_url": photo_url or fallback, "_image_fallback": fallback, "_image_is_reference": photo_url is None}


def representative_images(resource, rows):
    table, parent, photo_id = PHOTO_TABLES[resource]
    record_ids = tuple(row["_id"] for row in rows)
    placeholders = ", ".join("%s" for _ in record_ids)
    preferred = {}
    for photo in query(f"""
        SELECT {parent} AS record_id, image_url FROM {table}
        WHERE {parent} IN ({placeholders}) ORDER BY {parent}, uploaded_at DESC, {photo_id} DESC
    """, record_ids):
        record_id = photo["record_id"]
        if record_id not in preferred:
            link = displayable_photo(photo["image_url"])
            if link:
                preferred[record_id] = link
    for row in rows:
        row.update(image_preview(resource, row, preferred.get(row["_id"])))


def linked_rows(resource, rows, key):
    return [{**row, "_url": url_for("detail", resource=resource, record_id=row[key])} for row in rows]


@app.get("/records/<resource>/<int:record_id>")
def detail(resource, record_id):
    config = config_for(resource)
    item = find_record(resource, record_id)
    editing = can_edit()
    details = []
    sections = []
    photos = []
    ticket = None
    parts = []
    available_parts = []
    ticket_total = None
    record_image = None
    show_photos = resource in PHOTO_TABLES

    if resource == "customers":
        title = f"{item['first_name']} {item['last_name']}"
        details = [("Customer ID", record_id), ("City", item["city"]), ("State", item["state"])]
        if editing:
            details.extend([(label, item[key]) for key, label in (("phone", "Phone"), ("email", "Email"), ("street_address", "Street address"), ("zip_code", "ZIP code"))])
        sections.append({
            "title": "Devices", "columns": [("device_id", "Device ID"), ("device_type", "Type"), ("brand", "Brand"), ("model", "Model")],
            "rows": linked_rows("devices", query("SELECT device_id, device_type, brand, model FROM devices WHERE customer_id=%s ORDER BY device_id", (record_id,)), "device_id"),
        })
    elif resource == "devices":
        title = " ".join(value for value in (item["brand"], item["model"]) if value) or item["device_type"]
        owner = get_row("SELECT CONCAT(first_name,' ',last_name) AS name FROM customers WHERE customer_id=%s", (item["customer_id"],))
        details = [("Device ID", record_id), ("Customer", owner["name"]), ("Type", item["device_type"]), ("Brand", item["brand"]), ("Model", item["model"])]
        if editing:
            details.append(("Serial number", item["serial_number"]))
        sections.append({
            "title": "Repair history", "columns": [("ticket_id", "Ticket"), ("status", "Status"), ("opened_at", "Opened"), ("is_paid", "Paid")],
            "rows": linked_rows("tickets", query("SELECT ticket_id, status, opened_at, is_paid FROM repair_tickets WHERE device_id=%s ORDER BY opened_at DESC, ticket_id DESC", (record_id,)), "ticket_id"),
        })
    elif resource == "tickets":
        title = f"Repair ticket #{record_id}"
        ticket = get_row(TICKETS_QUERY + " WHERE t.ticket_id=%s", (record_id,))
        if not editing:
            ticket["repair_notes"] = None
        details = [("Customer", ticket["customer_name"]), ("Device", ticket["device_name"]), ("Technician", ticket["technician_name"] or "Unassigned"),
                   ("Status", ticket["status"]), ("Opened (UTC)", ticket["opened_at"]), ("Estimated completion (UTC)", ticket["estimated_completion_at"]),
                   ("Completed (UTC)", ticket["completed_at"]), ("Payment", "Paid in full" if ticket["is_paid"] else "Unpaid")]
        parts = query("""
            SELECT p.inventory_item_id, i.sku, i.item_name, p.quantity, p.unit_price, p.quantity * p.unit_price AS line_total
            FROM repair_ticket_items AS p JOIN inventory_items AS i ON i.inventory_item_id=p.inventory_item_id
            WHERE p.ticket_id=%s ORDER BY i.item_name, p.inventory_item_id
        """, (record_id,))
        ticket_total = ticket["labor_charge"] + sum((p["line_total"] for p in parts), Decimal("0.00"))
        if editing and not ticket["is_paid"]:
            available_parts = query("SELECT inventory_item_id, sku, item_name, stock_quantity, retail_price FROM inventory_items WHERE stock_quantity > 0 ORDER BY item_name")
    elif resource == "inventory":
        title = item["item_name"]
        details = [("SKU", item["sku"]), ("On hand", item["stock_quantity"]), ("Retail price", money(item["retail_price"])), ("Supplier", item["supplier_name"])]
    else:
        title = f"{item['first_name']} {item['last_name']}"
        details = [("Team member ID", record_id), ("Role", item["job_title"]), ("Active", "Yes" if item["is_active"] else "No"), ("Hire date", item["hire_date"])]
        if editing:
            details.extend([("Work email", item["work_email"]), ("Phone", item["phone"]), ("Responsibilities", item["responsibilities"])])

    if show_photos:
        table, parent, photo_id = PHOTO_TABLES[resource]
        photos = query(f"SELECT image_url, caption, uploaded_at, {photo_id} AS photo_id FROM {table} WHERE {parent}=%s ORDER BY {photo_id}", (record_id,))
        for photo in photos:
            photo["display_url"] = displayable_photo(photo["image_url"])
        latest = max((photo for photo in photos if photo["display_url"]),
                     key=lambda photo: (photo["uploaded_at"], photo["photo_id"]), default=None)
        record_image = image_preview(resource, item, latest["display_url"] if latest else None)
    return render_template(
        "detail.html", resource=resource, title=title, description=config["description"], record_id=record_id,
        details=details, sections=sections, photos=photos, show_photos=show_photos, record_image=record_image,
        ticket=ticket, parts=parts, available_parts=available_parts, ticket_total=ticket_total,
    )


def whole_number(raw, label, *, minimum=0):
    try:
        number = int(raw)
        if not minimum <= number <= 2147483647:
            raise ValueError
        return number
    except (TypeError, ValueError):
        raise FormError(f"Enter a whole number for {label.lower()} (minimum {minimum}).") from None


def price(raw, label):
    try:
        value = Decimal(raw)
        if not value.is_finite() or not Decimal(0) <= value <= Decimal("99999999.99") or value.as_tuple().exponent < -2:
            raise InvalidOperation
        return value.quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise FormError(f"Enter a nonnegative amount with up to two decimal places for {label.lower()}.") from None


def read_field(spec):
    kind = spec["type"]
    name, label = spec["name"], spec["label"]
    raw = request.form.get(name, "").strip()
    if kind == "checkbox":
        return int(raw.lower() in {"1", "true", "on", "yes"})
    if not raw:
        if spec["required"]:
            raise FormError(f"{label} is required.")
        return None
    if spec["limit"] and len(raw) > spec["limit"]:
        raise FormError(f"{label} must be at most {spec['limit']} characters.")
    if kind == "email" and (raw.count("@") != 1 or any(char.isspace() for char in raw) or not all(raw.split("@"))):
        raise FormError(f"Enter a valid {label.lower()}.")
    if kind == "number" or (kind == "select" and name.endswith("_id")):
        return whole_number(raw, label, minimum=int(kind == "select"))
    if kind == "money":
        return price(raw, label)
    if kind in {"date", "datetime-local"}:
        try:
            value = date.fromisoformat(raw) if kind == "date" else datetime.fromisoformat(raw)
            if value.year < 1000 or getattr(value, "tzinfo", None) is not None:
                raise ValueError
            return value
        except ValueError:
            raise FormError(f"Enter a valid {label.lower()}.") from None
    if kind == "select" and raw not in {value for value, _ in spec["choices"]}:
        raise FormError(f"Choose a valid {label.lower()}.")
    return raw


def technician_choices(current_id=None):
    return [(row["employee_id"], row["name"]) for row in query("""
        SELECT employee_id, CONCAT(first_name, ' ', last_name, IF(is_active=0, ' (inactive)', '')) AS name
        FROM employees WHERE is_active = 1 OR employee_id = %s ORDER BY last_name, first_name, employee_id
    """, (current_id,))]


def form_fields(config, record):
    available = {}
    singular = config["singular"]
    if singular == "device":
        available["customer_id"] = [(row["customer_id"], row["name"]) for row in query(
            "SELECT customer_id, CONCAT(first_name,' ',last_name) AS name FROM customers ORDER BY last_name, first_name"
        )]
    if singular == "repair ticket":
        available["device_id"] = [(row["device_id"], row["name"]) for row in query(f"""
            SELECT d.device_id, CONCAT({DEVICE_LABEL}, ' (', c.first_name, ' ', c.last_name, ')') AS name
            FROM devices AS d JOIN customers AS c ON c.customer_id=d.customer_id ORDER BY d.device_id DESC
        """)]
        available["assigned_employee_id"] = technician_choices(record.get("assigned_employee_id"))
    default = {"is_active": True, "labor_charge": "0.00", "stock_quantity": 0, "status": "Open"}
    fields = []
    for spec in config["fields"]:
        name, kind = spec["name"], spec["type"]
        value = record.get(name, default.get(name, ""))
        if isinstance(value, datetime) and kind == "datetime-local":
            value = value.strftime("%Y-%m-%dT%H:%M")
        if request.method == "POST":
            value = request.form.get(name, "") if kind != "checkbox" else request.form.get(name, "") in {"1", "on", "true", "yes"}
        choices = available.get(name, spec["choices"])
        if kind == "select" and not spec["required"]:
            choices = [("", "Unassigned"), *choices]
        fields.append({**spec, "choices": choices, "value": "" if value is None else value})
    return fields


def validate_new_assignment(employee_id):
    if employee_id:
        person = get_row("SELECT is_active FROM employees WHERE employee_id=%s FOR UPDATE", (employee_id,))
        if not person or not person["is_active"]:
            raise FormError("Choose an active team member for a new assignment.")


def save_record(resource, record_id):
    config = config_for(resource)
    values = {spec["name"]: read_field(spec) for spec in config["fields"]}

    def write():
        table, key = config["table"], config["id"]
        current = get_row(f"SELECT * FROM {table} WHERE {key}=%s FOR UPDATE", (record_id,)) if record_id else None
        if record_id and current is None:
            abort(404)
        if resource == "tickets":
            assigned = values["assigned_employee_id"]
            if assigned and (current is None or assigned != current["assigned_employee_id"]):
                validate_new_assignment(assigned)
            if values["is_paid"] and values["status"] != "Completed":
                raise FormError("Mark the repair completed before marking it paid.")
            if current and current["is_paid"] and values["is_paid"] and values["labor_charge"] != current["labor_charge"]:
                raise FormError("Mark the ticket unpaid before changing the labor charge.")
            completed = current["completed_at"] if current else None
            values["completed_at"] = (completed or datetime.now(timezone.utc).replace(tzinfo=None)) if values["status"] == "Completed" else None
        if current:
            setters = ", ".join(f"{name}=%s" for name in values)
            execute(f"UPDATE {table} SET {setters} WHERE {key}=%s", (*values.values(), record_id))
            return record_id
        return insert_row(table, values)

    return commit(write)


def record_form(resource, record_id=None):
    config = config_for(resource)
    record = find_record(resource, record_id) if record_id is not None else {}
    if not record:
        if resource == "devices":
            record["customer_id"] = request.args.get("customer_id", type=int)
        if resource == "tickets":
            record["device_id"] = request.args.get("device_id", type=int)
    error = None
    if request.method == "POST":
        try:
            saved_id = save_record(resource, record_id)
            flash(f"{config['singular'].capitalize()} saved.", "success")
            return redirect(url_for("detail", resource=resource, record_id=saved_id), code=303)
        except FormError as issue:
            error = str(issue)
    title = ("Edit " if record_id else "New ") + config["singular"]
    return render_template("form.html", resource=resource, title=title, description=config["description"],
                           fields=form_fields(config, record), record_id=record_id, error=error), (400 if error else 200)


INTAKE_CUSTOMER_FIELDS = RESOURCE_CONFIG["customers"]["fields"]
INTAKE_DEVICE_FIELDS = [spec for spec in RESOURCE_CONFIG["devices"]["fields"] if spec["name"] != "customer_id"]
INTAKE_TICKET_FIELDS = [
    {**spec, "required": False, "placeholder": "0.00"} if spec["name"] == "labor_charge" else spec
    for spec in RESOURCE_CONFIG["tickets"]["fields"] if spec["name"] not in {"device_id", "status", "is_paid"}
]
INTAKE_CUSTOMER_QUERY = """
    SELECT c.customer_id, CONCAT(c.first_name, ' ', c.last_name) AS name,
           c.first_name, c.last_name, c.phone, c.email, c.city
    FROM customers AS c
"""


def devices_for_customer(customer_id):
    return query(f"""
        SELECT d.device_id, {DEVICE_LABEL} AS device_label, d.device_type, d.brand, d.model, d.serial_number
        FROM devices AS d WHERE d.customer_id=%s ORDER BY device_label, d.device_id
    """, (customer_id,))


@app.get("/intake/customers")
@editor_required
def intake_customers():
    term = request.args.get("q", "").strip()[:100]
    if not term:
        return jsonify(customers=[])
    clause, params = match_for(term, ("CONCAT(c.first_name, ' ', c.last_name)", "c.phone", "c.email"))
    digits = re.sub(r"[^0-9]", "", term)
    if digits and re.fullmatch(r"[0-9()+ .-]+", term):
        clause += " OR REGEXP_REPLACE(COALESCE(c.phone, ''), '[^0-9]', '') LIKE %s"
        params += (f"%{digits}%",)
    return jsonify(customers=query(INTAKE_CUSTOMER_QUERY + clause + " ORDER BY c.last_name, c.first_name, c.customer_id LIMIT 20", params))


@app.get("/intake/customers/<int:customer_id>/devices")
@editor_required
def intake_customer_devices(customer_id):
    if not get_row("SELECT customer_id FROM customers WHERE customer_id=%s", (customer_id,)):
        return jsonify(error="Customer not found."), 404
    return jsonify(devices=devices_for_customer(customer_id))


def save_intake(customer_mode, device_mode):
    if customer_mode not in {"new", "existing"} or device_mode not in {"new", "existing"}:
        raise FormError("Choose new or existing for the customer and device.")
    if customer_mode == "new" and device_mode == "existing":
        raise FormError("Choose an existing customer for a device already on file.")

    customer_fields = {spec["name"]: read_field(spec) for spec in INTAKE_CUSTOMER_FIELDS} if customer_mode == "new" else {}
    device_fields = {spec["name"]: read_field(spec) for spec in INTAKE_DEVICE_FIELDS} if device_mode == "new" else {}
    ticket = {spec["name"]: read_field(spec) for spec in INTAKE_TICKET_FIELDS}
    ticket["labor_charge"] = ticket["labor_charge"] if ticket["labor_charge"] is not None else Decimal("0.00")

    def write():
        if customer_mode == "new":
            customer_id = insert_row("customers", customer_fields)
        else:
            customer_id = whole_number(request.form.get("customer_id"), "Customer", minimum=1)
            if not get_row("SELECT customer_id FROM customers WHERE customer_id=%s FOR UPDATE", (customer_id,)):
                raise FormError("Choose a customer from the search results.")
        if device_mode == "new":
            device_id = insert_row("devices", {"customer_id": customer_id, **device_fields})
        else:
            device_id = whole_number(request.form.get("device_id"), "Device", minimum=1)
            device = get_row("SELECT customer_id FROM devices WHERE device_id=%s FOR UPDATE", (device_id,))
            if not device or device["customer_id"] != customer_id:
                raise FormError("Choose a device that belongs to the selected customer.")
        validate_new_assignment(ticket["assigned_employee_id"])
        return insert_row("repair_tickets", {"device_id": device_id, "status": "Open", "is_paid": 0, **ticket})

    return commit(write)


@app.route("/intake", methods=["GET", "POST"])
@editor_required
def intake():
    fields = INTAKE_CUSTOMER_FIELDS + INTAKE_DEVICE_FIELDS + INTAKE_TICKET_FIELDS
    values = {name: "" for name in ("customer_id", "device_id", "customer_query", *(spec["name"] for spec in fields))}
    values.update(customer_mode="new", device_mode="new")
    error = None
    if request.method == "POST":
        values = {name: request.form.get(name, "") for name in values}
        try:
            ticket_id = save_intake(values["customer_mode"], values["device_mode"])
            flash(f"Repair ticket #{ticket_id} opened.", "success")
            return redirect(url_for("detail", resource="tickets", record_id=ticket_id), code=303)
        except FormError as issue:
            error = str(issue)
    else:
        requested_customer = request.args.get("customer_id", type=int)
        requested_device = request.args.get("device_id", type=int)
        if requested_device is not None:
            device = get_row("SELECT customer_id FROM devices WHERE device_id=%s", (requested_device,))
            if not device:
                abort(404, "Device not found.")
            if requested_customer is not None and requested_customer != device["customer_id"]:
                abort(400, "The requested device belongs to a different customer.")
            values.update(device_mode="existing", device_id=requested_device)
            requested_customer = device["customer_id"]
        if requested_customer is not None:
            values.update(customer_mode="existing", customer_id=requested_customer)

    customer_devices = []
    selected_customer = None
    if values["customer_mode"] == "existing" and values["customer_id"]:
        try:
            customer_id = whole_number(values["customer_id"], "Customer", minimum=1)
        except FormError:
            customer_id = None
        if customer_id is not None:
            selected_customer = get_row(INTAKE_CUSTOMER_QUERY + " WHERE c.customer_id=%s", (customer_id,))
            if selected_customer:
                customer_devices = devices_for_customer(customer_id)
        if selected_customer is None and request.method == "GET":
            abort(404, "Customer not found.")
    if request.method == "GET" and customer_devices and not values["device_id"]:
        values["device_mode"] = "existing"
    assignees = [("", "Unassigned"), *technician_choices()]

    def visible(spec):
        return {**spec, "value": values[spec["name"]], "choices": assignees if spec["name"] == "assigned_employee_id" else spec["choices"]}

    return render_template(
        "intake.html", title="Open a repair ticket", description="Create or select the customer and device, then record the repair details.",
        error=error, values=values, customer_fields=[visible(spec) for spec in INTAKE_CUSTOMER_FIELDS],
        device_fields=[visible(spec) for spec in INTAKE_DEVICE_FIELDS], ticket_fields=[visible(spec) for spec in INTAKE_TICKET_FIELDS],
        selected_customer=selected_customer, devices=customer_devices,
    ), (400 if error else 200)


@app.route("/records/<resource>/new", methods=["GET", "POST"])
@editor_required
def create(resource):
    if resource == "tickets" and request.method == "GET":
        selections = {key: value for key in ("customer_id", "device_id")
                      if (value := request.args.get(key, type=int)) is not None}
        return redirect(url_for("intake", **selections))
    if resource == "tickets" and "customer_mode" in request.form:
        return intake()
    return record_form(resource)


@app.route("/records/<resource>/<int:record_id>/edit", methods=["GET", "POST"])
@editor_required
def edit(resource, record_id):
    return record_form(resource, record_id)


def lock_ticket(ticket_id):
    ticket = get_row("SELECT ticket_id, is_paid FROM repair_tickets WHERE ticket_id=%s FOR UPDATE", (ticket_id,))
    if not ticket:
        abort(404)
    if ticket["is_paid"]:
        raise FormError("Mark the ticket unpaid before changing its parts.")


@app.post("/tickets/<int:ticket_id>/parts")
@editor_required
def add_part(ticket_id):
    def write():
        item_id = whole_number(request.form.get("inventory_item_id"), "inventory item", minimum=1)
        quantity = whole_number(request.form.get("quantity"), "quantity", minimum=1)
        submitted_price = request.form.get("unit_price", "").strip()
        lock_ticket(ticket_id)
        inventory = get_row("SELECT stock_quantity, retail_price FROM inventory_items WHERE inventory_item_id=%s FOR UPDATE", (item_id,))
        if not inventory:
            raise FormError("Choose an inventory item from the list.")
        if quantity > inventory["stock_quantity"]:
            raise FormError(f"Only {inventory['stock_quantity']} units are in stock.")
        line = get_row("SELECT quantity, unit_price FROM repair_ticket_items WHERE ticket_id=%s AND inventory_item_id=%s", (ticket_id, item_id))
        if line:
            if submitted_price and price(submitted_price, "unit price") != line["unit_price"]:
                raise FormError("This ticket already has this part at a different unit price. Remove that line first to change the price.")
            execute("UPDATE repair_ticket_items SET quantity=quantity+%s WHERE ticket_id=%s AND inventory_item_id=%s", (quantity, ticket_id, item_id))
        else:
            unit_price = price(submitted_price, "unit price") if submitted_price else inventory["retail_price"]
            execute("INSERT INTO repair_ticket_items (ticket_id, inventory_item_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                    (ticket_id, item_id, quantity, unit_price))
        execute("UPDATE inventory_items SET stock_quantity=stock_quantity-%s WHERE inventory_item_id=%s", (quantity, item_id))

    try:
        commit(write)
        flash("Part added and stock updated.", "success")
    except FormError as issue:
        flash(str(issue), "error")
    return redirect(url_for("detail", resource="tickets", record_id=ticket_id), code=303)


@app.post("/tickets/<int:ticket_id>/parts/<int:item_id>/remove")
@editor_required
def remove_part(ticket_id, item_id):
    def write():
        lock_ticket(ticket_id)
        inventory = get_row("SELECT stock_quantity FROM inventory_items WHERE inventory_item_id=%s FOR UPDATE", (item_id,))
        line = get_row("SELECT quantity FROM repair_ticket_items WHERE ticket_id=%s AND inventory_item_id=%s", (ticket_id, item_id))
        if not inventory or not line:
            raise FormError("That part is already absent from this ticket.")
        if inventory["stock_quantity"] + line["quantity"] > 2147483647:
            raise FormError("Returning this part would exceed the stock limit.")
        execute("DELETE FROM repair_ticket_items WHERE ticket_id=%s AND inventory_item_id=%s", (ticket_id, item_id))
        execute("UPDATE inventory_items SET stock_quantity=stock_quantity+%s WHERE inventory_item_id=%s", (line["quantity"], item_id))

    try:
        commit(write)
        flash("Part removed and stock returned.", "success")
    except FormError as issue:
        flash(str(issue), "error")
    return redirect(url_for("detail", resource="tickets", record_id=ticket_id), code=303)


@app.post("/records/<resource>/<int:record_id>/photos")
@editor_required
def add_photo(resource, record_id):
    if resource not in PHOTO_TABLES:
        abort(404)
    find_record(resource, record_id)
    table, parent, _ = PHOTO_TABLES[resource]
    try:
        link = displayable_photo(read_field(field("image_url", "Photo URL", required=True, limit=2048)))
        caption = read_field(field("caption", "Caption", limit=255))
        if not link:
            raise FormError("Enter a valid HTTPS link to the photo.")
        commit(lambda: execute(f"INSERT INTO {table} ({parent}, image_url, caption) VALUES (%s,%s,%s)", (record_id, link, caption)))
        flash("Photo link saved.", "success")
    except ValueError as issue:
        flash(str(issue) if isinstance(issue, FormError) else "Enter a valid HTTPS photo URL.", "error")
    return redirect(url_for("detail", resource=resource, record_id=record_id), code=303)


LOGIN_ATTEMPTS = {}
LOGIN_LOCK = Lock()


@app.post("/demo/start")
def start_demo():
    if not demo_enabled:
        abort(404)
    if session.get("staff") or current_demo_schema():
        return redirect(url_for("dashboard"), code=303)
    browser_key = hmac.new(secret.encode(), session["csrf_token"].encode(), "sha256").hexdigest()[:16]
    try:
        with database_connection(None, demo=True, seed=True) as connection:
            name = private_schema(connection, browser_key)
    except DemoError as error:
        flash(str(error), "error")
    except (OSError, pymysql.err.MySQLError):
        app.logger.exception("Repair Buddy could not initialize a demo schema")
        flash("Unable to start the demo right now. Please try again in a moment.", "error")
    else:
        session.permanent = True
        session["demo_active"] = True
        session["demo_schema"] = name
        flash("Your interactive demo is ready. Changes are private to this browser.", "success")
    return redirect(url_for("dashboard"), code=303)


@app.post("/demo/leave")
def leave_demo():
    if session.pop("demo_active", None):
        session.pop("demo_schema", None)
        flash("You’re back to browsing the sample records.", "success")
    return redirect(url_for("dashboard"), code=303)


@app.cli.command("demo-prune")
def prune_demos():
    if not demo_enabled:
        raise click.ClickException("Interactive demos are disabled.")
    try:
        with database_connection(None, demo=True, seed=True) as connection:
            count = prune(connection)
    except DemoError as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Active and closing demo schemas: {count}")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("staff"):
        return redirect(url_for("dashboard"))
    error = None
    code = 200
    if request.method == "POST":
        client = request.remote_addr or "unknown"
        now = monotonic()
        with LOGIN_LOCK:
            for address in list(LOGIN_ATTEMPTS):
                if LOGIN_ATTEMPTS[address][1] < now:
                    LOGIN_ATTEMPTS.pop(address)
            count, expires = LOGIN_ATTEMPTS.get(client, (0, now + 900))
            if count >= 8 or len(LOGIN_ATTEMPTS) >= 2048 and client not in LOGIN_ATTEMPTS:
                return render_template("login.html", error="Too many attempts. Wait a few minutes and try again."), 429
            LOGIN_ATTEMPTS[client] = (count + 1, expires)
        password = request.form.get("password", "")
        if admin_hash and 0 < len(password) <= 512 and check_password_hash(admin_hash, password):
            with LOGIN_LOCK:
                LOGIN_ATTEMPTS.pop(client, None)
            session.clear()
            session.permanent = True
            session["staff"] = True
            return redirect(url_for("dashboard"), code=303)
        error, code = "The staff password was rejected.", 401
    return render_template("login.html", error=error), code


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"), code=303)


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def request_error(error):
    return render_template("error.html", title=error.name, message=error.description), error.code


@app.errorhandler(pymysql.err.OperationalError)
def unavailable(error):
    app.logger.error("Database request unavailable: SQL error %s", error.args[0])
    return render_template("error.html", title="Database unavailable", message="Please try again in a moment."), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8080")))
