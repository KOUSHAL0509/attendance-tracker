const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 5000;
const DATA_FILE = path.join(__dirname, 'data', 'attendanceData.json');

// Middleware
app.use(cors({ origin: '*' }));
app.use(express.json());

// Initial Seed Data
const defaultData = {
  targetThreshold: 75,
  subjects: [
    { id: 'sub_1', code: '23CST102', name: 'Database Management Systems', attended: 26, total: 30, history: [] },
    { id: 'sub_2', code: '23CST103', name: 'Operating Systems', attended: 22, total: 32, history: [] },
    { id: 'sub_3', code: '23CST104', name: 'Computer Networks', attended: 29, total: 34, history: [] },
    { id: 'sub_4', code: '23AIML101', name: 'Machine Learning & AI', attended: 18, total: 28, history: [] },
    { id: 'sub_5', code: '23ENG201', name: 'Design & Analysis of Algorithms', attended: 35, total: 40, history: [] },
    { id: 'sub_6', code: '23HUM101', name: 'Universal Human Values', attended: 14, total: 15, history: [] }
  ]
};

// Persistence Helpers
function loadData() {
  try {
    if (!fs.existsSync(DATA_FILE)) {
      fs.mkdirSync(path.dirname(DATA_FILE), { recursive: true });
      fs.writeFileSync(DATA_FILE, JSON.stringify(defaultData, null, 2), 'utf8');
      return defaultData;
    }
    const raw = fs.readFileSync(DATA_FILE, 'utf8');
    return JSON.parse(raw);
  } catch (err) {
    console.error('Error reading data file, using default data:', err);
    return defaultData;
  }
}

function saveData(data) {
  try {
    fs.mkdirSync(path.dirname(DATA_FILE), { recursive: true });
    fs.writeFileSync(DATA_FILE, JSON.stringify(data, null, 2), 'utf8');
  } catch (err) {
    console.error('Error saving data file:', err);
  }
}

// Attendance Calculation Engine
function calculateSubjectMetrics(attended, total, threshold) {
  if (total === 0) {
    return { percentage: 0, safeBunks: 0, mustAttend: 0, status: 'safe' };
  }
  const perc = (attended / total) * 100;
  const ratio = threshold / 100;

  let safeBunks = 0;
  let mustAttend = 0;

  if (perc >= threshold) {
    // How many can I miss while staying >= threshold
    safeBunks = Math.floor((attended - ratio * total) / ratio);
    if (safeBunks < 0) safeBunks = 0;
  } else {
    // How many consecutive classes must I attend to reach threshold
    mustAttend = Math.ceil((ratio * total - attended) / (1 - ratio));
    if (mustAttend < 0) mustAttend = 0;
  }

  let status = 'safe';
  if (perc < threshold - 10) {
    status = 'danger';
  } else if (perc < threshold) {
    status = 'warning';
  }

  return {
    percentage: Number(perc.toFixed(2)),
    safeBunks,
    mustAttend,
    status
  };
}

function calculateSummary(subjects, threshold) {
  let totalAttended = 0;
  let totalConducted = 0;
  let globalSafeBunks = 0;
  let globalMustAttend = 0;
  let countDanger = 0;
  let countSafe = 0;

  const enrichedSubjects = subjects.map(sub => {
    const metrics = calculateSubjectMetrics(sub.attended, sub.total, threshold);
    totalAttended += sub.attended;
    totalConducted += sub.total;
    globalSafeBunks += metrics.safeBunks;
    globalMustAttend += metrics.mustAttend;

    if (metrics.percentage < threshold) {
      countDanger++;
    } else {
      countSafe++;
    }

    return {
      ...sub,
      metrics
    };
  });

  const overallPercentage = totalConducted > 0 
    ? Number(((totalAttended / totalConducted) * 100).toFixed(2)) 
    : 0;

  let overallStatus = 'safe';
  if (overallPercentage < threshold - 10) {
    overallStatus = 'danger';
  } else if (overallPercentage < threshold) {
    overallStatus = 'warning';
  }

  return {
    overall: {
      percentage: overallPercentage,
      attended: totalAttended,
      total: totalConducted,
      safeBunks: globalSafeBunks,
      mustAttend: globalMustAttend,
      status: overallStatus,
      targetThreshold: threshold,
      countAll: subjects.length,
      countDanger,
      countSafe
    },
    subjects: enrichedSubjects
  };
}

// ==================== API ROUTES ====================

// Health check
app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'attendance-tracker-api', timestamp: new Date() });
});

// GET full attendance overview & subject list
app.get('/api/attendance', (req, res) => {
  const data = loadData();
  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, ...result });
});

// POST add a new subject
app.post('/api/attendance/subject', (req, res) => {
  const { code, name, attended, total } = req.body;
  if (!name || attended === undefined || total === undefined) {
    return res.status(400).json({ success: false, error: 'Name, attended, and total are required.' });
  }

  const numAttended = parseInt(attended, 10);
  const numTotal = parseInt(total, 10);

  if (numAttended > numTotal) {
    return res.status(400).json({ success: false, error: 'Attended classes cannot exceed total conducted classes.' });
  }

  const data = loadData();
  const newSubject = {
    id: 'sub_' + Date.now(),
    code: code || '',
    name: name.trim(),
    attended: numAttended,
    total: numTotal,
    history: []
  };

  data.subjects.push(newSubject);
  saveData(data);

  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.status(201).json({ success: true, message: 'Subject added successfully', ...result });
});

