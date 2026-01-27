import { useState, useRef, useEffect } from 'react';
import Editor from "@monaco-editor/react"; // <--- IMPORT MONACO

// --- CUSTOM CF-STYLE BOILERPLATES ---
const BOILERPLATES = {
    python: `import sys\n\ndef solve():\n    input_data = sys.stdin.read().split()\n    if not input_data: return\n    iterator = iter(input_data)\n    try:\n        # n = int(next(iterator))\n        pass\n    except StopIteration: \n        pass\n\nif __name__ == "__main__":\n    solve()`,
    
    cpp: `#include <iostream>\n#include <vector>\nusing namespace std;\n\nvoid solve() {\n    // int n;\n    // cin >> n;\n}\n\nint main() {\n    ios_base::sync_with_stdio(false);\n    cin.tie(NULL);\n    solve();\n    return 0;\n}`,
    
    java: `import java.util.*;\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n    }\n}`,
    
    javascript: `const fs = require('fs');\nconst stdin = fs.readFileSync(0, 'utf-8');\n\nfunction solve() {\n    const tokens = stdin.trim().split(/\\s+/);\n}\nsolve();`
};

export default function DuelArena({ question, onAction, consoleLogs, timeLeft }) {
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState(BOILERPLATES.python);
  
  // Resizing State
  const [leftWidth, setLeftWidth] = useState(40); 
  const [isDragging, setIsDragging] = useState(false);
  const containerRef = useRef(null);

  // --- RESIZING LOGIC ---
  const handleMouseDown = (e) => {
    setIsDragging(true);
    e.preventDefault(); 
  };

  useEffect(() => {
    const handleMouseMove = (e) => {
      if (!isDragging || !containerRef.current) return;
      const containerRect = containerRef.current.getBoundingClientRect();
      const newWidth = ((e.clientX - containerRect.left) / containerRect.width) * 100;
      if (newWidth > 20 && newWidth < 80) setLeftWidth(newWidth);
    };
    const handleMouseUp = () => setIsDragging(false);
    if (isDragging) {
      document.addEventListener('mousemove', handleMouseMove);
      document.addEventListener('mouseup', handleMouseUp);
    }
    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging]);

  const handleLanguageChange = (newLang) => {
    setLanguage(newLang);
    setCode(BOILERPLATES[newLang]); 
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs < 10 ? '0' : ''}${secs}`;
  };

  const cleanText = (text) => {
    if (!text) return "";
    return text.replace(/\\r/g, '').replace(/\\n/g, '\n');
  };

  const formatTitle = (slug) => {
    if (!slug) return "Problem";
    return slug.split('-')
               .map(word => word.charAt(0).toUpperCase() + word.slice(1))
               .join(' ');
  };

  return (
    <div 
        ref={containerRef}
        className="game-container" 
        style={{
            display: 'flex', 
            height: '85vh',       
            width: '95vw',
            maxWidth: '100%',
            overflow: 'hidden',
            border: '1px solid #333',
            background: '#111'
        }}
    >
      
      {/* --- LEFT PANEL: PROBLEM --- */}
      <div style={{width: `${leftWidth}%`, display: 'flex', flexDirection: 'column', borderRight: '1px solid #444'}}>
        <div className="box" style={{flex: 1, textAlign: 'left', overflowY: 'auto', borderRadius: 0, border: 'none', padding: '20px'}}>
            
            {/* Header with Timer */}
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', borderBottom: '1px solid #333', paddingBottom: '10px'}}>
                <div style={{maxWidth: '70%'}}>
                    <h3 style={{color: '#fff', margin: 0, fontSize: '18px', lineHeight: '1.4'}}>
                        {formatTitle(question.title)}
                    </h3>
                    <span style={{
                        background: question.difficulty === 'Hard' ? '#f55' : '#5f5',
                        color: '#000', padding: '2px 6px', fontSize: '10px', fontWeight: 'bold', borderRadius: '2px', marginTop: '5px', display: 'inline-block'
                    }}>
                        {question.difficulty}
                    </span>
                </div>
                <div style={{textAlign: 'right'}}>
                    <div style={{fontSize: '10px', color: '#888'}}>TIME REMAINING</div>
                    <div style={{fontSize: '24px', fontWeight: 'bold', color: timeLeft < 60 ? '#f55' : '#fff', fontFamily: 'monospace'}}>
                        {formatTime(timeLeft)}
                    </div>
                </div>
            </div>
            
            <p style={{lineHeight: '1.6', color: '#ccc', fontSize: '15px', whiteSpace: 'pre-wrap'}}>
                {cleanText(question.problem_statement)}
            </p>

            {/* Formatted Test Cases */}
            <div style={{marginTop: '30px'}}>
                <h4 style={{color: '#888', fontSize: '12px', textTransform: 'uppercase', marginBottom: '10px'}}>Example Test Cases</h4>
                <div style={{background: '#1a1a1a', borderRadius: '4px', border: '1px solid #333', overflow: 'hidden'}}>
                    <div style={{display: 'flex', borderBottom: '1px solid #333'}}>
                        <div style={{flex: 1, padding: '8px', fontSize: '12px', color: '#888', background: '#222', borderRight: '1px solid #333'}}>INPUT</div>
                        <div style={{flex: 1, padding: '8px', fontSize: '12px', color: '#888', background: '#222'}}>OUTPUT</div>
                    </div>
                    <div style={{display: 'flex'}}>
                        <div style={{flex: 1, padding: '10px', fontFamily: 'monospace', fontSize: '13px', color: '#ddd', borderRight: '1px solid #333', whiteSpace: 'pre'}}>
                            5<br/>
                            1 2 3 4 5
                        </div>
                        <div style={{flex: 1, padding: '10px', fontFamily: 'monospace', fontSize: '13px', color: '#ddd', whiteSpace: 'pre'}}>
                            15
                        </div>
                    </div>
                </div>
            </div>
        </div>
      </div>

      {/* --- RESIZER HANDLE --- */}
      <div 
        onMouseDown={handleMouseDown}
        style={{
            width: '8px',
            background: isDragging ? '#0f0' : '#222',
            cursor: 'col-resize',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 10,
            borderLeft: '1px solid #000',
            borderRight: '1px solid #000'
        }}
      >
      </div>

      {/* --- RIGHT PANEL: EDITOR --- */}
      <div style={{flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0, background: '#1e1e1e', overflowX: 'hidden'}}>
        
        {/* Top Bar */}
        <div style={{
            height: '40px', 
            background: '#252526', 
            borderBottom: '1px solid #333', 
            display: 'flex', 
            alignItems: 'center', 
            justifyContent: 'flex-end',
            padding: '0 10px'
        }}>
            <select 
                value={language}
                onChange={(e) => handleLanguageChange(e.target.value)}
                style={{
                    background: '#333', 
                    color: '#fff', 
                    border: '1px solid #444',
                    padding: '4px 8px',
                    borderRadius: '2px',
                    cursor: 'pointer',
                    outline: 'none',
                    fontSize: '12px'
                }}
            >
                <option value="python">Python 3</option>
                <option value="cpp">C++ 17</option>
                <option value="java">Java 17</option>
                <option value="javascript">Node.js</option>
            </select>
        </div>

        {/* --- MONACO EDITOR REPLACEMENT --- */}
        <div style={{flex: 1, overflow: 'hidden'}}>
            <Editor
                height="100%"
                language={language} // maps 'python', 'cpp', 'java' directly
                theme="vs-dark"
                value={code}
                onChange={(value) => setCode(value || "")}
                loading={<div style={{padding: '20px', color: '#888'}}>Loading Editor...</div>}
                options={{
                    minimap: { enabled: false }, // Saves space
                    fontSize: 14,
                    lineNumbers: 'on',
                    scrollBeyondLastLine: false,
                    automaticLayout: true, // Crucial for resizing
                    contextmenu: true,
                    fontFamily: 'Consolas, "Courier New", monospace',
                }}
            />
        </div>

        {/* Bottom Actions Bar */}
        <div style={{
            padding: '10px', 
            background: '#252526', 
            borderTop: '1px solid #333',
            display: 'flex',
            gap: '10px',
            justifyContent: 'flex-end'
        }}>
            <button 
                onClick={() => onAction('run', code, language)}
                style={{
                    background: '#333', 
                    color: '#fff', 
                    border: '1px solid #555', 
                    padding: '8px 20px', 
                    cursor: 'pointer',
                    fontSize: '12px',
                    fontWeight: 'bold',
                    borderRadius: '2px'
                }}
            >
                RUN
            </button>
            <button 
                onClick={() => onAction('submit', code, language)}
                style={{
                    background: '#090', 
                    color: '#fff', 
                    border: 'none', 
                    padding: '8px 20px', 
                    cursor: 'pointer',
                    fontSize: '12px',
                    fontWeight: 'bold',
                    borderRadius: '2px'
                }}
            >
                SUBMIT
            </button>
        </div>

        {/* Terminal / Console */}
        <div style={{
            height: '180px',
            background: '#111', 
            borderTop: '1px solid #333', 
            display: 'flex', 
            flexDirection: 'column'
        }}>
            <div style={{
                padding: '5px 15px', 
                background: '#1a1a1a', 
                fontSize: '11px', 
                color: '#888', 
                borderBottom: '1px solid #333', 
                textTransform: 'uppercase', 
                letterSpacing: '1px',
                textAlign: 'left'
            }}>
                Output
            </div>
            <div style={{
                flex: 1, 
                padding: '15px', 
                fontFamily: 'monospace', 
                fontSize: '13px', 
                color: '#ccc', 
                overflowY: 'auto',
                whiteSpace: 'pre-wrap',
                textAlign: 'left'
            }}>
                {consoleLogs || "Result of your code execution will appear here..."}
            </div>
        </div>
      </div>
    </div>
  );
}