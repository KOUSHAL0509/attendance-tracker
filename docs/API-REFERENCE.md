# 📡 Interactive Attendance API Reference

## Base URL
```
http://localhost:5000
```

---

## 🎯 Core Endpoints

### 1. Mark Attendance
**Endpoint:** `POST /api/attendance/mark`

**Purpose:** Mark a class as attended or bunked

**Request Body:**
```json
{
  "user_id": "24691A28C9",
  "subject_code": "23CST102",
  "date": "2025-11-04",
  "status": "present"  // or "absent"
}
```

**Success Response (200):**
```json
{
  "ok": true,
  "subject": {
    "code": "23CST102",
    "name": "Database Management Systems",
    "attended": 57,
    "total": 72,
    "percentage": 79.17,
    "safe_bunks": 12,
    "impact_score": 0.456,
    "advice": "🔥 Boss level! 12 bunks safe ra"
  },
  "overall": {
    "percentage": 78.03,
    "attended": 239,
    "total": 306,
    "percentage_no_tt": 79.12,
    "attended_no_tt": 220,
    "total_no_tt": 278
  },
  "delta": 0.34,
  "ai_message": "😎 75%+ unnav, but madhyam ga undu - smart bunk okay!",
  "weather": {
    "condition": "Sunny",
    "temp": 28,
    "rain": 0,
    "icon": "01d"
  },
  "holiday": null,
  "timestamp": "2025-11-04T16:12:03Z",
  "can_undo": true,
  "undo_expires_in": 10
}
```

**Error Response (409 - Conflict):**
```json
{
  "ok": false,
  "error": "Already marked for this date",
  "conflict": true
}
```

**Error Response (404 - Not Found):**
```json
{
  "ok": false,
  "error": "Subject not found"
}
```

---

### 2. Undo Last Marking
**Endpoint:** `POST /api/attendance/undo`

**Purpose:** Revert the last attendance marking (within 10 seconds)

**Request Body:**
```json
{
  "user_id": "24691A28C9"
}
```

**Success Response (200):**
```json
{
  "ok": true,
  "message": "Undo successful! Bro tappu tappindi 😅",
  "subject": {
    "code": "23CST102",
    "attended": 56,
    "total": 71,
    "percentage": 78.87
  },
  "overall": {
    "percentage": 77.89,
    "attended": 238,
    "total": 305
  }
}
```

**Error Response (400 - Expired):**
```json
{
  "ok": false,
  "error": "Undo expired (>10 seconds)"
}
```

**Error Response (400 - No Action):**
```json
{
  "ok": false,
  "error": "No action to undo"
}
```

---

### 3. Simulate Bunks (What-If)
**Endpoint:** `POST /api/attendance/simulate`

**Purpose:** Simulate multiple bunks without modifying data

**Request Body:**
```json
{
  "user_id": "24691A28C9",
  "scenarios": [
    {"subject_code": "23CST102", "bunks": 2},
    {"subject_code": "23CST103", "bunks": 1},
    {"subject_code": "23CST104", "bunks": 3}
  ]
}
```

**Success Response (200):**
```json
{
  "ok": true,
  "simulations": [
    {
      "subject_code": "23CST102",
      "name": "DBMS",
      "current_percentage": 79.17,
      "predicted_percentage": 77.03,
      "delta": -2.14,
      "bunks_planned": 2,
      "is_safe": true,
      "risk_level": "safe",
      "advice": "✅ Safe ra bro! Go ahead"
    },
    {
      "subject_code": "23CST103",
      "name": "Operating Systems",
      "current_percentage": 73.50,
      "predicted_percentage": 72.22,
      "delta": -1.28,
      "bunks_planned": 1,
      "is_safe": false,
      "risk_level": "danger",
      "advice": "❌ Risky! Don't bunk - you'll drop below 75%"
    }
  ],
  "overall_impact": {
    "current": 78.03,
    "predicted": 76.12,
    "delta": -1.91,
    "total_bunks": 6,
    "is_safe": true
  }
}
```

---

### 4. Cache Attendance Data
**Endpoint:** `POST /api/attendance/cache`

