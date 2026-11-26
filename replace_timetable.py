#!/usr/bin/env python3
"""Replace timetable parsing logic with horizontal structure support."""

# Read the entire file
with open('app.py', 'r') as f:
    lines = f.readlines()

# New timetable parsing code (horizontal structure: days in rows, times in columns)
new_code = '''                if timetable_tab_clicked:
                    logging.info("🔍 Parsing timetable structure (horizontal: days in rows)...")
                    
                    # Take a screenshot for debugging
                    page.screenshot(path='/tmp/timetable_page.png')
                    logging.info("📸 Timetable screenshot saved")
                    
                    # Get all tables on the page
                    tables = page.locator('table').all()
                    logging.info(f"📊 Found {len(tables)} tables on timetable page")
                    
                    for table_idx, table in enumerate(tables):
                        try:
                            rows = table.locator('tr').all()
                            logging.info(f"   Table {table_idx + 1}: {len(rows)} rows")
                            
                            # Skip if too few rows
                            if len(rows) < 3:
                                continue
                            
                            # HORIZONTAL STRUCTURE: First row = time slots, subsequent rows = days
                            # Get first row (header with time slots)
                            first_row = rows[0]
                            header_cells = first_row.locator('th, td').all()
                            
                            # Extract time slots from first row (skip first cell which is usually "Day" or empty)
                            time_slots = []
                            for idx, cell in enumerate(header_cells):
                                cell_text = cell.inner_text().strip()
                                if idx == 0:
                                    continue  # Skip first column (usually "Day" label)
                                time_slots.append(cell_text if cell_text else f"Period {idx}")
                            
                            logging.info(f"   ⏰ Found {len(time_slots)} time slots: {time_slots[:3]}...")
                            
                            # Parse each subsequent row as a day
                            for row_idx in range(1, len(rows)):
                                row = rows[row_idx]
                                cells = row.locator('td, th').all()
                                
                                if len(cells) < 2:
                                    continue
                                
                                # First cell = day name
                                day_cell_text = cells[0].inner_text().strip().upper()
                                
                                # Map to full day name
                                day_name = None
                                if "MON" in day_cell_text:
                                    day_name = "Monday"
                                elif "TUE" in day_cell_text:
                                    day_name = "Tuesday"
                                elif "WED" in day_cell_text:
                                    day_name = "Wednesday"
                                elif "THU" in day_cell_text:
                                    day_name = "Thursday"
                                elif "FRI" in day_cell_text:
                                    day_name = "Friday"
                                elif "SAT" in day_cell_text:
                                    day_name = "Saturday"
                                elif "SUN" in day_cell_text:
                                    day_name = "Sunday"
                                
                                if not day_name:
                                    continue  # Not a day row
                                
                                logging.info(f"   📅 Parsing {day_name}...")
                                
                                # Parse each class (starting from second cell)
                                for col_idx in range(1, len(cells)):
                                    cell = cells[col_idx]
                                    cell_text = cell.inner_text().strip()
                                    
                                    # Skip empty cells, breaks, lunch
                                    if not cell_text or cell_text.upper() in ["", "-", "BREAK", "LUNCH", "FREE", "RECESS"]:
                                        continue
                                    
                                    # Get corresponding time slot (col_idx - 1 because we skipped first column)
                                    time_slot = time_slots[col_idx - 1] if (col_idx - 1) < len(time_slots) else f"Period {col_idx}"
                                    
                                    # Parse cell content: might be "SUBJECT\nFACULTY" or "SUBJECT\nROOM" or just "SUBJECT"
                                    lines = cell_text.split('\n')
                                    subject = lines[0].strip()
                                    
                                    # Try to extract classroom/faculty from additional lines
                                    classroom = "TBA"
                                    if len(lines) > 1:
                                        # Could be faculty name or room number
                                        extra_info = lines[1].strip()
                                        # If it looks like a room (contains numbers), use it
                                        if any(char.isdigit() for char in extra_info):
                                            classroom = extra_info
                                        else:
                                            # Might be faculty name, but we'll store it anyway
                                            classroom = extra_info
                                    
                                    # Also check for " - " separator in subject line
                                    if ' - ' in subject:
                                        parts = subject.split(' - ', 1)
                                        subject = parts[0].strip()
                                        classroom = parts[1].strip()
                                    
                                    timetable_dict[day_name].append({
                                        "time": time_slot,
                                        "subject": subject,
                                        "classroom": classroom
                                    })
                            
                            # Log what we found
                            total_classes = sum(len(classes) for classes in timetable_dict.values())
                            if total_classes > 0:
                                logging.info(f"✅ Parsed {total_classes} classes across all days")
                                for day, classes in timetable_dict.items():
                                    if classes:
                                        logging.info(f"   {day}: {len(classes)} classes - {[c['subject'] for c in classes]}")
                                break  # Found and parsed the timetable, exit table loop
                            
                        except Exception as e:
                            logging.warning(f"⚠️ Error parsing table {table_idx + 1}: {e}")
                            import traceback
                            logging.warning(traceback.format_exc())
                            continue
                    
                    # Check if we got any data
                    total_parsed = sum(len(classes) for classes in timetable_dict.values())
                    if total_parsed == 0:
'''

# Find start and end lines
start_line = None
end_line = None

for i, line in enumerate(lines):
    if 'if timetable_tab_clicked:' in line and i > 500:
        start_line = i
    if start_line and '# Check if we got any data' in line and i > start_line:
        end_line = i
        break

if start_line is None or end_line is None:
    print(f"Error: Could not find markers (start={start_line}, end={end_line})")
    exit(1)

print(f"Found section: lines {start_line + 1} to {end_line + 1}")
print(f"Replacing {end_line - start_line} lines with new code")

# Replace the section
new_lines = lines[:start_line] + [new_code + '\n'] + lines[end_line:]

# Write back
with open('app.py', 'w') as f:
    f.writelines(new_lines)

print("✅ Successfully replaced timetable parsing logic!")
print(f"Old: {end_line - start_line} lines")
print(f"New: {len(new_code.split(chr(10)))} lines")
