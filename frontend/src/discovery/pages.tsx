import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { errorMessage } from '../api'
import { availabilityLabels, changeDiscovery, discoveryCategories, useDiscovery } from './api'
import type { Catalog, Inquiry, Listing, Page, Provider } from './api'
import {
  CompareButton, Failure, Gallery, ListingCard, Loading, PageHeading, Pager, ProviderCard,
  SignInLink, providerPhoto, useComparison, usePageTitle,
} from './shared'
import { SponsoredSection, searchObservation, useObservation } from '../monetization/tracking'
import { RatingLine, VerificationBadges } from '../reputation/labels'
import { ProviderReviews } from '../reputation/reviews'

const categoryMarks: Record<string, string> = {
  breeders: '◇', shelters: '⌂', 'adoption-centres': '♡', veterinary: '+', 'pet-shops': '□',
  accessories: '◈', grooming: '✂', training: '◎', boarding: '⌂', 'pet-sitting': '◷', welfare: '♡',
}

export function DiscoveryHome() {
  usePageTitle('Find pet providers')
  const catalog = useDiscovery<Catalog>('/catalog/')
  const navigate = useNavigate()

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const params = new URLSearchParams()
    const query = String(data.get('q')).trim()
    if (query) params.set('q', query)
    const city = String(data.get('city'))
    if (city) params.set('city', city)
    navigate(`/search?${params}`)
  }

  return <>
    <section className="discovery-hero">
      <div className="hero-content">
        <p className="category-label hero-location"><span aria-hidden="true" /> Pune, India</p>
        <h1>Find the right people<br className="hero-break" /> for your pet.</h1>
        <p className="hero-copy">Meet adoptable animals, discover local providers, and find care for every stage of life.</p>
        <form className="hero-search" aria-label="Search pet providers" onSubmit={search}>
          <input name="q" aria-label="Search providers" placeholder="Search by name or service" />
          <select aria-label="City" name="city" defaultValue="">
            <option value="">All cities</option>
            {catalog.data?.cities.map((city) => <option value={city.slug} key={city.id}>{city.name}</option>)}
          </select>
          <button className="button" type="submit">Search <span aria-hidden="true">↗</span></button>
        </form>
        <div className="hero-links">
          <Link className="text-link" to="/adoptions">Explore adoption</Link>
        </div>
      </div>
      <aside className="hero-shortcuts" aria-label="Explore pet care in Pune">
        <Link to="/categories/veterinary"><strong>Veterinary care</strong><span>Find clinics and hospitals ↗</span></Link>
        <Link to="/categories/grooming"><strong>Grooming</strong><span>Find local grooming services ↗</span></Link>
        <Link to="/categories/boarding"><strong>Boarding</strong><span>Explore overnight care ↗</span></Link>
      </aside>
    </section>
    <section className="home-categories" aria-labelledby="categories-heading">
      <div className="section-heading">
        <h2 id="categories-heading">Explore by category</h2>
        <Link className="text-link" to="/search">Browse all providers ↗</Link>
      </div>
      {catalog.loading && <Loading>Loading categories…</Loading>}
      {catalog.error && <Failure message={catalog.error} retry={catalog.reload} />}
      <div className="category-grid">
        {catalog.data && discoveryCategories(catalog.data).map((category) =>
          <Link className="category-card" to={`/categories/${category.slug}`} key={category.id}>
            <span className="category-mark" aria-hidden="true">{categoryMarks[category.slug] ?? '·'}</span>
            <span>{category.name}</span><span className="category-arrow" aria-hidden="true">↗</span>
          </Link>,
        )}
      </div>
    </section>
    <SponsoredSection query="surface=home" />
    <section className="feature-grid" aria-label="Adoption and care">
      <Link className="feature-card" to="/adoptions">
        <div><h2>Meet adoptable animals</h2><p>Browse animal profiles and contact shelters.</p><span aria-hidden="true">↗</span></div>
      </Link>
      <Link className="feature-card" to="/categories/veterinary">
        <div><h2>Find veterinary care</h2><p>Explore clinics and hospitals near you.</p><span aria-hidden="true">↗</span></div>
      </Link>
    </section>
  </>
}

