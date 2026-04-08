"""
MEITAH CAMPSITE — FLASK BACKEND
Uses only: flask + Python stdlib (sqlite3, smtplib, hashlib, json, os)
No external packages needed beyond Flask itself.
"""

import os, sqlite3, json, uuid, base64, hashlib, hmac
import smtplib, ssl
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from functools import wraps
from flask import (Flask, request, jsonify, session,
                   send_from_directory, g)

# ── Try to import requests (for M-Pesa) ────────────────
try:
    import requests as http_requests
    HAS_REQUESTS = True
except ImportError:
    import urllib.request, urllib.error
    HAS_REQUESTS = False

# ── App setup ──────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.join(BASE_DIR, '..')
DB_PATH  = os.path.join(BASE_DIR, 'meitah.db')

app = Flask(__name__, static_folder=ROOT_DIR, static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY', 'meitah-safari-secret-2025')

# ── Load .env manually (no python-dotenv needed) ───────
def load_dotenv(path=None):
    path = path or os.path.join(BASE_DIR, '.env')
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())

load_dotenv()

CFG = {
    'MPESA_ENV':            os.environ.get('MPESA_ENV', 'sandbox'),
    'MPESA_CONSUMER_KEY':   os.environ.get('MPESA_CONSUMER_KEY', ''),
    'MPESA_CONSUMER_SECRET':os.environ.get('MPESA_CONSUMER_SECRET', ''),
    'MPESA_SHORTCODE':      os.environ.get('MPESA_SHORTCODE', '174379'),
    'MPESA_PASSKEY':        os.environ.get('MPESA_PASSKEY', ''),
    'MPESA_CALLBACK_URL':   os.environ.get('MPESA_CALLBACK_URL', 'https://your-domain.com/api/mpesa/callback'),
    'MAIL_HOST':            os.environ.get('MAIL_HOST', 'smtp.gmail.com'),
    'MAIL_PORT':            int(os.environ.get('MAIL_PORT', 587)),
    'MAIL_USER':            os.environ.get('MAIL_USER', ''),
    'MAIL_PASS':            os.environ.get('MAIL_PASS', ''),
    'MAIL_FROM':            os.environ.get('MAIL_FROM', 'info@meitahcampsite.co.ke'),
}

# ── CORS helper ────────────────────────────────────────
@app.after_request
def add_cors(resp):
    resp.headers['Access-Control-Allow-Origin']  = '*'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
    resp.headers['Access-Control-Allow-Methods'] = 'GET,POST,PATCH,DELETE,OPTIONS'
    return resp

@app.before_request
def handle_preflight():
    if request.method == 'OPTIONS':
        from flask import Response
        return Response(status=200)

# ── Database ───────────────────────────────────────────
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db: db.close()

