import { useState, type FormEvent } from 'react'
import './LoginPage.css'

type LoginPageProps = {
  onLogin: (username: string, password: string) => Promise<void>
}

export function LoginPage({ onLogin }: LoginPageProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await onLogin(username.trim(), password)
      setPassword('')
    } catch (loginError) {
      setError(loginError instanceof Error ? loginError.message : 'Sign-in failed. Check your credentials and try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-aside" aria-label="NetPulse network monitoring">
        <a className="login-brand" href="/" aria-label="NetPulse home">
          <span className="login-brand-mark">N</span><span>NetPulse</span>
        </a>
        <div className="login-aside-content">
          <p className="login-eyebrow">NETWORK OPERATIONS</p>
          <h1>Clarity across your connected fleet.</h1>
          <p>Monitor device health, investigate alerts, and keep infrastructure in view.</p>
          <div className="network-lines" aria-hidden="true"><span /><span /><span /><span /><span /></div>
        </div>
        <span className="login-aside-footer">SECURE OPERATIONS CONSOLE</span>
      </section>

      <section className="login-main" aria-labelledby="login-title">
        <div className="login-form-wrap">
          <p className="login-eyebrow login-mobile-eyebrow">NETPULSE ACCESS</p>
          <h2 id="login-title">Welcome back</h2>
          <p className="login-intro">Sign in with your operations account.</p>
          <form onSubmit={submit} className="login-form">
            <label htmlFor="login-username">Username</label>
            <input
              id="login-username"
              name="username"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              required
              maxLength={100}
              autoFocus
            />
            <label htmlFor="login-password">Password</label>
            <div className="password-field">
              <input
                id="login-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
              <button
                className="password-toggle"
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button className="login-submit" type="submit" disabled={submitting}>
              {submitting ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
          <p className="login-footnote">Access is managed by your NetPulse administrator.</p>
        </div>
      </section>
    </main>
  )
}
