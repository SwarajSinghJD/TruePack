import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'

import { errorMessage } from '../api'
import { useDiscovery } from '../discovery/api'
import type { BusinessProvider, Page } from '../discovery/api'
import { Failure, Loading, PageHeading, Pager } from '../discovery/shared'
import { displayDate, postReputation, reviewStatusLabels, useReputation, verificationLabels } from './api'
import type { AccountTrust, Evidence, OwnReview, Review, Verification, VerificationKind } from './api'
import { ReviewContent } from './reviews'

function useAction() {
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ message: string; failed: boolean }>()
  const run = async (action: () => Promise<void>, message: string) => {
    setBusy(true)
    setFeedback(undefined)
    try {
      await action()
      setFeedback({ message, failed: false })
    } catch (error) {
      setFeedback({ message: errorMessage(error), failed: true })
    } finally {
      setBusy(false)
    }
  }
  return {
    busy, run,
    feedback: feedback && <p role={feedback.failed ? 'alert' : 'status'}>{feedback.message}</p>,
  }
}

function EvidenceLinks({ items }: { items: Evidence[] }) {
  if (!items.length) return null
  return <ul className="card-actions evidence-links">{items.map((item, index) =>
    <li key={item.id}><a className="text-link" href={item.url}>Download private image {index + 1}</a></li>,
  )}</ul>
}

function VerificationRequests({ provider, emailVerified }: { provider?: BusinessProvider; emailVerified: boolean }) {
  const path = provider ? `/business/${provider.id}/verification/` : '/account/verification/'
  const [page, setPage] = useState(1)
  const cases = useReputation<Page<Verification>>(`${path}?page=${page}`)
  const action = useAction()
  const kinds: VerificationKind[] = provider ? ['business', 'documents'] : ['identity']
  if (provider?.category.slug === 'breeders') kinds.push('breeder_compliance')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    if (!provider) data.set('kind', 'identity')
    void action.run(async () => {
      await postReputation(path, data)
      form.reset()
      if (page === 1) cases.reload()
      else setPage(1)
    }, 'Verification request submitted.')
  }

  return <section className="content-card dashboard-section">
    <h2>{provider ? 'Business verification' : 'Identity verification'}</h2>
    <p className="reputation-note">{provider
      ? 'Choose the type of check and provide relevant supporting images. For breeder compliance, supply the current establishment registration and applicable inspection evidence.'
      : 'TruePack staff can review identity evidence privately. Identity and account email are separate checks.'}</p>
    {emailVerified ? <form className="form edit-form review-form" onSubmit={submit}>
      {provider && <label>Verification type<select name="kind">{kinds.map((kind) =>
        <option key={kind} value={kind}>{verificationLabels[kind]}</option>,
      )}</select></label>}
      <label>Supporting images<input name="documents" type="file" accept="image/jpeg,image/png,image/webp" multiple required /></label>
      <p className="small-copy full-field">Choose up to four readable images, up to 5 MB each. Redact unrelated personal details. Only you and authorized verification staff can download these files.</p>
      <label className="full-field">Context for the reviewer (optional)<textarea name="note" maxLength={1500} rows={3} /></label>
      {action.feedback && <div className="full-field">{action.feedback}</div>}
      <button className="button" disabled={action.busy}>{action.busy ? 'Submitting…' : 'Request verification'}</button>
    </form> : <p className="state-box">Verify your account email to submit documents. <Link className="text-link" to="/dashboard/trust">Account trust</Link></p>}
    <h3 className="trust-subheading">Request history</h3>
    {cases.loading && <Loading />}
    {cases.error && <Failure message={cases.error} retry={cases.reload} />}
    {cases.data && (cases.data.results.length > 0 ? <>
      <ul className="records">{cases.data.results.map((record) => <li key={record.id}>
        <div>
          <strong>{verificationLabels[record.kind]}</strong>
          <p>{displayDate(record.created_at)}{record.expires_on && ` · Expires ${displayDate(record.expires_on)}`}</p>
          {record.decision_reason && <p>{record.decision_reason}</p>}
          <EvidenceLinks items={record.documents} />
        </div>
        <span className="status-pill capitalize">{record.active ? 'Verified' : record.status === 'approved' ? 'Expired' : record.status}</span>
      </li>)}</ul>
      <Pager data={cases.data} onChange={setPage} />
    </> : <p className="state-box">There are no verification requests yet.</p>)}
  </section>
}

function OwnReviewCard({ review, reload }: { review: OwnReview; reload: () => void }) {
  const action = useAction()
  function attach(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    void action.run(async () => {
      await postReputation(`/reviews/${review.id}/evidence/`, data)
      form.reset()
      reload()
    }, 'Private evidence uploaded.')
  }
  return <article className="content-card review-card">
    <header className="review-header">
      <Link className="text-link" to={`/providers/${review.provider_id}`}>{review.provider_name}</Link>
      <span className="status-pill">{reviewStatusLabels[review.status]}</span>
    </header>
    <p>{review.rating}/5 · {displayDate(review.submitted_at)}</p>
    <p className="preserve-text">{review.body}</p>
    {review.incentive_disclosed && <p className="small-copy">This incentivized submission is ineligible for publication.</p>}
    <EvidenceLinks items={review.documents} />
    {review.documents.length < 3 && <form className="form inline-form" onSubmit={attach}>
      <label>Private proof of experience (optional)<input name="document" required type="file" accept="image/jpeg,image/png,image/webp" /></label>
      <button className="secondary" disabled={action.busy}>Upload evidence</button>
    </form>}
    {action.feedback}
  </article>
}

