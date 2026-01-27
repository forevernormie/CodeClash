// src/components/Scoreboard.jsx
import React from 'react';

export default function Scoreboard({ user, score, opponent, opponentScore, onExit }) {
  // ---------------------------------------------------------
  // DEBUGGING: Print exact props to console to verify data
  // ---------------------------------------------------------
  console.log("SCOREBOARD DATA:", { user, score, opponent, opponentScore });

  return (
    <div className="box" style={{textAlign: 'center', padding: '40px'}}>
      
      {/* 1. HEADER */}
      <h1 style={{fontSize: '48px', margin: '0 0 20px 0', color: '#fff'}}>
        GAME OVER
      </h1>

      {/* 2. SCORE DISPLAY */}
      <div style={{
          display: 'flex', 
          justifyContent: 'center', 
          gap: '50px', 
          marginBottom: '40px'
      }}>
        {/* PLAYER */}
        <div>
            <div style={{fontSize: '14px', color: '#888'}}>YOU</div>
            <div style={{fontSize: '36px', fontWeight: 'bold'}}>{score}</div>
        </div>

        {/* VS */}
        <div style={{fontSize: '24px', color: '#444', alignSelf: 'center'}}>VS</div>

        {/* OPPONENT */}
        <div>
            <div style={{fontSize: '14px', color: '#888'}}>{opponent}</div>
            <div style={{fontSize: '36px', fontWeight: 'bold', color: '#f55'}}>
                {/* This forces it to use the prop. If prop is missing, it shows 0 */}
                {opponentScore || 0} 
            </div>
        </div>
      </div>

      <hr style={{borderColor: '#333', marginBottom: '30px'}}/>

      <button onClick={onExit} style={{width: '200px', fontSize: '16px'}}>
        RETURN TO LOBBY
      </button>
    </div>
  );
}