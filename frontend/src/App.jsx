import { useState, useRef, useEffect } from 'react'
import Auth from './components/Auth'
import Lobby from './components/Lobby'
import QuizArena from './components/QuizArena'
import DuelArena from './components/DuelArena'
import Scoreboard from './components/Scoreboard';
import './App.css'

function App() {
  const [user, setUser] = useState(null);
  const [gameState, setGameState] = useState("AUTH"); 
  const [gameData, setGameData] = useState(null); 
  const [currentQIndex, setCurrentQIndex] = useState(0);
  
  // Stats
  const [score, setScore] = useState(0);
  const [opponentScore, setOpponentScore] = useState(0);
  const [streak, setStreak] = useState(0);
  const [timeLeft, setTimeLeft] = useState(15);
  const [isRoundLocked, setIsRoundLocked] = useState(false); 
  const [consoleOutput, setConsoleOutput] = useState("Ready...");

  const socketRef = useRef(null);

  // --- THE "MAGIC BACKPACK" (Refs) ---
  const stateRef = useRef({
    user,
    gameData,
    currentQIndex,
    isRoundLocked
  });

  const lastActionRef = useRef(null);

  // Keep Ref synced with state automatically
  useEffect(() => {
    stateRef.current = { user, gameData, currentQIndex, isRoundLocked };
  }, [user, gameData, currentQIndex, isRoundLocked]);


  // --- HELPER: MOVE TO NEXT QUESTION ---
  const handleNextQuestion = () => {
    const currentState = stateRef.current;
    const totalQuestions = currentState.gameData?.questions?.length || 1;
    const nextIndex = currentState.currentQIndex + 1;

    if (nextIndex < totalQuestions) {
        console.log("[GAME] Auto-Advancing to Q", nextIndex + 1);
        setCurrentQIndex(nextIndex);
        setConsoleOutput("Ready..."); 
        
        const resetTime = currentState.gameData.mode === 'duel' ? 900 : 15;
        setTimeLeft(resetTime);
      } else {
        console.log("[GAME] Finished. Waiting for opponent.");
    
        if (socketRef.current && currentState.gameData) {
          socketRef.current.send(JSON.stringify({
            type: "FINISH_GAME",
            game_id: currentState.gameData.game_id,
            opponent: currentState.gameData.opponent,
          }));
        }
    
        setGameState("WAITING");
      }
  };


  // --- TIMER LOGIC ---
  useEffect(() => {
    if (gameState === "GAME" && gameData) {
      const timer = setInterval(() => {
        setTimeLeft((prev) => {
          if (prev <= 1) {
            if (gameData.mode === 'blitz') {
                handleQuizAnswer(null); 
                return 15; 
            }
            if (gameData.mode === 'duel') {
                handleNextQuestion();
                return 900; 
            }
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
      return () => clearInterval(timer);
    }
  }, [gameState, currentQIndex, gameData]);


  const handleLogin = (username) => {
    setUser(username);
    setGameState("LOBBY");
  };

  // --- WEBSOCKET CONNECTION ---
  const handleJoinQueue = (mode) => {
    if (socketRef.current) return;

    console.log("[WS] Connecting...");
    // For local development: ws://127.0.0.1:8000
    // For production: wss://codeclash-70rt.onrender.com
    const ws = new WebSocket(`wss://codeclash-70rt.onrender.com/ws/matchmaking/${user}?mode=${mode}`);
    socketRef.current = ws; 

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      console.log("[WS] Received:", data.type); 

      const currentState = stateRef.current; 

      // 1. GAME START
      if (data.type === "GAME_START") {
        console.log("[GAME] Start!");
        setGameData(data);      
        setGameState("GAME"); 
        setScore(0);
        setOpponentScore(0);
        setStreak(0);
        
        const startTimer = data.config?.timer || 15;
        setTimeLeft(startTimer);

        setCurrentQIndex(0);
        setIsRoundLocked(false); 
      }

      // 2. ROUND OVER (Blitz)
      if (data.type === "ROUND_OVER") {
        const winner = data.winner;
        const myUser = currentState.user; 
        
        if (winner === myUser) {
            setScore(prev => prev + 10); 
            setStreak(prev => prev + 1);
        } else if (winner === null) {
            setStreak(0);
        } else {
            setStreak(0);
            setOpponentScore(prev => prev + 10);
        }
        setIsRoundLocked(false); 
        
        if (currentState.gameData.mode === 'blitz') {
            const nextIndex = data.next_q_index;
            if (nextIndex < (currentState.gameData.questions.length || 10)) {
                setCurrentQIndex(nextIndex); 
                setTimeLeft(15); 
            } else {
              if (socketRef.current && currentState.gameData) {
                socketRef.current.send(JSON.stringify({
                  type: "FINISH_GAME",
                  game_id: currentState.gameData.game_id,
                  opponent: currentState.gameData.opponent,
                }));
              }
              setGameState("WAITING");
            }
        }
      }

      // 3. OPPONENT UPDATE (Duel Mode Real-time Scores)
      if (data.type === "OPPONENT_UPDATE") {
         // Assuming backend sends { type: "OPPONENT_UPDATE", score: 10 }
         if (data.score !== undefined) {
             setOpponentScore(data.score);
         }
      }

      // 4. MATCH OVER (Global Sync)
      if (data.type === "MATCH_OVER") {
         console.log("[GAME] Match Over Signal Received");
         // Optional: Update final scores if payload has them
         if (data.final_scores) {
             // Logic to sync final scores ensures accuracy
         }
         setGameState("SCOREBOARD");
      }

      // 5. DUEL RESULT
      if (data.type === "CODE_RESULT") {
         setConsoleOutput(data.feedback);

         // --- NEW: UPDATE LOCAL SCORE ---
         // Assuming backend sends { type: "CODE_RESULT", points: 5, ... }
         if (data.points) {
             setScore(prev => prev + data.points);
         }

         if (lastActionRef.current === 'submit') {
             setTimeout(() => {
                 handleNextQuestion();
             }, 2000);
         }
      }
    };

    ws.onclose = () => {
        console.log("[WS] Disconnected");
        socketRef.current = null;
    };
  };

  const handleQuizAnswer = (ans) => {
    const { isRoundLocked, gameData, currentQIndex } = stateRef.current;
    if (isRoundLocked) return;
    if (!gameData || !gameData.questions) return;
    setIsRoundLocked(true);

    const currentQuestion = gameData.questions[currentQIndex];

    if (socketRef.current) {
        socketRef.current.send(JSON.stringify({
            type: "SUBMIT_ANSWER",
            game_id: gameData.game_id,
            q_id: currentQuestion.id,
            answer: ans,
            q_index: currentQIndex, 
            time_left: timeLeft,
            opponent: gameData.opponent
        }));
    }
  };

  return (
    <div className="container">
      <h2>&gt; CODECLASH</h2>

      {gameState === "AUTH" && <Auth onLogin={handleLogin} />}
      
      {gameState === "LOBBY" && (
        <Lobby 
          username={user} 
          onJoin={handleJoinQueue} 
          onCancel={() => {
              socketRef.current?.close();
              socketRef.current = null;
          }}
        />
      )}

      {/* WAITING ROOM SCREEN */}
      {gameState === "WAITING" && (
        <div className="box" style={{padding: '50px', textAlign: 'center'}}>
            <h1 style={{color: '#ff0', animation: 'pulse 1s infinite'}}>WAITING FOR OPPONENT...</h1>
            <p>You have finished your questions.</p>
            <p>Score: {score}</p>
            <div style={{marginTop: '20px', fontSize: '12px', color: '#888'}}>
                Do not refresh. The scoreboard will appear when the match ends.
            </div>
        </div>
      )}

      {gameState === "GAME" && (
        <div className="game-container">
            {/* HUD */}
            <div className="box" style={{display:'flex', justifyContent:'space-between', marginBottom: '10px', alignItems:'center'}}>
                <div style={{textAlign:'left'}}>
                    <div style={{fontWeight:'bold', fontSize:'20px'}}>{user}</div>
                    <div style={{color:'#0f0', fontSize:'14px'}}>
                        SCORE: {score} {streak > 1 && <span style={{color:'#ff0'}}>🔥 {streak}x</span>}
                    </div>
                </div>

                {gameData.mode !== 'duel' && (
                    <div style={{textAlign:'center'}}>
                        <div style={{fontSize:'10px', color:'#888'}}>TIMER</div>
                        <div style={{fontSize:'32px', fontWeight:'bold', color: timeLeft < 5 ? '#f55' : '#fff'}}>
                            {timeLeft}s
                        </div>
                    </div>
                )}
                {gameData.mode === 'duel' && (
                     <div style={{textAlign:'center', color: '#888', fontSize: '12px', letterSpacing: '2px'}}>
                        DUEL ARENA
                     </div>
                )}

                <div style={{textAlign:'right'}}>
                    <div style={{fontWeight:'bold', fontSize:'20px', color:'#f55'}}>{gameData.opponent}</div>
                    <div style={{fontSize:'12px', color:'#888'}}>
                       {gameData.mode === 'blitz' ? `Q: ${currentQIndex + 1}/${gameData.questions.length}` : "VS"}
                    </div>
                    {/* OPTIONAL: Show Opponent Score if available */}
                    <div style={{fontSize:'14px', color:'#f55'}}>SCORE: {opponentScore}</div>
                </div>
            </div>

            {/* BLITZ ARENA */}
            {gameData.mode === 'blitz' && (
                <QuizArena 
                    key={currentQIndex} 
                    question={gameData.questions[currentQIndex]} 
                    isLocked={isRoundLocked} 
                    onAnswer={handleQuizAnswer} 
                />
            )}

            {/* DUEL ARENA */}
            {gameData.mode === 'duel' && (
                <DuelArena 
                    question={gameData.questions[currentQIndex]} 
                    consoleLogs={consoleOutput}
                    timeLeft={timeLeft}
                    onAction={(action, code, language) => {
                        lastActionRef.current = action;
                        if (socketRef.current) {
                            socketRef.current.send(JSON.stringify({
                                type: "SUBMIT_CODE",
                                game_id: gameData.game_id,
                                code: code,
                                action: action, 
                                q_id: gameData.questions[currentQIndex].id,
                                language: language,
                                opponent: gameData.opponent
                            }));
                        }
                    }}
                />
            )}
        </div>
      )}

      {gameState === "SCOREBOARD" && (
        <Scoreboard 
            user={user}
            score={score}
            opponent={gameData.opponent}
            opponentScore={opponentScore}
            onExit={() => {
                setGameState("LOBBY"); 
                setScore(0); 
                setOpponentScore(0);
                setStreak(0);
            }}
        />
      )}
    </div>
  )
}

export default App