def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS bookings (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            reference       TEXT UNIQUE NOT NULL,
            first_name      TEXT NOT NULL,
            last_name       TEXT NOT NULL,
            email           TEXT NOT NULL,
            phone           TEXT NOT NULL,
            check_in        TEXT NOT NULL,
            check_out       TEXT NOT NULL,
            camp_type       TEXT NOT NULL,
            guests          INTEGER NOT NULL,
            total_amount    REAL NOT NULL,
            special_requests TEXT DEFAULT '',
            status          TEXT DEFAULT 'pending',
            payment_status  TEXT DEFAULT 'unpaid',
            mpesa_checkout_id TEXT DEFAULT '',
            mpesa_receipt   TEXT DEFAULT '',
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS contact_messages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            email       TEXT NOT NULL,
            subject     TEXT DEFAULT '',
            message     TEXT NOT NULL,
            read        INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS admin_users (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at   TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS prices (
            camp_type   TEXT PRIMARY KEY,
            price       REAL NOT NULL,
            updated_at  TEXT DEFAULT (datetime('now'))
        );
    """)

    # Default admin (password: meitah@admin2025)
    pw_hash = hashlib.sha256('meitah@admin2025'.encode()).hexdigest()
    db.execute("""
        INSERT OR IGNORE INTO admin_users (username, password_hash)
        VALUES ('admin', ?)
    """, (pw_hash,))

    # Default prices
    for camp, price in [('luxury', 15000), ('standard', 7500), ('group', 5000)]:
        db.execute("INSERT OR IGNORE INTO prices (camp_type, price) VALUES (?,?)", (camp, price))

    db.commit()
    db.close()
    print("✅ Database ready:", DB_PATH)

# ── Auth ────────────────────────────────────────────────
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return wrapper

# ── M-Pesa helpers ─────────────────────────────────────
def mpesa_base():
    return ('https://sandbox.safaricom.co.ke'
            if CFG['MPESA_ENV'] == 'sandbox'
            else 'https://api.safaricom.co.ke')

def mpesa_token():
    url = mpesa_base() + '/oauth/v1/generate?grant_type=client_credentials'
    creds = base64.b64encode(
        f"{CFG['MPESA_CONSUMER_KEY']}:{CFG['MPESA_CONSUMER_SECRET']}".encode()
    ).decode()
    if HAS_REQUESTS:
        r = http_requests.get(url, headers={'Authorization': f'Basic {creds}'}, timeout=10)
        return r.json()['access_token']
    else:
        req = urllib.request.Request(url, headers={'Authorization': f'Basic {creds}'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())['access_token']

def mpesa_stk(token, phone, amount, reference):
    ts = datetime.now().strftime('%Y%m%d%H%M%S')
    raw = CFG['MPESA_SHORTCODE'] + CFG['MPESA_PASSKEY'] + ts
    password = base64.b64encode(raw.encode()).decode()
    payload = {
        'BusinessShortCode': CFG['MPESA_SHORTCODE'],
        'Password': password,
        'Timestamp': ts,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': int(amount),
        'PartyA': phone,
        'PartyB': CFG['MPESA_SHORTCODE'],
        'PhoneNumber': phone,
        'CallBackURL': CFG['MPESA_CALLBACK_URL'],
        'AccountReference': reference,
        'TransactionDesc': f'Meitah Campsite {reference}',
    }
    url = mpesa_base() + '/mpesa/stkpush/v1/processrequest'
    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
    if HAS_REQUESTS:
        r = http_requests.post(url, json=payload, headers=headers, timeout=15)
        return r.json()
    else:
        data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())

def format_phone(phone):
    p = phone.strip().replace(' ', '').replace('-', '')
    if p.startswith('+254'): return p[1:]
    if p.startswith('0'):    return '254' + p[1:]
    return p

# ── Email helper ────────────────────────────────────────
def send_email(to, subject, html_body):
    if not CFG['MAIL_USER'] or not CFG['MAIL_PASS']:
        print(f"[EMAIL] Skipped (no credentials). To: {to}, Subject: {subject}")
        return
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From']    = CFG['MAIL_FROM']
        msg['To']      = to
        msg.attach(MIMEText(html_body, 'html'))
        ctx = ssl.create_default_context()
        with smtplib.SMTP(CFG['MAIL_HOST'], CFG['MAIL_PORT']) as s:
            s.starttls(context=ctx)
            s.login(CFG['MAIL_USER'], CFG['MAIL_PASS'])
            s.sendmail(CFG['MAIL_FROM'], [to], msg.as_string())
        print(f"[EMAIL] Sent to {to}")
    except Exception as e:
        print(f"[EMAIL] Error: {e}")

def booking_email_html(b):
    nights = (datetime.strptime(b['check_out'],'%Y-%m-%d') -
              datetime.strptime(b['check_in'],'%Y-%m-%d')).days
    return f"""
    <div style="font-family:sans-serif;max-width:600px;margin:0 auto;background:#faf6f0;padding:32px;border-radius:12px;">
      <h1 style="font-family:Georgia,serif;color:#4a2e18;">🦁 Booking Confirmed!</h1>
      <p style="color:#7a6a56;">Dear {b['first_name']},<br>Your safari adventure at Meitah Campsite is confirmed!</p>
      <table style="width:100%;border-collapse:collapse;margin:20px 0;background:white;border-radius:8px;overflow:hidden;">
        <tr style="background:#f0ede8;"><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Reference</td><td style="padding:10px 16px;font-weight:600;color:#2d5a27;">{b['reference']}</td></tr>
        <tr><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Camp</td><td style="padding:10px 16px;">{b['camp_type'].title()} Tent</td></tr>
        <tr style="background:#f0ede8;"><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Check-in</td><td style="padding:10px 16px;">{b['check_in']}</td></tr>
        <tr><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Check-out</td><td style="padding:10px 16px;">{b['check_out']}</td></tr>
        <tr style="background:#f0ede8;"><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Guests</td><td style="padding:10px 16px;">{b['guests']}</td></tr>
        <tr><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Nights</td><td style="padding:10px 16px;">{nights}</td></tr>
        <tr style="background:#f0ede8;"><td style="padding:10px 16px;color:#7a6a56;font-size:0.85rem;">Total Paid</td><td style="padding:10px 16px;font-weight:600;color:#2d5a27;">KES {b['total_amount']:,.0f}</td></tr>
      </table>
      <p style="color:#7a6a56;">Our team will WhatsApp you with full arrival details.</p>
      <p style="color:#c9622f;font-weight:600;">📞 +254 794 900 849 &nbsp;|&nbsp;
         💬 <a href="https://wa.me/254794900849" style="color:#25d366;">WhatsApp Us</a></p>
      <p style="font-size:0.75rem;color:#aaa;margin-top:24px;">Meitah Campsite · Maasai Mara National Reserve · Kenya</p>
    </div>"""

# ══════════════════════════════════════════════════════
#  ROUTES
# ══════════════════════════════════════════════════════

# ── Static pages ───────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory(ROOT_DIR, 'index.html')

@app.route('/admin')
def admin_page():
    return send_from_directory(ROOT_DIR, 'admin.html')

# ── Public prices ───────────────────────────────────────
@app.route('/api/prices')
def get_prices():
    db = get_db()
    rows = db.execute("SELECT camp_type, price FROM prices").fetchall()
    return jsonify({r['camp_type']: r['price'] for r in rows})

# ── Booking + M-Pesa STK Push ───────────────────────────
@app.route('/api/mpesa/stk-push', methods=['POST'])
def stk_push():
    data = request.get_json(silent=True) or {}

    required = ['firstName','lastName','email','phone','checkIn','checkOut','campType','guests']
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'success': False, 'message': f'Missing: {", ".join(missing)}'}), 400

    # Calculate amount server-side
    db     = get_db()
    row    = db.execute("SELECT price FROM prices WHERE camp_type=?", (data['campType'],)).fetchone()
    ppp    = row['price'] if row else 7500
    try:
        d1  = datetime.strptime(data['checkIn'],  '%Y-%m-%d')
        d2  = datetime.strptime(data['checkOut'], '%Y-%m-%d')
        nights = max(1, (d2 - d1).days)
    except ValueError:
        return jsonify({'success': False, 'message': 'Invalid dates'}), 400

    guests = max(1, int(data.get('guests', 1)))
    amount = ppp * guests * nights
    phone  = format_phone(str(data['phone']))
    ref    = 'MCK-' + str(uuid.uuid4())[:8].upper()

    # Save booking
    db.execute("""
        INSERT INTO bookings
          (reference,first_name,last_name,email,phone,check_in,check_out,
           camp_type,guests,total_amount,special_requests)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, (ref, data['firstName'], data['lastName'], data['email'], phone,
          data['checkIn'], data['checkOut'], data['campType'],
          guests, amount, data.get('requests', '')))
    db.commit()

    # ── Real M-Pesa ─────────────────────────────────────
    if CFG['MPESA_CONSUMER_KEY'] and CFG['MPESA_PASSKEY']:
        try:
            token  = mpesa_token()
            result = mpesa_stk(token, phone, amount, ref)
            if result.get('ResponseCode') == '0':
                db.execute("UPDATE bookings SET mpesa_checkout_id=? WHERE reference=?",
                           (result.get('CheckoutRequestID',''), ref))
                db.commit()
                return jsonify({
                    'success':    True,
                    'reference':  ref,
                    'message':    'M-Pesa prompt sent to your phone. Enter PIN to confirm.',
                    'checkoutId': result.get('CheckoutRequestID'),
                    'amount':     amount,
                })
            else:
                return jsonify({
                    'success': False, 'reference': ref,
                    'message': result.get('errorMessage','STK Push failed. Try WhatsApp.'),
                }), 400
        except Exception as e:
            print(f'[MPESA] Error: {e}')
            return jsonify({
                'success': False, 'reference': ref,
                'message': 'Payment service unavailable. Book via WhatsApp.',
            }), 500

    # ── Dev/demo mode: auto-confirm ─────────────────────
    db.execute("""UPDATE bookings SET status='confirmed', payment_status='paid',
                  mpesa_receipt=? WHERE reference=?""",
               ('DEMO-' + ref, ref))
    db.commit()
    booking_row = dict(db.execute("SELECT * FROM bookings WHERE reference=?", (ref,)).fetchone())
    send_email(data['email'],
               f"Booking Confirmed – Meitah Campsite ({ref})",
               booking_email_html(booking_row))
    return jsonify({'success': True, 'reference': ref,
                    'message': 'Booking confirmed!', 'amount': amount})


# ── M-Pesa callback ─────────────────────────────────────
@app.route('/api/mpesa/callback', methods=['POST'])
def mpesa_callback():
    data = request.get_json(silent=True) or {}
    try:
        stk  = data.get('Body', {}).get('stkCallback', {})
        cid  = stk.get('CheckoutRequestID','')
        code = stk.get('ResultCode')
        db   = get_db()
        row  = db.execute("SELECT * FROM bookings WHERE mpesa_checkout_id=?", (cid,)).fetchone()
        if row:
            if code == 0:
                items   = stk.get('CallbackMetadata',{}).get('Item',[])
                receipt = next((i['Value'] for i in items if i['Name']=='MpesaReceiptNumber'), '')
                db.execute("""UPDATE bookings
                              SET payment_status='paid', status='confirmed', mpesa_receipt=?
                              WHERE mpesa_checkout_id=?""", (receipt, cid))
                db.commit()
                booking_row = dict(db.execute("SELECT * FROM bookings WHERE mpesa_checkout_id=?", (cid,)).fetchone())
                send_email(booking_row['email'],
                           f"Booking Confirmed – Meitah Campsite ({booking_row['reference']})",
                           booking_email_html(booking_row))
            else:
                db.execute("UPDATE bookings SET payment_status='failed' WHERE mpesa_checkout_id=?", (cid,))
                db.commit()
    except Exception as e:
        print(f'[CALLBACK] Error: {e}')
    return jsonify({'ResultCode': 0, 'ResultDesc': 'Success'})


# ── Payment status poll ─────────────────────────────────
@app.route('/api/mpesa/status/<reference>')
def payment_status(reference):
    db  = get_db()
    row = db.execute("SELECT * FROM bookings WHERE reference=?", (reference,)).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'reference': reference,
                    'paymentStatus': row['payment_status'],
                    'bookingStatus': row['status'],
                    'mpesaReceipt':  row['mpesa_receipt']})


