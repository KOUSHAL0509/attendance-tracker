import React, { useState, useEffect, useCallback } from 'react';
import Navbar from './components/Navbar';
import StatsOverview from './components/StatsOverview';
import SubjectCard from './components/SubjectCard';
import BunkSimulator from './components/BunkSimulator';
import SubjectModal from './components/SubjectModal';

const API_BASE = 'http://localhost:5000/api/attendance';
const STORAGE_KEY = 'mits_react_attendance_data';
const THRESHOLD_KEY = 'mits_react_threshold';

const defaultSubjects = [
  { id: 'sub_1', code: '23CST102', name: 'Database Management Systems', attended: 26, total: 30, history: [] },
  { id: 'sub_2', code: '23CST103', name: 'Operating Systems', attended: 22, total: 32, history: [] },
  { id: 'sub_3', code: '23CST104', name: 'Computer Networks', attended: 29, total: 34, history: [] },
  { id: 'sub_4', code: '23AIML101', name: 'Machine Learning & AI', attended: 18, total: 28, history: [] },
  { id: 'sub_5', code: '23ENG201', name: 'Design & Analysis of Algorithms', attended: 35, total: 40, history: [] },
  { id: 'sub_6', code: '23HUM101', name: 'Universal Human Values', attended: 14, total: 15, history: [] }
];

