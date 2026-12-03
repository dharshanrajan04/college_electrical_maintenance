import sqlite3
from datetime import datetime, timedelta
from flask import current_app, g
from werkzeug.security import generate_password_hash


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS administrators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    phone TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS electricians (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    phone TEXT,
    specialization TEXT NOT NULL DEFAULT 'General Electrical',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS floors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    block_id INTEGER NOT NULL,
    floor_number INTEGER NOT NULL,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE CASCADE,
    UNIQUE (block_id, floor_number)
);

CREATE TABLE IF NOT EXISTS classrooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    floor_id INTEGER NOT NULL,
    room_number TEXT NOT NULL,
    name TEXT NOT NULL,
    room_type TEXT NOT NULL DEFAULT 'Lecture Hall',
    capacity INTEGER NOT NULL DEFAULT 60,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (floor_id) REFERENCES floors(id) ON DELETE CASCADE,
    UNIQUE (floor_id, room_number)
);

CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    classroom_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    equipment_type TEXT NOT NULL CHECK (equipment_type IN ('Fan', 'Light', 'Projector', 'Other')),
    equipment_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'Working Properly' CHECK (status IN ('Working Properly', 'Not Working Properly', 'Not Working')),
    last_serviced_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (classroom_id) REFERENCES classrooms(id) ON DELETE CASCADE,
    UNIQUE (classroom_id, name)
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_code TEXT NOT NULL UNIQUE,
    block_id INTEGER NOT NULL,
    floor_id INTEGER NOT NULL,
    classroom_id INTEGER NOT NULL,
    equipment_id INTEGER NOT NULL,
    reported_by_admin_id INTEGER NOT NULL,
    problem_condition TEXT NOT NULL CHECK (problem_condition IN ('Not Working Properly', 'Not Working')),
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('Low', 'Medium', 'High', 'Emergency')),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Assigned', 'In Progress', 'Resolved')),
    assigned_electrician_id INTEGER,
    allow_duplicate INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    resolved_at TEXT,
    FOREIGN KEY (block_id) REFERENCES blocks(id) ON DELETE CASCADE,
    FOREIGN KEY (floor_id) REFERENCES floors(id) ON DELETE CASCADE,
    FOREIGN KEY (classroom_id) REFERENCES classrooms(id) ON DELETE CASCADE,
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE CASCADE,
    FOREIGN KEY (reported_by_admin_id) REFERENCES administrators(id),
    FOREIGN KEY (assigned_electrician_id) REFERENCES electricians(id)
);

CREATE TABLE IF NOT EXISTS complaint_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    electrician_id INTEGER NOT NULL,
    assigned_by_admin_id INTEGER,
    assignment_type TEXT NOT NULL CHECK (assignment_type IN ('Admin Assigned', 'Self Accepted')),
    notes TEXT,
    assigned_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    FOREIGN KEY (electrician_id) REFERENCES electricians(id),
    FOREIGN KEY (assigned_by_admin_id) REFERENCES administrators(id)
);

CREATE TABLE IF NOT EXISTS repair_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    electrician_id INTEGER NOT NULL,
    status_from TEXT NOT NULL,
    status_to TEXT NOT NULL,
    equipment_condition TEXT NOT NULL CHECK (equipment_condition IN ('Working Properly', 'Not Working Properly', 'Not Working')),
    repair_description TEXT NOT NULL,
    repair_notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    FOREIGN KEY (electrician_id) REFERENCES electricians(id)
);

CREATE TABLE IF NOT EXISTS maintenance_bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_code TEXT NOT NULL UNIQUE,
    complaint_id INTEGER NOT NULL,
    electrician_id INTEGER NOT NULL,
    block_id INTEGER NOT NULL,
    floor_id INTEGER NOT NULL,
    classroom_id INTEGER NOT NULL,
    equipment_id INTEGER NOT NULL,
    repair_description TEXT NOT NULL,
    spare_parts_cost REAL NOT NULL DEFAULT 0.0 CHECK (spare_parts_cost >= 0),
    labour_charges REAL NOT NULL DEFAULT 0.0 CHECK (labour_charges >= 0),
    additional_expenses REAL NOT NULL DEFAULT 0.0 CHECK (additional_expenses >= 0),
    total_amount REAL NOT NULL DEFAULT 0.0 CHECK (total_amount >= 0),
    repair_completion_date TEXT NOT NULL,
    remarks TEXT,
    status TEXT NOT NULL DEFAULT 'Submitted' CHECK (status IN ('Submitted', 'Approved', 'Rejected', 'Paid')),
    reviewed_by_admin_id INTEGER,
    review_notes TEXT,
    submitted_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    reviewed_at TEXT,
    paid_at TEXT,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    FOREIGN KEY (electrician_id) REFERENCES electricians(id),
    FOREIGN KEY (block_id) REFERENCES blocks(id),
    FOREIGN KEY (floor_id) REFERENCES floors(id),
    FOREIGN KEY (classroom_id) REFERENCES classrooms(id),
    FOREIGN KEY (equipment_id) REFERENCES equipment(id),
    FOREIGN KEY (reviewed_by_admin_id) REFERENCES administrators(id)
);

