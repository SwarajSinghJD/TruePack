import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { errorMessage } from '../api'
import type { Page, Provider } from '../discovery/api'
import { Failure, Loading, Pager, SignInLink } from '../discovery/shared'
import { displayDate, postReputation, provenanceLabels, useReputation } from './api'
import type { Criterion, Evaluation, RatingDetails, Review } from './api'
import { RatingLine } from './labels'

function RatingOverview({ summary }: { summary: RatingDetails }) {
  return <div className="rating-overview">
    <div>
      <RatingLine average={summary.average_rating} count={summary.review_count} />
      {summary.latest_review_at && <p className="small-copy">Latest review submitted {displayDate(summary.latest_review_at)}</p>}
      <ul className="rating-pattern" aria-label="Rating distribution">
        {summary.distribution.map((bucket) => <li key={bucket.rating}>
          <span>{bucket.rating} {bucket.rating === 1 ? 'star' : 'stars'}</span>
          <meter min={0} max={Math.max(summary.review_count, 1)} value={bucket.count} aria-hidden="true" />
          <span aria-label={`${bucket.count} reviews`}>{bucket.count}</span>
        </li>)}
      </ul>
    </div>
    {summary.components.length > 0 && <div>
      <h3>Ratings by criterion</h3>
      <dl className="criteria-scores">{summary.components.map((item) => <div key={item.criterion_id}>
        <dt>{item.name}</dt><dd><strong>{item.average.toFixed(1)} / 5</strong> <span>({item.count})</span></dd>
      </div>)}</dl>
    </div>}
  </div>
}

function ReportForm({ id, signedIn }: { id: number; signedIn: boolean }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  if (!signedIn) return <SignInLink>Sign in to report</SignInLink>
  if (sent) return <p role="status">Report sent to TruePack staff.</p>
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await postReputation(`/reviews/${id}/report/`, { reason: data.get('reason'), details: data.get('details') })
      setSent(true)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }
  return <>
    <button type="button" className="text-link" aria-expanded={open} onClick={() => setOpen(!open)}>
      {open ? 'Cancel report' : 'Report review'}
    </button>
    {open && <form className="form stacked-form review-form" onSubmit={submit}>
      <label>Reason<select name="reason" defaultValue="" required>
        <option value="">Choose a reason</option><option value="spam">Spam or suspected fake review</option>
        <option value="abuse">Abusive content</option><option value="privacy">Personal information</option>
        <option value="incentive">Suspected incentive</option><option value="other">Other</option>
      </select></label>
      <label>Details (optional)<textarea name="details" rows={3} maxLength={1500} /></label>
      {error && <p role="alert">{error}</p>}
      <button className="secondary" disabled={busy}>{busy ? 'Sending…' : 'Send report'}</button>
    </form>}
  </>
}

export function ReviewContent({ review }: { review: Review }) {
  return <>
    <header className="review-header">
      <div><strong>{review.author_name}</strong><p className="small-copy">Submitted <time dateTime={review.submitted_at}>{displayDate(review.submitted_at)}</time></p></div>
      <span className="rating-line"><span className="rating-star" aria-hidden="true">★</span><strong>{review.rating} / 5</strong></span>
    </header>
    <span className="status-pill">{provenanceLabels[review.provenance]}</span>
    <p className="preserve-text review-body">{review.body}</p>
    {review.components.length > 0 && <ul className="tags">{review.components.map((item) => <li key={item.criterion.id}>
      {item.criterion.name} · {item.rating}/5
    </li>)}</ul>}
  </>
}

