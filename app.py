from flask import Flask, request, jsonify
import sqlite3

app = Flask(__name__)

# ------------------------
# Database setup
# ------------------------

def get_db():
    conn = sqlite3.connect('caregiver_system.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Extended users table for students and caregiver
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT UNIQUE,
            password   TEXT,
            role       TEXT,
            full_name  TEXT,
            cvv_id     TEXT,
            department TEXT,
            year       TEXT,
            phone      TEXT,
            email      TEXT,
            gender     TEXT
        )
    ''')

    # Token table with richer status
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tokens (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id    INTEGER,             -- FK to users.id (student)
            priority      TEXT,
            concern       TEXT,
            preferred_date TEXT,
            preferred_time TEXT,
            history       TEXT,
            symptoms      TEXT,
            medication    TEXT,
            confidentiality BOOLEAN,
            status        TEXT,                -- Pending / Accepted / In Progress / Completed / Hold / Declined
            caregiver_id  INTEGER,            -- FK to users.id (caregiver)
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Caregiver notes (visit history)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS caregiver_notes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            token_id    INTEGER,
            caregiver_id INTEGER,
            note        TEXT,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Built-in caregiver user
    cursor.execute('''
        INSERT OR IGNORE INTO users (
            username, password, role, full_name
        ) VALUES (?, ?, ?, ?)
    ''', ('keerthi', '3639', 'caregiver', 'Built-in Caregiver'))

    conn.commit()
    conn.close()

init_db()

# ------------------------
# Static pages
# ------------------------

@app.route('/')
def home():
    with open('login.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/register')
def register_page():
    with open('register.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/dashboard')
def dashboard():
    with open('dashboard.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/caregiver-dashboard')
def caregiver_dashboard_page():
    with open('caregiver-dashboard.html', 'r', encoding='utf-8') as f:
        return f.read()

# ------------------------
# Registration & login
# ------------------------

@app.route('/register', methods=['POST'])
def register_user():
    data = request.json

    username   = data.get('username')
    password   = data.get('password')
    role       = data.get('role')

    full_name  = data.get('full_name')
    cvv_id     = data.get('cvv_id')
    department = data.get('department')
    year       = data.get('year')
    phone      = data.get('phone')
    email      = data.get('email')
    gender     = data.get('gender')

    # Basic required checks
    if not username or not password or not role:
        return jsonify({"error": "Username, password and role are required"}), 400

    # Extra required fields
    if not full_name or not cvv_id or not department or not year or not phone or not email or not gender:
        return jsonify({"error": "All fields are required"}), 400

    # Password length rule
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long"}), 400

    # Block caregiver registration from form
    if role == 'caregiver':
        return jsonify({
            "error": "Caregiver registration is not allowed. Only students can register."
        }), 400

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute('''
            INSERT INTO users (
                username, password, role,
                full_name, cvv_id, department, year,
                phone, email, gender
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            username, password, role,
            full_name, cvv_id, department, year,
            phone, email, gender
        ))
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return jsonify({
            "message": "Registration successful! You can now login as a student.",
            "user_id": user_id,
            "username": username
        })
    except Exception:
        conn.close()
        return jsonify({"error": "Username already exists"}), 400

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, username, role, full_name
        FROM users
        WHERE username = ? AND password = ?
    ''', (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        # Block other caregiver logins
        if user['role'] == 'caregiver' and username != 'keerthi':
            return jsonify({
                "error": "Caregiver login is not allowed. Only the built-in caregiver account can access."
            }), 401

        return jsonify({
            "message": "Login successful",
            "user_id": user['id'],
            "username": user['username'],
            "role": user['role'],
            "full_name": user['full_name']
        })

    return jsonify({"error": "Invalid username or password. Please register first."}), 401

# ------------------------
# Token APIs (student + caregiver)
# ------------------------

@app.route('/create-token', methods=['POST'])
def create_token():
    data = request.json

    student_id     = data.get('student_id')      # this will be users.id for the student
    priority       = data.get('priority')
    concern        = data.get('concern')
    preferred_date = data.get('preferred_date')
    preferred_time = data.get('preferred_time')
    history        = data.get('history')
    symptoms       = data.get('symptoms')
    medication     = data.get('medication')
    confidentiality = data.get('confidentiality', False)

    if not student_id or not priority or not concern:
        return jsonify({"error": "student_id, priority, and concern are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO tokens (
            student_id, priority, concern, preferred_date, preferred_time,
            history, symptoms, medication, confidentiality, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
    ''', (
        student_id, priority, concern, preferred_date, preferred_time,
        history, symptoms, medication, confidentiality
    ))
    conn.commit()
    token_id = cursor.lastrowid
    conn.close()

    return jsonify({
        "message": "Token created successfully",
        "token_id": token_id
    })

