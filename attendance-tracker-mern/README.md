# 🎓 Smart Attendance Tracker (React + Node.js)

A modern full-stack Attendance Tracking and Bunk Optimizer application built with **React 18** and **Node.js (Express)**.

---

## 🏗️ Architecture

```
attendance-tracker-mern/
├── backend/
│   ├── package.json          # Node.js dependencies (express, cors, dotenv)
│   ├── server.js             # Express REST API & attendance calculations
│   └── data/
│       └── attendanceData.json # File-backed JSON persistence
├── frontend/
│   ├── package.json          # Vite + React 18 configuration
│   ├── vite.config.js        # Vite dev server with proxy to backend
│   ├── index.html            # Vite HTML template
│   ├── react-live.html       # Standalone React 18 single-file browser runner
│   └── src/
│       ├── main.jsx          # React DOM entry point
│       ├── App.jsx           # Master application state & API handler
│       ├── index.css         # Tailwind styles & theme variables
│       └── components/
│           ├── Navbar.jsx        # Glassmorphic header & connection indicator
│           ├── StatsOverview.jsx # Ring chart, safe bunks counter, threshold slider
│           ├── SubjectCard.jsx   # One-tap Attendance/Bunk logging & status
│           ├── BunkSimulator.jsx # What-if predictor for future lectures
│           └── SubjectModal.jsx  # Create and edit course modal
└── README.md
```

---

## ⚡ Quick Start

### 1. Instant Zero-Installation Preview (Browser)
You can directly open **`react_attendance_tracker.html`** or **`attendance-tracker-mern/frontend/react-live.html`** in any web browser (Chrome, Edge, Firefox).
- It executes full React 18 with hooks and components.
- Automatically connects to `http://localhost:5000` if the Node.js backend is running.
- Gracefully falls back to browser `localStorage` if the backend is not yet started.

---

### 2. Running the Node.js Backend

Open a terminal in `attendance-tracker-mern/backend`:

```bash
cd attendance-tracker-mern/backend
npm install
npm start
```

* Backend runs on **`http://localhost:5000`**
* Test healthcheck: `http://localhost:5000/health`
* Test API: `http://localhost:5000/api/attendance`

---

### 3. Running the React Frontend (Vite)

Open another terminal in `attendance-tracker-mern/frontend`:

```bash
cd attendance-tracker-mern/frontend
npm install
npm run dev
```

* Frontend runs on **`http://localhost:3000`**

---

## 📡 REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/attendance` | Returns summary metrics and all subjects |
| `POST` | `/api/attendance/subject` | Create new course (`{ code, name, attended, total }`) |
| `PUT` | `/api/attendance/subject/:id` | Update existing course |
| `DELETE` | `/api/attendance/subject/:id` | Remove a course |
| `POST` | `/api/attendance/mark` | Fast attendance update (`{ id, attended: true/false }`) |
| `POST` | `/api/attendance/undo` | Undo last logged class for a course |
| `PUT` | `/api/attendance/threshold` | Update target threshold (`{ threshold: 75 }`) |
| `POST` | `/api/attendance/simulate` | Forecast attendance for what-if scenarios |
| `POST` | `/api/attendance/reset` | Reset courses to MITS standard syllabus |
