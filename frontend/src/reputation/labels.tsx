import type { Provider } from '../discovery/api'

export function RatingLine({ average, count }: { average: number | null; count: number }) {
  if (average === null || count === 0) return <span className="rating-line">No published reviews</span>
  return <span className="rating-line">
    <span className="rating-star" aria-hidden="true">★</span>
    <strong>{average.toFixed(1)} / 5</strong> <span>· {count} {count === 1 ? 'review' : 'reviews'}</span>
  </span>
}

export function VerificationBadges({ provider }: { provider: Provider }) {
  if (!provider.business_verified && !provider.documents_verified && !provider.breeder_compliance_verified) return null
  return <ul className="verification-badges" aria-label="Current verifications">
    {provider.business_verified && <li>Business information verified</li>}
    {provider.documents_verified && <li>Supporting documents checked</li>}
    {provider.breeder_compliance_verified && <li>Breeder compliance documents checked</li>}
  </ul>
}
