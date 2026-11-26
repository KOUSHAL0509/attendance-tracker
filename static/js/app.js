// Application State - Using variables instead of localStorage due to sandbox restrictions
let currentUser = null;
let attendanceData = null;
let currentTab = 'overview';
let currentResource = 'DMS';
let weekEditData = {};
let selectedCourses = {}; // Track which courses user plans to attend

// Timetable Data (will be updated from API with student's actual timetable)
let timetable = {
  monday: [
    {time: "09:10-10:10", subject: "UHV", classroom: "WB-321"},
    {time: "10:10-11:10", subject: "DMS", classroom: "WB-322"},
    {time: "11:10-12:10", subject: "EFAE", classroom: "WB-315"},
    {time: "13:00-14:00", subject: "Python Lab", classroom: "Lab-09"},
    {time: "14:00-15:00", subject: "DBMS", classroom: "WB-320"}
  ],
  tuesday: [
    {time: "09:10-10:10", subject: "DLCO", classroom: "WB-321"},
    {time: "10:10-11:10", subject: "UHV", classroom: "WB-322"},
    {time: "11:10-12:10", subject: "DMS", classroom: "WB-315"},
    {time: "13:00-14:00", subject: "Python Lab", classroom: "Lab-09"},
    {time: "14:00-15:00", subject: "DBMS", classroom: "WB-320"},
    {time: "15:00-16:00", subject: "JAVA", classroom: "WB-315"}
  ],
  wednesday: [
    {time: "09:10-10:10", subject: "DBMS", classroom: "WB-320"},
    {time: "10:10-11:10", subject: "JAVA Lab", classroom: "Lab-10"},
    {time: "11:10-12:10", subject: "DMS", classroom: "WB-322"}
  ],
  thursday: [
    {time: "09:10-10:10", subject: "Soft Skills", classroom: "WB-321"},
    {time: "10:10-11:10", subject: "DMS", classroom: "WB-322"},
    {time: "11:10-12:10", subject: "JAVA", classroom: "WB-315"},
    {time: "13:00-14:00", subject: "DLCO", classroom: "WB-320"},
    {time: "14:00-15:00", subject: "Aptitude", classroom: "WB-321"},
    {time: "15:00-16:00", subject: "Technical Training", classroom: "Lab-09"}
  ],
  friday: [
    {time: "09:10-10:10", subject: "UHV", classroom: "WB-321"},
    {time: "10:10-11:10", subject: "DBMS Lab", classroom: "Lab-09"},
    {time: "11:10-12:10", subject: "DLCO", classroom: "WB-320"},
    {time: "13:00-14:00", subject: "DMS", classroom: "WB-322"},
    {time: "14:00-15:00", subject: "EFAE", classroom: "WB-315"},
    {time: "15:00-16:00", subject: "DBMS", classroom: "WB-320"}
  ],
  saturday: [
    {time: "09:10-10:10", subject: "JAVA", classroom: "WB-315"},
    {time: "10:10-11:10", subject: "Technical Training", classroom: "Lab-10"}
  ]
};

// Sample Course Data with remaining classes
const sampleCourses = [
  {name: "Discrete Mathematical Structures", code: "DMS", attended: 24, conducted: 32, remaining: 8},
  {name: "Database Management Systems", code: "DBMS", attended: 30, conducted: 40, remaining: 10},
  {name: "Java Programming", code: "JAVA", attended: 20, conducted: 28, remaining: 7},
  {name: "Python Programming Lab", code: "Python Lab", attended: 12, conducted: 14, remaining: 2},
  {name: "Digital Logic & Computer Organization", code: "DLCO", attended: 20, conducted: 28, remaining: 7},
  {name: "Universal Human Values", code: "UHV", attended: 8, conducted: 12, remaining: 4},
  {name: "Economics for All Engineers", code: "EFAE", attended: 6, conducted: 10, remaining: 5}
];

// Learning Resources
const learningResources = {
  DMS: {
    videos: ["https://www.youtube.com/embed/A3Kw3ngoXu4", "https://www.youtube.com/embed/DBugSTeX1zw"],
    practice: "https://www.geeksforgeeks.org/discrete-mathematics/"
  },
  JAVA: {
    videos: ["https://www.youtube.com/embed/eIrMbAQSU34"],
    compiler: "https://onecompiler.com/embed/java?theme=dark"
  },
  Python: {
    videos: ["https://www.youtube.com/embed/rfscVS0vtbw"],
    compiler: "https://onecompiler.com/embed/python?theme=dark"
  },
  DBMS: {
    videos: ["https://www.youtube.com/embed/kBdlM6hNDAE"],
    practice: "https://sqlbolt.com/"
  }
};

// Page Navigation
function showLanding() {
  switchPage('landing-page');
}

function showLogin() {
  switchPage('login-page');
}

function showLoading() {
  switchPage('loading-page');
  // Don't call simulateDataFetch - fetchAttendanceData handles everything
}

