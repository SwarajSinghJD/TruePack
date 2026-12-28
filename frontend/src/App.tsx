import { Component, lazy, Suspense, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { api, ApiError, errorMessage } from './api'
import type { Profile } from './api'
import { AdoptionPage, ComparePage, DiscoveryHome, ListingPage, ProviderPage, SearchPage } from './discovery/pages'
import { ComparisonState, Loading, useComparison, usePageTitle } from './discovery/shared'

const loadDashboard = () => import('./discovery/dashboard')
const loadTrust = () => import('./reputation/dashboard')
const BusinessDashboard = lazy(() => loadDashboard().then((page) => ({ default: page.BusinessDashboard })))
const BusinessListingPage = lazy(() => loadDashboard().then((page) => ({ default: page.BusinessListingPage })))
const BusinessProfilePage = lazy(() => loadDashboard().then((page) => ({ default: page.BusinessProfilePage })))
const ConsumerDashboard = lazy(() => loadDashboard().then((page) => ({ default: page.ConsumerDashboard })))
const InquiryDetailPage = lazy(() => loadDashboard().then((page) => ({ default: page.InquiryDetailPage })))
const InquiryListPage = lazy(() => loadDashboard().then((page) => ({ default: page.InquiryListPage })))
const NewBusiness = lazy(() => loadDashboard().then((page) => ({ default: page.NewBusiness })))
const SavedPage = lazy(() => loadDashboard().then((page) => ({ default: page.SavedPage })))
const AccountTrustPage = lazy(() => loadTrust().then((page) => ({ default: page.AccountTrustPage })))
const BusinessTrustPage = lazy(() => loadTrust().then((page) => ({ default: page.BusinessTrustPage })))
const VerifyEmailPage = lazy(() => loadTrust().then((page) => ({ default: page.VerifyEmailPage })))
const BusinessMetricsPage = lazy(() => import('./monetization/dashboard').then((page) => ({ default: page.BusinessMetricsPage })))

class RouteErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed
      ? <div role="alert" className="state-box">This page couldn’t load. <button className="text-link" onClick={() => window.location.reload()}>Reload page</button></div>
      : this.props.children
  }
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  usePageTitle(title)
  return (
    <section className="panel">
      <h1>{title}</h1>
      {children}
    </section>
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
        navigate('/login', { replace: true, state: { registered: true, next: location.state?.next } })
      } else {
        onLogin(await api.login({ username, password }))
        const next: unknown = location.state?.next
        navigate(typeof next === 'string' && next.startsWith('/') && !next.startsWith('//') ? next : '/profile', { replace: true })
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
            <Link className="text-link" to="/register" state={location.state}>Create an account</Link>
            <Link className="text-link" to="/reset-password" state={location.state}>Forgot password?</Link>
          </>
        ) : (
          <Link className="text-link" to="/login" state={location.state}>Back to sign in</Link>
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

function AccountRoute({ profile, session, children }: {
  profile: Profile | null; session: 'loading' | 'ready' | 'error'; children: ReactNode
}) {
  const location = useLocation()
  if (profile) return children
  if (session === 'loading') return <Loading>Checking your session…</Loading>
  if (session === 'error') return <Panel title="Session unavailable"><p>Reload the page to try again.</p></Panel>
  return <Navigate to="/login" replace state={{ next: location.pathname + location.search + location.hash }} />
}

function Application() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [session, setSession] = useState<'loading' | 'ready' | 'error'>('loading')
  const { ids } = useComparison()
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

  const account = (page: ReactNode) => <AccountRoute profile={profile} session={session}>{page}</AccountRoute>

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="site-header">
        <nav aria-label="Main navigation">
          <Link className="brand" to="/">True<span>Pack</span><i aria-hidden="true" /></Link>
          <div className="primary-links">
            <NavLink to="/search">Discover</NavLink>
            <NavLink to="/adoptions">Adopt</NavLink>
            <NavLink to="/compare">Compare{ids.length > 0 ? ` (${ids.length})` : ''}</NavLink>
          </div>
          <div className="account-links">
            <NavLink to="/business">For businesses</NavLink>
            {profile ? <NavLink className="secondary" to="/dashboard">Dashboard</NavLink>
              : <NavLink className="secondary" to="/login">Sign in</NavLink>}
          </div>
        </nav>
      </header>
      <main id="main" tabIndex={-1}>
        <RouteErrorBoundary><Suspense fallback={<Loading />}>
        <Routes>
          <Route path="/" element={<DiscoveryHome />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/categories/:category" element={<SearchPage />} />
          <Route path="/providers/:id" element={<ProviderPage signedIn={Boolean(profile)} />} />
          <Route path="/listings/:id" element={<ListingPage signedIn={Boolean(profile)} />} />
          <Route path="/adoptions" element={<AdoptionPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/dashboard" element={account(<ConsumerDashboard />)} />
          <Route path="/dashboard/saved" element={account(<SavedPage />)} />
          <Route path="/dashboard/trust" element={account(<AccountTrustPage />)} />
          <Route path="/verify-email" element={account(<VerifyEmailPage />)} />
          <Route path="/dashboard/inquiries" element={account(<InquiryListPage key="consumer" business={false} />)} />
          <Route path="/dashboard/inquiries/:id" element={account(<InquiryDetailPage business={false} />)} />
          <Route path="/business" element={account(<BusinessDashboard />)} />
          <Route path="/business/new" element={account(<NewBusiness />)} />
          <Route path="/business/:id" element={account(<BusinessProfilePage />)} />
          <Route path="/business/:id/trust" element={account(<BusinessTrustPage />)} />
          <Route path="/business/:id/analytics" element={account(<BusinessMetricsPage />)} />
          <Route path="/business/:id/listings/new" element={account(<BusinessListingPage />)} />
          <Route path="/business/:id/listings/:listingId" element={account(<BusinessListingPage />)} />
          <Route path="/business/inquiries" element={account(<InquiryListPage key="business" business />)} />
          <Route path="/business/inquiries/:id" element={account(<InquiryDetailPage business />)} />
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
        </Suspense></RouteErrorBoundary>
      </main>
      <footer className="site-footer">
        <Link className="brand" to="/">True<span>Pack</span></Link>
      </footer>
    </>
  )
}

export function App() {
  return <ComparisonState><Application /></ComparisonState>
}
