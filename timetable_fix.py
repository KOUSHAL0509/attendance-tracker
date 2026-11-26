# Replacement code for horizontal timetable parsing
# Insert this starting at line 572 in app.py

CODE = '''
                if timetable_tab_clicked:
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
                            
                            # HORIZONTAL: First row = time slots, First column = days
                            header_row = rows[0]
                            time_cells = header_row.locator('th, td').all()
                            time_slots = [cell.inner_text().strip() for cell in time_cells]
                            
                            logging.info(f"   ⏰ Time header: {time_slots[:5]}...")
                            
                            # Each subsequent row is a day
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
                                
                                logging.info(f"   📅 {day_name}...")
                                
                                # Parse each class (columns 1+)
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
                            
                            total = sum(len(v) for v in timetable_dict.values())
                            if total > 0:
                                logging.info(f"✅ Parsed {total} classes total")
                                for d, classes in timetable_dict.items():
                                    if classes:
                                        logging.info(f"   {d}: {len(classes)} - {[c['subject'] for c in classes]}")
                                break
                                
                        except Exception as e:
                            logging.warning(f"⚠️ Table {table_idx + 1} error: {e}")
                            logging.error(traceback.format_exc())
'''

print("Copy lines 572-685 from app.py and replace with the CODE above")