function showDashboard() {
  switchPage('dashboard-page');
  renderDashboard();
}

function switchPage(pageId) {
  document.querySelectorAll('.page').forEach(page => {
    page.classList.remove('active');
  });
  document.getElementById(pageId).classList.add('active');
}

// Fetch Attendance Data from Backend
async function fetchAttendanceData(username, password) {
  const loadingText = document.getElementById('loading-text');
  const loadingBar = document.getElementById('loading-bar');
  const loadingPercentage = document.getElementById('loading-percentage');
  const loadingJoke = document.getElementById('loading-joke');
  
  // Telugu jokes/memes for loading (in Roman script)
  const teluguJokes = [
    "Aagu aagu… server kuda coffee teesukuntundi! ☕",
    "Aagu raa… loading ayye lopala oka meme ready chestunna! 🎭",
    "Wait bro… code ki swag add chestunna! 😎",
    "Aagu babu… CPU kuda brake teesukuntundi! 🚗",
    "Aagu raa… data pothundi, patience pettuko! ⏰",
    "Aagu… style tho load avutundi, fast kaadhu! 💅",
    "Wait wait… sugar ah neku, lag ah naaku! 😂",
    "Aagu raa… backend lo drama nadusthundi! 🎬",
    "Wait chesi choodu… miracle jarugutundi! ✨",
    "Aagu… server ni kuda motivate chestunna 'ra'! 💪😂",
    "Loading… 1st period attendance kanna important ee scene! 📚",
    "Wait raa… today's classes kante ee loading fast eh! 🏃",
    "Aagu bro… morning class ki vellina kanna easy kadhu! 😴",
    "Loading… attendance kanna tension eh idi! 💭",
    "Wait… WiFi speed tho compare cheyaku, slow eh! 🐌",
    "Aagu… canteen line kanna fast eh loading! 🍕",
    "Wait bro… exam hall pressure kanna ekkuva suspense! 📝",
    "Loading… lab lo program run avvadam kanna fast! 💻",
    "Aagu raa… last bench nundi board kanna clear ga loading! 👀",
    "Wait… professor entry kanna dramatic ee loading! 🎯"
  ];
  
  // Animate progress bar
  function updateProgress(percent, message, joke) {
    loadingBar.style.width = percent + '%';
    loadingPercentage.textContent = percent + '%';
    loadingText.textContent = message;
    if (joke) {
      loadingJoke.textContent = joke;
    }
  }
  
  try {
    console.log('📡 Fetching attendance data for:', username);
    
    // Stage 1
    updateProgress(10, '🌐 Opening MITSIMS portal...', teluguJokes[0]);
    await new Promise(resolve => setTimeout(resolve, 800));
    
    // Stage 2
    updateProgress(25, '🔐 Authenticating credentials...', teluguJokes[1]);
    await new Promise(resolve => setTimeout(resolve, 600));
    
    // Stage 3 - Make the actual API call
    updateProgress(40, '⏳ Logging into student portal...', teluguJokes[2]);
    
    const response = await fetch('/api/scrape', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ username, password })
    });
    
    console.log('📥 Response status:', response.status);
    updateProgress(60, '📊 Fetching attendance data...', teluguJokes[Math.floor(Math.random() * teluguJokes.length)]);
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    console.log('📊 Received data:', data);
    
    updateProgress(85, '⚙️ Processing course information...', teluguJokes[Math.floor(Math.random() * teluguJokes.length)]);
    await new Promise(resolve => setTimeout(resolve, 500));
    
    if (data.success) {
      updateProgress(100, '✅ Loading complete!', 'Ayyindi! Ippudu choodu nee attendance! 🎉');
      
      // Update user info from API response - ALWAYS use new data, never fallback to old user
      currentUser = {
        username: data.roll_number || username,  // Use the login username if API doesn't return roll_number
        name: data.name || `Student ${username}`  // Use placeholder if API doesn't return name
      };
      
      // Update timetable with scraped data (student's actual timetable)
      if (data.timetable) {
        // Convert timetable keys to lowercase for consistency
        timetable = {};
        for (const day in data.timetable) {
          timetable[day.toLowerCase()] = data.timetable[day];
        }
        console.log('✅ Updated timetable from API:', timetable);
      }
      
      // Transform backend data to match frontend format
      attendanceData = data.courses.map(course => ({
        name: course.name,
        code: course.code,
        attended: course.attended,
        conducted: course.conducted,
        remaining: course.remaining || 18, // Default remaining classes
        percentage: course.percentage,
        can_skip: course.can_skip || 0,
        classes_needed_for_75: course.classes_needed_for_75 || 0,
        priority: course.priority || 'medium',
        status: course.status || ''
      }));
      
      console.log('✅ Updated currentUser:', currentUser);
      console.log('✅ Updated attendanceData:', attendanceData);
      
      setTimeout(() => {
        showDashboard();
        showToast('Data fetched successfully!');
      }, 800);
    } else {
      throw new Error(data.error || 'Failed to fetch attendance data');
    }
  } catch (error) {
    console.error('Error fetching attendance:', error);
    updateProgress(0, '❌ Error: ' + error.message, 'Ayyoo! Edho problem vachindi! 😢');
    showToast('Failed to fetch attendance data. Please try again.');
    
    setTimeout(() => {
      showLogin();
    }, 2500);
  }
}

