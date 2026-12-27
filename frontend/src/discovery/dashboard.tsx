import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { errorMessage } from '../api'
import { availabilityLabels, changeDiscovery, inquiryLabels, useDiscovery } from './api'
import type {
  BusinessListing, BusinessProvider, Catalog, Inquiry, InquiryDetail, InquiryStatus,
  Listing, Page, Photo, Provider, Species,
} from './api'
import { Failure, Loading, PageHeading, Pager, ProviderCard } from './shared'

const publicationLabels = { draft: 'Draft', pending: 'Pending review', approved: 'Approved', rejected: 'Rejected', suspended: 'Suspended' }
const adoptionCategories = ['shelters', 'adoption-centres', 'welfare']
const text = (data: FormData, key: string) => String(data.get(key) ?? '')
const optionalNumber = (data: FormData, key: string) => text(data, key) ? Number(data.get(key)) : null
const canEdit = (status?: BusinessProvider['status']) => status !== 'pending' && status !== 'suspended'
const canSubmit = (status: BusinessProvider['status']) => status === 'draft' || status === 'rejected'

function useMutation() {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  async function run(task: () => Promise<unknown>, message = '') {
    setPending(true)
    setError('')
    setNotice('')
    try {
      await task()
      setNotice(message)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setPending(false)
    }
  }
  const feedback = <>{error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}</>
  return { pending, feedback, run }
}

export function ConsumerDashboard() {
  return <>
    <PageHeading title="Your TruePack" intro="Keep track of providers and conversations." />
    <div className="dashboard-links">
      <Link to="/dashboard/saved"><h2>Saved providers</h2><p>Return to the providers you saved.</p></Link>
      <Link to="/dashboard/inquiries"><h2>Your inquiries</h2><p>Read replies and follow your inquiries.</p></Link>
      <Link to="/dashboard/trust"><h2>Trust and reviews</h2><p>Verify your email and track reviews and identity requests.</p></Link>
      <Link to="/profile"><h2>Your profile</h2><p>Edit your account details.</p></Link>
    </div>
  </>
}

export function SavedPage() {
  const [page, setPage] = useState(1)
  const remote = useDiscovery<Page<Provider>>(`/saved/?page=${page}`)
  return <>
    <PageHeading title="Saved providers"><Link className="text-link" to="/search">Find providers ↗</Link></PageHeading>
    {remote.loading && <Loading />}
    {remote.error && <Failure message={remote.error} retry={remote.reload} />}
    {remote.data && (remote.data.results.length ? <>
      <div className="result-grid">{remote.data.results.map((provider) => <ProviderCard key={provider.id} provider={provider} />)}</div>
      <Pager data={remote.data} onChange={setPage} />
    </> : <p className="state-box">You haven’t saved any providers yet.</p>)}
  </>
}

export function BusinessDashboard() {
  const [page, setPage] = useState(1)
  const remote = useDiscovery<Page<BusinessProvider>>(`/business/providers/?page=${page}`)
  return <>
    <PageHeading title="Business dashboard" intro="Manage your organizations, listings and incoming inquiries.">
      <div className="card-actions"><Link className="button" to="/business/new">Create business profile</Link>
        <Link className="secondary" to="/business/inquiries">Inquiry inbox</Link></div>
    </PageHeading>
    {remote.loading && <Loading />}
    {remote.error && <Failure message={remote.error} retry={remote.reload} />}
    {remote.data && (remote.data.results.length ? <>
      <ul className="records">{remote.data.results.map((provider) => <li key={provider.id}>
        <div><Link to={`/business/${provider.id}`}>{provider.name}</Link>
          <p>{provider.category.name} · {provider.locality.name}</p></div>
        <span className="status-pill">{publicationLabels[provider.status]}</span>
      </li>)}</ul>
      <Pager data={remote.data} onChange={setPage} />
    </> : <p className="state-box">Create a business profile to manage your listings and receive inquiries.</p>)}
  </>
}

