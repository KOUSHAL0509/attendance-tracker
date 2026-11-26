# Enhanced Attendance Planner with MITSIMS Integration
# Calculates and shows which classes you need to attend to reach 75%

```javascript
// ============================================================================
// ENHANCED ATTENDANCE PLANNER - Show classes needed to maintain 75%
// ============================================================================

class AttendancePlanner {
    constructor() {
        this.requiredPercentage = 75;
        this.classes = []; // All courses from MITSIMS
        this.plannedAttendance = {}; // Which classes user plans to attend
    }

    /**
     * Calculate how many more classes needed to reach required percentage
     * @param {number} currentAttended - Classes attended so far
     * @param {number} currentTotal - Total classes conducted so far
     * @param {number} remainingClasses - Classes remaining in semester
     * @returns {number} Classes needed to attend to reach 75%
     */
    calculateClassesNeeded(currentAttended, currentTotal, remainingClasses) {
        const totalClassesAtEnd = currentTotal + remainingClasses;
        const classesNeededToAttend = Math.ceil(
            (this.requiredPercentage / 100) * totalClassesAtEnd - currentAttended
        );

        return Math.max(0, Math.min(classesNeededToAttend, remainingClasses));
    }

    /**
     * Calculate percentage if you attend X more classes
     * @param {number} currentAttended
     * @param {number} currentTotal
     * @param {number} futurePlanned - How many more classes you plan to attend
     * @returns {number} Resulting attendance percentage
     */
    calculateResultingPercentage(currentAttended, currentTotal, futurePlanned) {
        const newAttended = currentAttended + futurePlanned;
        const newTotal = currentTotal + futurePlanned;
        return newTotal > 0 ? (newAttended / newTotal) * 100 : 0;
    }

    /**
     * Generate attendance plan for each class
     */
    generateAttendancePlan(courses) {
        const plan = [];

        courses.forEach(course => {
            const attended = course.attended || 0;
            const conducted = course.conducted || 0;
            const remaining = course.remaining || 0;
            
            // Current percentage for this course
            const currentPercent = conducted > 0 ? (attended / conducted) * 100 : 0;
            
            // Classes needed to reach 75%
            const classesNeeded = this.calculateClassesNeeded(attended, conducted, remaining);
            
            // If you attend the remaining classes, what's the final percentage?
            const maxPossiblePercent = (attended + remaining) / (conducted + remaining) * 100;
            
            // If you attend only the needed classes, what's the percentage?
            const attendingNeededPercent = (attended + classesNeeded) / (conducted + classesNeeded) * 100;

            plan.push({
                courseCode: course.code,
                courseName: course.name,
                currentAttended: attended,
                currentConducted: conducted,
                currentPercent: Math.round(currentPercent * 100) / 100,
                remaining: remaining,
                classesNeeded: classesNeeded,
                maxPossiblePercent: Math.round(maxPossiblePercent * 100) / 100,
                attendingNeededPercent: Math.round(attendingNeededPercent * 100) / 100,
                status: currentPercent >= 75 ? '✅ Safe' : '⚠️ At Risk',
                priority: currentPercent < 70 ? 'HIGH' : (currentPercent < 75 ? 'MEDIUM' : 'LOW')
            });
        });

        return plan.sort((a, b) => {
            const priorityOrder = { HIGH: 1, MEDIUM: 2, LOW: 3 };
            return priorityOrder[a.priority] - priorityOrder[b.priority];
        });
    }

    /**
     * Mark a class as "will attend"
     */
    markAsWillAttend(courseCode) {
        this.plannedAttendance[courseCode] = true;
    }

    /**
     * Unmark a class
     */
    markAsWontAttend(courseCode) {
        delete this.plannedAttendance[courseCode];
    }

    /**
     * Calculate overall percentage with planned attendance
     */
    calculateOverallWithPlans(courses) {
        let totalNewAttended = 0;
        let totalNewConducted = 0;

        courses.forEach(course => {
            const willAttend = this.plannedAttendance[course.code] || false;
            totalNewAttended += course.attended + (willAttend ? 1 : 0);
            totalNewConducted += course.conducted + 1;
        });

        return totalNewConducted > 0 ? (totalNewAttended / totalNewConducted) * 100 : 0;
    }
}

// ============================================================================
// INTEGRATION WITH MITSIMS - Fetch real data
// ============================================================================

class MITSIMSIntegration {
    constructor() {
        this.baseURL = '/api'; // Your Flask backend endpoint
    }

    /**
     * Fetch attendance data from MITSIMS via backend
     */
    async fetchAttendanceData(rollNumber, password) {
        try {
            const response = await fetch(`${this.baseURL}/scrape`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    username: rollNumber,
                    password: password
                })
            });

            if (!response.ok) {
                throw new Error('Failed to fetch attendance data');
            }

            const data = await response.json();
            return this.parseAttendanceData(data);

        } catch (error) {
            console.error('MITSIMS fetch error:', error);
            throw error;
        }
    }

    /**
     * Parse MITSIMS response into usable format
     */
    parseAttendanceData(rawData) {
        return rawData.courses.map((course, index) => ({
            code: this.extractCourseCode(course),
            name: course,
            attended: rawData.classes_attended[index] || 0,
            conducted: rawData.classes_conducted[index] || 0,
            percentage: rawData.percentages[index] || 0,
            remaining: this.estimateRemainingClasses(rawData.classes_conducted[index]) // Estimate
        }));
    }

    /**
     * Extract course code from course name
     */
    extractCourseCode(courseName) {
        const codeMap = {
            'DISCRETE MATHEMATICAL STRUCTURES': 'DMS',
            'DATABASE MANAGEMENT SYSTEMS': 'DBMS',
            'JAVA PROGRAMMING': 'JAVA',
            'PYTHON PROGRAMMING LAB': 'Python Lab',
            'DIGITAL LOGIC': 'DLCO',
            'UNIVERSAL HUMAN VALUES': 'UHV',
            'ECONOMICS': 'EFAE'
        };

        for (const [key, value] of Object.entries(codeMap)) {
            if (courseName.toUpperCase().includes(key)) {
                return value;
            }
        }
        return courseName.substring(0, 4);
    }

    /**
     * Estimate remaining classes (can be improved with actual semester data)
     */
    estimateRemainingClasses(conducted) {
        // Assuming 15-week semester, estimate remaining based on what's conducted
        const weeksPassed = Math.ceil(conducted / 2); // Rough estimate
        const weeksRemaining = Math.max(0, 15 - weeksPassed);
        return weeksRemaining * 2; // 2 classes per week average
    }
}

// ============================================================================
// UI COMPONENT - Display attendance planner
// ============================================================================

class AttendancePlannerUI {
    constructor(planner, containerId) {
        this.planner = planner;
        this.container = document.getElementById(containerId);
        this.plan = [];
    }

    /**
     * Render the attendance planner interface
     */
    renderPlan(courses) {
        this.plan = this.planner.generateAttendancePlan(courses);
        
        let html = `
            <div class="attendance-planner-container">
                <div class="planner-header">
                    <h2>📚 Attendance Optimizer</h2>
                    <p>Click classes to mark which ones you'll attend. See your updated percentage in real-time!</p>
                </div>

                <div class="planner-stats">
                    <div class="stat-box">
                        <span class="stat-label">Current Overall %</span>
                        <span class="stat-value" id="currentOverallPercent">--</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Target %</span>
                        <span class="stat-value target">75%</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">With Your Plan %</span>
                        <span class="stat-value planned" id="plannedOverallPercent">--</span>
                    </div>
                </div>

                <div class="courses-container">
        `;

        // Group by priority
        const highPriority = this.plan.filter(c => c.priority === 'HIGH');
        const mediumPriority = this.plan.filter(c => c.priority === 'MEDIUM');
        const lowPriority = this.plan.filter(c => c.priority === 'LOW');

        // Render high priority (at-risk) courses
        if (highPriority.length > 0) {
            html += `<div class="priority-section high-priority">
                <h3>🔴 HIGH PRIORITY - Attend These!</h3>
                <div class="courses-grid">`;
            
            highPriority.forEach(course => {
                html += this.renderCourseCard(course);
            });
            
            html += `</div></div>`;
        }

        // Render medium priority courses
        if (mediumPriority.length > 0) {
            html += `<div class="priority-section medium-priority">
                <h3>🟡 MEDIUM PRIORITY - Recommended</h3>
                <div class="courses-grid">`;
            
            mediumPriority.forEach(course => {
                html += this.renderCourseCard(course);
            });
            
            html += `</div></div>`;
        }

        // Render low priority courses
        if (lowPriority.length > 0) {
            html += `<div class="priority-section low-priority">
                <h3>🟢 LOW PRIORITY - You're Safe</h3>
                <div class="courses-grid">`;
            
            lowPriority.forEach(course => {
                html += this.renderCourseCard(course);
            });
            
            html += `</div></div>`;
        }

        html += `
                </div>
            </div>
        `;

        this.container.innerHTML = html;
        this.attachEventListeners();
        this.updateStats();
    }

    /**
     * Render individual course card
     */
    renderCourseCard(course) {
        const isPlanned = this.planner.plannedAttendance[course.courseCode] || false;
        
        return `
            <div class="course-card ${isPlanned ? 'selected' : ''} ${course.currentPercent >= 75 ? 'safe' : 'at-risk'}" 
                 data-course-code="${course.courseCode}">
                
                <div class="course-header">
                    <div class="course-code">${course.courseCode}</div>
                    <div class="course-status ${course.priority}">${course.status}</div>
                </div>

                <div class="course-name">${course.courseName}</div>

                <div class="attendance-info">
                    <div class="current-stats">
                        <span>Current: <strong>${course.currentAttended}/${course.currentConducted}</strong></span>
                        <span class="percent ${course.currentPercent >= 75 ? 'safe-percent' : 'risk-percent'}">
                            ${course.currentPercent.toFixed(1)}%
                        </span>
                    </div>

                    <div class="remaining-info">
                        <span>Remaining: <strong>${course.remaining}</strong> classes</span>
                    </div>

                    <div class="requirement-box">
                        <span class="label">Need to attend:</span>
                        <span class="needed">${course.classesNeeded}/${course.remaining}</span>
                        <span class="hint">to reach 75%</span>
                    </div>
                </div>

                <div class="percentage-projection">
                    <div class="projection-row">
                        <span>If you attend all remaining:</span>
                        <span class="percent-value success">${course.maxPossiblePercent.toFixed(1)}%</span>
                    </div>
                    <div class="projection-row">
                        <span>If you attend the required:</span>
                        <span class="percent-value target">${course.attendingNeededPercent.toFixed(1)}%</span>
                    </div>
                </div>

                <button class="attend-button ${isPlanned ? 'active' : ''}">
                    ${isPlanned ? '✅ Will Attend' : '📅 Plan to Attend'}
                </button>
            </div>
        `;
    }

    /**
     * Attach click handlers to course cards
     */
    attachEventListeners() {
        document.querySelectorAll('.course-card').forEach(card => {
            card.addEventListener('click', () => {
                const courseCode = card.dataset.courseCode;
                
                if (this.planner.plannedAttendance[courseCode]) {
                    this.planner.markAsWontAttend(courseCode);
                    card.classList.remove('selected');
                } else {
                    this.planner.markAsWillAttend(courseCode);
                    card.classList.add('selected');
                }

                this.updateStats();
            });
        });
    }

    /**
     * Update overall statistics
     */
    updateStats() {
        // Calculate current overall percentage
        let currentTotal = 0;
        let currentAttended = 0;

        this.plan.forEach(course => {
            currentTotal += course.currentConducted;
            currentAttended += course.currentAttended;
        });

        const currentOverallPercent = currentTotal > 0 
            ? (currentAttended / currentTotal) * 100 
            : 0;

        // Calculate planned overall percentage
        let plannedAttended = currentAttended;
        let plannedTotal = currentTotal;

        this.plan.forEach(course => {
            if (this.planner.plannedAttendance[course.courseCode]) {
                plannedAttended += 1;
                plannedTotal += 1;
            }
        });

        const plannedOverallPercent = plannedTotal > 0 
            ? (plannedAttended / plannedTotal) * 100 
            : 0;

        // Update UI
        document.getElementById('currentOverallPercent').textContent = 
            currentOverallPercent.toFixed(1) + '%';
        
        document.getElementById('plannedOverallPercent').textContent = 
            plannedOverallPercent.toFixed(1) + '%';

        // Change color based on if plan meets 75%
        const plannedElement = document.getElementById('plannedOverallPercent');
        if (plannedOverallPercent >= 75) {
            plannedElement.style.color = '#4CAF50'; // Green
            plannedElement.parentElement.style.backgroundColor = 'rgba(76, 175, 80, 0.1)';
        } else {
            plannedElement.style.color = '#ff5252'; // Red
            plannedElement.parentElement.style.backgroundColor = 'rgba(255, 82, 82, 0.1)';
        }
    }
}

// ============================================================================
// MAIN APPLICATION INTEGRATION
// ============================================================================

// Initialize when page loads
async function initializeAttendancePlanner(rollNumber, password) {
    try {
        // Show loading state
        showLoadingSpinner('Fetching your attendance data...');

        // Fetch data from MITSIMS
        const mitsims = new MITSIMSIntegration();
        const courses = await mitsims.fetchAttendanceData(rollNumber, password);

        // Create planner
        const planner = new AttendancePlanner();
        const ui = new AttendancePlannerUI(planner, 'attendancePlannerContainer');

        // Render UI
        ui.renderPlan(courses);

        hideLoadingSpinner();
        showToast('✅ Attendance data loaded successfully!');

    } catch (error) {
        console.error('Planner initialization error:', error);
        hideLoadingSpinner();
        showToast('❌ Error: ' + error.message);
    }
}

// Export for use in main app
window.AttendancePlanner = AttendancePlanner;
window.MITSIMSIntegration = MITSIMSIntegration;
window.AttendancePlannerUI = AttendancePlannerUI;
window.initializeAttendancePlanner = initializeAttendancePlanner;
```

