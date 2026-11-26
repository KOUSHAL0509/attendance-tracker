# 🎉 Events Feature - Complete Guide

## Overview
The Events feature allows students to view and register for campus events with integrated Razorpay payment support.

## Features

### ✨ For Students
- **Browse Events**: View all upcoming, ongoing, and completed events
- **Register for Events**: One-click registration with automatic payment handling
- **Free Events**: Instant registration confirmation
- **Paid Events**: Secure Razorpay payment integration
- **My Registrations**: Track all your event registrations
- **Payment Status**: View payment history and registration status

### 🎯 Event Categories
- Workshop
- Competition
- Seminar
- Festival
- General

## Quick Start

### 1. Setup Sample Events
```bash
python3 test_events.py
```

This creates 4 sample events:
- Python Workshop (FREE)
- 24-Hour Hackathon (₹300)
- AI & Machine Learning Seminar (FREE)
- TechFest 2024 (₹150)

### 2. Start the Application
```bash
python3 app.py
```

### 3. Access Events
1. Open: http://localhost:8080
2. Login with your GEMS credentials
3. Click the **"🎉 Events"** button in the header
4. Browse and register for events!

## Payment Integration

### Razorpay Configuration

#### Development Mode (Default)
- Uses demo Razorpay order IDs
- No actual payment processing
- Perfect for testing

#### Production Mode
1. Get your Razorpay keys from: https://dashboard.razorpay.com/app/keys
2. Create a `.env` file:
```env
RAZORPAY_KEY_ID=rzp_live_your_key_id
RAZORPAY_KEY_SECRET=your_secret_key
```

3. Uncomment Razorpay integration in `event_management/event_routes.py`:
   - Line 169: Create Razorpay order
   - Line 239: Verify payment signature

### Payment Flow

#### Free Events:
1. Click "Register Now"
2. ✅ Instant confirmation
3. Details sent to admin

#### Paid Events:
1. Click "Register Now"
2. 💳 Razorpay payment popup opens
3. Complete payment
4. ✅ Payment verified
5. Registration confirmed
6. Details sent to admin

## API Endpoints

### 1. List Events
```http
GET /api/events/list?status=upcoming&category=Workshop
```

Response:
```json
{
  "success": true,
  "events": [
    {
      "id": 1,
      "name": "Python Workshop",
      "description": "Learn Python basics...",
      "category": "Workshop",
      "entry_fee": 0.0,
      "event_date": "2025-11-13",
      "venue": "Computer Lab - Block A",
      "max_participants": 50,
      "participants_count": 0,
      "status": "upcoming"
    }
  ],
  "count": 1
}
```

### 2. Register for Event
```http
POST /api/events/register
Content-Type: application/json

{
  "event_id": 1,
  "student_roll_no": "24691A28C9",
  "student_name": "John Doe"
}
```

Response (Free Event):
```json
{
  "success": true,
  "message": "Registration successful!",
  "registration": {
    "id": "reg123",
    "status": "confirmed"
  },
  "requires_payment": false
}
```

Response (Paid Event):
```json
{
  "success": true,
  "message": "Registration created - payment required",
  "requires_payment": true,
  "payment": {
    "order_id": "order_xxx",
    "amount": 300.0,
    "razorpay_key": "rzp_test_xxx",
    "event_name": "24-Hour Hackathon"
  }
}
```

### 3. Verify Payment
```http
POST /api/events/payment/verify
Content-Type: application/json

{
  "razorpay_order_id": "order_xxx",
  "razorpay_payment_id": "pay_xxx",
  "razorpay_signature": "signature_xxx",
  "payment_id": "payment123"
}
```

### 4. My Registrations
```http
POST /api/events/my-registrations
Content-Type: application/json

{
  "student_roll_no": "24691A28C9"
}
```

### 5. Health Check
```http
GET /api/events/health
```

## Frontend Integration

### Opening Events Modal
```javascript
openEventsModal(); // Opens the events modal
```

### Switching Tabs
```javascript
switchEventsTab('all'); // Show all events
switchEventsTab('my-registrations'); // Show my registrations
```

### Register for Event
```javascript
registerForEvent('event_id'); // Handles both free and paid events
```

## Styling

The Events feature uses the same luxury dark theme as the main portal:

### Colors
- **Primary**: #f59e0b (Amber)
- **Background**: #0a0e27 (Dark Blue)
- **Glass Effect**: Glassmorphism with blur
- **Accent**: #ef4444 (Red)

### Components
- **Event Cards**: Glassmorphism cards with hover effects
- **Buttons**: Gradient amber buttons
- **Modal**: Full-screen overlay with blur
- **Tabs**: Smooth tab switching

## Database Models

### Event
```python
{
  "id": int,
  "name": str,
  "description": str,
  "category": str,  # Workshop, Competition, Seminar, Festival
  "entry_fee": float,  # 0 for free events
  "event_date": str,  # YYYY-MM-DD
  "venue": str,
  "max_participants": int,
  "participants_count": int,
  "status": str,  # upcoming, ongoing, completed, cancelled
  "coordinator_id": int,
  "created_at": str
}
```

### Registration
```python
{
  "id": str,  # UUID
  "event_id": int,
  "student_id": str,  # Roll number
  "student_name": str,
  "registered_at": str,
  "status": str,  # confirmed, pending, cancelled
  "payment_id": str  # If paid event
}
```

### Payment
```python
{
  "id": str,  # UUID
  "registration_id": str,
  "amount": float,
  "razorpay_order_id": str,
  "razorpay_payment_id": str,
  "razorpay_signature": str,
  "status": str,  # pending, success, failed
  "created_at": str,
  "completed_at": str
}
```

## Troubleshooting

### Events not loading?
- Check if sample events are created: `python3 test_events.py`
- Check browser console for JavaScript errors
- Verify API endpoint: `curl http://localhost:8080/api/events/list`

### Payment not working?
- **Development**: Uses demo mode by default (no actual payment)
- **Production**: Add Razorpay keys to `.env` file
- **Issue**: Check browser console for Razorpay errors

### Registration failing?
- Verify student roll number and name are passed correctly
- Check if event has available slots
- Check if event status is "upcoming"

## Future Enhancements

### Planned Features
- [ ] Event images/posters
- [ ] QR code tickets
- [ ] Event reminders
- [ ] Attendance tracking
- [ ] Event feedback/ratings
- [ ] Certificate generation
- [ ] Admin dashboard for event management
- [ ] Coordinator role for creating events
- [ ] Email notifications
- [ ] WhatsApp integration

### Database Migration
Currently using in-memory storage. To migrate to SQL:
1. Install SQLAlchemy: `pip install flask-sqlalchemy`
2. Update `event_management/models.py` with SQLAlchemy models
3. Create migrations
4. Update routes to use database sessions

## Support

For issues or questions:
1. Check the [API Reference](./API_INTEGRATION_GUIDE.md)
2. Review the [Testing Guide](./TESTING-GUIDE.md)
3. Check browser console for errors
4. Verify all dependencies are installed

## Credits

- **Payment Gateway**: Razorpay
- **Frontend**: Vanilla JavaScript with Glassmorphism design
- **Backend**: Flask with Blueprint architecture
- **Theme**: Luxury Dark Theme (Amber + Dark Blue)

---

**Version**: 1.0.0
**Last Updated**: November 2025
**Author**: MITS Attendance Optimizer Team
