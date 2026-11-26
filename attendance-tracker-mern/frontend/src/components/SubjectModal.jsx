import React, { useState, useEffect } from 'react';

export default function SubjectModal({ isOpen, onClose, onSave, editingSubject }) {
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [attended, setAttended] = useState(20);
  const [total, setTotal] = useState(24);

  useEffect(() => {
    if (editingSubject) {
      setName(editingSubject.name || '');
      setCode(editingSubject.code || '');
      setAttended(editingSubject.attended ?? 20);
      setTotal(editingSubject.total ?? 24);
    } else {
      setName('');
      setCode('');
      setAttended(20);
      setTotal(24);
    }
  }, [editingSubject, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!name.trim()) {
      alert('Subject name is required.');
      return;
    }
    const numAttended = parseInt(attended, 10);
    const numTotal = parseInt(total, 10);
    if (numAttended > numTotal) {
      alert('Attended classes cannot exceed total classes conducted.');
      return;
    }
    onSave({
      id: editingSubject?.id,
      name: name.trim(),
      code: code.trim(),
      attended: numAttended,
      total: numTotal
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fadeIn">
      <div className="glass-panel w-full max-w-md rounded-3xl p-6 sm:p-8 border border-white/10 relative shadow-2xl">
        <button
          onClick={onClose}
          className="absolute top-6 right-6 text-gray-400 hover:text-white transition"
        >
          <i className="fas fa-times text-lg"></i>
        </button>

        <h3 className="text-xl font-black text-white mb-1">
          {editingSubject ? 'Edit Subject' : 'Add Subject'}
        </h3>
        <p className="text-xs text-gray-400 mb-6">
          Enter subject title, code, and class counts.
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-semibold text-gray-300 block mb-1.5">Subject Name *</label>
            <input
              type="text"
              required
              placeholder="e.g. Database Management Systems"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-[#121622] border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-gray-300 block mb-1.5">Subject Code / Course ID</label>
            <input
              type="text"
              placeholder="e.g. 23CST102"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              className="w-full bg-[#121622] border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-semibold text-gray-300 block mb-1.5">Classes Attended *</label>
              <input
                type="number"
                min="0"
                required
                value={attended}
                onChange={(e) => setAttended(e.target.value)}
                className="w-full bg-[#121622] border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-gray-300 block mb-1.5">Total Classes *</label>
              <input
                type="number"
                min="1"
                required
                value={total}
                onChange={(e) => setTotal(e.target.value)}
                className="w-full bg-[#121622] border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          <div className="pt-4 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 rounded-xl text-xs font-semibold text-gray-400 hover:text-white hover:bg-white/5 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2.5 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white transition shadow-lg shadow-indigo-600/30 active:scale-95"
            >
              {editingSubject ? 'Update Subject' : 'Save Subject'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