**Purpose:** Store attendance data in backend cache (called after initial scrape)

**Request Body:**
```json
{
  "user_id": "24691A28C9",
  "attendance": [
    {
      "code": "23CST102",
      "name": "DBMS",
      "attended": 56,
      "conducted": 71
    },
    {
      "code": "23CST103",
      "name": "OS",
      "attended": 48,
      "conducted": 65
    }
    // ... more subjects
  ]
}
```

**Success Response (200):**
```json
{
  "ok": true,
  "message": "Attendance cached successfully",
  "subjects_count": 8
}
```

---

### 5. Get Impact Scores
**Endpoint:** `POST /api/attendance/impact-scores`

**Purpose:** Calculate which subjects have the most impact on overall attendance

**Request Body:**
```json
{
  "user_id": "24691A28C9"
}
```

**Success Response (200):**
```json
{
  "ok": true,
  "impact_scores": [
    {
      "subject_code": "23CST102",
      "name": "DBMS",
      "impact_score": 0.456,
      "percentage": 79.17,
      "safe_bunks": 12
    },
    {
      "subject_code": "TECHNICALTRAINING",
      "name": "Technical Training",
      "impact_score": 0.389,
      "percentage": 45.67,
      "safe_bunks": 0
    }
    // Sorted by impact_score (highest first)
  ],
  "highest_impact": {
    "subject_code": "23CST102",
    "name": "DBMS",
    "impact_score": 0.456,
    "percentage": 79.17,
    "safe_bunks": 12
  }
}
```

---

## 🧮 Calculation Endpoints

### 6. Calculate Safe Bunks
**Endpoint:** `POST /api/bunk-calc`

**Purpose:** Calculate how many classes can be safely bunked

**Request Body:**
```json
{
  "attended": 56,
  "conducted": 71,
  "planned_bunks": 1
}
```

**Success Response (200):**
```json
{
  "current": 78.87,
  "predicted": 77.78,
  "safe_bunks": 11,
  "is_safe": true
}
```

---

### 7. Get AI Bunk Advice
**Endpoint:** `POST /api/bunk-advice`

**Purpose:** Get Telugu-style AI advice based on attendance and weather

**Request Body:**
```json
{
  "attendance": 78.5,
  "city": "Guntur"
}
```

**Success Response (200):**
```json
{
  "message": "😎 75%+ unnav, but madhyam ga undu - smart bunk okay!",
  "weather": {
    "condition": "Sunny",
    "temp": 28,
    "rain": 0,
    "icon": "01d"
  },
  "holiday": null
}
```

---

### 8. Update XP
**Endpoint:** `POST /api/xp-update`

**Purpose:** Update XP based on attendance action

**Request Body:**
```json
{
  "username": "24691A28C9",
  "action": "attend"  // "attend", "safe_bunk", "unsafe_bunk"
}
```

**Success Response (200):**
```json
{
  "xp": 120,
  "level": 3,
  "streak": 7,
  "message": "Respect ✊ +10 XP"
}
```

**XP Actions:**
- `"attend"` → +10 XP
- `"safe_bunk"` → +5 XP
- `"unsafe_bunk"` → -10 XP

---

## 🎨 Status Codes

| Code | Meaning | Description |
|------|---------|-------------|
| 200 | Success | Request completed successfully |
| 400 | Bad Request | Missing required fields or invalid data |
| 401 | Unauthorized | Invalid credentials |
| 404 | Not Found | Subject or resource not found |
| 409 | Conflict | Already marked for this date |
| 500 | Server Error | Internal server error |

---

## 🔑 Data Models

### Subject Object
```typescript
{
  code: string;           // "23CST102"
  name: string;           // "Database Management Systems"
  attended: number;       // 56
  total: number;          // 71
  percentage: number;     // 78.87
  safe_bunks: number;     // 11
  impact_score: number;   // 0.456
  advice: string;         // "🔥 Boss level! 11 bunks safe ra"
}
```