# ── Contact form ────────────────────────────────────────
@app.route('/api/contact', methods=['POST'])
def contact():
    data = request.get_json(silent=True) or {}
    if not all([data.get('name'), data.get('email'), data.get('message')]):
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400
    db = get_db()
    db.execute("INSERT INTO contact_messages (name,email,subject,message) VALUES (?,?,?,?)",
               (data['name'], data['email'], data.get('subject','General Inquiry'), data['message']))
    db.commit()
    send_email(CFG['MAIL_USER'] or CFG['MAIL_FROM'],
               f"New Contact: {data.get('subject','Inquiry')} — {data['name']}",
               f"<p>From: {data['name']} &lt;{data['email']}&gt;</p><p>{data['message']}</p>")
    return jsonify({'success': True})


# ══════════════ ADMIN ROUTES ═══════════════════════════

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json(silent=True) or {}
    db   = get_db()
    row  = db.execute("SELECT * FROM admin_users WHERE username=?", (data.get('username',''),)).fetchone()
    pw_hash = hashlib.sha256(data.get('password','').encode()).hexdigest()
    if row and row['password_hash'] == pw_hash:
        session['admin'] = row['username']
        return jsonify({'success': True})
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/admin/stats')
@admin_required
def admin_stats():
    db = get_db()
    total    = db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    confirmed= db.execute("SELECT COUNT(*) FROM bookings WHERE status='confirmed'").fetchone()[0]
    pending  = db.execute("SELECT COUNT(*) FROM bookings WHERE status='pending'").fetchone()[0]
    revenue  = db.execute("SELECT COALESCE(SUM(total_amount),0) FROM bookings WHERE payment_status='paid'").fetchone()[0]
    unread   = db.execute("SELECT COUNT(*) FROM contact_messages WHERE read=0").fetchone()[0]
    return jsonify({'totalBookings': total, 'confirmed': confirmed,
                    'pending': pending, 'totalRevenue': revenue,
                    'unreadMessages': unread})