function ProviderForm({ profile, catalog, onSaved }: { profile?: BusinessProvider; catalog: Catalog; onSaved: (saved: BusinessProvider) => void }) {
  const [category, setCategory] = useState(profile?.category.id ?? 0)
  const breeder = catalog.categories.find((item) => item.id === category)?.slug === 'breeders'
  const mutation = useMutation()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    void mutation.run(async () => {
      const saved = await changeDiscovery<BusinessProvider>(
        profile ? `/business/providers/${profile.id}/` : '/business/providers/', profile ? 'PATCH' : 'POST',
        {
          name: text(data, 'name'), description: text(data, 'description'),
          category_id: Number(data.get('category_id')), locality_id: Number(data.get('locality_id')),
          contact_email: text(data, 'contact_email'), contact_phone: text(data, 'contact_phone'),
          website: text(data, 'website'), address: text(data, 'address'),
          experience_years: optionalNumber(data, 'experience_years'),
          breeding_practices: text(data, 'breeding_practices'), health_screening: text(data, 'health_screening'),
          documentation: text(data, 'documentation'), breed_ids: data.getAll('breed_ids').map(Number),
        },
      )
      onSaved(saved)
    }, profile ? 'Business profile saved.' : '')
  }

  return <form className="form edit-form" onSubmit={submit}>
    <label>Business name<input name="name" defaultValue={profile?.name} maxLength={150} required /></label>
    <label>Category<select name="category_id" value={category || ''} required onChange={(event) => setCategory(Number(event.target.value))}>
      <option value="">Choose a category</option>{catalog.categories.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
    </select></label>
    <label>City and locality<select name="locality_id" defaultValue={profile?.locality.id ?? ''} required>
      <option value="">Choose a locality</option>
      {catalog.localities.map((item) => <option key={item.id} value={item.id}>{item.city.name} · {item.name}</option>)}
    </select></label>
    <label className="full-field">Business description<textarea name="description" defaultValue={profile?.description} maxLength={5000} required rows={4} /></label>
    <label>Public email<input name="contact_email" type="email" defaultValue={profile?.contact_email} /></label>
    <label>Public phone<input name="contact_phone" type="tel" maxLength={30} defaultValue={profile?.contact_phone} /></label>
    <label>Website<input name="website" type="url" defaultValue={profile?.website} /></label>
    <label>Public address<input name="address" maxLength={250} defaultValue={profile?.address} /></label>
    {breeder && <>
      <label>Years of experience<input name="experience_years" type="number" min={0} max={100} defaultValue={profile?.experience_years ?? undefined} /></label>
      <fieldset className="full-field breed-input"><legend>Breed specializations</legend>
        {catalog.breeds.map((breed) => <label key={breed.id}>
          <input type="checkbox" name="breed_ids" value={breed.id} defaultChecked={profile?.breeds.some((item) => item.id === breed.id)} />{breed.name}
        </label>)}
      </fieldset>
      <label className="full-field">Reported breeding practices<textarea name="breeding_practices" defaultValue={profile?.breeding_practices} maxLength={3000} /></label>
      <label className="full-field">Reported health screening<textarea name="health_screening" defaultValue={profile?.health_screening} maxLength={3000} /></label>
      <label className="full-field">Reported documentation<textarea name="documentation" defaultValue={profile?.documentation} maxLength={3000} /></label>
    </>}
    {profile?.status === 'approved' && <p className="full-field">Saving edits returns the profile to draft for a new approval.</p>}
    <div className="full-field">{mutation.feedback}</div>
    <button className="button" disabled={mutation.pending}>{mutation.pending ? 'Saving…' : profile ? 'Save business profile' : 'Create draft'}</button>
  </form>
}