// Generate Student Name from Username
function generateStudentName(username) {
  const cleanUsername = username.replace(/[^a-zA-Z]/g, '');
  return cleanUsername.charAt(0).toUpperCase() + cleanUsername.slice(1) || 'Student';
}

// Render Dashboard
function renderDashboard() {
  // Update header
  document.getElementById('student-name').textContent = `Welcome, ${currentUser.name}`;
  document.getElementById('student-roll').textContent = `Roll No: ${currentUser.username}`;
  
  // Render TODAY'S CLASSES (new feature!)
  renderTodaysClasses();
  
  // Render WEEKLY PLANNING (new feature!)
  if (typeof renderWeeklyPlanning === 'function') {
    const weeklyData = {
      courses: attendanceData,
      name: currentUser.name
    };
    renderWeeklyPlanning(weeklyData);
  }
  
  // Render attendance optimizer
  renderAttendanceOptimizer();
  
  // Render learning resources
  renderLearningResources();
  
  // Update calculator
  updateCalculatorCourses();
  
  // Initialize scroll handlers after rendering
  setTimeout(initializeScrollHandlers, 100);
}

// Render Attendance Optimizer
function renderAttendanceOptimizer() {
  // Calculate current overall percentage
  let totalAttended = 0;
  let totalConducted = 0;
  
  attendanceData.forEach(course => {
    totalAttended += course.attended;
    totalConducted += course.conducted;
  });
  
  const currentOverall = totalConducted > 0 ? (totalAttended / totalConducted * 100).toFixed(2) : 0;
  document.getElementById('current-overall').textContent = `${currentOverall}%`;
  
  // Calculate projected percentage with selected courses
  const projectedOverall = calculateProjectedPercentage();
  const projectedEl = document.getElementById('projected-overall');
  projectedEl.textContent = `${projectedOverall}%`;
  
  if (projectedOverall >= 75) {
    projectedEl.classList.remove('below-target');
  } else {
    projectedEl.classList.add('below-target');
  }
  
  // Update optimizer message
  updateOptimizerMessage(projectedOverall);
  
  // Group courses by priority
  const highPriority = [];
  const mediumPriority = [];
  const lowPriority = [];
  
  attendanceData.forEach((course, index) => {
    const percentage = (course.attended / course.conducted * 100);
    const courseData = {...course, index, percentage};
    
    if (percentage < 70) {
      highPriority.push(courseData);
    } else if (percentage < 75) {
      mediumPriority.push(courseData);
    } else {
      lowPriority.push(courseData);
    }
  });
  
  // Render priority groups
  renderPriorityGroup('high', highPriority);
  renderPriorityGroup('medium', mediumPriority);
  renderPriorityGroup('low', lowPriority);
}

// Calculate Projected Percentage
function calculateProjectedPercentage() {
  let totalAttended = 0;
  let totalConducted = 0;
  
  attendanceData.forEach((course, index) => {
    totalAttended += course.attended;
    totalConducted += course.conducted;
    
    // Add selected courses
    if (selectedCourses[index]) {
      totalAttended += selectedCourses[index];
      totalConducted += selectedCourses[index];
    }
  });
  
  return totalConducted > 0 ? (totalAttended / totalConducted * 100).toFixed(2) : 0;
}

// Update Optimizer Message
function updateOptimizerMessage(projectedPercentage) {
  const messageEl = document.getElementById('optimizer-message');
  const hasSelections = Object.keys(selectedCourses).length > 0;
  
  if (!hasSelections) {
    messageEl.textContent = 'Click on courses you plan to attend to see your projected percentage';
    messageEl.className = 'optimizer-message';
  } else if (projectedPercentage >= 75) {
    messageEl.textContent = `✅ Great! Your plan will bring you to ${projectedPercentage}% - above the 75% target!`;
    messageEl.className = 'optimizer-message success';
  } else {
    messageEl.textContent = `⚠️ Your plan brings you to ${projectedPercentage}% - still below 75%. Select more classes!`;
    messageEl.className = 'optimizer-message warning';
  }
}

