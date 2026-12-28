import { errorMessage, request, write } from '../api'
import { useEffect, useState } from 'react'

export type Reference = { id: number; slug: string; name: string }
export type Locality = Reference & { city: Reference }
export type Species = 'dog' | 'cat' | 'other'
export type Breed = Reference & { species: Species }
export type Catalog = {
  categories: Reference[]; cities: Reference[]; localities: Locality[]; breeds: Breed[]
  breeder_discovery_enabled: boolean
}

export function discoveryCategories(catalog: Catalog) {
  return catalog.categories.filter((category) => category.slug !== 'breeders' || catalog.breeder_discovery_enabled)
}
export type Photo = { id: number; url: string; alt: string }
export type Provider = {
  id: number
  name: string
  description: string
  category: Reference
  locality: Locality
  breeds: Breed[]
  images: Photo[]
  contact_email: string
  contact_phone: string
  website: string
  address: string
  experience_years: number | null
  breeding_practices: string
  health_screening: string
  documentation: string
  is_demo: boolean
  average_rating: number | null
  review_count: number
  latest_review_at: string | null
  business_verified: boolean
  documents_verified: boolean
  breeder_compliance_verified: boolean
}
export type PublicationStatus = 'draft' | 'pending' | 'approved' | 'rejected' | 'suspended'
export type Publication = { status: PublicationStatus; review_note: string }
export type BusinessProvider = Provider & Publication & { organization_id: number; publicly_visible: boolean }
export type Availability = 'available' | 'on_hold' | 'adopted'
export type Animal = {
  species: Species; breed: Breed | null; age_months: number | null
  sex: string; availability: Availability; care_notes: string
}
export type Listing = {
  id: number; provider_id: number; provider_name: string; locality: Locality
  kind: 'adoption' | 'service'; title: string; description: string
  adoption: Animal | null; service: { hours: string; booking_notes: string } | null
  images: Photo[]; is_demo: boolean
}
export type BusinessListing = Listing & Publication
export type InquiryStatus = 'new' | 'in_progress' | 'closed'
export type Inquiry = {
  id: number; provider_id: number; provider_name: string; consumer_name: string
  listing_id: number | null; listing_title: string | null
  subject: string; status: InquiryStatus; created_at: string; updated_at: string
}
export type InquiryDetail = Inquiry & {
  events: {
    id: number; kind: 'message' | 'status'; actor: string | null
    message: string; status: InquiryStatus; created_at: string
  }[]
}
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }

export function useEndpoint<T>(path: string | null) {
  const [refresh, setRefresh] = useState(0)
  const [result, setResult] = useState<{ path: string; data?: T; error?: string }>()

  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    request<T>(path, { signal: controller.signal }).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ path, data })
      },
      (error) => {
        if (!controller.signal.aborted) setResult({ path, error: errorMessage(error) })
      },
    )
    return () => controller.abort()
  }, [path, refresh])

  const current = result?.path === path ? result : undefined
  return {
    data: current?.data, error: current?.error, loading: Boolean(path && !current),
    reload: () => setRefresh((value) => value + 1),
  }
}

export function useDiscovery<T>(path: string | null) {
  return useEndpoint<T>(path === null ? null : `/discovery${path}`)
}

export const changeDiscovery = <T,>(path: string, method: 'POST' | 'PATCH' | 'PUT' | 'DELETE', body?: object) =>
  write<T>(`/discovery${path}`, method, body)

export const availabilityLabels: Record<Availability, string> = {
  available: 'Available', on_hold: 'On hold', adopted: 'Adopted',
}
export const inquiryLabels: Record<InquiryStatus, string> = {
  new: 'New', in_progress: 'In progress', closed: 'Closed',
}
