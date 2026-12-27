import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { write } from '../api'
import { useEndpoint } from '../discovery/api'
import type { Catalog, Provider } from '../discovery/api'
import { providerPhoto } from '../discovery/shared'
import { RatingLine } from '../reputation/labels'

let telemetryQueue = Promise.resolve()

function sendTelemetry(path: string, payload: object) {
  const job = telemetryQueue.then(() => write<void>(
    `/monetization/${path}/`, 'POST', payload, AbortSignal.timeout(6000),
  ))
  telemetryQueue = job.catch(() => undefined)
}

type Observation =
  | { kind: 'search'; source: 'directory' | 'adoption'; category?: string; city?: string; locality?: string; breed?: string }
  | { kind: 'profile_impression' | 'profile_view' | 'compare'; providers: number[] }

export function useObservation(event?: Observation) {
  const payload = event ? JSON.stringify(event) : null
  useEffect(() => {
    if (payload) sendTelemetry('observe', JSON.parse(payload))
  }, [payload])
}

export function searchObservation(params: URLSearchParams, catalog: Catalog | undefined, source: 'directory' | 'adoption') {
  const query = params.get('q')?.trim().toLowerCase()
  return {
    kind: 'search' as const, source,
    category: params.get('category') ?? undefined,
    city: params.get('city') ?? undefined,
    locality: params.get('locality') ?? undefined,
    breed: params.get('breed') ?? catalog?.breeds.find((breed) => breed.name.toLowerCase() === query)?.slug,
  }
}

type Offer = { token: string; provider: Provider; disclosure: string }

function SponsoredCard({ offer }: { offer: Offer }) {
  const card = useRef<HTMLElement>(null)
  const reported = useRef(false)
  const { provider, token } = offer

  function impression() {
    if (!reported.current) {
      reported.current = true
      sendTelemetry('sponsored/engagement', { token, action: 'impression' })
    }
  }

  useEffect(() => {
    const element = card.current
    if (!element || !('IntersectionObserver' in window)) return
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting && entry.intersectionRatio >= 0.5 && document.visibilityState === 'visible') {
        impression()
        observer.disconnect()
      }
    }, { threshold: 0.5 })
    observer.observe(element)
    return () => observer.disconnect()
  }, [token])

  function click() {
    impression()
    sendTelemetry('sponsored/engagement', { token, action: 'click' })
  }

  const image = providerPhoto(provider)
  return <article className="result-card sponsored-card" ref={card}>
    {image && <img className="result-photo" src={image} alt={provider.images[0]?.alt ?? ''} loading="lazy" />}
    <div className="result-body">
      <p className="sponsor-label">{offer.disclosure}</p>
      <h3><Link to={`/providers/${provider.id}`} onClick={click}>{provider.name}</Link></h3>
      <RatingLine average={provider.average_rating} count={provider.review_count} />
      <p>{provider.category.name} · {provider.locality.name}, {provider.locality.city.name}</p>
    </div>
  </article>
}

export function SponsoredSection({ query }: { query: string | null }) {
  const offers = useEndpoint<Offer[]>(query ? `/monetization/sponsored/?${query}` : null)
  if (!offers.data?.length) return null
  return <section className="page-section sponsored-section" aria-label="Sponsored providers">
    <h2>Sponsored providers</h2>
    <div className="result-grid">
      {offers.data.map((offer) => <SponsoredCard key={offer.token} offer={offer} />)}
    </div>
  </section>
}