export default function App() {
  const [subjects, setSubjects] = useState([]);
  const [overall, setOverall] = useState(null);
  const [targetThreshold, setTargetThreshold] = useState(75);
  const [currentFilter, setCurrentFilter] = useState('all');
  const [backendConnected, setBackendConnected] = useState(false);

  // Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingSubject, setEditingSubject] = useState(null);

  // Simulation State
  const [simResult, setSimResult] = useState(null);

  // Local calculation fallback helper
  const computeLocalSummary = useCallback((subs, threshold) => {
    let totalAttended = 0;
    let totalConducted = 0;
    let globalSafeBunks = 0;
    let globalMustAttend = 0;
    let countDanger = 0;
    let countSafe = 0;

    const enriched = subs.map((sub) => {
      const perc = sub.total > 0 ? (sub.attended / sub.total) * 100 : 0;
      const ratio = threshold / 100;
      let safeBunks = 0;
      let mustAttend = 0;

      if (perc >= threshold) {
        safeBunks = Math.floor((sub.attended - ratio * sub.total) / ratio);
        if (safeBunks < 0) safeBunks = 0;
      } else {
        mustAttend = Math.ceil((ratio * sub.total - sub.attended) / (1 - ratio));
        if (mustAttend < 0) mustAttend = 0;
      }

      let status = 'safe';
      if (perc < threshold - 10) status = 'danger';
      else if (perc < threshold) status = 'warning';

      totalAttended += sub.attended;
      totalConducted += sub.total;
      globalSafeBunks += safeBunks;
      globalMustAttend += mustAttend;

      if (perc < threshold) countDanger++;
      else countSafe++;

      return {
        ...sub,
        metrics: {
          percentage: Number(perc.toFixed(1)),
          safeBunks,
          mustAttend,
          status
        }
      };
    });

    const overallPerc = totalConducted > 0 ? Number(((totalAttended / totalConducted) * 100).toFixed(1)) : 0;
    let overallStatus = 'safe';
    if (overallPerc < threshold - 10) overallStatus = 'danger';
    else if (overallPerc < threshold) overallStatus = 'warning';

    return {
      overall: {
        percentage: overallPerc,
        attended: totalAttended,
        total: totalConducted,
        safeBunks: globalSafeBunks,
        mustAttend: globalMustAttend,
        status: overallStatus,
        countAll: subs.length,
        countDanger,
        countSafe
      },
      subjects: enriched
    };
  }, []);

  // Fetch from Node.js Backend or Fallback
  const fetchData = useCallback(async () => {
    try {
      const res = await fetch(API_BASE);
      if (!res.ok) throw new Error('Backend offline');
      const data = await res.json();
      setSubjects(data.subjects);
      setOverall(data.overall);
      setTargetThreshold(data.overall.targetThreshold);
      setBackendConnected(true);
    } catch (err) {
      // Offline fallback to LocalStorage
      setBackendConnected(false);
      const savedThreshold = parseInt(localStorage.getItem(THRESHOLD_KEY) || '75', 10);
      setTargetThreshold(savedThreshold);
      const raw = localStorage.getItem(STORAGE_KEY);
      const loaded = raw ? JSON.parse(raw) : defaultSubjects;
      const computed = computeLocalSummary(loaded, savedThreshold);
      setSubjects(computed.subjects);
      setOverall(computed.overall);
    }
  }, [computeLocalSummary]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Initial simulation
  useEffect(() => {
    if (subjects.length > 0) {
      handleSimulate('overall', 3, 2);
    }
  }, [subjects.length, targetThreshold]);

  // Save changes locally if backend is unavailable
  const persistLocally = (newSubjects, threshold = targetThreshold) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(newSubjects));
    localStorage.setItem(THRESHOLD_KEY, threshold);
    const computed = computeLocalSummary(newSubjects, threshold);
    setSubjects(computed.subjects);
    setOverall(computed.overall);
  };

  // Mark Attended / Bunked
  const handleMark = async (id, attended) => {
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/mark`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id, attended })
        });
        const data = await res.json();
        setSubjects(data.subjects);
        setOverall(data.overall);
        return;
      } catch (e) {
        console.warn('API error, falling back locally', e);
      }
    }

    const updated = subjects.map((s) => {
      if (s.id === id) {
        const history = s.history ? [...s.history] : [];
        history.push({ attended: s.attended, total: s.total });
        return {
          ...s,
          attended: attended ? s.attended + 1 : s.attended,
          total: s.total + 1,
          history
        };
      }
      return s;
    });
    persistLocally(updated);
  };

  // Undo Last Action
  const handleUndo = async (id) => {
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/undo`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id })
        });
        if (res.ok) {
          const data = await res.json();
          setSubjects(data.subjects);
          setOverall(data.overall);
          return;
        }
      } catch (e) {
        console.warn('API error, falling back locally', e);
      }
    }

    const targetSub = subjects.find((s) => s.id === id);
    if (!targetSub?.history || targetSub.history.length === 0) {
      alert('No previous action to undo for this subject.');
      return;
    }

    const updated = subjects.map((s) => {
      if (s.id === id) {
        const prev = s.history[s.history.length - 1];
        return {
          ...s,
          attended: prev.attended,
          total: prev.total,
          history: s.history.slice(0, -1)
        };
      }
      return s;
    });
    persistLocally(updated);
  };

  // Add / Edit Subject
  const handleSaveSubject = async (subData) => {
    if (subData.id) {
      // Edit
      if (backendConnected) {
        try {
          const res = await fetch(`${API_BASE}/subject/${subData.id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(subData)
          });
          const data = await res.json();
          setSubjects(data.subjects);
          setOverall(data.overall);
          setIsModalOpen(false);
          return;
        } catch (e) {
          console.warn('API error, falling back locally', e);
        }
      }

      const updated = subjects.map((s) =>
        s.id === subData.id
          ? { ...s, name: subData.name, code: subData.code, attended: subData.attended, total: subData.total }
          : s
      );
      persistLocally(updated);
    } else {
      // Add New
      if (backendConnected) {
        try {
          const res = await fetch(`${API_BASE}/subject`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(subData)
          });
          const data = await res.json();
          setSubjects(data.subjects);
          setOverall(data.overall);
          setIsModalOpen(false);
          return;
        } catch (e) {
          console.warn('API error, falling back locally', e);
        }
      }

      const newSub = {
        id: 'sub_' + Date.now(),
        name: subData.name,
        code: subData.code,
        attended: subData.attended,
        total: subData.total,
        history: []
      };
      persistLocally([...subjects, newSub]);
    }
    setIsModalOpen(false);
  };

  // Delete Subject
  const handleDeleteSubject = async (id) => {
    if (!window.confirm('Are you sure you want to delete this subject?')) return;
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/subject/${id}`, { method: 'DELETE' });
        const data = await res.json();
        setSubjects(data.subjects);
        setOverall(data.overall);
        return;
      } catch (e) {
        console.warn('API error, falling back locally', e);
      }
    }
    persistLocally(subjects.filter((s) => s.id !== id));
  };

  // Threshold Change
  const handleThresholdChange = async (newVal) => {
    setTargetThreshold(newVal);
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/threshold`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ threshold: newVal })
        });
        const data = await res.json();
        setSubjects(data.subjects);
        setOverall(data.overall);
        return;
      } catch (e) {
        console.warn('API error, falling back locally', e);
      }
    }
    persistLocally(subjects, newVal);
  };

  // What-If Simulation
  const handleSimulate = async (subjectId, extraAttend, extraBunk) => {
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/simulate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ subjectId, extraAttend, extraBunk })
        });
        const data = await res.json();
        setSimResult(data.simulation);
        return;
      } catch (e) {
        console.warn('API error, simulating locally', e);
      }
    }

    // Local simulation calculation
    let curAttended = 0;
    let curTotal = 0;

    if (subjectId === 'overall') {
      subjects.forEach((s) => {
        curAttended += s.attended;
        curTotal += s.total;
      });
    } else {
      const sub = subjects.find((s) => s.id === subjectId);
      if (sub) {
        curAttended = sub.attended;
        curTotal = sub.total;
      }
    }

    const projAttended = curAttended + extraAttend;
    const projTotal = curTotal + extraAttend + extraBunk;
    const curPerc = curTotal > 0 ? Number(((curAttended / curTotal) * 100).toFixed(1)) : 0;
    const projPerc = projTotal > 0 ? Number(((projAttended / projTotal) * 100).toFixed(1)) : 0;
    const diff = Number((projPerc - curPerc).toFixed(1));

    let verdict = 'safe';
    let verdictText = `Well above ${targetThreshold}% threshold`;
    if (projPerc < targetThreshold - 10) {
      verdict = 'danger';
      verdictText = 'Critical Shortage - Risk of Detention';
    } else if (projPerc < targetThreshold) {
      verdict = 'warning';
      verdictText = `Below target threshold of ${targetThreshold}%`;
    }

    setSimResult({
      current: { attended: curAttended, total: curTotal, percentage: curPerc },
      projected: { attended: projAttended, total: projTotal, percentage: projPerc, diff },
      verdict,
      verdictText
    });
  };

  // Reset to Defaults
  const handleResetData = async () => {
    if (!window.confirm('Reset all subjects to standard college default courses?')) return;
    if (backendConnected) {
      try {
        const res = await fetch(`${API_BASE}/reset`, { method: 'POST' });
        const data = await res.json();
        setSubjects(data.subjects);
        setOverall(data.overall);
        return;
      } catch (e) {
        console.warn('API error, falling back locally', e);
      }
    }
    persistLocally(defaultSubjects, 75);
  };

  // Export Data
  const handleExport = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(
      JSON.stringify({ exportedAt: new Date().toISOString(), targetThreshold, subjects }, null, 2)
    );
    const dlAnchor = document.createElement('a');
    dlAnchor.setAttribute('href', dataStr);
    dlAnchor.setAttribute('download', `mits_react_attendance_${new Date().toISOString().slice(0, 10)}.json`);
    document.body.appendChild(dlAnchor);
    dlAnchor.click();
    dlAnchor.remove();
  };

  // Filtered Subjects
  const filteredSubjects = subjects.filter((sub) => {
    if (currentFilter === 'danger') return (sub.metrics?.percentage || 0) < targetThreshold;
    if (currentFilter === 'safe') return (sub.metrics?.percentage || 0) >= targetThreshold;
    return true;
  });

  return (
    <div className="relative flex flex-col min-h-screen">
      <Navbar
        onOpenAddModal={() => {
          setEditingSubject(null);
          setIsModalOpen(true);
        }}
        backendConnected={backendConnected}
      />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 w-full">
        {/* Overall Stats and Target Controls */}
        <StatsOverview
          overall={overall}
          targetThreshold={targetThreshold}
          onThresholdChange={handleThresholdChange}
        />

        {/* Toolbar & Filter Options */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mb-6">
          <div className="flex items-center gap-2 overflow-x-auto w-full sm:w-auto pb-2 sm:pb-0">
            <button
              onClick={() => setCurrentFilter('all')}
              className={`text-xs font-semibold px-4 py-2 rounded-xl transition whitespace-nowrap ${
                currentFilter === 'all'
                  ? 'bg-white/10 text-white border border-white/20'
                  : 'bg-white/[0.02] text-gray-400 hover:text-white border border-white/5'
              }`}
            >
              All Subjects ({overall?.countAll || subjects.length})
            </button>
            <button
              onClick={() => setCurrentFilter('danger')}
              className={`text-xs font-semibold px-4 py-2 rounded-xl transition whitespace-nowrap flex items-center gap-1.5 ${
                currentFilter === 'danger'
                  ? 'bg-white/10 text-white border border-white/20'
                  : 'bg-white/[0.02] text-gray-400 hover:text-white border border-white/5'
              }`}
            >
              <span className="w-2 h-2 rounded-full bg-red-500"></span>
              Below Target ({overall?.countDanger || 0})
            </button>
            <button
              onClick={() => setCurrentFilter('safe')}
              className={`text-xs font-semibold px-4 py-2 rounded-xl transition whitespace-nowrap flex items-center gap-1.5 ${
                currentFilter === 'safe'
                  ? 'bg-white/10 text-white border border-white/20'
                  : 'bg-white/[0.02] text-gray-400 hover:text-white border border-white/5'
              }`}
            >
              <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
              Safe Zone ({overall?.countSafe || 0})
            </button>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
            <button
              onClick={handleResetData}
              className="text-xs font-semibold px-3 py-2 rounded-xl bg-white/[0.04] text-gray-300 hover:text-white border border-white/10 hover:border-white/20 transition flex items-center gap-1.5"
              title="Reset to default courses"
            >
              <i className="fas fa-sync-alt"></i>
              <span>Demo Data</span>
            </button>
            <button
              onClick={handleExport}
              className="text-xs font-semibold px-3 py-2 rounded-xl bg-white/[0.04] text-gray-300 hover:text-white border border-white/10 hover:border-white/20 transition flex items-center gap-1.5"
            >
              <i className="fas fa-file-export"></i>
              <span>Export</span>
            </button>
          </div>
        </div>

        {/* Subjects Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-12">
          {filteredSubjects.length > 0 ? (
            filteredSubjects.map((sub) => (
              <SubjectCard
                key={sub.id}
                subject={sub}
                targetThreshold={targetThreshold}
                onMark={handleMark}
                onUndo={handleUndo}
                onEdit={(s) => {
                  setEditingSubject(s);
                  setIsModalOpen(true);
                }}
                onDelete={handleDeleteSubject}
              />
            ))
          ) : (
            <div className="col-span-full text-center py-12 glass-panel rounded-3xl">
              <i className="fas fa-folder-open text-gray-500 text-4xl mb-3"></i>
              <h4 className="text-gray-300 font-bold text-base">No subjects match this filter</h4>
              <p className="text-xs text-gray-500 mt-1">Try switching filter tabs or click "Add Subject".</p>
            </div>
          )}
        </div>

        {/* What-If Simulator */}
        <BunkSimulator
          subjects={subjects}
          targetThreshold={targetThreshold}
          onSimulate={handleSimulate}
          simResult={simResult}
        />
      </main>

      <SubjectModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSave={handleSaveSubject}
        editingSubject={editingSubject}
      />

      <footer className="border-t border-white/5 py-8 text-center text-xs text-gray-600">
        <p>Full-Stack Attendance Tracker • React 18 + Node.js Express API</p>
      </footer>
    </div>
  );
}
