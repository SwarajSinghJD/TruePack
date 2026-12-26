import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { api, ApiError, errorMessage } from './api'
import type { Profile } from './api'

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel">
      <h1>{title}</h1>
      {children}
    </section>
  )
}

function Home({ profile }: { profile: Profile | null }) {
  const [health, setHealth] = useState('Checking the API…')

  useEffect(() => {
    const controller = new AbortController()
    api.health(controller.signal).then(
      () => setHealth('API and database connected'),
      () => {
        if (!controller.signal.aborted) setHealth('API or database unavailable')
      },
    )
    return () => controller.abort()
  }, [])

  return (
    <Panel title="Welcome to PetStop">
      <p className="intro">PetStop is building a place to discover and connect with Pune’s pet community.</p>
      <div className="actions">
        {profile ? (
          <Link className="button" to="/profile">Open your profile</Link>
        ) : (
          <>
            <Link className="button" to="/register">Create an account</Link>
            <Link className="text-link" to="/login">Sign in</Link>
          </>
        )}
      </div>
      <p className="health" role="status">{health}</p>
    </Panel>
  )
}

function AccountForm({
  mode,
  onLogin,
}: {
  mode: 'login' | 'register' | 'reset'
  onLogin: (profile: Profile) => void
}) {
  const [feedback, setFeedback] = useState<{ text: string; error: boolean } | null>(null)
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const heading = { login: 'Sign in', register: 'Create your account', reset: 'Reset your password' }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const username = String(form.get('username') ?? '')
    const password = String(form.get('password') ?? '')
    const email = String(form.get('email') ?? '')
    setFeedback(null)
    setPending(true)

    try {
      if (mode === 'reset') {
        const result = await api.resetPassword(email)
        setFeedback({ text: result.detail, error: false })
      } else if (mode === 'register') {
        await api.register({ username, email, password })
        navigate('/login', { replace: true, state: { registered: true } })
      } else {
        onLogin(await api.login({ username, password }))
        navigate('/profile', { replace: true })
      }
    } catch (error) {
      setFeedback({ text: errorMessage(error), error: true })
    } finally {
      setPending(false)
    }
  }

  return (
    <Panel title={heading[mode]}>
      {mode === 'login' && location.state?.registered && (
        <p className="mb-4" role="status">Account created. Sign in to finish setting up your profile.</p>
      )}
      <form className="form" onSubmit={submit}>
        {mode !== 'reset' && (
          <label>
            Username
            <input name="username" required maxLength={150} autoComplete="username" />
          </label>
        )}
        {mode !== 'login' && (
          <label>
            Email address
            <input name="email" type="email" required maxLength={254} autoComplete="email" />
          </label>
        )}
        {mode !== 'reset' && (
          <label>
            Password
            <input
              name="password"
              type="password"
              required
              minLength={mode === 'register' ? 8 : undefined}
              maxLength={mode === 'register' ? 128 : undefined}
              autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
            />
          </label>
        )}
        {feedback && <p role={feedback.error ? 'alert' : 'status'}>{feedback.text}</p>}
        <button className="button" disabled={pending} type="submit">
          {pending ? 'Please wait…' : mode === 'reset' ? 'Send reset link' : heading[mode]}
        </button>
      </form>
      <div className="actions">
        {mode === 'login' ? (
          <>
            <Link className="text-link" to="/register">Create an account</Link>
            <Link className="text-link" to="/reset-password">Forgot password?</Link>
          </>
        ) : (
          <Link className="text-link" to="/login">Back to sign in</Link>
        )}
      </div>
    </Panel>
  )
}