export function AccountTrustPage() {
  const trust = useReputation<AccountTrust>('/account/')
  const [page, setPage] = useState(1)
  const reviews = useReputation<Page<OwnReview>>(`/account/reviews/?page=${page}`)
  const action = useAction()
  return <>
    <Link className="text-link" to="/dashboard">Your TruePack ↗</Link>
    <PageHeading title="Account trust and reviews" />
    {trust.loading && <Loading />}
    {trust.error && <Failure message={trust.error} retry={trust.reload} />}
    {trust.data && <>
      <section className="content-card">
        <h2>Account email</h2>
        <p>{trust.data.email || 'No email on file'} · {trust.data.email_verified ? 'Verified' : 'Verification required to write reviews'}</p>
        {!trust.data.email_verified && trust.data.email && <button className="button spaced-button" disabled={action.busy} onClick={() =>
          void action.run(async () => { await postReputation('/account/email/send/') }, 'Verification link sent.')
        }>Send verification email</button>}
        {action.feedback}
      </section>
      <VerificationRequests emailVerified={trust.data.email_verified} />
    </>}
    <section className="page-section">
      <h2>Your review activity</h2>
      {reviews.loading && <Loading />}
      {reviews.error && <Failure message={reviews.error} retry={reviews.reload} />}
      {reviews.data && (reviews.data.results.length ? <>
        <div className="review-list">{reviews.data.results.map((review) =>
          <OwnReviewCard key={review.id} review={review} reload={reviews.reload} />,
        )}</div>
        <Pager data={reviews.data} onChange={setPage} />
      </> : <p className="state-box">You haven’t submitted a review yet.</p>)}
    </section>
  </>
}

export function VerifyEmailPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const token = new URLSearchParams(location.hash.slice(1)).get('token')
  const action = useAction()
  const [complete, setComplete] = useState(false)
  return <>
    <PageHeading title="Verify your email" />
    <section className="content-card">
      {complete ? <p role="status">Email verified. <Link className="text-link" to="/dashboard/trust">Open account trust</Link></p>
        : token ? <button className="button" disabled={action.busy} onClick={() => void action.run(async () => {
          await postReputation('/account/email/confirm/', { token })
          setComplete(true)
          navigate('/verify-email', { replace: true })
        }, '')}>Confirm email verification</button>
        : <p>Request a new link from <Link className="text-link" to="/dashboard/trust">account trust</Link>.</p>}
      {action.feedback}
    </section>
  </>
}

function BusinessReviewCard({ review, reload }: { review: Review; reload: () => void }) {
  const action = useAction()
  return <article className="content-card review-card">
    <ReviewContent review={review} />
    <div className="review-response">
      <h3>Business response</h3>
      {review.response && <p className="small-copy">{reviewStatusLabels[review.response.status]}</p>}
      {review.response?.status === 'pending' ? <p className="preserve-text">{review.response.body}</p>
        : <form className="form stacked-form" onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          void action.run(async () => {
            await postReputation(`/reviews/${review.id}/response/`, { body: data.get('body') })
            reload()
          }, 'Response submitted for moderation.')
        }}>
          <label>{review.response ? 'Revise response' : 'Write a response'}
            <textarea name="body" rows={3} defaultValue={review.response?.body} minLength={10} maxLength={2000} required />
          </label>
          <button className="secondary" disabled={action.busy}>Submit response</button>
        </form>}
      {action.feedback}
    </div>
  </article>
}

export function BusinessTrustPage() {
  const { id } = useParams()
  const profile = useDiscovery<BusinessProvider>(`/business/providers/${id}/`)
  const trust = useReputation<AccountTrust>('/account/')
  const [page, setPage] = useState(1)
  const reviews = useReputation<Page<Review>>(profile.data ? `/business/${id}/reviews/?page=${page}` : null)
  if (profile.error) return <Failure message={profile.error} retry={profile.reload} />
  if (!profile.data) return <Loading />
  return <>
    <Link className="text-link" to={`/business/${id}`}>{profile.data.name} ↗</Link>
    <PageHeading title="Business reputation" intro="Manage verification requests and respond to published consumer reviews." />
    {trust.loading && <Loading />}
    {trust.error && <Failure message={trust.error} retry={trust.reload} />}
    {trust.data && <VerificationRequests key={id} provider={profile.data} emailVerified={trust.data.email_verified} />}
    <section className="page-section">
      <h2>Published reviews</h2>
      {reviews.loading && <Loading />}
      {reviews.error && <Failure message={reviews.error} retry={reviews.reload} />}
      {reviews.data && (reviews.data.results.length ? <>
        <div className="review-list">{reviews.data.results.map((review) => <BusinessReviewCard key={review.id} review={review} reload={reviews.reload} />)}</div>
        <Pager data={reviews.data} onChange={setPage} />
      </> : <p className="state-box">There are no published reviews for this provider yet.</p>)}
    </section>
  </>
}