@app.route('/api/admin/bookings')
@admin_required
def admin_bookings():
    db     = get_db()
    status = request.args.get('status','')
    page   = max(1, int(request.args.get('page', 1)))
    limit  = 20; offset = (page-1)*limit
    if status:
        rows  = db.execute("SELECT * FROM bookings WHERE status=? ORDER BY created_at DESC LIMIT ? OFFSET ?", (status, limit, offset)).fetchall()
        total = db.execute("SELECT COUNT(*) FROM bookings WHERE status=?", (status,)).fetchone()[0]
    else:
        rows  = db.execute("SELECT * FROM bookings ORDER BY created_at DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        total = db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    return jsonify({'bookings': [dict(r) for r in rows],
                    'total': total, 'pages': (total+limit-1)//limit})

@app.route('/api/admin/bookings/<int:bid>', methods=['PATCH'])
@admin_required
def update_booking(bid):
    data = request.get_json(silent=True) or {}
    db   = get_db()
    if 'status' in data:
        db.execute("UPDATE bookings SET status=? WHERE id=?", (data['status'], bid))
    if 'paymentStatus' in data:
        db.execute("UPDATE bookings SET payment_status=? WHERE id=?", (data['paymentStatus'], bid))
    db.commit()
    row = db.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
    return jsonify(dict(row) if row else {})

@app.route('/api/admin/prices', methods=['POST'])
@admin_required
def update_prices():
    data = request.get_json(silent=True) or {}
    db   = get_db()
    for camp, price in data.items():
        db.execute("INSERT OR REPLACE INTO prices (camp_type, price, updated_at) VALUES (?,?,datetime('now'))",
                   (camp, float(price)))
    db.commit()
    return jsonify({'success': True})

@app.route('/api/admin/messages')
@admin_required
def admin_messages():
    db   = get_db()
    rows = db.execute("SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 100").fetchall()
    db.execute("UPDATE contact_messages SET read=1")
    db.commit()
    return jsonify([dict(r) for r in rows])

# ══════════════════════════════════════════════════════
if __name__ == '__main__':
    init_db()
    print("\n🦁  Meitah Campsite server starting...")
    print("    Website : http://localhost:5000")
    print("    Admin   : http://localhost:5000/admin")
    print("    Login   : admin / meitah@admin2025\n")
    app.run(debug=True, host='0.0.0.0', port=5000)
