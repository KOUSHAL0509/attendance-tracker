#!/usr/bin/env python3
"""
Test the new percentage calculation method
"""

# Sample subjects data
subjects = [
    {'name': 'DBMS', 'attended': 20, 'conducted': 40, 'percentage': 50.0},
    {'name': 'Python', 'attended': 30, 'conducted': 40, 'percentage': 75.0},
    {'name': 'DSA', 'attended': 35, 'conducted': 40, 'percentage': 87.5},
    {'name': 'OS', 'attended': 28, 'conducted': 40, 'percentage': 70.0},
    {'name': 'TT', 'attended': 15, 'conducted': 30, 'percentage': 50.0}
]

# OLD METHOD: Total attended / Total conducted
total_attended = sum(s['attended'] for s in subjects)
total_conducted = sum(s['conducted'] for s in subjects)
old_method = (total_attended / total_conducted) * 100

# NEW METHOD: Average of all subject percentages
new_method_all = sum(s['percentage'] for s in subjects) / len(subjects)

# NEW METHOD: Average excluding TT
non_tt_subjects = [s for s in subjects if s['name'] != 'TT']
new_method_official = sum(s['percentage'] for s in non_tt_subjects) / len(non_tt_subjects)

print("=" * 70)
print("📊 PERCENTAGE CALCULATION COMPARISON")
print("=" * 70)
print("\nSubjects:")
for s in subjects:
    print(f"  {s['name']:10} {s['attended']}/{s['conducted']} = {s['percentage']:.2f}%")

print(f"\n{'─' * 70}")
print(f"OLD METHOD (Total attended/conducted):")
print(f"  {total_attended}/{total_conducted} = {old_method:.2f}%")

print(f"\n{'─' * 70}")
print(f"NEW METHOD (Average of subject percentages):")
print(f"  Official (excl. TT): (50+75+87.5+70)/4 = {new_method_official:.2f}%")
print(f"  Overall (with TT):   (50+75+87.5+70+50)/5 = {new_method_all:.2f}%")

print(f"\n{'─' * 70}")
print(f"DIFFERENCE:")
print(f"  Old method: {old_method:.2f}%")
print(f"  New method (official): {new_method_official:.2f}%")
print(f"  Difference: {abs(old_method - new_method_official):.2f}%")

print(f"\n{'─' * 70}")
print("✨ WHY THE CHANGE?")
print("The new method gives equal weight to each subject,")
print("regardless of the number of classes conducted.")
print("This is more fair and accurate for overall performance.")
print("=" * 70)