@app.route('/get-tokens', methods=['GET'])
def get_tokens():
    role    = request.args.get('role')
    user_id = request.args.get('user_id')

    conn = get_db()
    cursor = conn.cursor()

    if role == 'student':
        # student_id is users.id
        cursor.execute('''
            SELECT t.id, t.student_id, t.priority, t.concern, t.preferred_date, t.preferred_time,
                   t.history, t.symptoms, t.medication, t.confidentiality,
                   t.status, t.caregiver_id, t.created_at
            FROM tokens t
            WHERE t.student_id = ?
            ORDER BY t.created_at DESC
        ''', (user_id,))
    else:  # caregiver
        cursor.execute('''
            SELECT t.id, t.student_id, t.priority, t.concern, t.preferred_date, t.preferred_time,
                   t.history, t.symptoms, t.medication, t.confidentiality,
                   t.status, t.caregiver_id, t.created_at,
                   u.full_name, u.cvv_id, u.department, u.year
            FROM tokens t
            LEFT JOIN users u ON t.student_id = u.id
            WHERE t.caregiver_id = ? OR t.caregiver_id IS NULL
            ORDER BY t.created_at DESC
        ''', (user_id,))

    tokens = cursor.fetchall()
    conn.close()
    return jsonify({"tokens": [dict(token) for token in tokens]})

@app.route('/update-token-status', methods=['POST'])
def update_token_status():
    data        = request.json
    token_id    = data.get('token_id')
    caregiver_id = data.get('caregiver_id')
    status      = data.get('status')  # Accepted / In Progress / Completed / Hold / Declined

    if not token_id or not status:
        return jsonify({"error": "token_id and status are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE tokens
        SET status = ?, caregiver_id = ?
        WHERE id = ?
    ''', (status, caregiver_id, token_id))
    conn.commit()
    conn.close()

    return jsonify({"message": f"Token status updated to {status}"})


# ------------------------
# Notes & visit summary
# ------------------------

@app.route('/add-notes', methods=['POST'])
def add_notes():
    data        = request.json
    token_id    = data.get('token_id')
    caregiver_id = data.get('caregiver_id')
    note        = data.get('note')

    if not token_id or not caregiver_id or not note:
        return jsonify({"error": "token_id, caregiver_id, and note are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO caregiver_notes (token_id, caregiver_id, note)
        VALUES (?, ?, ?)
    ''', (token_id, caregiver_id, note))
    conn.commit()
    note_id = cursor.lastrowid
    conn.close()

    return jsonify({"message": "Note added successfully", "note_id": note_id})

@app.route('/get-notes', methods=['GET'])
def get_notes():
    token_id = request.args.get('token_id')
    if not token_id:
        return jsonify({"error": "token_id required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, token_id, caregiver_id, note, created_at
        FROM caregiver_notes
        WHERE token_id = ?
        ORDER BY created_at ASC
    ''', (token_id,))
    notes = cursor.fetchall()
    conn.close()

    return jsonify({"notes": [dict(note) for note in notes]})

# ------------------------
# Search & summary APIs
# ------------------------

@app.route('/search-tokens', methods=['GET'])
def search_tokens():
    student_search = request.args.get('student_search', '').strip()

    conn = get_db()
    cursor = conn.cursor()

    base_sql = '''
        SELECT t.id, t.student_id, t.priority, t.concern,
               t.preferred_date, t.preferred_time,
               t.history, t.symptoms, t.medication,
               t.confidentiality, t.status, t.caregiver_id, t.created_at,
               u.full_name, u.cvv_id, u.department, u.year
        FROM tokens t
        LEFT JOIN users u ON t.student_id = u.id
        WHERE 1 = 1
    '''
    params = []

    if student_search:
        base_sql += ' AND (u.full_name LIKE ? OR u.cvv_id LIKE ?)'
        like = f'%{student_search}%'
        params.extend([like, like])

    base_sql += ' ORDER BY t.created_at DESC'

    cursor.execute(base_sql, params)
    rows = cursor.fetchall()
    conn.close()

    return jsonify({"tokens": [dict(row) for row in rows]})

@app.route('/monthly-summary', methods=['GET'])
def monthly_summary():
    conn = get_db()
    cursor = conn.cursor()

    # Total registrations (students)
    cursor.execute('''
        SELECT COUNT(*) AS total_registrations
        FROM users
        WHERE role = 'student'
    ''')
    total_reg = cursor.fetchone()['total_registrations']

    # Total accepted
    cursor.execute('''
        SELECT COUNT(*) AS total_accepted
        FROM tokens
        WHERE status = 'Accepted'
    ''')
    total_accepted = cursor.fetchone()['total_accepted']

    # Total hold
    cursor.execute('''
        SELECT COUNT(*) AS total_hold
        FROM tokens
        WHERE status = 'Hold'
    ''')
    total_hold = cursor.fetchone()['total_hold']

    # Total completed
    cursor.execute('''
        SELECT COUNT(*) AS total_completed
        FROM tokens
        WHERE status = 'Completed'
    ''')
    total_completed = cursor.fetchone()['total_completed']

    conn.close()

    return jsonify({
        "total_registrations": total_reg,
        "total_accepted": total_accepted,
        "total_hold": total_hold,
        "total_completed": total_completed
    })

# ------------------------
# Run server
# ------------------------

if __name__ == '__main__':
    print("🚀 Server running on http://localhost:5000")
    print("👤 Built-in Caregiver: username = keerthi, password = 3639")
    print("❌ Caregiver registration from form is BLOCKED")
    print("✅ Only students can register from the UI")
    app.run(port=5000, debug=True)