// PUT update existing subject
app.put('/api/attendance/subject/:id', (req, res) => {
  const { id } = req.params;
  const { code, name, attended, total } = req.body;

  const data = loadData();
  const subIndex = data.subjects.findIndex(s => s.id === id);
  if (subIndex === -1) {
    return res.status(404).json({ success: false, error: 'Subject not found.' });
  }

  const numAttended = parseInt(attended, 10);
  const numTotal = parseInt(total, 10);

  if (numAttended > numTotal) {
    return res.status(400).json({ success: false, error: 'Attended classes cannot exceed total conducted classes.' });
  }

  data.subjects[subIndex].name = name ? name.trim() : data.subjects[subIndex].name;
  data.subjects[subIndex].code = code !== undefined ? code : data.subjects[subIndex].code;
  data.subjects[subIndex].attended = numAttended;
  data.subjects[subIndex].total = numTotal;

  saveData(data);
  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, message: 'Subject updated successfully', ...result });
});

// DELETE subject
app.delete('/api/attendance/subject/:id', (req, res) => {
  const { id } = req.params;
  const data = loadData();

  const originalLength = data.subjects.length;
  data.subjects = data.subjects.filter(s => s.id !== id);

  if (data.subjects.length === originalLength) {
    return res.status(404).json({ success: false, error: 'Subject not found.' });
  }

  saveData(data);
  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, message: 'Subject deleted', ...result });
});

// POST quick mark attendance (+ attended or + bunked)
app.post('/api/attendance/mark', (req, res) => {
  const { id, attended } = req.body;
  const data = loadData();
  const sub = data.subjects.find(s => s.id === id);

  if (!sub) {
    return res.status(404).json({ success: false, error: 'Subject not found.' });
  }

  if (!sub.history) sub.history = [];
  sub.history.push({ attended: sub.attended, total: sub.total });

  sub.total += 1;
  if (attended) {
    sub.attended += 1;
  }

  saveData(data);
  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, message: attended ? 'Marked as attended' : 'Marked as bunked', ...result });
});

// POST undo last mark for a subject
app.post('/api/attendance/undo', (req, res) => {
  const { id } = req.body;
  const data = loadData();
  const sub = data.subjects.find(s => s.id === id);

  if (!sub) {
    return res.status(404).json({ success: false, error: 'Subject not found.' });
  }

  if (!sub.history || sub.history.length === 0) {
    return res.status(400).json({ success: false, error: 'No previous actions to undo for this subject.' });
  }

  const prev = sub.history.pop();
  sub.attended = prev.attended;
  sub.total = prev.total;

  saveData(data);
  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, message: 'Last action undone', ...result });
});

// PUT update target threshold
app.put('/api/attendance/threshold', (req, res) => {
  const { threshold } = req.body;
  const numThreshold = parseInt(threshold, 10);
  if (isNaN(numThreshold) || numThreshold < 50 || numThreshold > 100) {
    return res.status(400).json({ success: false, error: 'Threshold must be between 50 and 100.' });
  }

  const data = loadData();
  data.targetThreshold = numThreshold;
  saveData(data);

  const result = calculateSummary(data.subjects, data.targetThreshold);
  res.json({ success: true, message: 'Threshold updated', ...result });
});

// POST simulate what-if scenario
app.post('/api/attendance/simulate', (req, res) => {
  const { subjectId, extraAttend = 0, extraBunk = 0 } = req.body;
  const data = loadData();
  const threshold = data.targetThreshold;

  let curAttended = 0;
  let curTotal = 0;

  if (subjectId === 'overall' || !subjectId) {
    data.subjects.forEach(s => {
      curAttended += s.attended;
      curTotal += s.total;
    });
  } else {
    const sub = data.subjects.find(s => s.id === subjectId);
    if (!sub) {
      return res.status(404).json({ success: false, error: 'Subject not found for simulation.' });
    }
    curAttended = sub.attended;
    curTotal = sub.total;
  }

  const addAttend = Math.max(0, parseInt(extraAttend, 10) || 0);
  const addBunk = Math.max(0, parseInt(extraBunk, 10) || 0);
  const projAttended = curAttended + addAttend;
  const projTotal = curTotal + addAttend + addBunk;

  const currentPerc = curTotal > 0 ? Number(((curAttended / curTotal) * 100).toFixed(2)) : 0;
  const projectedPerc = projTotal > 0 ? Number(((projAttended / projTotal) * 100).toFixed(2)) : 0;
  const diff = Number((projectedPerc - currentPerc).toFixed(2));

  let verdict = 'safe';
  let verdictText = 'Safe Zone - Meets target threshold';
  if (projectedPerc < threshold - 10) {
    verdict = 'danger';
    verdictText = 'Critical Shortage - Risk of Detention';
  } else if (projectedPerc < threshold) {
    verdict = 'warning';
    verdictText = 'Warning Zone - Below target threshold';
  }

  res.json({
    success: true,
    simulation: {
      current: { attended: curAttended, total: curTotal, percentage: currentPerc },
      projected: { attended: projAttended, total: projTotal, percentage: projectedPerc, diff },
      verdict,
      verdictText,
      targetThreshold: threshold
    }
  });
});

// POST reset to defaults
app.post('/api/attendance/reset', (req, res) => {
  const freshData = JSON.parse(JSON.stringify(defaultData));
  saveData(freshData);
  const result = calculateSummary(freshData.subjects, freshData.targetThreshold);
  res.json({ success: true, message: 'Reset to default MITS curriculum', ...result });
});

// Start Server
app.listen(PORT, () => {
  console.log(`===============================================`);
  console.log(`🚀 Node.js Attendance Server running on port ${PORT}`);
  console.log(`📡 API Endpoints available at http://localhost:${PORT}/api/attendance`);
  console.log(`===============================================`);
});
