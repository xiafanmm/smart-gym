import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, NavLink } from 'react-router-dom';
import UploadVideo from './components/UploadVideo';
import Analyzing from './components/Analyzing';
import Dashboard from './components/Dashboard';
import History from './components/History';
import BackendStatus from './components/BackendStatus';

const navLinkClass = ({ isActive }) =>
  `rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
    isActive
      ? 'bg-blue-500/15 text-blue-300'
      : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
  }`;

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-900 text-slate-100 font-sans">
        <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur sticky top-0 z-50">
          <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-blue-500 flex items-center justify-center font-bold text-white shadow-lg shadow-blue-500/20">
                SG
              </div>
              <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
                Smart Gym
              </h1>
            </div>
            <div className="flex items-center gap-2">
              <nav className="flex items-center gap-1">
                <NavLink to="/upload" className={navLinkClass}>
                  上传
                </NavLink>
                <NavLink to="/history" className={navLinkClass}>
                  历史
                </NavLink>
              </nav>
              <BackendStatus />
            </div>
          </div>
        </header>

        <main className="max-w-5xl mx-auto px-6 py-8">
          <Routes>
            <Route path="/" element={<Navigate to="/upload" replace />} />
            <Route path="/upload" element={<UploadVideo />} />
            <Route path="/history" element={<History />} />
            <Route path="/analyzing/:videoId" element={<Analyzing />} />
            <Route path="/dashboard/:videoId" element={<Dashboard />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