export function NewBusiness() {
  const catalog = useDiscovery<Catalog>('/catalog/')
  const navigate = useNavigate()
  return <>
    <PageHeading title="Create a business profile" intro="Start with a draft. Add photos and submit it for review from your dashboard." />
    {catalog.loading && <Loading />}
    {catalog.error && <Failure message={catalog.error} retry={catalog.reload} />}
    {catalog.data && <section className="content-card"><ProviderForm catalog={catalog.data} onSaved={(saved) => navigate(`/business/${saved.id}`)} /></section>}
  </>
}

function ReviewPanel({ publication, path, reload, children }: {
  publication: BusinessProvider | BusinessListing; path: string; reload: () => void; children?: ReactNode
}) {
  const mutation = useMutation()
  return <div className="review-panel">
    <div><strong>Publication</strong> <span className="status-pill">{publicationLabels[publication.status]}</span>
      {publication.review_note && <p>{publication.review_note}</p>}</div>
    <div className="card-actions">
      {children}
      {canSubmit(publication.status) && <button className="button" type="button" disabled={mutation.pending} onClick={() =>
        void mutation.run(async () => { await changeDiscovery(`${path}submit/`, 'POST'); reload() }, 'Submitted for review.')
      }>Submit for approval</button>}
    </div>
    {mutation.feedback}
  </div>
}

function UploadPanel({ images, path, editable, reload }: {
  images: Photo[]; path: string; editable: boolean; reload: () => void
}) {
  const mutation = useMutation()
  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    void mutation.run(async () => {
      await changeDiscovery(`${path}images/`, 'POST', data)
      form.reset()
      reload()
    }, 'Photo uploaded.')
  }
  return <section className="content-card dashboard-section">
    <h2>Photos</h2>
    {images.length > 0 && <ul className="upload-gallery">
      {images.map((photo) => <li key={photo.id}><img src={photo.url} alt={photo.alt} />
        {editable && <button type="button" className="text-link" disabled={mutation.pending} onClick={() =>
          void mutation.run(async () => { await changeDiscovery(`${path}images/${photo.id}/`, 'DELETE'); reload() }, 'Photo removed.')
        }>Remove photo</button>}
      </li>)}
    </ul>}
    {!images.length && <p>No photos uploaded.</p>}
    {editable && images.length < 6 && <form className="form edit-form" onSubmit={upload}>
      <label>Photo<input name="image" type="file" accept="image/jpeg,image/png,image/webp" required /></label>
      <label>Describe the photo<input name="alt" required maxLength={150} /></label>
      <p className="small-copy full-field">JPEG, PNG or WebP, up to 5 MB. Changing photos on approved content returns it to draft.</p>
      <button className="secondary" disabled={mutation.pending}>Upload photo</button>
    </form>}
    {mutation.feedback}
  </section>
}

function BusinessListings({ profile }: { profile: BusinessProvider }) {
  const [page, setPage] = useState(1)
  const listings = useDiscovery<Page<BusinessListing>>(`/business/providers/${profile.id}/listings/?page=${page}`)
  return <section className="dashboard-section">
    <div className="section-heading"><h2>Listings</h2>
      {profile.status !== 'suspended' && <Link className="button" to={`/business/${profile.id}/listings/new`}>Add a listing</Link>}</div>
    {listings.loading && <Loading />}
    {listings.error && <Failure message={listings.error} retry={listings.reload} />}
    {listings.data && (listings.data.results.length ? <>
      <ul className="records">{listings.data.results.map((listing) => <li key={listing.id}>
        <Link to={`/business/${profile.id}/listings/${listing.id}`}>{listing.title}</Link>
        <span className="status-pill">{publicationLabels[listing.status]}</span>
      </li>)}</ul>
      <Pager data={listings.data} onChange={setPage} />
    </> : <p className="state-box">No listings created yet.</p>)}
  </section>
}