function SearchFilters({ catalog, params, category, onSubmit }: {
  catalog: Catalog; params: URLSearchParams; category?: string; onSubmit: (values: URLSearchParams) => void
}) {
  const [city, setCity] = useState(params.get('city') ?? '')
  const [locality, setLocality] = useState(params.get('locality') ?? '')
  return <form className="filter-panel" aria-label="Provider filters" onSubmit={(event) => {
    event.preventDefault()
    const values = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (typeof value === 'string' && value.trim()) values.set(key, value.trim())
    }
    onSubmit(values)
  }}>
    <label>Search providers<input name="q" placeholder="Name or service" defaultValue={params.get('q') ?? ''} maxLength={120} /></label>
    {!category && <label>Category<select name="category" defaultValue={params.get('category') ?? ''}>
      <option value="">All categories</option>
      {discoveryCategories(catalog).map((item) => <option value={item.slug} key={item.id}>{item.name}</option>)}
    </select></label>}
    <label>City<select name="city" value={city} onChange={(event) => { setCity(event.target.value); setLocality('') }}>
      <option value="">All cities</option>
      {catalog.cities.map((item) => <option value={item.slug} key={item.id}>{item.name}</option>)}
    </select></label>
    <label>Locality<select name="locality" value={locality} onChange={(event) => setLocality(event.target.value)} disabled={!city}>
      <option value="">All localities</option>
      {catalog.localities.filter((item) => item.city.slug === city).map((item) =>
        <option value={item.slug} key={item.id}>{item.name}</option>,
      )}
    </select></label>
    <label>Breed<select name="breed" defaultValue={params.get('breed') ?? ''}>
      <option value="">All breeds</option>
      {catalog.breeds.map((item) => <option value={item.slug} key={item.id}>{item.name}</option>)}
    </select></label>
    <label>Sort<select name="sort" defaultValue={params.get('sort') ?? 'relevance'}>
      <option value="relevance">Relevance</option>
      <option value="top_rated">Top rated</option>
      <option value="most_reviewed">Most reviewed</option>
      <option value="newest">Newest</option><option value="name">Name A–Z</option>
    </select></label>
    <label>Minimum average<select name="min_rating" defaultValue={params.get('min_rating') ?? ''}>
      <option value="">Any rating</option>
      <option value="3">3 and up</option><option value="4">4 and up</option><option value="4.5">4.5 and up</option>
    </select></label>
    <label className="filter-check"><input type="checkbox" name="verified_business" value="true"
      defaultChecked={params.get('verified_business') === 'true'} /> Business information verified</label>
    <button className="button" type="submit">Apply filters</button>
  </form>
}