### Overall Attendance Object
```typescript
{
  percentage: number;        // 78.03 (with TT)
  attended: number;          // 239
  total: number;             // 306
  percentage_no_tt: number;  // 79.12 (without TT)
  attended_no_tt: number;    // 220
  total_no_tt: number;       // 278
}
```

### Weather Object
```typescript
{
  condition: string;  // "Sunny", "Rainy", "Cloudy"
  temp: number;       // 28 (Celsius)
  rain: number;       // 0-100 (percentage)
  icon: string;       // "01d" (OpenWeather icon code)
}
```

---

## 🔧 Integration Examples

### JavaScript (Fetch API)
```javascript
// Mark attendance
async function markAttendance(subjectCode, status) {
  const response = await fetch('/api/attendance/mark', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: localStorage.getItem('username'),
      subject_code: subjectCode,
      date: new Date().toISOString().split('T')[0],
      status: status
    })
  });
  
  const data = await response.json();
  
  if (data.ok) {
    console.log('Success!', data.subject.percentage);
  } else {
    console.error('Error:', data.error);
  }
}

// Undo
async function undoMarking() {
  const response = await fetch('/api/attendance/undo', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: localStorage.getItem('username')
    })
  });
  
  const data = await response.json();
  console.log(data.message);
}

// Simulate
async function simulateBunks(scenarios) {
  const response = await fetch('/api/attendance/simulate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: localStorage.getItem('username'),
      scenarios: scenarios
    })
  });
  
  const data = await response.json();
  return data.simulations;
}
```

### Python (Requests)
```python
import requests

BASE_URL = "http://localhost:5000"

# Mark attendance
def mark_attendance(user_id, subject_code, status):
    response = requests.post(f"{BASE_URL}/api/attendance/mark", json={
        "user_id": user_id,
        "subject_code": subject_code,
        "date": "2025-11-04",
        "status": status
    })
    return response.json()

# Undo
def undo_marking(user_id):
    response = requests.post(f"{BASE_URL}/api/attendance/undo", json={
        "user_id": user_id
    })
    return response.json()

# Simulate
def simulate_bunks(user_id, scenarios):
    response = requests.post(f"{BASE_URL}/api/attendance/simulate", json={
        "user_id": user_id,
        "scenarios": scenarios
    })
    return response.json()

# Example usage
result = mark_attendance("24691A28C9", "23CST102", "present")
print(f"New percentage: {result['subject']['percentage']}%")
```

---

## 🚨 Error Handling

### Example: Handling all possible errors
```javascript
async function safeMarkAttendance(subjectCode, status) {
  try {
    const response = await fetch('/api/attendance/mark', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: localStorage.getItem('username'),
        subject_code: subjectCode,
        date: new Date().toISOString().split('T')[0],
        status: status
      })
    });
    
    const data = await response.json();
    
    if (!data.ok) {
      if (data.conflict) {
        alert('Already marked for today!');
      } else if (response.status === 404) {
        alert('Subject not found!');
      } else {
        alert(`Error: ${data.error}`);
      }
      return null;
    }
    
    return data;
    
  } catch (error) {
    console.error('Network error:', error);
    alert('Connection failed. Please check your internet.');
    return null;
  }
}
```

---

## 🎯 Best Practices

1. **Always cache attendance data** after initial scrape
2. **Check for conflicts** before marking (409 status)
3. **Implement optimistic UI** for better UX
4. **Show undo button** for 10 seconds after marking
5. **Handle network errors** gracefully with rollback
6. **Use impact scores** to highlight important subjects
7. **Simulate before bulk marking** to avoid mistakes

---

## 📊 Rate Limits

Currently **no rate limits** (development server).  
In production, consider:
- **10 requests/minute** per user
- **1 undo per 10 seconds** per user
- **5 simulations/minute** per user

---

## 🔐 Authentication

Currently using **localStorage** for session:
```javascript
localStorage.setItem('username', '24691A28C9');
localStorage.getItem('username');
```

In production, use:
- JWT tokens
- Session cookies
- OAuth 2.0

---

**API Version:** 3.0  
**Last Updated:** November 4, 2025  
**Base URL:** http://localhost:5000