export function BusinessProfilePage() {
  const { id } = useParams()
  const path = `/business/providers/${id}/`
  const profile = useDiscovery<BusinessProvider>(path)
  const catalog = useDiscovery<Catalog>('/catalog/')
  if (profile.error) return <Failure message={profile.error} retry={profile.reload} />
  if (!profile.data) return <Loading />
  const business = profile.data
  return <>
    <Link className="text-link" to="/business">Business dashboard ↗</Link>
    <PageHeading title={business.name} intro={`${business.category.name} · ${business.locality.name}`} />
    <ReviewPanel publication={business} path={path} reload={profile.reload}>
      {business.publicly_visible && <Link className="secondary" to={`/providers/${business.id}`}>View public profile</Link>}
      <Link className="secondary" to={`/business/${business.id}/trust`}>Reviews and verification</Link>
      <Link className="secondary" to={`/business/${business.id}/analytics`}>Analytics and promotions</Link>
    </ReviewPanel>
    {catalog.error && <Failure message={catalog.error} retry={catalog.reload} />}
    {catalog.data && canEdit(business.status) && <section className="content-card dashboard-section"><h2>Edit business profile</h2>
      <ProviderForm key={business.id} profile={business} catalog={catalog.data} onSaved={profile.reload} /></section>}
    <UploadPanel images={business.images} path={path} editable={canEdit(business.status)} reload={profile.reload} />
    <BusinessListings key={business.id} profile={business} />
  </>
}

