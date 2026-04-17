# app.py
from flask import Flask, render_template, request, jsonify
import sqlite3
import os

app = Flask(__name__)

# Works on your Windows laptop AND on Render deployment
if os.environ.get('RENDER'):
    # On Render servers — use temp folder
    DB_FOLDER = '/tmp/parking_db'
else:
    # On your Windows laptop
    DB_FOLDER = r'C:\parking_db'

DB_PATH = os.path.join(DB_FOLDER, 'parking.db')

def get_db():
    """Create a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create the slots table and populate it if it doesn't exist."""
    if not os.path.exists(DB_FOLDER):
        os.mkdir(DB_FOLDER)

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY,
            vehicle_number TEXT,
            status TEXT NOT NULL DEFAULT 'EMPTY'
        )
    ''')

    cursor.execute('SELECT COUNT(*) FROM slots')
    count = cursor.fetchone()[0]

    if count == 0:
        for i in range(1, 11):
            cursor.execute(
                'INSERT INTO slots (id, vehicle_number, status) VALUES (?, ?, ?)',
                (i, None, 'EMPTY')
            )

    conn.commit()
    conn.close()

@app.route('/')
def index():
    """Fetch all slots and render the main page."""
    conn = get_db()
    slots = conn.execute('SELECT * FROM slots ORDER BY id').fetchall()
    conn.close()
    return render_template('index.html', slots=slots)

@app.route('/slots')
def get_slots():
    """Return all slot data as JSON."""
    conn = get_db()
    slots = conn.execute('SELECT * FROM slots ORDER BY id').fetchall()
    conn.close()
    return jsonify([dict(row) for row in slots])

@app.route('/park', methods=['POST'])
def park_vehicle():
    """Find the first available slot and assign the vehicle to it."""
    data = request.get_json()
    vehicle_number = data.get('vehicle_number', '').strip().upper()

    if not vehicle_number:
        return jsonify({'success': False, 'message': 'Vehicle number is required.'})

    conn = get_db()

    existing = conn.execute(
        'SELECT * FROM slots WHERE vehicle_number = ?', (vehicle_number,)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify({'success': False, 'message': f'{vehicle_number} is already parked in Slot {existing["id"]}.'})

    empty_slot = conn.execute(
        'SELECT * FROM slots WHERE status = "EMPTY" ORDER BY id LIMIT 1'
    ).fetchone()

    if not empty_slot:
        conn.close()
        return jsonify({'success': False, 'message': 'Parking lot is full!'})

    conn.execute(
        'UPDATE slots SET status = "OCCUPIED", vehicle_number = ? WHERE id = ?',
        (vehicle_number, empty_slot['id'])
    )
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'message': f'{vehicle_number} parked in Slot {empty_slot["id"]}.',
        'slot_id': empty_slot['id']
    })

@app.route('/remove', methods=['POST'])
def remove_vehicle():
    """Free up a parking slot."""
    data = request.get_json()
    slot_id = data.get('slot_id')

    conn = get_db()

    slot = conn.execute('SELECT * FROM slots WHERE id = ?', (slot_id,)).fetchone()

    if not slot or slot['status'] == 'EMPTY':
        conn.close()
        return jsonify({'success': False, 'message': 'This slot is already empty.'})

    vehicle = slot['vehicle_number']

    conn.execute(
        'UPDATE slots SET status = "EMPTY", vehicle_number = NULL WHERE id = ?',
        (slot_id,)
    )
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'message': f'{vehicle} has been removed from Slot {slot_id}.'
    })

if __name__ == '__main__':
    init_db()
    app.run(debug=True)