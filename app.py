from flask import Flask, request, jsonify
import sqlite3


app = Flask(__name__)


# Serve login page
@app.route('/')
def home():
    with open('login.html', 'r') as f:
        return f.read()


# Serve registration page
@app.route('/register')
def register_page():
    with open('register.html', 'r') as f:
        return f.read()


# Serve student dashboard
@app.route('/dashboard')
def dashboard():
    with open('dashboard.html', 'r') as f:
        return f.read()


# Serve caregiver dashboard
@app.route('/caregiver-dashboard')
def caregiver_dashboard():
    with open('caregiver-dashboard.html', 'r') as f:
        return f.read()


# Database connection function
def get_db():
    conn = sqlite3.connect('caregiver_system.db')
    conn.row_factory = sqlite3.Row
    return conn


# Initialize database with built-in caregiver
def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    ''')
    
    # Create tokens table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            priority TEXT,
            concern TEXT,
            preferred_date TEXT,
            preferred_time TEXT,
            alternative_date TEXT,
            alternative_time TEXT,
            other_points TEXT,
            history TEXT,
            symptoms TEXT,
            medication TEXT,
            confidentiality BOOLEAN,
            status TEXT,
            caregiver_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create caregiver_notes table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS caregiver_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token_id INTEGER,
            caregiver_id INTEGER,
            note TEXT
        )
    ''')
    
    # Insert built-in caregiver user (keerthi) if not exists
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, role) 
        VALUES (?, ?, ?)
    ''', ('keerthi', '3639', 'caregiver'))
    
    conn.commit()
    conn.close()


# Initialize database on startup
init_db()


# Register API - BLOCK CAREGIVER REGISTRATION
@app.route('/register', methods=['POST'])
def register_user():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    role = data.get('role')
    
    if not username or not password or not role:
        return jsonify({"error": "All fields required"}), 400
    
    # ❌ BLOCK CAREGIVER REGISTRATION
    if role == 'caregiver':
        return jsonify({
            "error": "Caregiver registration is not allowed. Only students can register."
        }), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO users (username, password, role) 
            VALUES (?, ?, ?)
        ''', (username, password, role))
        conn.commit()
        conn.close()
        
        return jsonify({
            "message": "Registration successful! You can now login as a student.", 
            "username": username
        })
    except Exception as e:
        conn.close()
        return jsonify({"error": "Username already exists"}), 400


# Login API - BLOCK CAREGIVER LOGIN (except built-in keerthi)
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
        SELECT id, username, role FROM users 
        WHERE username = ? AND password = ?
    ''', (username, password))
    
    user = cursor.fetchone()
    conn.close()
    
    if user:
        # ❌ BLOCK CAREGIVER LOGIN (except built-in keerthi)
        if user[2] == 'caregiver' and username != 'keerthi':
            return jsonify({
                "error": "Caregiver login is not allowed. Only the built-in caregiver account can access."
            }), 401
        
        return jsonify({
            "message": "Login successful",
            "user_id": user[0],
            "username": user[1],
            "role": user[2]
        })
    else:
        return jsonify({"error": "Invalid username or password. Please register first."}), 401


# Create Token API
@app.route('/create-token', methods=['POST'])
def create_token():
    data = request.json
    student_id = data.get('student_id')
    priority = data.get('priority')
    concern = data.get('concern')
    preferred_date = data.get('preferred_date')
    preferred_time = data.get('preferred_time')
    alternative_date = data.get('alternative_date')
    alternative_time = data.get('alternative_time')
    other_points = data.get('other_points')
    history = data.get('history')
    symptoms = data.get('symptoms')
    medication = data.get('medication')
    confidentiality = data.get('confidentiality', False)
    
    if not student_id or not priority or not concern:
        return jsonify({"error": "student_id, priority, and concern required"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO tokens (student_id, priority, concern, preferred_date, preferred_time, 
                           alternative_date, alternative_time, other_points, history, symptoms, 
                           medication, confidentiality, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
    ''', (student_id, priority, concern, preferred_date, preferred_time,
          alternative_date, alternative_time, other_points, history, symptoms,
          medication, confidentiality))
    
    conn.commit()
    token_id = cursor.lastrowid
    conn.close()
    
    return jsonify({
        "message": "Token created successfully",
        "token_id": token_id
    })


# Get All Tokens API
@app.route('/get-tokens', methods=['GET'])
def get_tokens():
    role = request.args.get('role')
    user_id = request.args.get('user_id')
    
    conn = get_db()
    cursor = conn.cursor()
    
    if role == 'student':
        cursor.execute('''
            SELECT id, student_id, priority, concern, preferred_date, preferred_time,
                   alternative_date, alternative_time, other_points, history, symptoms,
                   medication, confidentiality, status, caregiver_id, created_at
            FROM tokens WHERE student_id = ?
        ''', (user_id,))
    else:
        cursor.execute('''
            SELECT id, student_id, priority, concern, preferred_date, preferred_time,
                   alternative_date, alternative_time, other_points, history, symptoms,
                   medication, confidentiality, status, caregiver_id, created_at
            FROM tokens WHERE caregiver_id = ? OR caregiver_id IS NULL
        ''', (user_id,))
    
    tokens = cursor.fetchall()
    conn.close()
    
    return jsonify({"tokens": [dict(token) for token in tokens]})


# Update Token Status API
@app.route('/update-token-status', methods=['POST'])
def update_token_status():
    data = request.json
    token_id = data.get('token_id')
    caregiver_id = data.get('caregiver_id')
    status = data.get('status')
    
    if not token_id or not status:
        return jsonify({"error": "token_id and status required"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE tokens SET status = ?, caregiver_id = ? WHERE id = ?
    ''', (status, caregiver_id, token_id))
    
    conn.commit()
    conn.close()
    
    return jsonify({"message": f"Token status updated to {status}"})


# Add Caregiver Notes API
@app.route('/add-notes', methods=['POST'])
def add_notes():
    data = request.json
    token_id = data.get('token_id')
    caregiver_id = data.get('caregiver_id')
    note = data.get('note')
    
    if not token_id or not caregiver_id or not note:
        return jsonify({"error": "token_id, caregiver_id, and note required"}), 400
    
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


# Close Token API
@app.route('/close-token', methods=['POST'])
def close_token():
    data = request.json
    token_id = data.get('token_id')
    
    if not token_id:
        return jsonify({"error": "token_id required"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE tokens SET status = 'Closed' WHERE id = ?
    ''', (token_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({"message": "Token closed successfully"})


# Run the server
if __name__ == '__main__':
    print("🚀 Server running on http://localhost:5000")
    print("👤 Built-in Caregiver: username = keerthi, password = 3639")
    print("❌ Caregiver registration and login are BLOCKED")
    print("✅ Only students can register")
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
