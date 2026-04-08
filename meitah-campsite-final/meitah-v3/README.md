# 🦁 Meitah Campsite Website

Safari camping at Maasai Mara National Reserve, Kenya.
Full-stack website with online booking, M-Pesa STK Push, WhatsApp, and admin panel.

---

## ⚡ QUICK START (2 steps)

### Step 1 — Make sure Python is installed
- Download from https://python.org (version 3.8+)

### Step 2 — Run the server

**Windows:** Double-click `start.bat`

**Mac / Linux:**
```bash
chmod +x start.sh
./start.sh
```

Then open your browser: **http://localhost:5000**

---

## 📁 File Structure

```
meitah-campsite/
├── index.html          ← Full website (all pages)
├── styles.css          ← All styling
├── script.js           ← Frontend JavaScript
├── admin.html          ← Admin dashboard
├── start.bat           ← Windows launcher
├── start.sh            ← Mac/Linux launcher
└── backend/
    ├── app.py          ← Flask server (ONLY requires Flask)
    ├── meitah.db       ← SQLite database (auto-created)
    ├── requirements.txt
    ├── .env.example    ← Config template
    └── .env            ← Your config (create this)
```

---

## 🛡️ Admin Panel

URL: http://localhost:5000/admin

| Username | Password         |
|----------|-----------------|
| admin    | meitah@admin2025 |

**Features:**
- Dashboard with live stats (bookings, revenue)
- View and manage all bookings
- Confirm or cancel bookings
- Update camp prices
- Read contact messages

⚠️ Change the admin password before going live!

---

## 💳 M-Pesa Setup (Optional for testing — works without it)

Without M-Pesa credentials the site **auto-confirms bookings** (demo mode).
To enable real payments:

1. Register at https://developer.safaricom.co.ke
2. Create app → copy Consumer Key & Consumer Secret
3. Copy `backend/.env.example` → `backend/.env`
4. Fill in your M-Pesa credentials
5. Set `MPESA_CALLBACK_URL` to your public server URL + `/api/mpesa/callback`
   - For local testing use ngrok: `ngrok http 5000`
6. Restart the server

**Sandbox test numbers:**
- Phone: `254708374149`
- PIN: `12345`

---

## 📧 Email Notifications (Optional)

1. Enable 2-Step Verification on Gmail
2. Go to: Google Account → Security → App Passwords → Create
3. Add to `backend/.env`:
   ```
   MAIL_USER=your@gmail.com
   MAIL_PASS=your-16-char-app-password
   ```

---

## 💬 WhatsApp

WhatsApp button always opens: **https://wa.me/254794900849**
Floating button visible on every page. No setup needed.

---

## 🌐 Production Deployment

```bash
pip install gunicorn
cd backend
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

Checklist before going live:
- [ ] Set strong `SECRET_KEY` in `.env`
- [ ] Switch `MPESA_ENV=production` in `.env`
- [ ] Use real Safaricom production credentials
- [ ] Enable HTTPS (required for M-Pesa callbacks)
- [ ] Change admin password in admin panel

---

## 🔧 Dependencies

Only **Flask** is required. Everything else uses Python's built-in standard library.

```bash
pip install flask
```

---

*Meitah Campsite · Maasai Mara National Reserve · Kenya*
*📞 +254 794 900 849 · 💬 https://wa.me/254794900849*