## CSS Styling

```css
/* Attendance Planner Styles */

.attendance-planner-container {
    padding: 20px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    border-radius: 12px;
    color: white;
    margin: 20px 0;
}

.planner-header {
    text-align: center;
    margin-bottom: 30px;
}

.planner-header h2 {
    font-size: 28px;
    margin-bottom: 10px;
    color: white;
}

.planner-header p {
    font-size: 14px;
    opacity: 0.9;
    color: white;
}

.planner-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 15px;
    margin-bottom: 30px;
}

.stat-box {
    background: rgba(255, 255, 255, 0.1);
    padding: 20px;
    border-radius: 8px;
    text-align: center;
    backdrop-filter: blur(10px);
}

.stat-label {
    display: block;
    font-size: 12px;
    opacity: 0.8;
    margin-bottom: 8px;
    text-transform: uppercase;
    letter-spacing: 1px;
}

.stat-value {
    display: block;
    font-size: 32px;
    font-weight: bold;
    color: white;
}

.stat-value.target {
    color: #FFD700;
}

.priority-section {
    margin-bottom: 40px;
}

.priority-section h3 {
    font-size: 18px;
    margin-bottom: 15px;
    color: white;
    text-transform: uppercase;
}

.courses-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 15px;
}

.course-card {
    background: white;
    border-radius: 10px;
    padding: 20px;
    cursor: pointer;
    transition: all 0.3s ease;
    border: 3px solid transparent;
    color: #333;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.course-card:hover {
    transform: translateY(-5px);
    box-shadow: 0 8px 12px rgba(0, 0, 0, 0.2);
}

.course-card.selected {
    border-color: #4CAF50;
    background-color: #f1f8f4;
}

.course-card.at-risk {
    border-left: 5px solid #ff5252;
}

.course-card.safe {
    border-left: 5px solid #4CAF50;
}

.course-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
}

.course-code {
    font-weight: bold;
    font-size: 16px;
    color: #667eea;
}

.course-status {
    font-size: 12px;
    padding: 4px 8px;
    border-radius: 4px;
    font-weight: bold;
}

.course-status.HIGH {
    background: #ff5252;
    color: white;
}

.course-status.MEDIUM {
    background: #FFC107;
    color: #333;
}

.course-status.LOW {
    background: #4CAF50;
    color: white;
}

.course-name {
    font-size: 14px;
    font-weight: 500;
    margin-bottom: 15px;
    color: #555;
}

.attendance-info {
    background: #f5f5f5;
    padding: 15px;
    border-radius: 6px;
    margin-bottom: 15px;
}

.current-stats,
.remaining-info {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    margin-bottom: 10px;
}

.current-stats strong,
.remaining-info strong {
    color: #333;
    font-weight: 600;
}

.percent {
    font-weight: bold;
    padding: 2px 6px;
    border-radius: 3px;
}

.percent.safe-percent {
    background: #4CAF50;
    color: white;
}

.percent.risk-percent {
    background: #ff5252;
    color: white;
}

.requirement-box {
    background: #fff3cd;
    padding: 10px;
    border-radius: 4px;
    font-size: 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 10px;
}

.needed {
    font-weight: bold;
    color: #ff6f00;
    font-size: 16px;
}

.hint {
    font-size: 11px;
    color: #888;
    text-align: right;
    flex: 1;
}

.percentage-projection {
    background: #e3f2fd;
    padding: 12px;
    border-radius: 6px;
    margin-bottom: 15px;
    font-size: 12px;
}

.projection-row {
    display: flex;
    justify-content: space-between;
    margin-bottom: 8px;
}

.projection-row:last-child {
    margin-bottom: 0;
}

.percent-value {
    font-weight: bold;
    padding: 2px 6px;
    border-radius: 3px;
}

.percent-value.success {
    background: #4CAF50;
    color: white;
}

.percent-value.target {
    background: #FFC107;
    color: #333;
}

.attend-button {
    width: 100%;
    padding: 10px;
    border: 2px solid #667eea;
    background: white;
    color: #667eea;
    border-radius: 6px;
    font-weight: bold;
    cursor: pointer;
    transition: all 0.3s ease;
}

.attend-button:hover {
    background: #667eea;
    color: white;
}

.attend-button.active {
    background: #4CAF50;
    border-color: #4CAF50;
    color: white;
}

/* Loading spinner */
.loading-spinner {
    text-align: center;
    padding: 40px;
}

.spinner {
    border: 4px solid #f3f3f3;
    border-top: 4px solid #667eea;
    border-radius: 50%;
    width: 40px;
    height: 40px;
    animation: spin 1s linear infinite;
    margin: 0 auto 20px;
}

@keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}

/* Responsive */
@media (max-width: 768px) {
    .courses-grid {
        grid-template-columns: 1fr;
    }

    .planner-stats {
        grid-template-columns: 1fr;
    }

    .stat-value {
        font-size: 24px;
    }
}
```

## Usage in HTML

```html
<!-- Add to your main app HTML -->
<div id="attendancePlannerContainer"></div>

<!-- Include the script -->
<script src="attendance-planner.js"></script>

<!-- Initialize after login -->
<script>
    // After user logs in successfully
    const rollNumber = '22CS1234';
    const password = 'yourPassword';
    
    initializeAttendancePlanner(rollNumber, password);
</script>
```

## Features:

✅ **Real Data from MITSIMS** - Fetches actual attendance data  
✅ **Smart Priority System** - Highlights at-risk courses  
✅ **Interactive Planning** - Click to mark classes you'll attend  
✅ **Real-time Percentage** - See how your attendance changes instantly  
✅ **Per-Class Calculation** - Shows exactly how many classes needed in each course  
✅ **Visual Feedback** - Color-coded priorities and projections  
✅ **Mobile Responsive** - Works on all devices  

This will give you a beautiful, interactive interface that shows which classes you need to attend to maintain 75% attendance! 🎓