function ReviewForm({ provider, criteria, eligibility }: { provider: number; criteria: Criterion[]; eligibility: Evaluation }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const values = new FormData(event.currentTarget)
    const components = criteria.flatMap((criterion) => {
      const value = values.get(`rating-${criterion.id}`)
      return value ? [{ criterion_id: criterion.id, rating: Number(value) }] : []
    })
    try {
      await postReputation(`/providers/${provider}/submit/`, {
        rating: Number(values.get('rating')), body: values.get('body'), experienced_on: values.get('experienced_on'),
        incentive_disclosed: values.get('incentive') === 'yes', inquiry_id: Number(values.get('inquiry_id')) || null, components,
      })
      setSent(true)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }
  if (sent) return <div className="state-box" role="status">
    Review submitted for moderation. <Link className="text-link" to="/dashboard/trust">View your review activity</Link>
  </div>
  if (!eligibility.eligible) return <div className="state-box">
    <p>{eligibility.reason}</p><Link className="text-link" to="/dashboard/trust">Open your trust dashboard</Link>
  </div>
  const scoreOptions = [5, 4, 3, 2, 1].map((score) => <option key={score} value={score}>{score} / 5</option>)
  return <form className="form edit-form review-form" onSubmit={submit}>
    <label>Overall rating<select name="rating" required defaultValue=""><option value="">Choose a rating</option>{scoreOptions}</select></label>
    <label>Experience date<input name="experienced_on" type="date" required /></label>
    <label className="full-field">Describe your own experience<textarea name="body" rows={4} minLength={30} maxLength={3500} required /></label>
    {criteria.length > 0 && <fieldset className="full-field form edit-form">
      <legend>Optional criteria</legend>
      {criteria.map((criterion) => <label key={criterion.id}>{criterion.name}
        <select name={`rating-${criterion.id}`} defaultValue=""><option value="">Skip criterion</option>{scoreOptions}</select>
      </label>)}
    </fieldset>}
    {eligibility.inquiries.length > 0 && <label className="full-field">Link a platform inquiry (optional)
      <select name="inquiry_id"><option value="">No inquiry</option>
        {eligibility.inquiries.map((inquiry) => <option key={inquiry.id} value={inquiry.id}>{inquiry.subject}</option>)}
      </select>
    </label>}
    <label className="full-field">Were you offered an incentive for this review?
      <select name="incentive" defaultValue="" required>
        <option value="">Choose an answer</option><option value="no">No</option><option value="yes">Yes</option>
      </select>
    </label>
    <p className="small-copy full-field">Disclose any review incentive. Incentivized submissions are ineligible for publication.</p>
    {error && <p className="full-field" role="alert">{error}</p>}
    <button className="button" disabled={busy}>{busy ? 'Submitting…' : 'Submit review'}</button>
  </form>
}

export function ProviderReviews({ provider, signedIn }: { provider: Provider; signedIn: boolean }) {
  const [page, setPage] = useState(1)
  const [writing, setWriting] = useState(false)
  const root = `/providers/${provider.id}`
  const summary = useReputation<RatingDetails>(`${root}/ratings/`)
  const list = useReputation<Page<Review>>(`${root}/reviews/?page=${page}`)
  const eligibility = useReputation<Evaluation>(signedIn && writing ? `${root}/eligibility/` : null)
  return <section className="page-section" id="consumer-reviews">
    <div className="section-heading">
      <h2>Consumer reviews</h2>
      {signedIn ? <button type="button" className="secondary" aria-expanded={writing} onClick={() => setWriting(!writing)}>
        {writing ? 'Close review form' : 'Write a review'}
      </button> : <SignInLink>Sign in to write a review</SignInLink>}
    </div>
    <p className="reputation-note">Reviews describe individual experiences. Medical and welfare assessments require independent evaluation. A confirmed platform exchange establishes only that the business replied.</p>
    {summary.loading && <Loading>Loading ratings…</Loading>}
    {summary.error && <Failure message={summary.error} retry={summary.reload} />}
    {summary.data && <RatingOverview summary={summary.data} />}
    {writing && signedIn && <section className="content-card dashboard-section">
      <h3>Write a review</h3>
      {eligibility.loading && <Loading>Checking review eligibility…</Loading>}
      {eligibility.error && <Failure message={eligibility.error} retry={eligibility.reload} />}
      {eligibility.data && summary.data && <ReviewForm provider={provider.id} criteria={summary.data.criteria} eligibility={eligibility.data} />}
    </section>}
    {list.loading && <Loading>Loading reviews…</Loading>}
    {list.error && <Failure message={list.error} retry={list.reload} />}
    {list.data && (list.data.results.length ? <>
      <div className="review-list">{list.data.results.map((review) => <article className="content-card review-card" key={review.id}>
        <ReviewContent review={review} />
        {review.response && <aside className="review-response">
          <h3>Provider response</h3><p className="preserve-text">{review.response.body}</p>
        </aside>}
        <ReportForm id={review.id} signedIn={signedIn} />
      </article>)}</div>
      <Pager data={list.data} onChange={setPage} />
    </> : <p className="state-box">There are no published reviews yet.</p>)}
  </section>
}