// Render Priority Group
function renderPriorityGroup(priority, courses) {
  const sectionEl = document.getElementById(`${priority}-priority-section`);
  const coursesEl = document.getElementById(`${priority}-priority-courses`);
  
  if (courses.length === 0) {
    sectionEl.classList.remove('has-courses');
    return;
  }
  
  sectionEl.classList.add('has-courses');
  
  coursesEl.innerHTML = courses.map(course => {
    const percentage = course.percentage.toFixed(1);
    const totalClasses = course.conducted + course.remaining;
    const requiredFor75 = Math.max(0, Math.ceil((75 / 100) * totalClasses - course.attended));
    const percentIfAttendAll = ((course.attended + course.remaining) / totalClasses * 100).toFixed(1);
    const percentIfAttendRequired = requiredFor75 > 0 ? ((course.attended + requiredFor75) / (course.conducted + requiredFor75) * 100).toFixed(1) : percentage;
    
    let percentageClass = 'success';
    if (percentage < 70) percentageClass = 'danger';
    else if (percentage < 75) percentageClass = 'warning';
    
    let statusBadge = 'LOW';
    let statusClass = 'low';
    if (percentage < 70) {
      statusBadge = 'HIGH';
      statusClass = 'high';
    } else if (percentage < 75) {
      statusBadge = 'MEDIUM';
      statusClass = 'medium';
    }
    
    const isSelected = selectedCourses[course.index] || false;
    
    return `
      <div class="course-planning-card ${statusClass}-priority ${isSelected ? 'selected' : ''}" 
           onclick="toggleCourseSelection(${course.index})">
        <div class="selected-checkmark">✓</div>
        
        <div class="course-card-header">
          <span class="course-code-badge">${course.code}</span>
          <span class="course-status-badge ${statusClass}">${statusBadge}</span>
        </div>
        
        <div class="course-card-name">${course.name}</div>
        
        <div class="course-card-stats">
          <div class="course-stat-row">
            <span class="course-stat-label">Current:</span>
            <span class="course-stat-value">${course.attended}/${course.conducted} classes</span>
          </div>
          <div class="course-stat-row">
            <span class="course-stat-label">Percentage:</span>
            <span class="course-stat-value percentage ${percentageClass}">${percentage}%</span>
          </div>
          <div class="course-stat-row">
            <span class="course-stat-label">Remaining:</span>
            <span class="course-stat-value">${course.remaining} classes</span>
          </div>
        </div>
        
        <div class="need-to-attend">
          <div class="need-to-attend-text">
            ${requiredFor75 > 0 ? `Need to attend: ${requiredFor75}/${course.remaining} to reach 75%` : '✅ Already at target!'}
          </div>
        </div>
        
        <div class="projections">
          <div class="projection-item">
            <span>If attend all remaining:</span>
            <span class="projection-value">${percentIfAttendAll}%</span>
          </div>
          ${requiredFor75 > 0 ? `
          <div class="projection-item">
            <span>If attend ${requiredFor75} classes:</span>
            <span class="projection-value">${percentIfAttendRequired}%</span>
          </div>
          ` : ''}
        </div>
      </div>
    `;
  }).join('');
}

// Toggle Course Selection
function toggleCourseSelection(courseIndex) {
  const course = attendanceData[courseIndex];
  const totalClasses = course.conducted + course.remaining;
  const requiredFor75 = Math.max(0, Math.ceil((75 / 100) * totalClasses - course.attended));
  
  if (selectedCourses[courseIndex]) {
    // Deselect
    delete selectedCourses[courseIndex];
    showToast(`Removed ${course.code} from plan`);
  } else {
    // Select with required classes
    selectedCourses[courseIndex] = Math.min(requiredFor75, course.remaining);
    if (requiredFor75 === 0) {
      selectedCourses[courseIndex] = course.remaining; // If already at target, assume attend all
    }
    showToast(`Added ${course.code} to plan (${selectedCourses[courseIndex]} classes)`);
  }
  
  // Re-render optimizer
  renderAttendanceOptimizer();
}













// Switch Tab
function switchTab(tabName) {
  currentTab = tabName;
  
  // Update tab buttons
  document.querySelectorAll('.nav-tab').forEach(tab => {
    tab.classList.remove('active');
    if (tab.dataset.tab === tabName) {
      tab.classList.add('active');
    }
  });
  
  // Update tab content
  document.querySelectorAll('.tab-content').forEach(content => {
    content.classList.remove('active');
  });
  document.getElementById(`${tabName}-tab`).classList.add('active');
}

// Learning Resources
function renderLearningResources() {
  switchResource('DMS');
}

