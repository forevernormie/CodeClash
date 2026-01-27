import { useState } from 'react';

// Added 'onCancel' prop
export default function Lobby({ username, onJoin, onCancel }) {
  const [mode, setMode] = useState("duel");
  const [isSearching, setIsSearching] = useState(false);

  const handleSearch = () => {
    setIsSearching(true);
    onJoin(mode); 
  };

  // New function: Stop searching without refreshing page
  const handleAbort = () => {
    setIsSearching(false);
    onCancel(); // Tell parent to close the socket
  };

  return (
    <div className="box">
      <h3>__LOBBY__</h3>
      <p>Operator: <span style={{color:'#0f0'}}>{username}</span></p>

      <div style={{margin: '20px 0'}}>
        <label>Select Protocol: </label>
        <select value={mode} onChange={(e) => setMode(e.target.value)} disabled={isSearching}>
          <option value="duel">⚔️ DUEL (Standard I/O)</option>
          <option value="blitz">⚡ BLITZ (Rapid Quiz)</option>
        </select>
      </div>

      {isSearching ? (
        <div>
            <p className="log-entry" style={{color:'#ff0'}}>Scanning for opponent...</p>
            {/* Call handleAbort instead of reload */}
            <button className="secondary" onClick={handleAbort}>ABORT SEARCH</button>
        </div>
      ) : (
        <button onClick={handleSearch} style={{width: '100%'}}>
            INITIATE MATCH
        </button>
      )}

      <p style={{marginTop:'15px', color:'#888', fontSize:'12px'}}>
        System Status: <span style={{color:'#0f0'}}>Online</span>
      </p>
    </div>
  );
}