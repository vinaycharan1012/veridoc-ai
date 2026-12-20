"""
MediMate — Full Backend & Static Web Server (Zero External Dependencies)
Serves the MediMate web app + SQLite user/medicine persistence + OTP API.
"""
import gzip
import hashlib
import hmac
import http.server
import json
import os
import secrets
import smtplib
import socket
import socketserver
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from email.message import EmailMessage

PORT = int(os.environ.get("PORT", "8080"))
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DIRECTORY, "medimate.db")
OTP_SECRET = os.environ.get("OTP_SECRET", "medimate-arise-snist-local-secret").encode("utf-8")


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA busy_timeout = 30000")
    except Exception:
        pass
    return conn


def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def norm_phone(num):
    digits = "".join(ch for ch in str(num or "") if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            mobile_key TEXT PRIMARY KEY,
            name TEXT,
            email TEXT,
            mobile TEXT,
            role TEXT,
            text_lang TEXT,
            voice_lang TEXT,
            profile_json TEXT,
            medicines_json TEXT,
            taken_json TEXT,
            history_json TEXT,
            vitals_json TEXT,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            mobile TEXT,
            role TEXT,
            info TEXT,
            verified_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def sign_otp_token(email, mobile, otp):
    exp = int(time.time()) + 600
    msg = f"{email}:{mobile}:{otp}:{exp}".encode("utf-8")
    otp_hash = hmac.new(OTP_SECRET, msg, hashlib.sha256).hexdigest()
    payload = json.dumps({"email": email, "mobile": mobile, "otpHash": otp_hash, "exp": exp})
    sig = hmac.new(OTP_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return json.dumps({"p": payload, "s": sig})


def verify_otp_token(token, email, mobile, otp):
    try:
        obj = json.loads(token)
        payload, sig = obj["p"], obj["s"]
        expected_sig = hmac.new(OTP_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return False
        data = json.loads(payload)
        if time.time() > data["exp"]:
            return False
        msg = f"{email}:{mobile}:{otp}:{data['exp']}".encode("utf-8")
        expected_hash = hmac.new(OTP_SECRET, msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_hash, data["otpHash"])
    except Exception:
        return False


def dispatch_external_otp(name, email, mobile, otp):
    channels = []

    # 1) Resend Email API
    resend_key = os.environ.get("RESEND_API_KEY")
    if resend_key and email:
        try:
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps({
                    "from": os.environ.get("RESEND_FROM", "MediMate <onboarding@resend.dev>"),
                    "to": [email],
                    "subject": f"MediMate Verification OTP: {otp}",
                    "html": f"<p>Hello <b>{name}</b>, your MediMate OTP is <b>{otp}</b> (valid 10 min).</p>"
                }).encode("utf-8"),
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                if 200 <= resp.status < 300:
                    channels.append("email")
        except Exception:
            pass

    # 2) Optional SMTP Email (Gmail App Password etc.)
    smtp_host = os.environ.get("SMTP_HOST")
    smtp_user = os.environ.get("SMTP_USER")
    smtp_pass = os.environ.get("SMTP_PASS")
    if smtp_host and smtp_user and smtp_pass and email and "email" not in channels:
        try:
            msg = EmailMessage()
            msg["Subject"] = f"MediMate Verification OTP: {otp}"
            msg["From"] = smtp_user
            msg["To"] = email
            msg.set_content(f"Hello {name},\n\nYour MediMate verification OTP is: {otp}\nValid for 10 minutes.")
            with smtplib.SMTP_SSL(smtp_host, int(os.environ.get("SMTP_PORT", "465")), timeout=8) as s:
                s.login(smtp_user, smtp_pass)
                s.send_message(msg)
            channels.append("email")
        except Exception:
            pass

    # 3) Fast2SMS / Twilio SMS
    fast2sms = os.environ.get("FAST2SMS_API_KEY")
    digits = norm_phone(mobile)
    if fast2sms and len(digits) == 10:
        try:
            req = urllib.request.Request(
                "https://www.fast2sms.com/dev/bulkV2",
                data=json.dumps({
                    "route": "q",
                    "message": f"Your MediMate verification OTP is {otp}. Valid for 10 minutes.",
                    "language": "english",
                    "numbers": digits,
                }).encode("utf-8"),
                headers={"authorization": fast2sms, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                if 200 <= resp.status < 300:
                    channels.append("sms")
        except Exception:
            pass

    return channels


class MediMateHandler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def send_bytes(self, body, content_type, status=200, extra_headers=None):
        use_gzip = False
        if len(body) > 512 and "gzip" in self.headers.get("Accept-Encoding", "").lower():
            body = gzip.compress(body, compresslevel=6)
            use_gzip = True
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_OPTIONS(self):
        try:
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_bytes(body, "application/json; charset=utf-8", status=status)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if parsed.path in ("/", "/index.html"):
            idx = os.path.join(DIRECTORY, "index.html")
            if os.path.exists(idx):
                with open(idx, "rb") as f:
                    return self.send_bytes(f.read(), "text/html; charset=utf-8", extra_headers={"Cache-Control": "no-cache"})

        if parsed.path == "/api/health":
            conn = get_db()
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            conn.close()
            return self.send_json({"status": "ok", "users": count, "server": "MediMate Python Server", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")})

        if parsed.path == "/api/users":
            conn = get_db()
            rows = conn.execute(
                "SELECT name, email, mobile, role, info, verified_at FROM login_audit ORDER BY id DESC LIMIT 30"
            ).fetchall()
            conn.close()
            return self.send_json({
                "users": [
                    {"name": r[0], "email": r[1], "mobile": r[2], "role": r[3], "info": r[4], "time": r[5]}
                    for r in rows
                ]
            })

        if parsed.path == "/api/user/by-mobile":
            qs = urllib.parse.parse_qs(parsed.query)
            key = norm_phone(qs.get("mobile", [""])[0])
            if not key:
                return self.send_json({"found": False}, 404)
            conn = get_db()
            row = conn.execute(
                "SELECT name, email, mobile, role, text_lang, voice_lang, profile_json, medicines_json, taken_json, history_json, vitals_json FROM users WHERE mobile_key = ?",
                (key,)
            ).fetchone()
            if not row:
                # Also allow lookup by linked caregiver mobile inside profile_json
                all_rows = conn.execute(
                    "SELECT name, email, mobile, role, text_lang, voice_lang, profile_json, medicines_json, taken_json, history_json, vitals_json FROM users"
                ).fetchall()
                for cand in all_rows:
                    prof = json.loads(cand[6] or "{}")
                    cgs = [norm_phone(c) for c in prof.get("caregivers", [])]
                    if key in cgs:
                        row = cand
                        break
            conn.close()
            if not row:
                return self.send_json({"found": False}, 404)
            return self.send_json({
                "found": True,
                "textLang": row[4],
                "voiceLang": row[5],
                "profile": json.loads(row[6] or "{}"),
                "medicines": json.loads(row[7] or "[]"),
                "takenDoseKeys": json.loads(row[8] or "[]"),
                "doseHistory": json.loads(row[9] or "[]"),
                "vitals": json.loads(row[10] or "{}"),
            })

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self.read_json_body()
        except Exception:
            return self.send_json({"error": "Invalid JSON"}, 400)

        if parsed.path in ("/.netlify/functions/otp", "/api/otp", "/api/otp/send", "/api/otp/verify"):
            action = body.get("action") or ("verify" if parsed.path.endswith("/verify") else "send")
            email = str(body.get("email", "")).strip()
            mobile = str(body.get("mobile", "")).strip()
            name = str(body.get("name", "User")).strip()

            if action == "send":
                if not email or not mobile:
                    return self.send_json({"error": "Email and mobile required"}, 400)
                otp = f"{secrets.randbelow(900000) + 100000}"
                token = sign_otp_token(email, mobile, otp)
                channels = dispatch_external_otp(name, email, mobile, otp)
                if not channels:
                    return self.send_json({"ok": False, "reason": "no_gateway_configured", "token": token})
                return self.send_json({"ok": True, "channels": channels, "token": token})

            if action == "verify":
                otp = str(body.get("otp", "")).strip()
                ok = verify_otp_token(body.get("token", ""), email, mobile, otp)
                return self.send_json({"ok": ok, "verified": ok}, 200 if ok else 400)

        if parsed.path == "/api/user/sync":
            prof = body.get("profile") or {}
            mobile = prof.get("mobile", "")
            key = norm_phone(mobile)
            if not key:
                return self.send_json({"ok": False, "reason": "missing_mobile"}, 400)
            now_str = time.strftime("%Y-%m-%d %H:%M:%S")
            conn = get_db()
            conn.execute(
                """
                INSERT INTO users (mobile_key, name, email, mobile, role, text_lang, voice_lang, profile_json, medicines_json, taken_json, history_json, vitals_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(mobile_key) DO UPDATE SET
                  name=excluded.name, email=excluded.email, mobile=excluded.mobile, role=excluded.role,
                  text_lang=excluded.text_lang, voice_lang=excluded.voice_lang, profile_json=excluded.profile_json,
                  medicines_json=excluded.medicines_json, taken_json=excluded.taken_json, history_json=excluded.history_json,
                  vitals_json=excluded.vitals_json, updated_at=excluded.updated_at
                """,
                (
                    key, prof.get("name", ""), prof.get("email", ""), mobile, prof.get("role", "patient"),
                    body.get("textLang", "en"), body.get("voiceLang", "en-IN"),
                    json.dumps(prof), json.dumps(body.get("medicines", [])),
                    json.dumps(body.get("takenDoseKeys", [])), json.dumps(body.get("doseHistory", [])),
                    json.dumps(body.get("vitals", {})), now_str
                ),
            )
            if body.get("recordLogin"):
                info = f"{', '.join(prof.get('diseases', []))} · {body.get('textLang', 'en')}/{body.get('voiceLang', 'en-IN')}"
                conn.execute(
                    "INSERT INTO login_audit (name, email, mobile, role, info, verified_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (prof.get("name", ""), prof.get("email", ""), mobile, prof.get("role", "patient"), info, now_str),
                )
            conn.commit()
            conn.close()
            return self.send_json({"ok": True})

        return self.send_json({"error": "Not found"}, 404)


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    init_db()
    lan_ip = get_lan_ip()
    for candidate_port in (PORT, PORT + 1):
        try:
            with ThreadingHTTPServer(("0.0.0.0", candidate_port), MediMateHandler) as httpd:
                print("=======================================================================")
                print("  MediMate Server + SQLite Backend is LIVE!")
                print(f"  Laptop URL : http://localhost:{candidate_port}")
                print(f"  Phone URL  : http://{lan_ip}:{candidate_port}")
                print(f"  SQLite DB  : {DB_PATH}")
                print("=======================================================================")
                httpd.serve_forever()
                break
        except OSError as exc:
            print(f"Port {candidate_port} unavailable ({exc}); trying next port...")
