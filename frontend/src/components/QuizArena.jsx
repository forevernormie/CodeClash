// src/components/QuizArena.jsx
export default function QuizArena({ question, onAnswer, isLocked }) {
    if (!question) return <div>Loading Question...</div>;
  
    return (
      <div className="box" style={{textAlign: 'center'}}>
        {/* 1. The Question Text */}
        <h3 style={{minHeight: '60px', display:'flex', alignItems:'center', justifyContent:'center'}}>
          {question.title} 
        </h3>
  
        {/* 2. The Options Grid */}
        <div style={{
            display: 'grid', 
            gridTemplateColumns: '1fr 1fr', 
            gap: '15px', 
            marginTop: '20px'
        }}>
          {['A', 'B', 'C', 'D'].map((opt) => (
              <button 
                  key={opt}
                  className="quiz-btn" // We will style this in a second
                  disabled={isLocked}  // Disable if already clicked
                  onClick={() => onAnswer(opt)}
                  style={{
                      padding: '20px', 
                      fontSize: '18px',
                      backgroundColor: isLocked ? '#222' : '#111',
                      border: '1px solid #444',
                      color: '#ddd',
                      cursor: isLocked ? 'not-allowed' : 'pointer'
                  }}
                  // Add a hover effect via inline logic or CSS
                  onMouseOver={(e) => !isLocked && (e.target.style.borderColor = '#0f0')}
                  onMouseOut={(e) => !isLocked && (e.target.style.borderColor = '#444')}
              >
                  {/* Dynamically get option_a, option_b, etc. */}
                  {question[`option_${opt.toLowerCase()}`]}
              </button>
          ))}
        </div>
      </div>
    );
  }