import React from 'react';

export default function Navbar({ onOpenAddModal, backendConnected }) {
  return (
    <header className="sticky top-0 z-50 border-b border-white/10 bg-black/60 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-indigo-600 to-emerald-500 p-[1px] flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <div className="w-full h-full bg-[#0d1017] rounded-[15px] flex items-center justify-center">
              <i className="fas fa-clipboard-check text-indigo-400 text-lg"></i>
            </div>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-black tracking-tight text-white">
                ATTENDANCE<span className="text-indigo-400">TRACKER</span>
              </span>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
                React + Node.js
              </span>
            </div>
            <p className="text-xs text-gray-400">Smart Bunk Optimizer & Real-Time Balance</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/[0.03] border border-white/5 text-[11px]">
            <span className={`w-2 h-2 rounded-full ${backendConnected ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`}></span>
            <span className="text-gray-400">{backendConnected ? 'Node.js API Connected' : 'Local Fallback Mode'}</span>
          </div>

          <button
            onClick={onOpenAddModal}
            className="text-xs font-semibold px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white transition flex items-center gap-2 shadow-lg shadow-indigo-600/25 active:scale-95"
          >
            <i className="fas fa-plus"></i>
            <span>Add Subject</span>
          </button>
        </div>
      </div>
    </header>
  );
}
