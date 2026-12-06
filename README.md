# VERIDOC • वेरीडॉक — Regulatory Verification & Audit Platform

> **Live Web & Mobile App Link:** **[https://veridoc-ai-1-np0b.onrender.com/](https://veridoc-ai-1-np0b.onrender.com/)**

VERIDOC is an AI-powered Document Verification, Fraud Detection, Live Person/Login Tracking, and Institutional Compliance platform built for fast browser, mobile, and native Android (Java) operations.

---

## 🌐 Live Access

| Platform | URL / Location | Notes |
| :--- | :--- | :--- |
| **Live Cloud App (Web & Mobile)** | **[https://veridoc-ai-1-np0b.onrender.com/](https://veridoc-ai-1-np0b.onrender.com/)** | Works on all phones, laptops & tablets |
| **GitHub Repository** | **[https://github.com/vinaycharan1012/veridoc-ai](https://github.com/vinaycharan1012/veridoc-ai)** | Full source + Android Java app |
| **Demo Login** | `officer@veridoc.gov` / `password123` | Also supports Instant One-Click Launch |

---

## ✨ Key Features

- **Automatic 1-Minute / 1-Hour / 1-Day Server Sync:** Continuously refreshes active sessions, institutional verification telemetry, and day-to-day audit ledgers (`server/app.py` + Java `VeriDocSyncManager.java`).
- **Live Login Numbers (`LGN-2026-XXXXXX`) & Session Audit:** Tracks every person logging in with name, phone, email, organization, role, device, IP, and timestamp.
- **5-Stage Document Tracking System (`TRK-VD-XXXXXX`):** Every uploaded document receives a real-time tracking ID (`Uploaded` → `SHA-256 Lock` → `AI ELA & OCR Scan` → `Officer Review` → `Final Verdict`).
- **Fake & Tampered Document Spotlight:** Flags forged/suspicious documents verified by the app with full uploader details, Login #, Tracking ID, ELA tamper score, and APH clause violations.
- **Applicants Taken & Officer Assignment:** Shows who took each applicant/application, current risk score, status, and directives.
- **Native Android Java App (`gov.veridoc.app`):** Uses `VeriDocSyncManager`, `VeriDocBridge` (`@JavascriptInterface`), and an in-app live tracking bar.

---

## 🚀 Run Locally

```bash
python server/app.py
```

Then open **[http://localhost:8000](http://localhost:8000)** on your PC or `http://<YOUR_LAN_IP>:8000` on your phone.