CREATE TABLE IF NOT EXISTS bill_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Spare Parts', 'Labour', 'Additional')),
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 1),
    unit_cost REAL NOT NULL DEFAULT 0.0 CHECK (unit_cost >= 0),
    subtotal REAL NOT NULL DEFAULT 0.0 CHECK (subtotal >= 0),
    FOREIGN KEY (bill_id) REFERENCES maintenance_bills(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_role TEXT NOT NULL CHECK (recipient_role IN ('admin', 'electrician')),
    recipient_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    link_url TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS maintenance_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER NOT NULL,
    complaint_id INTEGER,
    electrician_id INTEGER,
    bill_id INTEGER,
    event_type TEXT NOT NULL,
    condition_before TEXT,
    condition_after TEXT,
    details TEXT NOT NULL,
    cost REAL NOT NULL DEFAULT 0.0,
    recorded_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE CASCADE,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE SET NULL,
    FOREIGN KEY (electrician_id) REFERENCES electricians(id) ON DELETE SET NULL,
    FOREIGN KEY (bill_id) REFERENCES maintenance_bills(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_floors_block ON floors(block_id);
CREATE INDEX IF NOT EXISTS idx_classrooms_floor ON classrooms(floor_id);
CREATE INDEX IF NOT EXISTS idx_equipment_classroom ON equipment(classroom_id);
CREATE INDEX IF NOT EXISTS idx_equipment_status ON equipment(status);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_block ON complaints(block_id);
CREATE INDEX IF NOT EXISTS idx_complaints_electrician ON complaints(assigned_electrician_id);
CREATE INDEX IF NOT EXISTS idx_bills_status ON maintenance_bills(status);
CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_role, recipient_id, is_read);
CREATE INDEX IF NOT EXISTS idx_history_equipment ON maintenance_history(equipment_id);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE_PATH"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _create_standalone_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str):
    """Initialize SQLite schema and seed initial college structure & sample data idempotently."""
    conn = _create_standalone_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        _seed_initial_data(conn)
        conn.execute("DELETE FROM notifications WHERE category = 'billing' OR link_url LIKE '%/billing%' OR link_url LIKE '%/bills%'")
        conn.commit()
    finally:
        conn.close()


def _seed_initial_data(conn: sqlite3.Connection):
    cur = conn.cursor()

    # 1. Default Administrator
    admin_count = cur.execute("SELECT COUNT(*) FROM administrators").fetchone()[0]
    if admin_count == 0:
        cur.execute(
            """
            INSERT INTO administrators (username, password_hash, full_name, email, phone)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "admin",
                generate_password_hash("Admin@123"),
                "Dr. Suresh Menon",
                "admin.maintenance@apexcollege.edu",
                "+91-98450-10001",
            ),
        )

    admin_id = cur.execute("SELECT id FROM administrators ORDER BY id ASC LIMIT 1").fetchone()[0]

    # 2. Sample Electricians
    elec_count = cur.execute("SELECT COUNT(*) FROM electricians").fetchone()[0]
    if elec_count == 0:
        electricians_seed = [
            ("rajesh", "Elec@123", "Rajesh Kumar", "rajesh.k@apexcollege.edu", "+91-98450-20101", "Power & Ceiling Fans", 1),
            ("anitha", "Elec@123", "Anitha Sharma", "anitha.s@apexcollege.edu", "+91-98450-20102", "LED Lighting & Circuits", 1),
            ("vikram", "Elec@123", "Vikram Nair", "vikram.n@apexcollege.edu", "+91-98450-20103", "Projectors & Smart Boards", 1),
        ]
        for uname, pwd, fname, email, phone, spec, active in electricians_seed:
            cur.execute(
                """
                INSERT INTO electricians (username, password_hash, full_name, email, phone, specialization, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (uname, generate_password_hash(pwd), fname, email, phone, spec, active),
            )

    # 3. College Structure: 4 Blocks -> 4 Floors -> 10 Classrooms -> 9 Equipment items
    block_count = cur.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
    if block_count == 0:
        blocks_meta = [
            ("A", "Block A", "Computer Science & Main Academic Wing"),
            ("B", "Block B", "Electronics & Electrical Engineering Wing"),
            ("C", "Block C", "Mechanical & Civil Engineering Wing"),
            ("D", "Block D", "Basic Sciences & Auditorium Complex"),
        ]
        floors_meta = [
            (0, "Ground Floor"),
            (1, "First Floor"),
            (2, "Second Floor"),
            (3, "Third Floor"),
        ]
        equipment_template = [
            ("Fan 1", "Fan", "FAN1"),
            ("Fan 2", "Fan", "FAN2"),
            ("Fan 3", "Fan", "FAN3"),
            ("Fan 4", "Fan", "FAN4"),
            ("Light 1", "Light", "LGT1"),
            ("Light 2", "Light", "LGT2"),
            ("Light 3", "Light", "LGT3"),
            ("Light 4", "Light", "LGT4"),
            ("Projector 1", "Projector", "PRJ1"),
        ]

        for b_code, b_name, b_desc in blocks_meta:
            cur.execute(
                "INSERT INTO blocks (code, name, description) VALUES (?, ?, ?)",
                (b_code, b_name, b_desc),
            )
            block_id = cur.lastrowid

            for f_num, f_name in floors_meta:
                cur.execute(
                    "INSERT INTO floors (block_id, floor_number, name) VALUES (?, ?, ?)",
                    (block_id, f_num, f_name),
                )
                floor_id = cur.lastrowid

                for idx in range(1, 11):
                    room_num = f"{f_num}{idx:02d}"
                    room_name = f"Classroom {room_num}"
                    room_type = "Seminar Hall" if idx == 10 else ("Smart Classroom" if idx <= 3 else "Lecture Hall")
                    capacity = 90 if idx == 10 else 60
                    cur.execute(
                        """
                        INSERT INTO classrooms (floor_id, room_number, name, room_type, capacity)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (floor_id, room_num, room_name, room_type, capacity),
                    )
                    classroom_id = cur.lastrowid

                    for eq_name, eq_type, eq_short in equipment_template:
                        eq_code = f"BLK-{b_code}-{room_num}-{eq_short}"
                        cur.execute(
                            """
                            INSERT INTO equipment (classroom_id, name, equipment_type, equipment_code, status)
                            VALUES (?, ?, ?, ?, 'Working Properly')
                            """,
                            (classroom_id, eq_name, eq_type, eq_code),
                        )

        conn.commit()
        _seed_sample_operations(conn, admin_id)

    conn.commit()


def _seed_sample_operations(conn: sqlite3.Connection, admin_id: int):
    """Create realistic sample complaints, repairs, bills, history, and notifications."""
    cur = conn.cursor()
    now = datetime.now()

    def dt_str(days_ago: int, hours_offset: int = 0) -> str:
        return (now - timedelta(days=days_ago, hours=hours_offset)).strftime("%Y-%m-%d %H:%M:%S")

    def d_str(days_ago: int) -> str:
        return (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")

    rajesh_id = cur.execute("SELECT id FROM electricians WHERE username = 'rajesh'").fetchone()[0]
    anitha_id = cur.execute("SELECT id FROM electricians WHERE username = 'anitha'").fetchone()[0]
    vikram_id = cur.execute("SELECT id FROM electricians WHERE username = 'vikram'").fetchone()[0]

    def get_eq(b_code: str, room_num: str, eq_name: str):
        row = cur.execute(
            """
            SELECT e.id AS equipment_id, c.id AS classroom_id, f.id AS floor_id, b.id AS block_id
            FROM equipment e
            JOIN classrooms c ON e.classroom_id = c.id
            JOIN floors f ON c.floor_id = f.id
            JOIN blocks b ON f.block_id = b.id
            WHERE b.code = ? AND c.room_number = ? AND e.name = ?
            """,
            (b_code, room_num, eq_name),
        ).fetchone()
        return row

    sample_cases = [
        # 1. Resolved + Paid
        {
            "code": "CMP-2026-0001",
            "loc": ("A", "001", "Fan 2"),
            "cond": "Not Working",
            "desc": "Ceiling fan motor jammed and emitting humming sound without rotating.",
            "priority": "High",
            "status": "Resolved",
            "elec_id": rajesh_id,
            "created": dt_str(24, 3),
            "updated": dt_str(22, 1),
            "resolved": dt_str(22, 1),
            "eq_final": "Working Properly",
            "repair_desc": "Replaced burnt 2.5uF capacitor and lubricated ball bearings.",
            "repair_notes": "Tested at all 5 regulator speeds for 20 minutes.",
            "bill": ("BILL-2026-0001", 320.0, 250.0, 50.0, d_str(22), "Paid", "Approved and settled via petty cash."),
        },
        # 2. Resolved + Paid
        {
            "code": "CMP-2026-0002",
            "loc": ("B", "103", "Projector 1"),
            "cond": "Not Working",
            "desc": "Projector fails to power on; power indicator blinking amber.",
            "priority": "Emergency",
            "status": "Resolved",
            "elec_id": vikram_id,
            "created": dt_str(18, 4),
            "updated": dt_str(17, 2),
            "resolved": dt_str(17, 2),
            "eq_final": "Working Properly",
            "repair_desc": "Replaced faulty PSU ballast fuse and cleaned clogged thermal intake filter.",
            "repair_notes": "HDMI & VGA signal verified with podium desktop.",
            "bill": ("BILL-2026-0002", 1850.0, 600.0, 150.0, d_str(17), "Paid", "Original spare invoice attached."),
        },
        # 3. Resolved + Approved (awaiting payment)
        {
            "code": "CMP-2026-0003",
            "loc": ("C", "202", "Light 3"),
            "cond": "Not Working Properly",
            "desc": "LED tube batten flickering intermittently during morning lectures.",
            "priority": "Medium",
            "status": "Resolved",
            "elec_id": anitha_id,
            "created": dt_str(10, 5),
            "updated": dt_str(9, 1),
            "resolved": dt_str(9, 1),
            "eq_final": "Working Properly",
            "repair_desc": "Replaced degraded LED driver module and tightened loose neutral terminal.",
            "repair_notes": "Voltage measured steady at 231V.",
            "bill": ("BILL-2026-0003", 480.0, 200.0, 0.0, d_str(9), "Approved", "Verified by maintenance office."),
        },
        # 4. Resolved + Submitted (awaiting admin review)
        {
            "code": "CMP-2026-0004",
            "loc": ("D", "105", "Fan 4"),
            "cond": "Not Working",
            "desc": "Fan regulator burnt out and fan stopped completely.",
            "priority": "High",
            "status": "Resolved",
            "elec_id": rajesh_id,
            "created": dt_str(5, 2),
            "updated": dt_str(3, 4),
            "resolved": dt_str(3, 4),
            "eq_final": "Working Properly",
            "repair_desc": "Installed new step-type modular regulator and rewired switchboard jumper.",
            "repair_notes": "Switchboard faceplate secured.",
            "bill": ("BILL-2026-0004", 290.0, 200.0, 40.0, d_str(3), "Submitted", None),
        },
        # 5. In Progress (equipment yellow)
        {
            "code": "CMP-2026-0005",
            "loc": ("A", "101", "Light 2"),
            "cond": "Not Working Properly",
            "desc": "Light is flickering continuously and dims every few minutes.",
            "priority": "High",
            "status": "In Progress",
            "elec_id": anitha_id,
            "created": dt_str(2, 6),
            "updated": dt_str(1, 2),
            "resolved": None,
            "eq_final": "Not Working Properly",
            "repair_desc": "Inspected ceiling junction box; ordered replacement 22W LED driver.",
            "repair_notes": "Temporary isolation done on light sub-circuit.",
            "bill": None,
        },
        # 6. Assigned (equipment red)
        {
            "code": "CMP-2026-0006",
            "loc": ("B", "004", "Projector 1"),
            "cond": "Not Working",
            "desc": "Projector lamp warning LED solid red; no image output.",
            "priority": "Emergency",
            "status": "Assigned",
            "elec_id": vikram_id,
            "created": dt_str(1, 5),
            "updated": dt_str(1, 3),
            "resolved": None,
            "eq_final": "Not Working",
            "repair_desc": None,
            "repair_notes": None,
            "bill": None,
        },
        # 7. Pending (unassigned, equipment red)
        {
            "code": "CMP-2026-0007",
            "loc": ("C", "301", "Fan 1"),
            "cond": "Not Working",
            "desc": "Fan does not spin even when switch and regulator are turned to max.",
            "priority": "Medium",
            "status": "Pending",
            "elec_id": None,
            "created": dt_str(0, 4),
            "updated": dt_str(0, 4),
            "resolved": None,
            "eq_final": "Not Working",
            "repair_desc": None,
            "repair_notes": None,
            "bill": None,
        },
        # 8. Pending (unassigned, equipment yellow)
        {
            "code": "CMP-2026-0008",
            "loc": ("D", "207", "Light 4"),
            "cond": "Not Working Properly",
            "desc": "Light output is at 40% brightness with mild buzzing noise.",
            "priority": "Low",
            "status": "Pending",
            "elec_id": None,
            "created": dt_str(0, 2),
            "updated": dt_str(0, 2),
            "resolved": None,
            "eq_final": "Not Working Properly",
            "repair_desc": None,
            "repair_notes": None,
            "bill": None,
        },
    ]

    for case in sample_cases:
        loc = get_eq(*case["loc"])
        cur.execute(
            """
            INSERT INTO complaints (
                complaint_code, block_id, floor_id, classroom_id, equipment_id,
                reported_by_admin_id, problem_condition, description, priority,
                status, assigned_electrician_id, created_at, updated_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case["code"],
                loc["block_id"],
                loc["floor_id"],
                loc["classroom_id"],
                loc["equipment_id"],
                admin_id,
                case["cond"],
                case["desc"],
                case["priority"],
                case["status"],
                case["elec_id"],
                case["created"],
                case["updated"],
                case["resolved"],
            ),
        )
        complaint_id = cur.lastrowid

        # Sync equipment status
        last_serviced = case["resolved"] if case["eq_final"] == "Working Properly" else None
        cur.execute(
            "UPDATE equipment SET status = ?, last_serviced_at = ? WHERE id = ?",
            (case["eq_final"], last_serviced, loc["equipment_id"]),
        )

        # History: Complaint Registered
        cur.execute(
            """
            INSERT INTO maintenance_history (
                equipment_id, complaint_id, event_type, condition_before, condition_after, details, recorded_at
            ) VALUES (?, ?, 'Complaint Registered', 'Working Properly', ?, ?, ?)
            """,
            (loc["equipment_id"], complaint_id, case["cond"], f"{case['code']}: {case['desc']}", case["created"]),
        )

        # Assignment record if assigned
        if case["elec_id"]:
            cur.execute(
                """
                INSERT INTO complaint_assignments (
                    complaint_id, electrician_id, assigned_by_admin_id, assignment_type, notes, assigned_at
                ) VALUES (?, ?, ?, 'Admin Assigned', 'Assigned based on equipment specialization.', ?)
                """,
                (complaint_id, case["elec_id"], admin_id, case["created"]),
            )

        # Repair update if applicable
        if case["repair_desc"]:
            cur.execute(
                """
                INSERT INTO repair_updates (
                    complaint_id, electrician_id, status_from, status_to,
                    equipment_condition, repair_description, repair_notes, created_at
                ) VALUES (?, ?, 'Assigned', ?, ?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    case["elec_id"],
                    case["status"],
                    case["eq_final"],
                    case["repair_desc"],
                    case["repair_notes"],
                    case["updated"],
                ),
            )
            cur.execute(
                """
                INSERT INTO maintenance_history (
                    equipment_id, complaint_id, electrician_id, event_type,
                    condition_before, condition_after, details, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    loc["equipment_id"],
                    complaint_id,
                    case["elec_id"],
                    "Complaint Resolved" if case["status"] == "Resolved" else "Repair Started",
                    case["cond"],
                    case["eq_final"],
                    case["repair_desc"],
                    case["updated"],
                ),
            )

        # Bill if applicable
        if case["bill"]:
            b_code, parts, labour, extra, comp_date, b_status, rev_notes = case["bill"]
            total = round(parts + labour + extra, 2)
            reviewed_by = admin_id if b_status in ("Approved", "Paid", "Rejected") else None
            reviewed_at = case["resolved"] if reviewed_by else None
            paid_at = case["resolved"] if b_status == "Paid" else None

            cur.execute(
                """
                INSERT INTO maintenance_bills (
                    bill_code, complaint_id, electrician_id, block_id, floor_id, classroom_id, equipment_id,
                    repair_description, spare_parts_cost, labour_charges, additional_expenses, total_amount,
                    repair_completion_date, remarks, status, reviewed_by_admin_id, review_notes,
                    submitted_at, reviewed_at, paid_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    b_code,
                    complaint_id,
                    case["elec_id"],
                    loc["block_id"],
                    loc["floor_id"],
                    loc["classroom_id"],
                    loc["equipment_id"],
                    case["repair_desc"],
                    parts,
                    labour,
                    extra,
                    total,
                    comp_date,
                    case["repair_notes"],
                    b_status,
                    reviewed_by,
                    rev_notes,
                    case["resolved"],
                    reviewed_at,
                    paid_at,
                ),
            )
            bill_id = cur.lastrowid

            # Sample bill items
            if parts > 0:
                cur.execute(
                    """
                    INSERT INTO bill_items (bill_id, item_name, category, quantity, unit_cost, subtotal)
                    VALUES (?, 'Electrical Replacement Component', 'Spare Parts', 1, ?, ?)
                    """,
                    (bill_id, parts, parts),
                )
            if labour > 0:
                cur.execute(
                    """
                    INSERT INTO bill_items (bill_id, item_name, category, quantity, unit_cost, subtotal)
                    VALUES (?, 'Technician Repair Service', 'Labour', 1, ?, ?)
                    """,
                    (bill_id, labour, labour),
                )
            if extra > 0:
                cur.execute(
                    """
                    INSERT INTO bill_items (bill_id, item_name, category, quantity, unit_cost, subtotal)
                    VALUES (?, 'Consumables & Insulation', 'Additional', 1, ?, ?)
                    """,
                    (bill_id, extra, extra),
                )

            cur.execute(
                """
                INSERT INTO maintenance_history (
                    equipment_id, complaint_id, electrician_id, bill_id, event_type,
                    condition_before, condition_after, details, cost, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    loc["equipment_id"],
                    complaint_id,
                    case["elec_id"],
                    bill_id,
                    f"Bill {b_status}",
                    case["eq_final"],
                    case["eq_final"],
                    f"{b_code} ({b_status}) - Total ₹{total:.2f}",
                    total,
                    case["resolved"],
                ),
            )

    # Sample notifications
    sample_notifications = [
        ("admin", admin_id, "New Maintenance Bill Submitted", "Rajesh Kumar submitted BILL-2026-0004 (₹530.00) for Fan 4 in Block D Classroom 105.", "billing", "/admin/billing", 0, dt_str(3, 4)),
        ("admin", admin_id, "New Complaint Registered", "CMP-2026-0007 registered for Fan 1 in Block C Classroom 301.", "complaint", "/admin/complaints/7", 0, dt_str(0, 4)),
        ("admin", admin_id, "New Complaint Registered", "CMP-2026-0008 registered for Light 4 in Block D Classroom 207.", "complaint", "/admin/complaints/8", 0, dt_str(0, 2)),
        ("electrician", vikram_id, "New Complaint Assigned", "Emergency complaint CMP-2026-0006 (Block B, Classroom 004, Projector 1) has been assigned to you.", "assignment", "/electrician/complaints/6", 0, dt_str(1, 3)),
        ("electrician", anitha_id, "Bill Approved", "Your maintenance bill BILL-2026-0003 (₹680.00) was approved by the administrator.", "billing", "/electrician/bills/3", 0, dt_str(8, 1)),
        ("electrician", rajesh_id, "Bill Paid", "Your maintenance bill BILL-2026-0001 (₹620.00) has been marked as Paid.", "billing", "/electrician/bills/1", 1, dt_str(21, 1)),
    ]
    for role, rid, title, msg, cat, link, is_read, created in sample_notifications:
        cur.execute(
            """
            INSERT INTO notifications (recipient_role, recipient_id, title, message, category, link_url, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (role, rid, title, msg, cat, link, is_read, created),
        )
