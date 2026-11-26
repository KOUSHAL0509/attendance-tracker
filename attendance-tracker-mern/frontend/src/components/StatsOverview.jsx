import React from 'react';

export default function StatsOverview({ overall, targetThreshold, onThresholdChange }) {
  const percentage = overall?.percentage || 0;
  const attended = overall?.attended || 0;
  const total = overall?.total || 0;
  const safeBunks = overall?.safeBunks || 0;
  const mustAttend = overall?.mustAttend || 0;
  const status = overall?.status || 'safe';

  // Circle stroke offset calculation
  const radius = 42;
  const circumference = 2 * Math.PI * radius; // ~263.89
  const offset = circumference - (percentage / 100) * circumference;

  let strokeColor = '#10b981';
  let badgeClass = 'status-safe';
  let badgeLabel = 'Safe Zone';
  let title = `You are ${safeBunks > 0 ? safeBunks + ' classes' : 'safely'} above target!`;
  let desc = `Your overall attendance is above ${targetThreshold}%. You have flexibility to miss upcoming classes without dropping below requirements.`;

  if (status === 'warning') {
    strokeColor = '#f59e0b';
    badgeClass = 'status-warning';
    badgeLabel = 'Warning Zone';
    title = `Attend next ${mustAttend} classes to reach ${targetThreshold}%`;
    desc = `You are slightly below your target. Do not bunk any more classes until your score recovers.`;
  } else if (status === 'danger') {
    strokeColor = '#ef4444';
    badgeClass = 'status-danger';
    badgeLabel = 'Critical Shortage';
    title = `Urgent: Shortage of ${mustAttend} classes`;
    desc = `Severe attendance deficit. You are at risk of condonation or detention. Mandatory regular attendance required.`;
  }

  return (
    <div className="glass-panel rounded-3xl p-6 sm:p-8 mb-8 relative overflow-hidden">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Ring & Recommendation */}
        <div className="lg:col-span-5 flex flex-col sm:flex-row items-center gap-6">
          <div className="relative w-36 h-36 flex-shrink-0">
            <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
              <circle cx="50" cy="50" r={radius} stroke="rgba(255,255,255,0.06)" strokeWidth="8" fill="none" />
              <circle
                cx="50"
                cy="50"
                r={radius}
                stroke={strokeColor}
                strokeWidth="8"
                strokeDasharray={circumference}
                strokeDashoffset={isNaN(offset) ? circumference : Math.max(0, offset)}
                strokeLinecap="round"
                fill="none"
                style={{ transition: 'stroke-dashoffset 0.5s ease, stroke 0.3s ease' }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
              <span className="text-3xl font-black font-mono tracking-tight text-white">{percentage}%</span>
              <span className="text-[10px] uppercase font-bold tracking-wider text-gray-400">Overall</span>
            </div>
          </div>

          <div className="text-center sm:text-left space-y-2">
            <div className="flex items-center justify-center sm:justify-start gap-2">
              <span className={`${badgeClass} text-xs font-bold px-3 py-1 rounded-full border`}>
                <i className="fas fa-shield-alt mr-1"></i> {badgeLabel}
              </span>
              <span className="text-xs text-gray-400 font-mono">{attended} / {total} Attended</span>
            </div>
            <h2 className="text-xl font-bold text-white tracking-tight">{title}</h2>
            <p className="text-xs text-gray-400 leading-relaxed max-w-sm">{desc}</p>
          </div>
        </div>

        {/* Counter Cards */}
        <div className="lg:col-span-4 grid grid-cols-2 gap-4">
          <div className="p-4 rounded-2xl bg-white/[0.03] border border-white/5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-gray-400 text-xs mb-2">
              <span>Safe Bunks</span>
              <i className="fas fa-bed text-emerald-400"></i>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-black font-mono text-emerald-400">{safeBunks}</span>
              <span className="text-[11px] text-gray-500">classes</span>
            </div>
            <span className="text-[10px] text-gray-500 mt-1">Available to miss safely</span>
          </div>

          <div className="p-4 rounded-2xl bg-white/[0.03] border border-white/5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-gray-400 text-xs mb-2">
              <span>Must Attend</span>
              <i className="fas fa-fire text-amber-400"></i>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-black font-mono text-amber-400">{mustAttend}</span>
              <span className="text-[11px] text-gray-500">classes</span>
            </div>
            <span className="text-[10px] text-gray-500 mt-1">To reach target threshold</span>
          </div>
        </div>

        {/* Threshold Slider */}
        <div className="lg:col-span-3 p-4 rounded-2xl bg-white/[0.03] border border-white/5">
          <div className="flex items-center justify-between mb-3">
            <label className="text-xs font-semibold text-gray-300 flex items-center gap-1.5">
              <i className="fas fa-bullseye text-indigo-400"></i>
              <span>Target Threshold</span>
            </label>
            <span className="text-sm font-mono font-bold text-indigo-400 bg-indigo-500/10 px-2 py-0.5 rounded border border-indigo-500/20">
              {targetThreshold}%
            </span>
          </div>
          <input
            type="range"
            min="60"
            max="90"
            value={targetThreshold}
            onChange={(e) => onThresholdChange(parseInt(e.target.value, 10))}
            className="w-full h-1.5 bg-gray-700 rounded-lg cursor-pointer mb-2 accent-indigo-500"
          />
          <div className="flex justify-between text-[10px] text-gray-500 font-mono">
            <span>60% (Low)</span>
            <span>75% (Standard)</span>
            <span>90% (Strict)</span>
          </div>
        </div>
      </div>
    </div>
  );
}
