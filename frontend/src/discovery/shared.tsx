import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import type { Listing, Page, Photo, Provider } from './api'
import { availabilityLabels } from './api'
import { RatingLine } from '../reputation/labels'

export const photos = {
  breeder: '/photos/golden-retriever.webp',
  adoption: '/photos/adoption.webp',
  veterinary: '/photos/veterinary.webp',
}

export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} | TruePack`
    return () => { document.title = 'TruePack' }
  }, [title])
}

export function PageHeading({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  usePageTitle(title)
  return <header className="page-heading">
    <div><h1>{title}</h1>{intro && <p>{intro}</p>}</div>
    {children}
  </header>
}

export function Loading({ children = 'Loading…' }: { children?: ReactNode }) {
  return <p role="status" className="state-box">{children}</p>
}

export function Failure({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="state-box">
    <p role="alert">{message}</p>
    {retry && <button className="text-link" type="button" onClick={retry}>Try again</button>}
  </div>
}

export function Pager({ data, onChange }: { data: Page<unknown>; onChange: (page: number) => void }) {
  const number = (link: string) => Number(new URL(link, window.location.origin).searchParams.get('page') ?? 1)
  if (!data.previous && !data.next) return null
  return <nav aria-label="Result pages" className="pagination">
    <button className="secondary" disabled={!data.previous} onClick={() => data.previous && onChange(number(data.previous))}>
      Previous
    </button>
    <button className="secondary" disabled={!data.next} onClick={() => data.next && onChange(number(data.next))}>
      Next
    </button>
  </nav>
}

const CompareContext = createContext<{ ids: number[]; toggle: (id: number) => void; clear: () => void } | null>(null)

export function ComparisonState({ children }: { children: ReactNode }) {
  const [ids, setIds] = useState<number[]>(() => {
    try {
      const saved: unknown = JSON.parse(localStorage.getItem('petstop-compare') ?? '[]')
      return Array.isArray(saved) ? saved.filter((id): id is number => Number.isSafeInteger(id) && id > 0).slice(0, 4) : []
    } catch {
      return []
    }
  })
  const update = (next: number[]) => {
    setIds(next)
    try { localStorage.setItem('petstop-compare', JSON.stringify(next)) } catch { /* In-memory selection remains available. */ }
  }
  const toggle = (id: number) => {
    if (ids.includes(id)) update(ids.filter((item) => item !== id))
    else if (ids.length < 4) update([...ids, id])
  }
  return <CompareContext.Provider value={{ ids, toggle, clear: () => update([]) }}>{children}</CompareContext.Provider>
}

export function useComparison() {
  const context = useContext(CompareContext)
  if (!context) throw new Error('Comparison state is required.')
  return context
}

export function CompareButton({ id, name }: { id: number; name: string }) {
  const { ids, toggle } = useComparison()
  const selected = ids.includes(id)
  return <button type="button" className="secondary" aria-pressed={selected}
    aria-label={`${selected ? 'Remove' : 'Compare'} ${name}`}
    disabled={!selected && ids.length === 4} onClick={() => toggle(id)}>
    {selected ? 'Selected for comparison' : 'Compare'}
  </button>
}

export function providerPhoto(provider: Provider) {
  return provider.images[0]?.url ?? (provider.is_demo
    ? provider.category.slug === 'breeders' ? photos.breeder
      : provider.category.slug === 'veterinary' ? photos.veterinary : photos.adoption
    : undefined)
}

export function ProviderCard({ provider }: { provider: Provider }) {
  const image = providerPhoto(provider)
  return <article className="result-card">
    {image && <img className="result-photo" src={image} alt={provider.images[0]?.alt ?? ''} loading="lazy" />}
    <div className="result-body">
      <p className="category-label">{provider.category.name}{provider.is_demo && ' · Demo'}</p>
      <h2><Link to={`/providers/${provider.id}`}>{provider.name}</Link></h2>
      <RatingLine average={provider.average_rating} count={provider.review_count} />
      {provider.business_verified && <span className="status-pill">Business information verified</span>}
      <p>{provider.locality.name}, {provider.locality.city.name}</p>
      <p className="clamp">{provider.description}</p>
      {provider.breeds.length > 0 && <p className="small-copy">{provider.breeds.map((breed) => breed.name).join(' · ')}</p>}
      <div className="card-actions">
        <Link className="text-link" to={`/providers/${provider.id}`}>View profile <span aria-hidden="true">↗</span></Link>
        <CompareButton id={provider.id} name={provider.name} />
      </div>
    </div>
  </article>
}

export function ListingCard({ listing }: { listing: Listing }) {
  const image = listing.images[0]?.url
  return <article className="result-card">
    {image && <img className="result-photo" src={image} alt={listing.images[0].alt} loading="lazy" />}
    <div className="result-body">
      <p className="category-label">
        {listing.adoption ? availabilityLabels[listing.adoption.availability] : 'Service'}{listing.is_demo && ' · Demo'}
      </p>
      <h2><Link to={`/listings/${listing.id}`}>{listing.title}</Link></h2>
      <p>{listing.provider_name} · {listing.locality.name}</p>
      <p className="clamp">{listing.description}</p>
      <Link className="text-link" to={`/listings/${listing.id}`}>View {listing.adoption ? 'animal profile' : 'listing'} ↗</Link>
    </div>
  </article>
}

export function Gallery({ images }: { images: Photo[] }) {
  if (!images.length) return null
  return <div className="gallery">{images.map((photo) => <img src={photo.url} alt={photo.alt} key={photo.id} />)}</div>
}

export function SignInLink({ children }: { children: ReactNode }) {
  const location = useLocation()
  return <Link className="text-link" to="/login" state={{ next: location.pathname + location.search }}>{children}</Link>
}