function ListingForm({ provider, listing, catalog, onSaved }: {
  provider: BusinessProvider; listing?: BusinessListing; catalog: Catalog; onSaved: (listing: BusinessListing) => void
}) {
  const [kind, setKind] = useState<Listing['kind']>(listing?.kind ?? 'service')
  const [species, setSpecies] = useState<Species>(listing?.adoption?.species ?? 'dog')
  const [breed, setBreed] = useState(listing?.adoption?.breed?.id ?? 0)
  const mutation = useMutation()
  const path = `/business/providers/${provider.id}/listings/`

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const details = kind === 'adoption' ? {
      adoption: {
        species, breed_id: breed || null, sex: text(data, 'sex'), age_months: optionalNumber(data, 'age_months'),
        care_notes: text(data, 'care_notes'), ...(listing ? {} : { availability: text(data, 'availability') }),
      },
    } : { service: { hours: text(data, 'hours'), booking_notes: text(data, 'booking_notes') } }
    void mutation.run(async () => {
      const saved = await changeDiscovery<BusinessListing>(
        listing ? `${path}${listing.id}/` : path, listing ? 'PATCH' : 'POST',
        { kind, title: text(data, 'title'), description: text(data, 'description'), ...details },
      )
      onSaved(saved)
    }, listing ? 'Listing saved.' : '')
  }

  return <form className="form edit-form" onSubmit={submit}>
    {!listing && <label>Listing type<select value={kind} onChange={(event) => setKind(event.target.value as Listing['kind'])}>
      <option value="service">Service or products</option>
      {adoptionCategories.includes(provider.category.slug) && <option value="adoption">Animal for adoption</option>}
    </select></label>}
    <label>{kind === 'adoption' ? 'Animal name' : 'Title'}<input name="title" maxLength={150} defaultValue={listing?.title} required /></label>
    <label className="full-field">Description<textarea name="description" maxLength={5000} defaultValue={listing?.description} rows={4} required /></label>
    {kind === 'adoption' ? <>
      <label>Species<select value={species} onChange={(event) => { setSpecies(event.target.value as Species); setBreed(0) }}>
        <option value="dog">Dog</option><option value="cat">Cat</option><option value="other">Other</option>
      </select></label>
      <label>Breed<select value={breed || ''} onChange={(event) => setBreed(Number(event.target.value))}>
        <option value="">Unspecified</option>
        {catalog.breeds.filter((item) => item.species === species).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <label>Age in months<input name="age_months" type="number" min={0} max={600} defaultValue={listing?.adoption?.age_months ?? undefined} /></label>
      <label>Sex<select name="sex" defaultValue={listing?.adoption?.sex ?? 'unknown'}>
        <option value="unknown">Unknown</option><option value="female">Female</option><option value="male">Male</option>
      </select></label>
      {!listing && <label>Availability<select name="availability" defaultValue="available">
        {Object.entries(availabilityLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>}
      <label className="full-field">Care notes<textarea name="care_notes" maxLength={3000} defaultValue={listing?.adoption?.care_notes} /></label>
    </> : <>
      <label>Hours or availability<input name="hours" maxLength={150} defaultValue={listing?.service?.hours} /></label>
      <label className="full-field">Service details<textarea name="booking_notes" maxLength={3000} defaultValue={listing?.service?.booking_notes} /></label>
    </>}
    {listing?.status === 'approved' && <p className="full-field">Saving edits returns the listing to draft for a new approval.</p>}
    <div className="full-field">{mutation.feedback}</div>
    <button className="button" disabled={mutation.pending}>{mutation.pending ? 'Saving…' : listing ? 'Save listing' : 'Create listing draft'}</button>
  </form>
}

function AvailabilityForm({ listing, path, reload }: { listing: BusinessListing; path: string; reload: () => void }) {
  const mutation = useMutation()
  return <form className="form inline-form" onSubmit={(event) => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    void mutation.run(async () => {
      await changeDiscovery(`${path}availability/`, 'PATCH', { availability: data.get('availability') })
      reload()
    }, 'Availability updated.')
  }}>
    <label>Adoption availability<select name="availability" defaultValue={listing.adoption?.availability}>
      {Object.entries(availabilityLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    <button className="secondary" disabled={mutation.pending}>Update availability</button>
    {mutation.feedback}
  </form>
}

export function BusinessListingPage() {
  const { id, listingId } = useParams()
  const navigate = useNavigate()
  const path = `/business/providers/${id}/listings/${listingId}/`
  const provider = useDiscovery<BusinessProvider>(`/business/providers/${id}/`)
  const listing = useDiscovery<BusinessListing>(listingId ? path : null)
  const catalog = useDiscovery<Catalog>('/catalog/')
  const problem = provider.error || listing.error || catalog.error
  if (problem) return <Failure message={problem} retry={provider.error ? provider.reload : listing.error ? listing.reload : catalog.reload} />
  if (!provider.data || !catalog.data || (listingId && !listing.data)) return <Loading />
  const profile = provider.data
  const record = listing.data
  const editable = profile.status !== 'suspended' && canEdit(record?.status)
  return <>
    <Link className="text-link" to={`/business/${profile.id}`}>{profile.name} ↗</Link>
    <PageHeading title={record?.title ?? 'Add a listing'} />
    {record && <ReviewPanel publication={record} path={path} reload={listing.reload}>
      {record.status === 'approved' && profile.publicly_visible &&
        <Link className="secondary" to={`/listings/${record.id}`}>View public listing</Link>}
    </ReviewPanel>}
    {editable && <section className="content-card dashboard-section">
      {record?.adoption && <AvailabilityForm listing={record} path={path} reload={listing.reload} />}
      <ListingForm key={listingId ?? 'new'} provider={profile} catalog={catalog.data} listing={record} onSaved={(saved) => {
        if (listingId) listing.reload()
        else navigate(`/business/${profile.id}/listings/${saved.id}`)
      }} />
    </section>}
    {record && <UploadPanel images={record.images} path={path} editable={editable} reload={listing.reload} />}
  </>
}

const inquiryPath = (business: boolean) => business ? '/business/inquiries' : '/inquiries'
const inboxPath = (business: boolean) => business ? '/business/inquiries' : '/dashboard/inquiries'

export function InquiryListPage({ business }: { business: boolean }) {
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  const path = `${inquiryPath(business)}/?page=${page}${filter ? `&status=${filter}` : ''}`
  const remote = useDiscovery<Page<Inquiry>>(path)
  return <>
    <PageHeading title={business ? 'Inquiry inbox' : 'Your inquiries'} intro={
      business ? 'Read incoming questions, respond and update their status.' : 'Read responses and follow your conversations.'
    } />
    {business && <label className="standalone-label">Filter by status<select value={filter} onChange={(event) => { setFilter(event.target.value); setPage(1) }}>
      <option value="">All statuses</option>{Object.entries(inquiryLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
    </select></label>}
    {remote.loading && <Loading />}
    {remote.error && <Failure message={remote.error} retry={remote.reload} />}
    {remote.data && (remote.data.results.length ? <>
      <ul className="records">{remote.data.results.map((inquiry) => <li key={inquiry.id}>
        <div><Link to={`${inboxPath(business)}/${inquiry.id}`}>{inquiry.subject}</Link>
          <p>{business ? `From ${inquiry.consumer_name} · ` : ''}{inquiry.provider_name}{inquiry.listing_title && ` · ${inquiry.listing_title}`}</p></div>
        <span className="status-pill">{inquiryLabels[inquiry.status]}</span>
      </li>)}</ul>
      <Pager data={remote.data} onChange={setPage} />
    </> : <p className="state-box">There are no inquiries to show.</p>)}
  </>
}

function InquiryThread({ inquiry, business, path, reload }: {
  inquiry: InquiryDetail; business: boolean; path: string; reload: () => void
}) {
  const mutation = useMutation()
  const allowed: InquiryStatus[] = inquiry.status === 'new' ? ['in_progress', 'closed']
    : inquiry.status === 'in_progress' ? ['closed'] : ['in_progress']
  return <>
    <PageHeading title={inquiry.subject} intro={`${inquiry.provider_name}${inquiry.listing_title ? ` · ${inquiry.listing_title}` : ''}`}>
      <span className="status-pill">{inquiryLabels[inquiry.status]}</span>
    </PageHeading>
    <section className="content-card thread">
      <h2>Inquiry history</h2>
      <ol>{inquiry.events.map((event) => <li key={event.id}>
        <p><strong>{event.actor ?? 'Former account'}</strong> · <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time></p>
        <p className="preserve-text">{event.kind === 'message' ? event.message : `Status changed to ${inquiryLabels[event.status]}.`}</p>
      </li>)}</ol>
      {inquiry.status !== 'closed' && <form className="form stacked-form" onSubmit={(event) => {
        event.preventDefault()
        const form = event.currentTarget
        const data = new FormData(form)
        void mutation.run(async () => {
          await changeDiscovery(`${path}events/`, 'POST', { message: data.get('message') })
          form.reset()
          reload()
        }, 'Reply sent.')
      }}>
        <label>Reply<textarea name="message" maxLength={2000} required rows={4} /></label>
        <button className="button" disabled={mutation.pending}>Send reply</button>
      </form>}
      {business && <form className="form inline-form" key={inquiry.status} onSubmit={(event) => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        void mutation.run(async () => {
          await changeDiscovery(`${path}events/`, 'POST', { status: data.get('status') })
          reload()
        }, 'Status updated.')
      }}>
        <label>Update status<select name="status">{allowed.map((status) => <option key={status} value={status}>{inquiryLabels[status]}</option>)}</select></label>
        <button className="secondary" disabled={mutation.pending}>Update</button>
      </form>}
      {mutation.feedback}
    </section>
  </>
}

export function InquiryDetailPage({ business }: { business: boolean }) {
  const { id } = useParams()
  const path = `${inquiryPath(business)}/${id}/`
  const remote = useDiscovery<InquiryDetail>(path)
  return <>
    <Link className="text-link" to={inboxPath(business)}>{business ? 'Inquiry inbox' : 'Your inquiries'} ↗</Link>
    {remote.loading && <Loading />}
    {remote.error && <Failure message={remote.error} retry={remote.reload} />}
    {remote.data && <InquiryThread key={remote.data.id} inquiry={remote.data} path={path} reload={remote.reload} business={business} />}
  </>
}
