// src/components/Auth.jsx
import { useState } from 'react';

// We pass a function 'onLogin' from the parent so this component can say "I'm done!"
export default function Auth({ onLogin }) {
  const [isRegister, setIsRegister] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState("");

  const handleAuth = async () => {
    const endpoint = isRegister ? '/register' : '/login';
    const body = isRegister 
      ? { username, password, email } 
      : { username, password };

    // For local development: http://127.0.0.1:8000      
    // For production: https://codeclash-70rt.onrender.com
    try {
      const res = await fetch(`https://codeclash-70rt.onrender.com${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });

      if (res.ok) {
        if (isRegister) {
          setMsg("Registration Successful! Please Login.");
          setIsRegister(false); // Switch back to login mode
        } else {
          // Call the parent function to tell App.jsx we are in!
          onLogin(username);
        }
      } else {
        setMsg("Access Denied: Check credentials.");
      }
    } catch (err) {
      setMsg("Connection Error: Is backend running?");
    }
  };

  return (
    <div className="box">
      <h3>{isRegister ? "__REGISTER__" : "__IDENTIFY__"}</h3>
      
      <input 
        placeholder="Username" 
        value={username}
        onChange={(e) => setUsername(e.target.value)}
      />
      
      <input 
        type="password"
        placeholder="Password" 
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />

      {isRegister && (
        <input 
          placeholder="Email" 
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      )}

      <br />
      <button onClick={handleAuth}>
        {isRegister ? "CREATE ACCOUNT" : "LOGIN"}
      </button>

      <p className="text-link" onClick={() => setIsRegister(!isRegister)}>
        {isRegister ? "Already have an account? Login." : "Need access? Register here."}
      </p>

      {msg && <p className="error-msg">{msg}</p>}
    </div>
  );
}