function ProfileForm({
  profile,
  onUpdate,
  onLogout,
}: {
  profile: Profile
  onUpdate: (profile: Profile) => void
  onLogout: () => void
}) {
  const [feedback, setFeedback] = useState<{ text: string; error: boolean } | null>(null)
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setPending(true)
    setFeedback(null)
    try {
      onUpdate(await api.updateProfile({
        first_name: String(form.get('first_name') ?? ''),
        last_name: String(form.get('last_name') ?? ''),
        city: String(form.get('city') ?? ''),
      }))
      setFeedback({ text: 'Profile saved.', error: false })
    } catch (error) {
      if (error instanceof ApiError && error.status === 403) {
        try {
          await api.profile()
        } catch (profileError) {
          if (profileError instanceof ApiError && profileError.status === 403) {
            onLogout()
            navigate('/login', { replace: true })
            return
          }
        }
      }
      setFeedback({ text: errorMessage(error), error: true })
    } finally {
      setPending(false)
    }
  }

  async function signOut() {
    setPending(true)
    setFeedback(null)
    try {
      await api.logout()
      onLogout()
      navigate('/login', { replace: true })
    } catch (error) {
      setFeedback({ text: errorMessage(error), error: true })
    } finally {
      setPending(false)
    }
  }

  return (
    <Panel title="Your profile">
      <dl className="identity">
        <div><dt>Username</dt><dd>{profile.username}</dd></div>
        <div><dt>Email address</dt><dd>{profile.email}</dd></div>
      </dl>
      <form className="form" onSubmit={submit}>
        <label>
          First name
          <input name="first_name" autoComplete="given-name" maxLength={150} defaultValue={profile.first_name} />
        </label>
        <label>
          Last name
          <input name="last_name" autoComplete="family-name" maxLength={150} defaultValue={profile.last_name} />
        </label>
        <label>
          City
          <input name="city" autoComplete="address-level2" maxLength={100} defaultValue={profile.city} />
        </label>
        {feedback && <p role={feedback.error ? 'alert' : 'status'}>{feedback.text}</p>}
        <div className="actions">
          <button className="button" type="submit" disabled={pending}>Save profile</button>
          <button className="text-link" type="button" disabled={pending} onClick={signOut}>Sign out</button>
        </div>
      </form>
    </Panel>
  )
}

export function App() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [session, setSession] = useState<'loading' | 'ready' | 'error'>('loading')
  const markSignedIn = (user: Profile) => {
    setProfile(user)
    setSession('ready')
  }

  useEffect(() => {
    const controller = new AbortController()
    api.profile(controller.signal).then(
      (user) => {
        setProfile(user)
        setSession('ready')
      },
      (error: unknown) => {
        if (!controller.signal.aborted) {
          setSession(error instanceof ApiError && error.status === 403 ? 'ready' : 'error')
        }
      },
    )
    return () => controller.abort()
  }, [])

  return (
    <>
      <header className="site-header">
        <nav aria-label="Main navigation">
          <Link className="brand" to="/">PetStop</Link>
          {profile
            ? <Link className="text-link" to="/profile">Profile</Link>
            : <Link className="text-link" to="/login">Sign in</Link>}
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home profile={profile} />} />
          <Route
            path="/login"
            element={profile ? <Navigate to="/profile" replace /> : <AccountForm key="login" mode="login" onLogin={markSignedIn} />}
          />
          <Route
            path="/register"
            element={profile ? <Navigate to="/profile" replace /> : <AccountForm key="register" mode="register" onLogin={markSignedIn} />}
          />
          <Route path="/reset-password" element={<AccountForm key="reset" mode="reset" onLogin={markSignedIn} />} />
          <Route path="/profile" element={
            profile
              ? <ProfileForm key={profile.id} profile={profile} onUpdate={setProfile} onLogout={() => setProfile(null)} />
              : session === 'ready'
                ? <Navigate to="/login" replace />
                : <Panel title="Your profile"><p role="status">{session === 'loading' ? 'Loading your profile…' : 'Could not check your session. Reload the page to try again.'}</p></Panel>
          } />
          <Route path="*" element={<Panel title="Page not found"><Link className="text-link" to="/">Return home</Link></Panel>} />
        </Routes>
      </main>
    </>
  )
}