function switchResource(subject) {
  currentResource = subject;
  
  // Update resource tabs
  document.querySelectorAll('.resource-tab').forEach(tab => {
    tab.classList.remove('active');
    if (tab.dataset.subject === subject) {
      tab.classList.add('active');
    }
  });
  
  // Render resource content
  const resourceContent = document.getElementById('resource-content');
  const resources = learningResources[subject];
  
  if (!resources) {
    resourceContent.innerHTML = '<p>No resources available for this subject.</p>';
    return;
  }
  
  let html = '';
  
  if (resources.videos) {
    html += '<div class="resource-section"><h4>Video Lectures</h4>';
    resources.videos.forEach(video => {
      html += `
        <div class="video-container">
          <iframe src="${video}" allowfullscreen></iframe>
        </div>
      `;
    });
    html += '</div>';
  }
  
  if (resources.compiler) {
    html += `
      <div class="resource-section">
        <h4>Online Compiler</h4>
        <div class="compiler-container">
          <iframe src="${resources.compiler}"></iframe>
        </div>
      </div>
    `;
  }
  
  if (resources.practice) {
    html += `
      <div class="resource-section">
        <h4>Practice Resources</h4>
        <a href="${resources.practice}" target="_blank" class="resource-link">
          📚 Practice Exercises
        </a>
      </div>
    `;
  }
  
  resourceContent.innerHTML = html;
}

// Bunk Calculator
function updateCalculatorCourses() {
  const calcCourseSelect = document.getElementById('calc-course');
  
  calcCourseSelect.innerHTML = attendanceData.map((course, index) => 
    `<option value="${index}">${course.name} (${course.code})</option>`
  ).join('');
  
  updateCalculator();
}

function updateCalculator() {
  const calcCourseSelect = document.getElementById('calc-course');
  const courseIndex = parseInt(calcCourseSelect.value) || 0;
  const course = attendanceData[courseIndex];
  
  if (!course) return;
  
  const percentage = (course.attended / course.conducted * 100).toFixed(2);
  const canBunk = calculateCanBunk(course.attended, course.conducted);
  const mustAttend = calculateMustAttend(course.attended, course.conducted);
  
  document.getElementById('calc-current').textContent = `${percentage}%`;
  document.getElementById('calc-attended').textContent = course.attended;
  document.getElementById('calc-conducted').textContent = course.conducted;
  document.getElementById('calc-bunk').textContent = `${canBunk} classes`;
  document.getElementById('calc-must-attend').textContent = `${mustAttend} classes`;
}

function calculateCanBunk(attended, conducted) {
  const requiredPercentage = 75;
  let bunks = 0;
  
  while (true) {
    const newConducted = conducted + bunks + 1;
    const percentage = (attended / newConducted) * 100;
    
    if (percentage >= requiredPercentage) {
      bunks++;
    } else {
      break;
    }
    
    // Safety limit
    if (bunks > 100) break;
  }
  
  return Math.max(0, bunks);
}

function calculateMustAttend(attended, conducted) {
  const requiredPercentage = 75;
  const currentPercentage = (attended / conducted) * 100;
  
  if (currentPercentage >= requiredPercentage) {
    return 0;
  }
  
  let mustAttend = 0;
  let tempAttended = attended;
  let tempConducted = conducted;
  
  while ((tempAttended / tempConducted) * 100 < requiredPercentage) {
    tempAttended++;
    tempConducted++;
    mustAttend++;
    
    // Safety limit
    if (mustAttend > 100) break;
  }
  
  return mustAttend;
}

// Week Edit Modal
function openWeekModal() {
  const modal = document.getElementById('week-modal');
  const weekCourseSelect = document.getElementById('week-course');
  
  // Populate course dropdown
  weekCourseSelect.innerHTML = attendanceData.map((course, index) => 
    `<option value="${index}">${course.name} (${course.code})</option>`
  ).join('');
  
  // Initialize week edit data
  weekEditData = {};
  
  // Render week days
  renderWeekDays();
  
  modal.classList.add('active');
  
  // Add event listener for course change
  weekCourseSelect.onchange = renderWeekDays;
}

function renderWeekDays() {
  const weekCourseSelect = document.getElementById('week-course');
  const courseIndex = parseInt(weekCourseSelect.value) || 0;
  const course = attendanceData[courseIndex];
  const weekDaysContainer = document.getElementById('week-days');
  
  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  
  // Initialize week edit data for this course if not exists
  if (!weekEditData[courseIndex]) {
    weekEditData[courseIndex] = {};
  }
  
  let html = '';
  
  days.forEach((day, dayIndex) => {
    const dayKey = day.toLowerCase();
    const classes = timetable[dayKey] || [];
    const hasClass = classes.some(cls => cls.subject === course.code || cls.subject.includes(course.code));
    
    if (!hasClass) return;
    
    const status = weekEditData[courseIndex][dayKey] || 'none';
    
    html += `
      <div class="week-day-item">
        <span class="week-day-label">${day}</span>
        <div class="week-day-buttons">
          <button class="week-btn ${status === 'present' ? 'present' : ''}" 
            onclick="markWeekDay(${courseIndex}, '${dayKey}', 'present')">Present</button>
          <button class="week-btn ${status === 'absent' ? 'absent' : ''}" 
            onclick="markWeekDay(${courseIndex}, '${dayKey}', 'absent')">Absent</button>
        </div>
      </div>
    `;
  });
  
  if (!html) {
    html = '<p style="padding: var(--space-16); text-align: center; color: var(--color-text-secondary);">No classes found for this course in the timetable.</p>';
  }
  
  weekDaysContainer.innerHTML = html;
}

