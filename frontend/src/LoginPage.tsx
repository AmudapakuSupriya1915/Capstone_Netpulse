import { useState, type FormEvent } from 'react'
import { Activity, Eye, EyeOff } from 'lucide-react'
import { useAuth } from './AuthContext'
import './auth.css'

export default function LoginPage() {
  const { login, register } = useAuth()
  const [isRegistering, setIsRegistering] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return
    setLoading(true)
    setError('')
    setNotice('')
    try {
      if (isRegistering) {
        await register(username, password)
        setPassword('')
        setIsRegistering(false)
        setNotice('Account created. Sign in to continue.')
        setLoading(false)
      } else {
        await login(username, password)
      }
    } catch {
      setError(isRegistering ? 'Unable to create your account.' : 'Unable to sign in with those credentials.')
      setLoading(false)
    }
  }

  if (import.meta.env.MODE !== 'fastapi') {
    return (
      <main className="login-shell django-login-shell">
        <section className="login-brand-panel" aria-label="NetPulse">
          <div className="login-brand">
            <span className="login-brand-mark"><Activity size={21} strokeWidth={2.2} /></span>
            <span>NETPULSE</span>
          </div>
          <div className="login-signal" aria-hidden="true"><span /><span /><span /><span /><i /></div>
          <div className="login-panel-caption">NETWORK OPERATIONS / SECURE ACCESS</div>
        </section>
        <section className="login-form-panel">
          <div className="login-form">
            <div className="login-kicker">ACCOUNT ACCESS</div>
            <h1>Continue to sign in</h1>
            <p>Use your NetPulse account to continue.</p>
            <a className="login-submit" href="/accounts/login/?next=/">Continue</a>
          </div>
        </section>
      </main>
    )
  }

  return (
    <main className="login-shell">
      <section className="login-brand-panel" aria-label="NetPulse">
        <div className="login-brand">
          <span className="login-brand-mark"><Activity size={21} strokeWidth={2.2} /></span>
          <span>NETPULSE</span>
        </div>
        <div className="login-signal" aria-hidden="true"><span /><span /><span /><span /><i /></div>
        <div className="login-panel-caption">NETWORK OPERATIONS / SECURE ACCESS</div>
      </section>
      <section className="login-form-panel">
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="login-kicker">ACCOUNT ACCESS</div>
          <h1>{isRegistering ? 'Create your account' : 'Sign in to NetPulse'}</h1>
          <p>{isRegistering ? 'New accounts start with Viewer access.' : 'Use your assigned account to continue.'}</p>
          <label htmlFor="login-username">Username</label>
          <input
            id="login-username"
            name="username"
            autoComplete="username"
            required
            maxLength={64}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
          <label htmlFor="login-password">Password</label>
          <div className="login-password-field">
            <input
              id="login-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete={isRegistering ? 'new-password' : 'current-password'}
              required
              minLength={isRegistering ? 8 : 1}
              maxLength={256}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button
              className="password-visibility"
              type="button"
              onClick={() => setShowPassword((visible) => !visible)}
              title={showPassword ? 'Hide password' : 'Show password'}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
          {notice && <div className="login-notice" role="status">{notice}</div>}
          {error && <div className="login-error" role="alert" aria-live="polite">{error}</div>}
          <button className="login-submit" type="submit" disabled={loading || !username || !password}>
            {loading ? (isRegistering ? 'Creating account…' : 'Signing in…') : (isRegistering ? 'Create account' : 'Sign in')}
          </button>
          <div className="login-form-footer">
            {isRegistering ? 'Already have an account? ' : 'New to NetPulse? '}
            <button
              className="login-mode-switch"
              type="button"
              onClick={() => {
                setIsRegistering((value) => !value)
                setError('')
                setNotice('')
              }}
            >
              {isRegistering ? 'Sign in' : 'Create an account'}
            </button>
          </div>
        </form>
      </section>
    </main>
  )
}