export function SearchPage() {
  const { category } = useParams()
  const [params, setParams] = useSearchParams()
  const catalog = useDiscovery<Catalog>('/catalog/')
  const requestParams = new URLSearchParams(params)
  if (category) requestParams.set('category', category)
  const results = useDiscovery<Page<Provider>>(`/providers/?${requestParams}`)
  const match = catalog.data && discoveryCategories(catalog.data).find((item) => item.slug === category)
  const firstPage = !params.has('page') || params.get('page') === '1'
  const surface = requestParams.has('city') && requestParams.has('locality') ? 'locality'
    : requestParams.has('category') ? 'category' : 'search'
  const sponsoredParams = new URLSearchParams(requestParams)
  sponsoredParams.set('surface', surface)
  useObservation(results.data && firstPage && (catalog.data || catalog.error)
    ? searchObservation(requestParams, catalog.data, 'directory') : undefined)
  useObservation(results.data?.results.length
    ? { kind: 'profile_impression', providers: results.data.results.map((provider) => provider.id) } : undefined)
  if (category && catalog.data && !match) return <Failure message="This category could not be found." />
  return <>
    <PageHeading title={match?.name ?? 'Find pet providers'} intro={
      category === 'breeders' ? 'Explore breed specializations and compare providers’ reported practices.'
        : 'Search by category, breed and location.'
    }>
      {category && <Link className="text-link" to="/search">All providers ↗</Link>}
    </PageHeading>
    {catalog.error && <Failure message={catalog.error} retry={catalog.reload} />}
    {catalog.data && <SearchFilters key={`${category}:${params}`} catalog={catalog.data} params={params}
      category={category} onSubmit={setParams} />}
    {results.loading && <Loading>Looking for providers…</Loading>}
    {results.error && <Failure message={results.error} retry={results.reload} />}
    {results.data && <>
      <SponsoredSection query={firstPage ? sponsoredParams.toString() : null} />
      {params.get('sort') === 'top_rated' && <p className="small-copy result-count">
        Top rated weighs both the average and the number of published reviews. Displayed averages use the actual ratings.
      </p>}
      <p className="result-count" role="status">{results.data.count} {results.data.count === 1 ? 'provider' : 'providers'}</p>
      {results.data.results.length === 0
        ? <p className="state-box">No providers match those filters. Try a different breed, location or search term.</p>
        : <div className="result-grid">{results.data.results.map((provider) =>
          <ProviderCard provider={provider} key={provider.id} />,
        )}</div>}
      <Pager data={results.data} onChange={(page) => setParams((previous) => new URLSearchParams({ ...Object.fromEntries(previous), page: String(page) }))} />
    </>}
  </>
}

