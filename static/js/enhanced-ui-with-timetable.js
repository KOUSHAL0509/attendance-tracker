// ATTENDANCE OPTIMIZER WITH TIMETABLE INTEGRATION

class TimetableManager {
    constructor(timetable) {
        this.timetable = timetable;
        this.today = this.getToday();
    }

    getToday() {
        const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
        const today = new Date();
        return {
            name: days[today.getDay()],
            date: today.toLocaleDateString(),
            fullDate: today.toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })
        };
    }

    getTodaysSchedule() {
        return this.timetable[this.today.name] || [];
    }

    getWeeklySchedule() {
        const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
        const weekSchedule = {};
        days.forEach(day => {
            weekSchedule[day] = this.timetable[day] || [];
        });
        return weekSchedule;
    }
}

class EnhancedAttendanceUI {
    constructor(containerId, timetable) {
        this.container = document.getElementById(containerId);
        this.timetableManager = new TimetableManager(timetable);
    }

    render(analysis) {
        let html = `<div class="enhanced-dashboard">`;
        html += this.renderTodaysClassesBanner(analysis);
        html += this.renderTabInterface(analysis);
        html += `</div>`;
        this.container.innerHTML = html;
        this.attachEventListeners();
    }

    renderTodaysClassesBanner(analysis) {
        const todaysClasses = this.timetableManager.getTodaysSchedule();
        const mustAttendClasses = todaysClasses.filter(cls => {
            const courseData = analysis.courses.find(c => c.code === cls.code);
            return courseData && courseData.priority === 'CRITICAL';
        });

        const canSkipClasses = todaysClasses.filter(cls => {
            const courseData = analysis.courses.find(c => c.code === cls.code);
            return courseData && courseData.priority === 'LOW';
        });

        return `
            <div class="todays-classes-banner">
                <div class="banner-header">
                    <h2>📅 TODAY'S CLASSES</h2>
                    <span class="today-date">${this.timetableManager.today.fullDate}</span>
                </div>
                <div class="todays-classes-grid">
                    <div class="must-attend-section">
                        <h3>🔴 MUST ATTEND (${mustAttendClasses.length})</h3>
                        ${mustAttendClasses.map(cls => this.renderTodayCard(cls, analysis)).join('')}
                    </div>
                    <div class="can-skip-section">
                        <h3>🟢 CAN SKIP (${canSkipClasses.length})</h3>
                        ${canSkipClasses.map(cls => this.renderTodayCard(cls, analysis)).join('')}
                    </div>
                </div>
                <div class="goal-progress">
                    <div class="goal-value">${analysis.currentOverallPercent}% / 75%</div>
                    <div class="progress-bar-container">
                        <div class="progress-bar">
                            <div class="progress-fill" style="width: ${Math.min(analysis.currentOverallPercent, 100)}%"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderTodayCard(cls, analysis) {
        const courseData = analysis.courses.find(c => c.code === cls.code);
        const colorClass = courseData ? courseData.color : 'medium';
        return `
            <div class="today-card ${colorClass}">
                <div class="time">${cls.time_start}</div>
                <div class="code">${cls.code}</div>
                <div class="room">📍 ${cls.room}</div>
                <div class="faculty">👨‍🏫 ${cls.faculty}</div>
                ${courseData ? `<div class="impact">+${courseData.impactPerClass}%</div>` : ''}
            </div>
        `;
    }

    renderTabInterface(analysis) {
        return `
            <div class="dashboard-tabs">
                <div class="tab-buttons">
                    <button class="tab-btn active" data-tab="overview">📊 Overview</button>
                    <button class="tab-btn" data-tab="timetable">📅 Timetable</button>
                    <button class="tab-btn" data-tab="weekly">📆 Weekly</button>
                    <button class="tab-btn" data-tab="courses">📚 Courses</button>
                </div>
                <div class="tab-content">
                    <div id="overview" class="tab-pane active">${this.renderOverview(analysis)}</div>
                    <div id="timetable" class="tab-pane">${this.renderTimetable(analysis)}</div>
                    <div id="weekly" class="tab-pane">${this.renderWeeklySchedule()}</div>
                    <div id="courses" class="tab-pane">${this.renderAllCourses(analysis)}</div>
                </div>
            </div>
        `;
    }

    renderOverview(analysis) {
        return `
            <div class="overview">
                <div class="stats-grid">
                    <div class="stat-card"><span class="label">Current</span><span class="value">${analysis.currentOverallPercent}%</span></div>
                    <div class="stat-card"><span class="label">Goal</span><span class="value">75%</span></div>
                    <div class="stat-card"><span class="label">Subjects</span><span class="value">${analysis.numSubjects}</span></div>
                    <div class="stat-card"><span class="label">Avg Impact</span><span class="value">${analysis.averageImpact}%</span></div>
                </div>
                <div class="critical-list">
                    <h3>🔴 Critical Classes</h3>
                    ${analysis.criticalClasses.map(c => `<div class="course-item">${c.code} - ${c.currentPercent}%</div>`).join('')}
                </div>
            </div>
        `;
    }

    renderTimetable(analysis) {
        const todaysClasses = this.timetableManager.getTodaysSchedule();
        if (todaysClasses.length === 0) return '<p class="no-classes">No classes today! 🎉</p>';
        return `
            <div class="timeline">
                ${todaysClasses.sort((a, b) => a.time_start.localeCompare(b.time_start))
                    .map(cls => {
                        const courseData = analysis.courses.find(c => c.code === cls.code);
                        return `
                            <div class="timeline-item ${courseData ? courseData.color : 'medium'}">
                                <div class="time">${cls.time_start}</div>
                                <div class="content">
                                    <h4>${cls.code}</h4>
                                    <p>${cls.subject}</p>
                                    <small>📍 ${cls.room} | 👨‍🏫 ${cls.faculty}</small>
                                </div>
                            </div>
                        `;
                    }).join('')}
            </div>
        `;
    }

    renderWeeklySchedule() {
        const weeklySchedule = this.timetableManager.getWeeklySchedule();
        const days = Object.keys(weeklySchedule);
        return `
            <div class="weekly-grid">
                ${days.map(day => `
                    <div class="day-col">
                        <h4>${day}</h4>
                        ${(weeklySchedule[day] || []).map(cls => `
                            <div class="week-class">${cls.time_start} ${cls.code}</div>
                        `).join('')}
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderAllCourses(analysis) {
        const groups = { CRITICAL: [], HIGH: [], MEDIUM: [], LOW: [] };
        analysis.courses.forEach(c => groups[c.priority].push(c));

        return Object.entries(groups).map(([priority, courses]) => {
            if (courses.length === 0) return '';
            const emoji = { CRITICAL: '🔴', HIGH: '🟠', MEDIUM: '🟡', LOW: '🟢' }[priority];
            return `
                <div class="course-group">
                    <h3>${emoji} ${priority} (${courses.length})</h3>
                    <div class="courses-list">
                        ${courses.map(c => `
                            <div class="course-card ${c.color}">
                                <span class="code">${c.code}</span>
                                <span class="percent">${c.currentPercent}%</span>
                                <span class="impact">+${c.impactPerClass}%</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
        }).join('');
    }

    attachEventListeners() {
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
                e.target.classList.add('active');
                const tabName = e.target.getAttribute('data-tab');
                document.getElementById(tabName).classList.add('active');
            });
        });
    }
}