function markWeekDay(courseIndex, day, status) {
  if (!weekEditData[courseIndex]) {
    weekEditData[courseIndex] = {};
  }
  
  // Toggle status
  if (weekEditData[courseIndex][day] === status) {
    weekEditData[courseIndex][day] = 'none';
  } else {
    weekEditData[courseIndex][day] = status;
  }
  
  renderWeekDays();
}

function saveWeekEdit() {
  const weekCourseSelect = document.getElementById('week-course');
  const courseIndex = parseInt(weekCourseSelect.value) || 0;
  const course = attendanceData[courseIndex];
  
  if (!weekEditData[courseIndex]) {
    closeWeekModal();
    return;
  }
  
  let attendedChange = 0;
  let conductedChange = 0;
  
  Object.values(weekEditData[courseIndex]).forEach(status => {
    if (status === 'present') {
      attendedChange++;
      conductedChange++;
    } else if (status === 'absent') {
      conductedChange++;
    }
  });
  
  attendanceData[courseIndex].attended += attendedChange;
  attendanceData[courseIndex].conducted += conductedChange;
  
  closeWeekModal();
  renderDashboard();
  showToast(`Week attendance updated for ${course.name}!`);
}

function closeWeekModal() {
  document.getElementById('week-modal').classList.remove('active');
  weekEditData = {};
}

// Logout
function logout() {
  // Clear all user-specific data
  currentUser = null;
  attendanceData = null;
  weekEditData = {};
  selectedCourses = {};
  
  // Reset timetable to default (will be replaced on next login)
  timetable = {
    monday: [],
    tuesday: [],
    wednesday: [],
    thursday: [],
    friday: [],
    saturday: [],
    sunday: []
  };
  
  document.body.classList.remove('pink-theme');
  showLanding();
  showToast('Logged out successfully!');
}

// Toast Notification
function showToast(message) {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.classList.add('show');
  
  setTimeout(() => {
    toast.classList.remove('show');
  }, 3000);
}

// Initialize
window.addEventListener('DOMContentLoaded', () => {
  console.log('✅ DOM Content Loaded');
  showLanding();
  
  // Login Handler - must be inside DOMContentLoaded
  const loginForm = document.getElementById('login-form');
  console.log('Login form element:', loginForm);
  
  if (loginForm) {
    loginForm.addEventListener('submit', function(e) {
      e.preventDefault();
      console.log('🔐 Login form submitted!');
      
      const username = document.getElementById('username').value;
      const password = document.getElementById('password').value;
      console.log('Username:', username, 'Password length:', password.length);
      
      if (!username || !password) {
        showToast('Please enter both username and password');
        return;
      }
      
      // Pink theme easter egg
      if (username.includes('🩷')) {
        document.body.classList.add('pink-theme');
      } else {
        document.body.classList.remove('pink-theme');
      }
      
      currentUser = {
        username: username,
        name: generateStudentName(username)
      };
      
      console.log('🚀 Starting loading screen and fetching data...');
      showLoading();
      
      // Fetch real attendance data from Flask backend
      fetchAttendanceData(username, password);
    });
  } else {
    console.error('❌ Login form not found!');
  }
  
  // Initialize scroll handlers after dashboard loads
  setTimeout(initializeScrollHandlers, 1000);
});

// ============================================
// SCROLL HANDLERS FOR HORIZONTAL SCROLLING
// ============================================
function initializeScrollHandlers() {
  const prioritySections = document.querySelectorAll('.priority-section');
  
  prioritySections.forEach(section => {
    const coursesContainer = section.querySelector('.priority-courses');
    if (!coursesContainer) return;
    
    // Create scroll buttons
    const leftBtn = document.createElement('button');
    leftBtn.className = 'scroll-indicator left hidden';
    leftBtn.innerHTML = '←';
    leftBtn.onclick = () => scrollCourses(coursesContainer, 'left');
    
    const rightBtn = document.createElement('button');
    rightBtn.className = 'scroll-indicator right';
    rightBtn.innerHTML = '→';
    rightBtn.onclick = () => scrollCourses(coursesContainer, 'right');
    
    section.appendChild(leftBtn);
    section.appendChild(rightBtn);
    
    // Update button visibility on scroll
    coursesContainer.addEventListener('scroll', () => {
      updateScrollButtons(coursesContainer, leftBtn, rightBtn);
    });
    
    // Initial button state
    updateScrollButtons(coursesContainer, leftBtn, rightBtn);
  });
}

function scrollCourses(container, direction) {
  const scrollAmount = 340; // Card width + gap
  const currentScroll = container.scrollLeft;
  
  if (direction === 'left') {
    container.scrollTo({
      left: currentScroll - scrollAmount,
      behavior: 'smooth'
    });
  } else {
    container.scrollTo({
      left: currentScroll + scrollAmount,
      behavior: 'smooth'
    });
  }
}

