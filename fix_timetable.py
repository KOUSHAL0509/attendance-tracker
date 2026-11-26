#!/usr/bin/env python3
"""Fix timetable parsing to handle horizontal structure"""

with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the start of the timetable parsing section
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if 'if timetable_tab_clicked:' in line and 'Now scrape Time Table' in ''.join(lines[max(0,i-10):i]):
        start_idx = i
    elif start_idx and '# Check if we got any data' in line:
        end_idx = i
        break

if not start_idx or not end_idx:
    print("Could not find timetable section")
    exit(1)

print(f"Found timetable section: lines {start_idx+1} to {end_idx+1}")

# New horizontal parsing code
new_code = '''                if timetable_tab_clicked:
                    logging.info("🔍 Parsing HORIZONTAL timetable (days in rows, times in columns)...")
                    
                    # Take a screenshot for debugging
                    page.screenshot(path='/tmp/timetable_page.png')
                    logging.info("📸 Timetable screenshot saved")
                    
                    # Get all tables on the page
                    tables = page.locator('table').all()
                    logging.info(f"📋 Found {len(tables)} tables on timetable page")
                    
                    for table_idx, table in enumerate(tables):
                        try:
                            rows = table.locator('tr').all()
                            logging.info(f"   Table {table_idx + 1}: {len(rows)} rows")
                            
                            if len(rows) < 3:
                                continue
                            
                            # HORIZONTAL: First row = time slots, Each row = one day
                            header_row = rows[0]
                            time_cells = header_row.locator('th, td').all()
                            time_slots = [cell.inner_text().strip() for cell in time_cells]
                            
                            logging.info(f"   ⏰ Time slots: {time_slots[:5] if len(time_slots) > 5 else time_slots}")
                            
                            # Parse each day row
                            for row_idx in range(1, len(rows)):
                                row = rows[row_idx]
                                cells = row.locator('td, th').all()
                                
                                if len(cells) < 2:
                                    continue
                                
                                # First cell = day name
                                day_text = cells[0].inner_text().strip().upper()
                                
                                day_name = None
                                if "MON" in day_text:
                                    day_name = "Monday"
                                elif "TUE" in day_text:
                                    day_name = "Tuesday"
                                elif "WED" in day_text:
                                    day_name = "Wednesday"
                                elif "THU" in day_text:
                                    day_name = "Thursday"
                                elif "FRI" in day_text:
                                    day_name = "Friday"
                                elif "SAT" in day_text:
                                    day_name = "Saturday"
                                elif "SUN" in day_text:
                                    day_name = "Sunday"
                                
                                if not day_name:
                                    continue
                                
                                logging.info(f"   📅 Parsing {day_name}...")
                                
                                # Parse each time slot (columns 1+)
                                for col_idx in range(1, len(cells)):
                                    cell_text = cells[col_idx].inner_text().strip()
                                    
                                    if not cell_text or cell_text.upper() in ["", "-", "BREAK", "LUNCH", "FREE"]:
                                        continue
                                    
                                    time_slot = time_slots[col_idx] if col_idx < len(time_slots) else "TBA"
                                    
                                    lines = cell_text.split('\\n')
                                    subject = lines[0].strip().replace('...', '')
                                    classroom = lines[1].strip() if len(lines) > 1 else "TBA"
                                    
                                    timetable_dict[day_name].append({
                                        "time": time_slot,
                                        "subject": subject,
                                        "classroom": classroom
                                    })
                                    
                                    logging.info(f"      • {time_slot}: {subject}")
                            
                            total = sum(len(v) for v in timetable_dict.values())
                            if total > 0:
                                logging.info(f"✅ Parsed {total} classes across all days")
                                for d, classes in timetable_dict.items():
                                    if classes:
                                        logging.info(f"   {d}: {len(classes)} classes")
                                break
                                
                        except Exception as e:
                            logging.warning(f"⚠️ Error parsing table {table_idx + 1}: {e}")
                            logging.error(traceback.format_exc())
                    
                    # Check if we got any data
'''

# Replace the section
new_lines = lines[:start_idx] + [new_code + '\n'] + lines[end_idx:]

# Write back
with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("✅ Fixed! Timetable parsing now handles horizontal structure.")
