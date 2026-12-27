import { write } from '../api'
import { useEndpoint } from '../discovery/api'

export type Criterion = { id: number; name: string; slug: string }
export type RatingDetails = {
  average_rating: number | null
  review_count: number
  latest_review_at: string | null
  distribution: { rating: number; count: number }[]
  components: { criterion_id: number; name: string; average: number; count: number }[]
  criteria: Criterion[]
}

export type Provenance = 'general' | 'platform_exchange' | 'evidence_reviewed'
export type ReviewStatus = 'pending' | 'published' | 'rejected' | 'hidden'
export type ReviewResponse = { body: string; status: ReviewStatus; submitted_at: string; published_at: string | null }
export type Review = {
  id: number; author_name: string; rating: number; body: string; experienced_on: string; submitted_at: string
  provenance: Provenance
  components: { criterion: Criterion; rating: number }[]
  response: ReviewResponse | null
}

export type Evaluation = { eligible: boolean; reason: string; inquiries: { id: number; subject: string }[] }
export type Evidence = { id: number; url: string; created_at: string }
export type OwnReview = {
  id: number; provider_id: number; provider_name: string; rating: number; body: string; status: ReviewStatus
  provenance: Provenance; incentive_disclosed: boolean; submitted_at: string; documents: Evidence[]
}
export type AccountTrust = { email: string; email_verified: boolean; identity_verified: boolean }
export type VerificationKind = 'identity' | 'business' | 'documents' | 'breeder_compliance'
export type Verification = {
  id: number; kind: VerificationKind; status: 'pending' | 'approved' | 'rejected' | 'revoked' | 'superseded'
  active: boolean; created_at: string; expires_on: string | null; decision_reason: string; documents: Evidence[]
}

export const useReputation = <T,>(path: string | null) => useEndpoint<T>(path === null ? null : `/reputation${path}`)
export const postReputation = <T,>(path: string, body?: object) => write<T>(`/reputation${path}`, 'POST', body)

export const provenanceLabels: Record<Provenance, string> = {
  general: 'Consumer-reported experience',
  platform_exchange: 'Platform exchange confirmed',
  evidence_reviewed: 'Experience evidence reviewed',
}

export const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending: 'Pending moderation', published: 'Published', rejected: 'Rejected', hidden: 'Hidden',
}

export const verificationLabels: Record<VerificationKind, string> = {
  identity: 'Identity', business: 'Business information', documents: 'Supporting documents',
  breeder_compliance: 'Breeder compliance',
}

export function displayDate(date: string) {
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata',
  }).format(new Date(date))
}
