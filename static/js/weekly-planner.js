/**
 * Weekly Attendance Planner
 * Displays weekly class schedule and attendance strategy
 */

function renderWeeklyPlanning(data) {
    if (!data || !data.courses) {
        console.error('No data available for weekly planning');
        return;
    }

    console.log('📅 Rendering weekly planner with', data.courses.length, 'courses');

    // Calculate totals
    let totalClassesWeek = 0;
    let mustAttendWeek = 0;
    let canBunkWeek = 0;

    data.courses.forEach(course => {
        totalClassesWeek += course.classes_this_week || 0;
        mustAttendWeek += course.must_attend_this_week || 0;
        canBunkWeek += course.can_bunk_this_week || 0;
    });

    // Update summary cards
    document.getElementById('totalClassesWeek').textContent = totalClassesWeek;
    document.getElementById('mustAttendWeek').textContent = mustAttendWeek;
    document.getElementById('canBunkWeek').textContent = canBunkWeek;

    // Update week summary text
    const weekSummary = document.getElementById('weekSummary');
    weekSummary.textContent = `Attend ${mustAttendWeek}/${totalClassesWeek} classes to maintain 75%`;

    // Render individual course cards
    const weeklyCoursesContainer = document.getElementById('weekly-courses-container');
    weeklyCoursesContainer.innerHTML = '';

    // Filter courses that have classes this week
    const coursesThisWeek = data.courses.filter(course => 
        course.classes_this_week && course.classes_this_week > 0
    );

    // Sort by priority (must attend first)
    coursesThisWeek.sort((a, b) => {
        // Courses with must_attend > 0 come first
        if (a.must_attend_this_week > 0 && b.must_attend_this_week === 0) return -1;
        if (a.must_attend_this_week === 0 && b.must_attend_this_week > 0) return 1;
        
        // Then sort by percentage (lower percentage = higher priority)
        return a.percentage - b.percentage;
    });

    coursesThisWeek.forEach(course => {
        const card = createWeeklyCourseCard(course);
        weeklyCoursesContainer.appendChild(card);
    });

    // Show the banner
    document.getElementById('weekly-planning-banner').style.display = 'block';
}

function createWeeklyCourseCard(course) {
    const card = document.createElement('div');
    card.className = 'weekly-course-card';

    // Determine badge
    let badgeClass = '';
    let badgeText = '';
    if (course.can_bunk_this_week === course.classes_this_week && course.classes_this_week > 0) {
        badgeClass = 'can-bunk-all';
        badgeText = '🎉 Can Bunk All';
    } else if (course.must_attend_this_week > 0) {
        badgeClass = 'must-attend';
        badgeText = '⚠️ Must Attend';
    }

    card.innerHTML = `
        <div class="weekly-course-header">
            <h4 class="weekly-course-name">${course.name}</h4>
            ${badgeText ? `<span class="weekly-course-badge ${badgeClass}">${badgeText}</span>` : ''}
        </div>
        
        <div class="weekly-course-stats">
            <div class="weekly-stat-mini">
                <div class="weekly-stat-mini-value">${course.classes_this_week}</div>
                <div class="weekly-stat-mini-label">Classes</div>
            </div>
            <div class="weekly-stat-mini">
                <div class="weekly-stat-mini-value">${course.percentage.toFixed(1)}%</div>
                <div class="weekly-stat-mini-label">Current</div>
            </div>
        </div>

        <div class="weekly-course-strategy">
            <div class="weekly-strategy-row">
                <span class="weekly-strategy-label">✅ Must Attend:</span>
                <span class="weekly-strategy-value">${course.must_attend_this_week} ${course.must_attend_this_week === 1 ? 'class' : 'classes'}</span>
            </div>
            <div class="weekly-strategy-row">
                <span class="weekly-strategy-label">❌ Can Bunk:</span>
                <span class="weekly-strategy-value">${course.can_bunk_this_week} ${course.can_bunk_this_week === 1 ? 'class' : 'classes'}</span>
            </div>
        </div>

        <div class="weekly-projection">
            <div class="projection-item">
                <div class="projection-value">${course.percentage_if_attend_all_week?.toFixed(1) || '--'}%</div>
                <div class="projection-label">If Attend All</div>
            </div>
            <div class="projection-item">
                <div class="projection-value">${course.percentage_if_bunk_all_week?.toFixed(1) || '--'}%</div>
                <div class="projection-label">If Bunk All</div>
            </div>
        </div>
    `;

    return card;
}

console.log('✅ Weekly planner script loaded');