function updateScrollButtons(container, leftBtn, rightBtn) {
  const isAtStart = container.scrollLeft <= 0;
  const isAtEnd = container.scrollLeft + container.clientWidth >= container.scrollWidth - 5;
  
  if (isAtStart) {
    leftBtn.classList.add('hidden');
  } else {
    leftBtn.classList.remove('hidden');
  }
  
  if (isAtEnd) {
    rightBtn.classList.add('hidden');
  } else {
    rightBtn.classList.remove('hidden');
  }
}

// ==========================================================================
// TODAY'S CLASSES FEATURE
// ==========================================================================

// Subject name mapping (timetable name -> course code patterns)
const SUBJECT_MAPPING = {
  'UHV': ['23HUM101', 'UHV', 'HUMAN'],
  'DMS': ['23MAT108', 'DMS', 'DISCRETE'],
  'EFAE': ['23HUM102', 'EFAE'],
  'Python Lab': ['23CST102', 'PYTHON'],
  'DBMS': ['23CST202', 'DBMS', 'DATABASE'],
  'DBMS Lab': ['23CST202', 'DBMS', 'DATABASE'],
  'JAVA': ['23CST601', 'JAVA'],
  'JAVA Lab': ['23CST601', 'JAVA'],
  'DLCO': ['23CST201', 'DLCO', 'DIGITAL'],
  'Soft Skills': ['SOFTSKILLS', 'SOFT'],
  'Aptitude': ['APTITUDE', 'APT'],
  'Technical Training': ['TECHNICALTRAINING', 'TECHNICAL']
};

function matchSubjectToAttendance(timetableSubject, attendanceList) {
  // First try exact match
  let match = attendanceList.find(a => 
    a.code.toUpperCase() === timetableSubject.toUpperCase() ||
    a.name.toUpperCase() === timetableSubject.toUpperCase()
  );
  
  if (match) return match;
  
  // Try mapped patterns
  const patterns = SUBJECT_MAPPING[timetableSubject] || [];
  for (const pattern of patterns) {
    match = attendanceList.find(a => 
      a.code.toUpperCase().includes(pattern.toUpperCase()) ||
      a.name.toUpperCase().includes(pattern.toUpperCase())
    );
    if (match) return match;
  }
  
  // Fallback: partial match
  match = attendanceList.find(a => 
    a.name.toUpperCase().includes(timetableSubject.toUpperCase()) ||
    timetableSubject.toUpperCase().includes(a.code.toUpperCase())
  );
  
  return match || null;
}

class TodaysClassesManager {
  constructor(attendance, timetableData) {
    this.attendance = attendance;
    this.timetable = timetableData;
    this.today = this.getToday();
  }
  
  getToday() {
    const days = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
    const today = new Date();
    return {
      dayName: days[today.getDay()],
      dayDate: today.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' }),
      dayOfWeek: today.getDay()
    };
  }
  
  getTodaysClasses() {
    const dayName = this.today.dayName;
    const todaysClasses = this.timetable[dayName] || [];
    
    console.log(`📅 Today is ${dayName}, found ${todaysClasses.length} classes`);
    
    // Enrich with attendance data and impact
    return todaysClasses.map(cls => {
      const attendanceData = matchSubjectToAttendance(cls.subject, this.attendance);
      
      if (!attendanceData) {
        console.log(`⚠️ No attendance data found for ${cls.subject}`);
      }
      
      const attended = attendanceData?.attended || 0;
      const conducted = attendanceData?.conducted || 0;
      const currentPercent = conducted > 0 ? (attended / conducted * 100) : 0;
      
      console.log(`📊 ${cls.subject}: ${attended}/${conducted} = ${currentPercent.toFixed(1)}%`);
      
      return {
        ...cls,
        code: attendanceData?.code || cls.subject,
        attended,
        conducted,
        currentPercent,
        impact: this.calculateImpact(attended, conducted),
        priority: this.determinePriority(currentPercent),
        urgency: this.determineUrgency(currentPercent)
      };
    });
  }
  
  calculateImpact(attended, conducted) {
    // Impact of attending one more class
    if (conducted === 0) return 0;
    const newPercent = ((attended + 1) / (conducted + 1)) * 100;
    const oldPercent = (attended / conducted) * 100;
    return newPercent - oldPercent;
  }
  
  determinePriority(currentPercent) {
    if (currentPercent < 50) return 'CRITICAL';
    if (currentPercent < 70) return 'HIGH';
    if (currentPercent < 75) return 'MEDIUM';
    return 'LOW';
  }
  
  determineUrgency(currentPercent) {
    if (currentPercent < 75) return 'must-attend';
    return 'can-skip';
  }
  