function InquiryForm({ provider, listing, signedIn }: { provider: number; listing?: number; signedIn: boolean }) {
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const [sent, setSent] = useState<Inquiry>()
  if (!signedIn) return <div className="state-box"><SignInLink>Sign in to send an inquiry</SignInLink></div>
  if (sent) return <div className="state-box" role="status">
    Inquiry sent. <Link className="text-link" to={`/dashboard/inquiries/${sent.id}`}>Open inquiry history</Link>
  </div>
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setFailure('')
    const data = new FormData(event.currentTarget)
    try {
      setSent(await changeDiscovery<Inquiry>('/inquiries/', 'POST', {
        provider_id: provider, listing_id: listing, subject: data.get('subject'), message: data.get('message'),
      }))
    } catch (error) {
      setFailure(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }
  return <form className="form stacked-form" onSubmit={submit}>
    <label>Subject<input name="subject" maxLength={120} required /></label>
    <label>Your message<textarea name="message" minLength={15} maxLength={2000} rows={4} required /></label>
    {failure && <p role="alert">{failure}</p>}
    <button className="button" disabled={busy}>{busy ? 'Sending…' : 'Send inquiry'}</button>
  </form>
}

function SaveProviderButton({ id, signedIn }: { id: number; signedIn: boolean }) {
  const path = `/saved/${id}/`
  const saved = useDiscovery<{ saved: boolean }>(signedIn ? path : null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [choice, setChoice] = useState<boolean>()
  if (!signedIn) return <SignInLink>Sign in to save</SignInLink>
  const current = choice ?? saved.data?.saved
  async function toggle() {
    setBusy(true)
    setError('')
    try {
      await changeDiscovery(path, current ? 'DELETE' : 'PUT')
      setChoice(!current)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }
  return <>
    <button type="button" className="secondary" disabled={busy || current === undefined}
      aria-pressed={Boolean(current)} onClick={() => void toggle()}>{current ? 'Remove saved provider' : 'Save provider'}</button>
    {(error || saved.error) && <p role="alert">{error || saved.error}</p>}
  </>
}

function ProviderDetails({ provider, signedIn }: { provider: Provider; signedIn: boolean }) {
  const [page, setPage] = useState(1)
  const listings = useDiscovery<Page<Listing>>(`/providers/${provider.id}/listings/?page=${page}`)
  const illustration = provider.is_demo && !provider.images.length ? providerPhoto(provider) : undefined
  return <>
    <Link className="text-link" to={`/categories/${provider.category.slug}`}>{provider.category.name}</Link>
    <PageHeading title={provider.name} intro={`${provider.locality.name}, ${provider.locality.city.name}`}>
      <div className="card-actions"><SaveProviderButton id={provider.id} signedIn={signedIn} />
        <CompareButton id={provider.id} name={provider.name} /></div>
    </PageHeading>
    {provider.is_demo && <p className="demo-note">Development example · fictional business and contact details</p>}
    <div className="provider-trust-line">
      <a href="#consumer-reviews"><RatingLine average={provider.average_rating} count={provider.review_count} /></a>
      <VerificationBadges provider={provider} />
    </div>
    <Gallery images={provider.images} />
    {illustration && <figure className="demo-illustration">
      <img src={illustration} alt="" /><figcaption>Illustrative photograph</figcaption>
    </figure>}
    <div className="detail-grid">
      <section className="content-card">
        <h2>About</h2><p className="preserve-text">{provider.description}</p>
        {provider.breeds.length > 0 && <><h3>Breed specializations</h3>
          <ul className="tags">{provider.breeds.map((breed) => <li key={breed.id}>
            <Link to={`/categories/${provider.category.slug}?breed=${encodeURIComponent(breed.slug)}`}>{breed.name}</Link>
          </li>)}</ul></>}
        {provider.category.slug === 'breeders' && <div className="reported">
          <h3>Reported by the breeder</h3>
          <p>TruePack has yet to verify these details.</p>
          <dl className="facts">
            <div><dt>Experience</dt><dd>{provider.experience_years === null ? 'Unspecified' : `${provider.experience_years} years`}</dd></div>
            <div><dt>Breeding practices</dt><dd>{provider.breeding_practices || 'Unspecified'}</dd></div>
            <div><dt>Health screening</dt><dd>{provider.health_screening || 'Unspecified'}</dd></div>
            <div><dt>Documentation</dt><dd>{provider.documentation || 'Unspecified'}</dd></div>
          </dl>
        </div>}
      </section>
      <aside className="content-card">
        <h2>Contact</h2>
        {provider.address && <p>{provider.address}</p>}
        <ul className="contact-list">
          {provider.contact_email && <li><a href={`mailto:${provider.contact_email}`}>{provider.contact_email}</a></li>}
          {provider.contact_phone && <li><a href={`tel:${provider.contact_phone.replace(/[^+0-9]/g, '')}`}>{provider.contact_phone}</a></li>}
          {provider.website && <li><a href={provider.website} target="_blank" rel="noreferrer">Visit website ↗</a></li>}
        </ul>
        <h3>Send an inquiry</h3><InquiryForm provider={provider.id} signedIn={signedIn} />
      </aside>
    </div>
    <section className="page-section">
      <h2>Listings</h2>
      {listings.loading && <Loading />}
      {listings.error && <Failure message={listings.error} retry={listings.reload} />}
      {listings.data && (listings.data.results.length ? <>
        <div className="result-grid">{listings.data.results.map((listing) => <ListingCard listing={listing} key={listing.id} />)}</div>
        <Pager data={listings.data} onChange={setPage} />
      </> : <p className="state-box">This provider has no published listings yet.</p>)}
    </section>
    <ProviderReviews provider={provider} signedIn={signedIn} />
    <SponsoredSection query={`surface=profile&profile=${provider.id}`} />
  </>
}

export function ProviderPage({ signedIn }: { signedIn: boolean }) {
  const { id } = useParams()
  const remote = useDiscovery<Provider>(`/providers/${id}/`)
  useObservation(remote.data ? { kind: 'profile_view', providers: [remote.data.id] } : undefined)
  if (remote.error) return <Failure message={remote.error} retry={remote.reload} />
  if (!remote.data) return <Loading>Loading provider profile…</Loading>
  return <ProviderDetails key={remote.data.id} provider={remote.data} signedIn={signedIn} />
}

function AdoptionFilters({ params, catalog, update }: {
  params: URLSearchParams; catalog: Catalog; update: (filters: URLSearchParams) => void
}) {
  const [city, setCity] = useState(params.get('city') ?? '')
  const [locality, setLocality] = useState(params.get('locality') ?? '')
  return <form className="filter-panel adoption-filters" onSubmit={(event) => {
    event.preventDefault()
    const next = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget)) if (typeof value === 'string' && value) next.set(key, value)
    update(next)
  }}>
      <label>City<select name="city" value={city} onChange={(event) => { setCity(event.target.value); setLocality('') }}>
        <option value="">All cities</option>
        {catalog.cities.map((item) => <option key={item.id} value={item.slug}>{item.name}</option>)}
      </select></label>
      <label>Locality<select name="locality" value={locality} onChange={(event) => setLocality(event.target.value)} disabled={!city}>
        <option value="">All localities</option>
        {catalog.localities.filter((item) => item.city.slug === city).map((item) =>
          <option value={item.slug} key={item.id}>{item.name}</option>,
        )}
      </select></label>
      <label>Breed<select name="breed" defaultValue={params.get('breed') ?? ''}>
        <option value="">All breeds</option>
        {catalog.breeds.map((breed) => <option key={breed.id} value={breed.slug}>{breed.name}</option>)}
      </select></label>
      <label>Availability<select name="availability" defaultValue={params.get('availability') ?? 'available'}>
        {Object.entries(availabilityLabels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
      </select></label>
      <button className="button">Apply filters</button>
  </form>
}

export function AdoptionPage() {
  const [params, setParams] = useSearchParams()
  const data = useDiscovery<Page<Listing>>(`/adoptions/?${params}`)
  const catalog = useDiscovery<Catalog>('/catalog/')
  useObservation(data.data && (catalog.data || catalog.error) && (!params.has('page') || params.get('page') === '1')
    ? searchObservation(params, catalog.data, 'adoption') : undefined)
  return <>
    <PageHeading title="Animals for adoption" intro="Meet animals in the care of shelters, adoption centres and welfare organizations." />
    {catalog.data && <AdoptionFilters key={params.toString()} params={params} catalog={catalog.data} update={setParams} />}
    {catalog.error && <Failure message={catalog.error} retry={catalog.reload} />}
    {data.loading && <Loading />}
    {data.error && <Failure message={data.error} retry={data.reload} />}
    {data.data && (data.data.results.length ? <>
      <div className="result-grid">{data.data.results.map((listing) => <ListingCard listing={listing} key={listing.id} />)}</div>
      <Pager data={data.data} onChange={(page) => setParams((previous) => new URLSearchParams({ ...Object.fromEntries(previous), page: String(page) }))} />
    </> : <p className="state-box">No animals match those filters.</p>)}
  </>
}

export function ListingPage({ signedIn }: { signedIn: boolean }) {
  const { id } = useParams()
  const remote = useDiscovery<Listing>(`/listings/${id}/`)
  if (remote.error) return <Failure message={remote.error} retry={remote.reload} />
  if (!remote.data) return <Loading />
  const listing = remote.data
  const animal = listing.adoption
  return <>
    <Link className="text-link" to={`/providers/${listing.provider_id}`}>{listing.provider_name} ↗</Link>
    <PageHeading title={listing.title} intro={`${listing.locality.name}, ${listing.locality.city.name}`} />
    {listing.is_demo && <p className="demo-note">Development example · fictional listing</p>}
    <Gallery images={listing.images} />
    <div className="detail-grid">
      <section className="content-card">
        <h2>{animal ? 'Animal profile' : 'About this listing'}</h2><p className="preserve-text">{listing.description}</p>
        {animal && <dl className="facts">
          <div><dt>Availability</dt><dd>{availabilityLabels[animal.availability]}</dd></div>
          <div><dt>Species</dt><dd className="capitalize">{animal.species}</dd></div>
          <div><dt>Breed</dt><dd>{animal.breed?.name ?? 'Unspecified'}</dd></div>
          <div><dt>Age</dt><dd>{animal.age_months === null ? 'Unspecified' : `${animal.age_months} months`}</dd></div>
          <div><dt>Sex</dt><dd className="capitalize">{animal.sex}</dd></div>
          {animal.care_notes && <div><dt>Care notes</dt><dd>{animal.care_notes}</dd></div>}
        </dl>}
        {listing.service?.hours && <p><strong>Hours and availability</strong> {listing.service.hours}</p>}
        {listing.service?.booking_notes && <p>{listing.service.booking_notes}</p>}
      </section>
      <aside className="content-card">
        <h2>{animal ? 'Ask about adoption' : 'Contact the provider'}</h2>
        {animal && <p>Tell the shelter a little about your home and the kind of care you can offer.</p>}
        {animal && animal.availability !== 'available'
          ? <p className="state-box">The shelter is currently unable to accept adoption inquiries for this animal.</p>
          : <InquiryForm key={listing.id} provider={listing.provider_id} listing={listing.id} signedIn={signedIn} />}
        <Link className="text-link" to={`/providers/${listing.provider_id}`}>Provider contact details ↗</Link>
      </aside>
    </div>
  </>
}

export function ComparePage() {
  const { ids, toggle, clear } = useComparison()
  const remote = useDiscovery<Provider[]>(ids.length >= 2 ? `/providers/compare/?ids=${ids.join(',')}` : null)
  useObservation(remote.data ? { kind: 'compare', providers: remote.data.map((profile) => profile.id) } : undefined)
  const rows: [string, (provider: Provider) => string][] = [
    ['Category', (p) => p.category.name], ['Location', (p) => `${p.locality.name}, ${p.locality.city.name}`],
    ['Consumer rating', (p) => p.average_rating === null ? 'No published reviews' : `${p.average_rating.toFixed(1)} / 5 · ${p.review_count} reviews`],
    ['Business information', (p) => p.business_verified ? 'Verified' : 'Verification unavailable'],
    ['Description', (p) => p.description], ['Breed specializations', (p) => p.breeds.map((item) => item.name).join(', ')],
    ['Reported experience', (p) => p.experience_years === null ? '' : `${p.experience_years} years`],
    ['Reported breeding practices', (p) => p.breeding_practices], ['Reported health screening', (p) => p.health_screening],
    ['Reported documentation', (p) => p.documentation],
  ]
  return <>
    <PageHeading title="Compare providers" intro="Compare up to four profiles side by side. Breeder details are self-reported.">
      {ids.length > 0 && <button className="secondary" onClick={clear}>Clear selection</button>}
    </PageHeading>
    {ids.length < 2 && <div className="state-box">Select at least two providers to compare. <Link className="text-link" to="/search">Find providers ↗</Link></div>}
    {remote.loading && <Loading />}
    {remote.error && <Failure message={remote.error} retry={remote.reload} />}
    {remote.data && <div className="comparison-table" tabIndex={0} aria-label="Side-by-side provider comparison">
      <table>
        <thead><tr><th scope="col">Profile details</th>{remote.data.map((provider) => <th key={provider.id} scope="col">
          <Link to={`/providers/${provider.id}`}>{provider.name}</Link>{provider.is_demo && <span className="small-copy"> · Demo</span>}
          <button className="text-link" onClick={() => toggle(provider.id)} aria-label={`Remove ${provider.name}`}>Remove</button>
        </th>)}</tr></thead>
        <tbody>{rows.map(([label, render]) => <tr key={label}><th scope="row">{label}</th>
          {remote.data?.map((provider) => <td key={provider.id}>{render(provider) || '—'}</td>)}</tr>)}</tbody>
      </table>
    </div>}
  </>
}
