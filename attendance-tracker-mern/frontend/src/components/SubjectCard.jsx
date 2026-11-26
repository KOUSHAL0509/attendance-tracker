import React from 'react';

export default function SubjectCard({ subject, targetThreshold, onMark, onUndo, onEdit, onDelete }) {
  const { id, code, name, attended, total, metrics } = subject;
  const percentage = metrics?.percentage || 0;
  const safeBunks = metrics?.safeBunks || 0;
  const mustAttend = metrics?.mustAttend || 0;
  const status = metrics?.status || 'safe';

  let badgeClass = 'status-safe';
  let badgeText = 'Safe';
  let progressColor = 'bg-emerald-500';
  let percColor = 'text-emerald-400';

  if (status === 'danger') {
    badgeClass = 'status-danger';
    badgeText = 'Critical';
    progressColor = 'bg-red-500';
    percColor = 'text-red-400';
  } else if (status === 'warning') {
    badgeClass = 'status-warning';
    badgeText = 'Borderline';
    progressColor = 'bg-amber-500';
    percColor = 'text-amber-400';
  }

  return (
    <div className="glass-panel rounded-3xl p-6 relative overflow-hidden flex flex-col justify-between group transition duration-300 hover:border-white/20">
      <div>
        {/* Header */}
        <div className="flex items-start justify-between gap-3 mb-3">
          <div>
            <span className="text-[10px] font-mono tracking-wider uppercase px-2 py-0.5 rounded bg-white/5 text-gray-400 border border-white/5">
              {code || 'COURSE'}
            </span>
            <h4 className="text-base font-bold text-white mt-1.5 leading-snug group-hover:text-indigo-400 transition">
              {name}
            </h4>
          </div>
          <span className={`${badgeClass} text-[11px] font-bold px-2.5 py-0.5 rounded-full border flex-shrink-0`}>
            {badgeText}
          </span>
        </div>

        {/* Percentage & Progress Bar */}
        <div className="mt-4 mb-4">
          <div className="flex items-baseline justify-between mb-1.5">
            <span className={`text-2xl font-black font-mono ${percColor}`}>
              {percentage}%
            </span>
            <span className="text-xs text-gray-400 font-mono">
              {attended} / {total} classes
            </span>
          </div>
          <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
            <div
              className={`${progressColor} h-full rounded-full transition-all duration-300`}
              style={{ width: `${Math.min(100, percentage)}%` }}
            ></div>
          </div>
        </div>

        {/* Advice / Recommendation Pill */}
        <div className="text-xs bg-white/[0.02] border border-white/5 rounded-xl px-3 py-2 text-center mb-5">
          {percentage >= targetThreshold ? (
            <span className="text-emerald-400 font-semibold">
              <i className="fas fa-check-circle mr-1"></i>Can safely bunk {safeBunks} class{safeBunks === 1 ? '' : 'es'}
            </span>
          ) : (
            <span className="text-red-400 font-semibold">
              <i className="fas fa-exclamation-circle mr-1"></i>Must attend next {mustAttend} class{mustAttend === 1 ? '' : 'es'}
            </span>
          )}
        </div>
      </div>

      {/* Action Controls */}
      <div className="border-t border-white/5 pt-4">
        <div className="grid grid-cols-2 gap-2 mb-2">
          <button
            onClick={() => onMark(id, true)}
            className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 text-xs font-bold transition active:scale-95"
          >
            <i className="fas fa-plus text-[10px]"></i> Attended
          </button>
          <button
            onClick={() => onMark(id, false)}
            className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 text-xs font-bold transition active:scale-95"
          >
            <i className="fas fa-times text-[10px]"></i> Bunked
          </button>
        </div>

        <div className="flex items-center justify-between text-xs text-gray-500 pt-1 px-1">
          <button onClick={() => onEdit(subject)} className="hover:text-indigo-400 transition flex items-center gap-1">
            <i className="fas fa-edit text-[10px]"></i> Edit
          </button>
          <button onClick={() => onUndo(id)} className="hover:text-amber-400 transition flex items-center gap-1" title="Undo last action">
            <i className="fas fa-undo text-[10px]"></i> Undo
          </button>
          <button onClick={() => onDelete(id)} className="hover:text-red-400 transition flex items-center gap-1" title="Delete subject">
            <i className="fas fa-trash text-[10px]"></i>
          </button>
        </div>
      </div>
    </div>
  );
}
