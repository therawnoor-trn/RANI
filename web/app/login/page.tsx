"use client";
import { FormEvent, useEffect, useState } from "react";
export default function LoginPage() {
  useEffect(() => {
    let cancelled = false;
    // Wake a scale-to-zero database while the person is reading the sign-in form.
    fetch("/api/rani/auth/session", { cache: "no-store" })
      .then((response) => { if (!cancelled && response.ok) window.location.replace("/"); })
      .catch(() => { /* Sign-in remains available if the warm-up request fails. */ });
    return () => { cancelled = true; };
  }, []);
  const [mode, setMode] = useState<"login" | "register" | "reset">("login");
  const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [name, setName] = useState("");
  const [busy, setBusy] = useState(false); const [message, setMessage] = useState(""); const [error, setError] = useState("");
  async function resendVerification() {
    setBusy(true); setError(""); setMessage("");
    try {
      const response = await fetch("/api/rani/auth/verification/request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not request verification email");
      setMessage(data.message || "If the account needs verification, a new email will be sent.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not request verification email");
    } finally { setBusy(false); }
  }
  async function submit(event: FormEvent) { event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try { const endpoint = mode === "login" ? "/api/rani/auth/login" : mode === "register" ? "/api/rani/auth/register" : "/api/rani/auth/password-reset/request";
      const payload = mode === "register" ? { email, password, display_name: name } : mode === "login" ? { email, password } : { email };
      const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }); const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Request failed");
      if (mode === "login") { window.location.assign("/"); return; }
      if (mode === "register") {
        setMode("login");
        setPassword("");
        setMessage(data.message || "Account created successfully. Sign in to continue.");
        return;
      }
      setMessage(data.message || "Request received.");
    } catch (err) { setError(err instanceof Error ? err.message : "Something went wrong"); } finally { setBusy(false); }
  }
  const googleUrl = process.env.NEXT_PUBLIC_RANI_OIDC_ENABLED === "true" ? "/api/rani/auth/oidc/start" : null;
  return <main className="login-shell"><section className="login-card"><div className="login-mark">R</div><div className="login-eyebrow">YOUR QUEEN · YOUR WORKSPACE</div><h1>{mode === "login" ? "Welcome back." : mode === "register" ? "Create your RANI account." : "Reset your password."}</h1><p>Your RANI identity, with secure access to your workspace.</p>
    <form onSubmit={submit} className="native-auth-form">{mode === "register" && <label>Name<input autoComplete="name" value={name} onChange={e=>setName(e.target.value)} maxLength={160}/></label>}<label>Email<input type="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)} maxLength={320}/></label>{mode !== "reset" && <label>Password<input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required value={password} onChange={e=>setPassword(e.target.value)} minLength={mode === "register" ? 12 : 1} maxLength={1024}/>{mode === "register" && <small>Use at least 12 characters.</small>}</label>}<button className="login-button" type="submit" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : mode === "register" ? "Create account" : "Send reset instructions"}</button></form>
    {error && <p role="alert" className="auth-error">{error}</p>}{message && <p role="status" className="auth-message">{message}</p>}<div className="auth-links">{mode !== "login" ? <button onClick={()=>{setMode("login");setError("");setMessage("")}}>Back to sign in</button> : <><button onClick={()=>setMode("register")}>Create account</button><button onClick={()=>setMode("reset")}>Forgot password?</button></>}</div>
    {googleUrl && <><div className="auth-divider">OR</div><a className="login-button secondary-login" href={googleUrl}>Continue with Google</a></>}<small>Google sign-in appears when RANI's identity provider is configured.</small></section></main>;
}
