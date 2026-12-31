export const dynamic = "force-dynamic";

export default function LoginPage() {
  const api = process.env.RANI_API_PUBLIC_URL?.replace(/\/$/, "");
  const configured = Boolean(api);
  return (
    <main className="login-shell">
      <section className="login-card">
        <div className="login-mark">R</div>
        <div className="login-eyebrow">YOUR QUEEN · YOUR WORKSPACE</div>
        <h1>Welcome back.</h1>
        <p>One intelligent workspace for your conversations, connections and work.</p>
        {configured ? <a className="login-button" href={`${api}/v1/auth/oidc/start`}>Continue securely</a> : <div className="login-warning">Sign-in is not configured yet. Add RANI_API_PUBLIC_URL and configure an OIDC provider to enable secure sign-in.</div>}
        <small>Your account is protected by your identity provider and a private RANI session.</small>
      </section>
    </main>
  );
}
