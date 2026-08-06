import React, { useState, useEffect } from 'react';

function App() {
  const [health, setHealth] = useState('Checking backend health...');

  useEffect(() => {
    fetch('/api/health')
      .then(res => res.json())
      .then(data => setHealth(`Backend status: ${data.status}`))
      .catch(err => setHealth('Backend status: Error connecting'));
  }, []);

  return (
    <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
      <h1>AI-Powered Multilingual Legal Aid Assistant</h1>
      <p>Welcome to Phase 0.</p>
      <div style={{ marginTop: '1rem', padding: '1rem', background: '#f5f5f5', borderRadius: '4px' }}>
        <strong>System Status:</strong> {health}
      </div>
    </div>
  );
}

export default App;
