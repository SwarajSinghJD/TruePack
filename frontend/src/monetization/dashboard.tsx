import { Link, useParams } from 'react-router'
import { useEndpoint } from '../discovery/api'
import { Failure, Loading, PageHeading } from '../discovery/shared'

type Campaign = {
  id: number
  name: string
  status: string
  availability: string
  starts_at: string
  ends_at: string
  placements: string[]
  impression_allocation: number
  impressions: number
  clicks: number
  ctr: number | null
  attributed_inquiries: number
}

type ProviderMetrics = {
  provider_name: string
  profile_impressions: number
  profile_views: number
  saved_profiles: number
  inquiries: number
  response_rate: number | null
  average_rating: number | null
  published_reviews: number
  review_trend: { week: string; published_reviews: number }[]
  sponsored_impressions: number
  sponsored_clicks: number
  campaign_ctr: number | null
  attributed_inquiries: number
  campaigns: Campaign[]
  plan: {
    name: string
    monthly_price_paise: number
    additional_listings: number
    promotion_credits: number
    enhanced_profile: boolean
    inquiry_tools: boolean
    advanced_analytics: boolean
    welfare_only: boolean
  }
}

const count = new Intl.NumberFormat()
const percentage = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 2 })
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
const rate = (value: number | null) => value === null ? '—' : percentage.format(value)

function Metrics({ items }: { items: [string, number | string][] }) {
  return <dl className="metric-grid">
    {items.map(([label, value]) => <div key={label}>
      <dt>{label}</dt><dd>{typeof value === 'number' ? count.format(value) : value}</dd>
    </div>)}
  </dl>
}

export function BusinessMetricsPage() {
  const { id } = useParams()
  const report = useEndpoint<ProviderMetrics>(`/monetization/providers/${id}/metrics/`)
  if (report.error) return <Failure message={report.error} retry={report.reload} />
  if (!report.data) return <Loading>Loading analytics…</Loading>
  const data = report.data
  const plan = data.plan
  const features = [
    plan.enhanced_profile && 'Enhanced profile',
    plan.inquiry_tools && 'Inquiry management tools',
    plan.advanced_analytics && 'Advanced analytics',
  ].filter(Boolean)

  return <>
    <PageHeading title="Business analytics" intro={data.provider_name}>
      <Link className="text-link" to={`/business/${id}`}>Manage business ↗</Link>
    </PageHeading>
    <section className="content-card page-section">
      <h2>Discovery and inquiries</h2>
      <Metrics items={[
        ['Organic card impressions · 30 days', data.profile_impressions], ['Profile views · 30 days', data.profile_views],
        ['Current saves', data.saved_profiles], ['All-time inquiries', data.inquiries],
        ['All-time inquiry response rate', rate(data.response_rate)],
        ['Published review average', data.average_rating === null ? '—' : `${data.average_rating.toFixed(2)} / 5`],
        ['Published reviews', data.published_reviews],
      ]} />
      <h3>Published reviews by week · last 90 days</h3>
      {data.review_trend.length ? <ul className="records">{data.review_trend.map((week) =>
        <li key={week.week}><time dateTime={week.week}>{week.week}</time><span>{week.published_reviews}</span></li>,
      )}</ul> : <p>No reviews published in this period.</p>}
    </section>
    <section className="content-card page-section">
      <h2>Sponsored performance · simulation</h2>
      <Metrics items={[
        ['All-time sponsored impressions', data.sponsored_impressions], ['Sponsored clicks', data.sponsored_clicks],
        ['Campaign click-through rate', rate(data.campaign_ctr)], ['Attributed inquiries', data.attributed_inquiries],
      ]} />
      {data.campaigns.length ? <div className="comparison-table" tabIndex={0} aria-label="Campaign results">
        <table>
          <thead><tr><th>Campaign</th><th>Availability</th><th>Dates</th><th>Impressions / allocation</th>
            <th>Clicks</th><th>CTR</th><th>Attributed inquiries</th></tr></thead>
          <tbody>{data.campaigns.map((campaign) => <tr key={campaign.id}>
            <th scope="row">{campaign.name}<p className="small-copy">{campaign.placements.join(', ') || 'No enabled placements'}</p></th>
            <td>{campaign.availability}</td>
            <td>{date.format(new Date(campaign.starts_at))} to {date.format(new Date(campaign.ends_at))}</td>
            <td>{campaign.impressions} / {campaign.impression_allocation}</td>
            <td>{campaign.clicks}</td><td>{rate(campaign.ctr)}</td><td>{campaign.attributed_inquiries}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p>No simulated campaigns have been assigned to this organization.</p>}
      <p className="small-copy">Campaigns run while active, within their date range, with credits and an eligible public profile.
        Category and locality placements match the provider’s profile. Search placements follow the selected filters.
        Profile placements appear on other providers’ profiles in the same city and category.</p>
    </section>
    <section className="content-card page-section">
      <h2>Subscription plan</h2>
      <p><strong>{plan.name}</strong> · {inr.format(plan.monthly_price_paise / 100)} per month (illustrative)</p>
      {plan.welfare_only && <p>Staff confirmed eligibility for the Community plan.</p>}
      <p>Planned benefits include {plan.additional_listings} additional listings and {plan.promotion_credits} promotion credits.</p>
      {features.length > 0 && <ul>{features.map((feature) => <li key={String(feature)}>{feature}</li>)}</ul>}
    </section>
  </>
}
