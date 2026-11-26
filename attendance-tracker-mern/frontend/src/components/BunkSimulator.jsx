import React, { useState } from 'react';

export default function BunkSimulator({ subjects, targetThreshold, onSimulate, simResult }) {
  const [selectedSubject, setSelectedSubject] = useState('overall');
  const [extraAttend, setExtraAttend] = useState(3);
  const [extraBunk, setExtraBunk] = useState(2);

  const handleRun = (subjectId, attend, bunk) => {
    onSimulate(subjectId, attend, bunk);
  };

  const handleSubjectChange = (val) => {
    setSelectedSubject(val);
    handleRun(val, extraAttend, extraBunk);
  };

  const handleAttendChange = (val) => {
    const num = Math.max(0, parseInt(val || 0, 10));
    setExtraAttend(num);
    handleRun(selectedSubject, num, extraBunk);
  };

  const handleBunkChange = (val) => {
    const num = Math.max(0, parseInt(val || 0, 10));
    setExtraBunk(num);
    handleRun(selectedSubject, extraAttend, num);
  };

  const currentPerc = simResult?.current?.percentage ?? 0;
  const projPerc = simResult?.projected?.percentage ?? 0;
  const diff = simResult?.projected?.diff ?? 0;
  const verdict = simResult?.verdict ?? 'safe';
  const verdictText = simResult?.verdictText ?? 'Analyzing...';

  let verdictBadgeClass = 'status-safe';
  if (verdict === 'danger') verdictBadgeClass = 'status-danger';
  else if (verdict === 'warning') verdictBadgeClass = 'status-warning';

  return (
    <div className="glass-panel rounded-3xl p-6 sm:p-8 mb-12">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <i className="fas fa-calculator text-indigo-400 text-lg"></i>
            <h3 className="text-xl font-black text-white tracking-tight">Interactive Bunk Simulator</h3>
          </div>
          <p className="text-xs text-gray-400">Simulate upcoming classes to plan leaves or recovery sessions before skipping.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        {/* Controls */}
        <div className="lg:col-span-4 space-y-4">
          <div>
            <label className="text-xs font-semibold text-gray-400 block mb-2">Select Target Subject</label>
            <select
              value={selectedSubject}
              onChange={(e) => handleSubjectChange(e.target.value)}
              className="w-full bg-[#121622] border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-indigo-500"
            >
              <option value="overall">All Subjects (Combined Semester)</option>
              {subjects.map((sub) => (
                <option key={sub.id} value={sub.id}>
                  {sub.code ? `${sub.code} - ` : ''}{sub.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-gray-400 block mb-2">Attend Next</label>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleAttendChange(extraAttend - 1)}
                  className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 text-white font-bold text-sm"
                >
                  -
                </button>
                <input
                  type="number"
                  min="0"
                  value={extraAttend}
                  onChange={(e) => handleAttendChange(e.target.value)}
                  className="w-full bg-[#121622] border border-white/10 rounded-lg py-1 px-2 text-center text-sm font-mono text-emerald-400 focus:outline-none"
                />
                <button
                  onClick={() => handleAttendChange(extraAttend + 1)}
                  className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 text-white font-bold text-sm"
                >
                  +
                </button>
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-gray-400 block mb-2">Bunk Next</label>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleBunkChange(extraBunk - 1)}
                  className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 text-white font-bold text-sm"
                >
                  -
                </button>
                <input
                  type="number"
                  min="0"
                  value={extraBunk}
                  onChange={(e) => handleBunkChange(e.target.value)}
                  className="w-full bg-[#121622] border border-white/10 rounded-lg py-1 px-2 text-center text-sm font-mono text-red-400 focus:outline-none"
                />
                <button
                  onClick={() => handleBunkChange(extraBunk + 1)}
                  className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 text-white font-bold text-sm"
                >
                  +
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Prediction Results Display */}
        <div className="lg:col-span-8 p-6 rounded-2xl bg-white/[0.02] border border-white/5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-center">
            <div>
              <span className="text-xs text-gray-400 block mb-1">Current Attendance</span>
              <span className="text-2xl font-black font-mono text-white">{currentPerc}%</span>
              <span className="text-[11px] text-gray-500 block mt-1">
                {simResult?.current?.attended ?? 0} / {simResult?.current?.total ?? 0} classes
              </span>
            </div>

            <div className="border-y sm:border-y-0 sm:border-x border-white/5 py-4 sm:py-0">
              <span className="text-xs text-gray-400 block mb-1">Projected Attendance</span>
              <span className="text-3xl font-black font-mono text-indigo-400">{projPerc}%</span>
              <span className={`text-[11px] font-bold block mt-1 ${diff >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                {diff >= 0 ? `+${diff}% Gain` : `${diff}% Drop`}
              </span>
            </div>

            <div>
              <span className="text-xs text-gray-400 block mb-1">Status Verdict</span>
              <div className={`inline-block mt-1 ${verdictBadgeClass} text-xs font-bold px-3 py-1 rounded-full border`}>
                {verdict.toUpperCase()}
              </div>
              <span className="text-[11px] text-gray-400 block mt-2">{verdictText}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
