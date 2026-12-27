import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { BrandMark, Icon } from '../components/Icon'
import { ThemeToggle } from '../components/ThemeToggle'

export function LoginPage() {
  const { isLoggedIn, login, signup } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (isLoggedIn) return <Navigate to="/" replace />

  async function onSubmit(e: FormEvent) {
    e.preventDefault() // stop the browser's default full-page form submit
    setError(null)
    if (mode === 'signup' && password !== confirm) return setError('The two passwords don’t match.')
    setSubmitting(true)
    try {
      if (mode === 'login') await login(email, password)
      else await signup(email, name, password)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setSubmitting(false)
    }
  }

  const isSignup = mode === 'signup'
  return (
    <div className="auth-page">
      <ThemeToggle floating />
      <section className="auth-hero">
        <div className="brand"><BrandMark /> <span>Study<em>planner</em></span></div>
        <h1>Walk into every exam <em>prepared.</em></h1>
        <ul className="auth-points">
          <li><Icon name="check" /> Drop in your syllabus and the planner reads it for you.</li>
          <li><Icon name="check" /> A timetable built around your lectures and your free hours.</li>
          <li><Icon name="check" /> Crash mode: only the topics that matter, when time is short.</li>
        </ul>
      </section>
      <main className="auth-panel">
      <form className="card stack auth-card" onSubmit={onSubmit}>
        <div>
          <h2>{isSignup ? 'Create your account' : 'Welcome back'}</h2>
          <p className="muted">{isSignup ? 'It takes a minute.' : 'Log in to see today’s plan.'}</p>
        </div>

        <div className="tabs" role="tablist">
          <button type="button" role="tab" aria-selected={!isSignup} className={!isSignup ? 'tab active' : 'tab'} onClick={() => { setMode('login'); setConfirm(''); setError(null) }}>
            Log in
          </button>
          <button type="button" role="tab" aria-selected={isSignup} className={isSignup ? 'tab active' : 'tab'} onClick={() => { setMode('signup'); setError(null) }}>
            Sign up
          </button>
        </div>

        <label className="field">
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </label>
        {isSignup && (
          <label className="field">
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} autoComplete="name" />
          </label>
        )}
        <label className="field">
          Password
          <span className="password-wrap">
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => { setPassword(e.target.value); setError(null) }}
              required
              minLength={isSignup ? 8 : undefined}
              autoComplete={isSignup ? 'new-password' : 'current-password'}
            />
            <button
              type="button" className="password-toggle" aria-pressed={showPassword}
              aria-label={showPassword ? 'Hide password' : 'Show password'} title={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((v) => !v)}
            >
              <Icon name={showPassword ? 'eye-off' : 'eye'} />
            </button>
          </span>
          {isSignup && <small className="muted">At least 8 characters</small>}
        </label>
        {isSignup && (
          <label className="field">
            Confirm password
            <span className="password-wrap">
              <input
                type={showPassword ? 'text' : 'password'}
                value={confirm}
                onChange={(e) => { setConfirm(e.target.value); setError(null) }}
                required
                autoComplete="new-password"
                aria-invalid={confirm !== '' && confirm !== password}
              />
            </span>
            {confirm !== '' && confirm !== password && <small className="field-error">Doesn’t match yet.</small>}
          </label>
        )}

        {error && <div className="alert" role="alert">{error}</div>}

        <button className="btn btn-primary" disabled={submitting}>
          {submitting ? 'Please wait…' : isSignup ? 'Create account' : 'Log in'}
        </button>
      </form>
      </main>
    </div>
  )
}
