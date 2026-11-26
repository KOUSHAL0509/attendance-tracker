#!/usr/bin/env python3
import json

with open('/tmp/test_weekly.json', 'r') as f:
    data = json.load(f)

print('\n' + '='*70)
print('  📅 WEEKLY ATTENDANCE PLANNING')
print('='*70 + '\n')
print(f'Student: {data["name"]}')
print(f'Overall: {data["overall_percentage"]}%\n')
print('-'*70)

for course in data['courses'][:8]:
    print(f"\n📚 {course['name']}")
    print(f"   Current: {course['attended']}/{course['conducted']} = {course['percentage']}%")
    print(f"   Status: {course['status']}")
    print(f"   📅 Classes THIS WEEK: {course['classes_this_week']}")
    
    if course['must_attend_this_week'] > 0:
        print(f"   ✅ Must Attend: {course['must_attend_this_week']}")
        print(f"   ❌ Can Bunk: {course['can_bunk_this_week']}")
    else:
        print(f"   🎉 Can bunk ALL {course['can_bunk_this_week']} classes!")
    
    print(f"   📊 If attend all week: {course['percentage_if_attend_all_week']}%")
    print(f"   📊 If bunk all week: {course['percentage_if_bunk_all_week']}%")

print('\n' + '='*70)
print('  🎯 WEEKLY SUMMARY')
print('='*70 + '\n')

total_classes = sum(c['classes_this_week'] for c in data['courses'])
must_attend = sum(c['must_attend_this_week'] for c in data['courses'])
can_bunk = sum(c['can_bunk_this_week'] for c in data['courses'])

print(f"Total classes this week: {total_classes}")
print(f"Must attend to stay above 75%: {must_attend}")
print(f"Can safely bunk: {can_bunk}")
print(f"\n💡 Recommendation: Attend {must_attend}/{total_classes} classes")

print('\n' + '='*70)
