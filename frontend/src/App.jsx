import React, { useState } from 'react';

export default function App() {
  const [tab, setTab] = useState('overview');

  return (
    <div style={{ background: '#0a0d14', color: '#f0f4f8', minHeight: '100vh', fontFamily: 'sans-serif' }}>
      <header style={{ padding: '16px 28px', borderBottom: '1px solid #1e2638', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div style={{ width: '36px', height: '36px', background: 'linear-gradient(135deg, #00f2fe, #7f00ff)', borderRadius: '8px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 'bold', color: '#000' }}>⚛</div>
          <div>
            <h1 style={{ fontSize: '18px', margin: 0 }}>Telugu AI & Quantum YouTube Automation</h1>
            <span style={{ fontSize: '11px', color: '#00f2fe' }}>React Production Studio</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <a href="/dashboard.html" style={{ background: '#00f2fe', color: '#000', padding: '8px 16px', borderRadius: '6px', textDecoration: 'none', fontWeight: 'bold', fontSize: '13px' }}>
            Open Full Standalone Studio →
          </a>
        </div>
      </header>
      <main style={{ padding: '32px' }}>
        <h2>Welcome to the Automation Platform</h2>
        <p style="color: #8a99ad">The complete 10-tab dashboard is live and interactive in <code>frontend/dashboard.html</code>.</p>
      </main>
    </div>
  );
}
