"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";

function VerifyEmailContent() {
 const params = useSearchParams();
 const [status,setStatus] = useState("Verifying your email…");
 const [failed,setFailed] = useState(false);
 useEffect(()=>{ const token=params.get("token"); if(!token){setStatus("This verification link is incomplete.");setFailed(true);return;} fetch("/api/rani/auth/verify-email",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({token})}).then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||d.error||"Verification failed");setStatus(d.message||"Email verified. You can sign in.");}).catch(e=>{setStatus(e instanceof Error?e.message:"Verification failed");setFailed(true);});},[params]);
 return <main className="login-shell"><section className="login-card"><div className="login-mark">R</div><div className="login-eyebrow">RANI ACCOUNT SECURITY</div><h1>{failed?"Verification issue":"Email verification"}</h1><p role="status">{status}</p><a className="login-button" href="/login">Continue to sign in</a></section></main>;
}
export default function VerifyEmailPage() {
 return <Suspense fallback={<main className="login-shell"><section className="login-card"><p>Loading verification…</p></section></main>}><VerifyEmailContent /></Suspense>;
}
