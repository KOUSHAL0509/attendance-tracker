#!/usr/bin/env python3
"""
Test script for Events feature
"""

from event_management.models import Event, add_event, get_all_events
from datetime import datetime, timedelta

def create_sample_events():
    """Create sample events for testing"""
    
    # Event 1: Free workshop
    event1 = Event(
        name="Python Workshop",
        description="Learn Python programming basics with hands-on exercises. Perfect for beginners!",
        category="Workshop",
        event_date=(datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d'),
        venue="Computer Lab - Block A",
        max_participants=50,
        entry_fee=0.0,
        coordinator_id=1  # Default coordinator
    )
    add_event(event1)
    print(f"✓ Created event: {event1.name} (Free)")
    
    # Event 2: Paid hackathon
    event2 = Event(
        name="24-Hour Hackathon",
        description="Build innovative solutions to real-world problems. Win prizes worth ₹50,000!",
        category="Competition",
        event_date=(datetime.now() + timedelta(days=14)).strftime('%Y-%m-%d'),
        venue="Main Auditorium",
        max_participants=100,
        entry_fee=300.0,
        coordinator_id=1
    )
    add_event(event2)
    print(f"✓ Created event: {event2.name} (₹{event2.entry_fee})")
    
    # Event 3: Free seminar
    event3 = Event(
        name="AI & Machine Learning Seminar",
        description="Industry experts share insights on latest trends in AI and ML",
        category="Seminar",
        event_date=(datetime.now() + timedelta(days=21)).strftime('%Y-%m-%d'),
        venue="Seminar Hall",
        max_participants=200,
        entry_fee=0.0,
        coordinator_id=1
    )
    add_event(event3)
    print(f"✓ Created event: {event3.name} (Free)")
    
    # Event 4: Paid cultural fest
    event4 = Event(
        name="TechFest 2024",
        description="Annual technical and cultural festival with performances, competitions, and food stalls",
        category="Festival",
        event_date=(datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d'),
        venue="College Grounds",
        max_participants=500,
        entry_fee=150.0,
        coordinator_id=1
    )
    add_event(event4)
    print(f"✓ Created event: {event4.name} (₹{event4.entry_fee})")

def list_all_events():
    """List all created events"""
    events = get_all_events()
    print(f"\n📋 Total Events: {len(events)}")
    print("="*80)
    for event in events:
        print(f"\n🎉 {event.name}")
        print(f"   Category: {event.category} | Status: {event.status}")
        print(f"   Date: {event.event_date}")
        print(f"   Location: {event.venue}")
        print(f"   Fee: {'FREE' if event.entry_fee == 0 else f'₹{event.entry_fee}'}")
        print(f"   Max Participants: {event.max_participants}")
        print(f"   Coordinator ID: {event.coordinator_id}")

if __name__ == '__main__':
    print("🚀 Creating sample events...")
    print("="*80)
    create_sample_events()
    list_all_events()
    print("\n✅ Sample events created successfully!")
    print("\n💡 You can now:")
    print("   1. Start the app: python3 app.py")
    print("   2. Open: http://localhost:8080")
    print("   3. Login and click the 'Events' button")
    print("   4. View and register for events!")