  getRecommendation() {
    const todaysClasses = this.getTodaysClasses();
    const mustAttend = todaysClasses.filter(c => c.urgency === 'must-attend');
    const canSkip = todaysClasses.filter(c => c.urgency === 'can-skip');
    
    // Calculate overall impact
    const totalAttended = this.attendance.reduce((sum, c) => sum + c.attended, 0);
    const totalConducted = this.attendance.reduce((sum, c) => sum + c.conducted, 0);
    const currentOverall = totalConducted > 0 ? (totalAttended / totalConducted * 100) : 0;
    
    // Calculate impact if attend all must classes
    const impactIfAttendMust = mustAttend.reduce((sum, c) => {
      const totalSubjects = this.attendance.length;
      return sum + (100 / (totalSubjects * (c.conducted + 1)));
    }, 0);
    
    const newOverallIfAttendMust = currentOverall + impactIfAttendMust;
    
    return {
      mustAttend,
      canSkip,
      currentOverall,
      newOverallIfAttendMust,
      recommendation: mustAttend.length > 0 
        ? `Attend ${mustAttend.length} critical class${mustAttend.length > 1 ? 'es' : ''} today to improve from ${currentOverall.toFixed(1)}% to ${newOverallIfAttendMust.toFixed(1)}%`
        : `Great! You can skip today's classes and maintain ${currentOverall.toFixed(1)}% attendance`
    };
  }
}

function renderTodaysClasses() {
  if (!attendanceData || attendanceData.length === 0) {
    console.log('⚠️ No attendance data available for Today\'s Classes');
    return;
  }
  
  const manager = new TodaysClassesManager(attendanceData, timetable);
  const recommendation = manager.getRecommendation();
  
  console.log('📅 Today\'s Classes Recommendation:', recommendation);
  
  // Update date
  document.getElementById('todayDate').textContent = manager.today.dayDate;
  
  // Update goal tracker
  document.getElementById('goal-current').textContent = recommendation.currentOverall.toFixed(1) + '%';
  document.getElementById('goal-after').textContent = recommendation.newOverallIfAttendMust.toFixed(1) + '%';
  document.getElementById('goal-message').textContent = recommendation.recommendation;
  
  // Render MUST ATTEND classes
  const mustAttendGrid = document.getElementById('must-attend-grid');
  const mustAttendSection = document.getElementById('must-attend-section');
  
  if (recommendation.mustAttend.length === 0) {
    mustAttendSection.style.display = 'none';
  } else {
    mustAttendSection.style.display = 'block';
    mustAttendSection.querySelector('h3').textContent = `🔴 MUST ATTEND TODAY (${recommendation.mustAttend.length} class${recommendation.mustAttend.length > 1 ? 'es' : ''})`;
    mustAttendGrid.innerHTML = recommendation.mustAttend.map(cls => `
      <div class="today-class-card ${cls.priority.toLowerCase()}">
        <div class="class-time">${cls.time}</div>
        <div class="class-code">${cls.subject}</div>
        <div class="class-room">${cls.classroom}</div>
        <div class="class-impact">+${cls.impact.toFixed(2)}% impact</div>
        <div class="class-reason">
          ${cls.priority === 'CRITICAL' ? '🔴 Critical' : cls.priority === 'HIGH' ? '🟠 High' : '🟡 Medium'} 
          (${cls.currentPercent.toFixed(1)}%)
        </div>
        <button class="mark-attended">✅ Will Attend</button>
      </div>
    `).join('');
  }
  
  // Render CAN SKIP classes
  const canSkipGrid = document.getElementById('can-skip-grid');
  const canSkipSection = document.getElementById('can-skip-section');
  
  if (recommendation.canSkip.length === 0) {
    canSkipSection.style.display = 'none';
  } else {
    canSkipSection.style.display = 'block';
    canSkipSection.querySelector('h3').textContent = `🟢 CAN SKIP TODAY (${recommendation.canSkip.length} class${recommendation.canSkip.length > 1 ? 'es' : ''})`;
    canSkipGrid.innerHTML = recommendation.canSkip.map(cls => `
      <div class="today-class-card low">
        <div class="class-time">${cls.time}</div>
        <div class="class-code">${cls.subject}</div>
        <div class="class-room">${cls.classroom}</div>
        <div class="class-impact">+${cls.impact.toFixed(2)}% impact</div>
        <div class="class-reason">🟢 Safe (${cls.currentPercent.toFixed(1)}%)</div>
        <button class="mark-attended">⭕ Can Skip</button>
      </div>
    `).join('');
  }
  
  // Show "No classes today" if no classes
  if (recommendation.mustAttend.length === 0 && recommendation.canSkip.length === 0) {
    document.getElementById('todays-classes-container').innerHTML = `
      <div class="no-classes-today">
        <h3>🎉 No Classes Today!</h3>
        <p>Enjoy your day off and relax</p>
      </div>
    `;
  }
}