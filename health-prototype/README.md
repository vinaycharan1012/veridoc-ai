# MediMate — Smart Medication & Nutrition Companion (ARISE • SNIST)

> **Live Web & Mobile App URL:** **[https://singular-squirrel-620649.netlify.app](https://singular-squirrel-620649.netlify.app)**

An elderly-friendly smart medication reminder, double-dose safety lock, meal-linked schedule, audio/voice alarm, and caregiver monitoring dashboard built as a zero-dependency web application.

---

## Live Links & Source

| Resource | Link |
| :--- | :--- |
| **Live App (Web & Mobile)** | **[https://singular-squirrel-620649.netlify.app](https://singular-squirrel-620649.netlify.app)** |
| **GitHub Source Folder** | **[health-prototype/](https://github.com/vinaycharan1012/veridoc-ai/tree/main/health-prototype)** |

---

## Key Features

- **Patient View & Caregiver Dashboard:** Instant sidebar role toggle for elderly patients and caregivers.
- **Meal-Synced Daily Timeline:** Morning, Afternoon, and Night cards pairing Indian meal guidance with Before/After food pills.
- **Double-Dose Safety Lock:** Locks confirmed doses and triggers a warning modal + voice alert if tapped again.
- **Audio Chime & Voice Alarm:** Web Audio chime + Speech Synthesis voice reminders with 10-minute snooze.
- **Smart Medicine Box Simulator & Vitals / Stock / History Pages:** Track BP, blood sugar, pill inventory, appointments, and 7-day dose history (persisted in `localStorage`).

---

## Daily Update Workflow

1. Edit [index.html](index.html) locally.
2. Double-click `PUSH_MEDIMATE_UPDATE.bat` in the project root (or run `git add health-prototype netlify.toml && git commit -m "Update MediMate" && git push origin main`).
3. Once your Netlify site (`singular-squirrel-620649`) is linked to this GitHub repository (`vinaycharan1012/veridoc-ai`), every `git push` automatically updates **https://singular-squirrel-620649.netlify.app**.
