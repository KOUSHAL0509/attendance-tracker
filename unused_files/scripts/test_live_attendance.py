#!/usr/bin/env python3
"""
Test script to verify live attendance monitoring with your IMS credentials
"""
import sys
import json
from app import scrape_attendance

def test_ims_scraping(username, password):
    """Test IMS scraping with provided credentials"""
    print("=" * 60)
    print("🧪 Testing IMS Portal Connection")
    print("=" * 60)
    print(f"\n📋 Username: {username}")
    print("🔐 Password: {'*' * len(password)}")
    print("\n🔄 Attempting to scrape attendance data...")
    print("-" * 60)
    
    try:
        result = scrape_attendance(username, password)
        
        if result:
            print("\n✅ SUCCESS! IMS portal connection working")
            print("=" * 60)
            
            # Display student info
            if 'studentName' in result:
                print(f"\n👤 Student: {result['studentName']}")
            if 'rollNumber' in result:
                print(f"🎓 Roll Number: {result['rollNumber']}")
            
            # Display attendance data
            if 'attendanceData' in result and result['attendanceData']:
                print(f"\n📊 Attendance Data Retrieved:")
                print("-" * 60)
                
                for subject_name, subject_data in result['attendanceData'].items():
                    present = subject_data.get('present', 0)
                    absent = subject_data.get('absent', 0)
                    total = subject_data.get('total', 0)
                    percentage = subject_data.get('percentage', 0)
                    
                    status_icon = "✅" if percentage >= 75 else "⚠️"
                    
                    print(f"\n{status_icon} {subject_name}")
                    print(f"   Present: {present} | Absent: {absent} | Total: {total}")
                    print(f"   Percentage: {percentage}%")
                
                print("\n" + "=" * 60)
                print("🎉 Live attendance monitoring will work perfectly!")
                print("=" * 60)
                
                # Summary
                total_subjects = len(result['attendanceData'])
                low_attendance = sum(1 for s in result['attendanceData'].values() 
                                   if s.get('percentage', 0) < 75)
                
                print(f"\n📈 Summary:")
                print(f"   Total Subjects: {total_subjects}")
                print(f"   Low Attendance (< 75%): {low_attendance}")
                
                if low_attendance > 0:
                    print(f"\n⚠️  Warning: {low_attendance} subject(s) below 75% attendance")
                else:
                    print(f"\n✅ All subjects have sufficient attendance!")
                
                return True
            else:
                print("\n⚠️  No attendance data found")
                print("This might be normal if no classes have been held yet.")
                return True
                
        else:
            print("\n❌ FAILED - Could not retrieve data from IMS portal")
            print("\nPossible reasons:")
            print("  1. Incorrect username or password")
            print("  2. IMS portal is down")
            print("  3. Network connection issue")
            print("  4. Account locked/suspended")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR occurred: {str(e)}")
        print("\nFull error details:")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🎯 IMS Live Attendance - Credentials Test")
    print("=" * 60)
    
    # Get credentials
    if len(sys.argv) >= 3:
        username = sys.argv[1]
        password = sys.argv[2]
    else:
        print("\n📝 Please enter your IMS credentials:")
        username = input("Username (e.g., 24691A28C9): ").strip()
        password = input("Password: ").strip()
    
    if not username or not password:
        print("\n❌ Error: Username and password are required!")
        sys.exit(1)
    
    # Test the connection
    success = test_ims_scraping(username, password)
    
    if success:
        print("\n" + "=" * 60)
        print("✅ READY TO USE LIVE ATTENDANCE!")
        print("=" * 60)
        print("\n🚀 Next steps:")
        print("   1. Open: http://localhost:8080/mobile-live-login")
        print("   2. Enter your credentials")
        print("   3. Start monitoring")
        print("   4. Get real-time updates when attendance is marked!")
        print("\n" + "=" * 60)
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("❌ CREDENTIALS TEST FAILED")
        print("=" * 60)
        print("\n🔧 Please:")
        print("   1. Verify your IMS credentials at http://mitsims.in")
        print("   2. Check if IMS portal is accessible")
        print("   3. Try again with correct credentials")
        print("\n" + "=" * 60)
        sys.exit(1)
