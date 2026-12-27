CREATE VIEW truepack_platform_overview AS
SELECT
    (SELECT count(*) FROM accounts_user) AS total_users,
    (SELECT count(DISTINCT actor) FROM monetization_analyticsevent
     WHERE account_actor AND kind IN ('search','profile_view','save','compare','inquiry','review')
       AND occurred_at >= now() - interval '30 days') AS active_accounts_30d,
    (SELECT count(DISTINCT actor) FROM monetization_analyticsevent
     WHERE NOT account_actor AND kind IN ('search','profile_view','compare')
       AND occurred_at >= now() - interval '30 days') AS active_anonymous_sessions_30d,
    (SELECT count(DISTINCT p.id) FROM monetization_analyticsevent e
     JOIN discovery_providerprofile p ON p.id = e.provider_id
     WHERE p.status = 'approved' AND e.kind IN ('profile_view','inquiry','answer','listing_approved','review')
       AND e.occurred_at >= now() - interval '30 days') AS active_providers_30d,
    (SELECT count(*) FROM monetization_promotioncampaign) AS simulated_campaigns,
    (SELECT coalesce(sum(impressions_used), 0) FROM monetization_promotioncampaign) AS sponsored_impressions,
    (SELECT count(*) FROM monetization_promotionclick) AS sponsored_clicks,
    (SELECT count(*) FROM monetization_attributedinquiry) AS attributed_inquiries,
    (SELECT count(*) FROM monetization_providersubscription s
     JOIN discovery_providerprofile p ON p.organization_id = s.organization_id
     JOIN monetization_subscriptionplan plan ON plan.id = s.plan_id
     JOIN discovery_providercategory c ON c.id = p.category_id
     WHERE s.enabled AND s.starts_at <= now() AND (s.ends_at IS NULL OR s.ends_at > now())
       AND (NOT plan.welfare_only OR (
           s.welfare_eligibility_confirmed AND c.slug IN ('shelters', 'adoption-centres', 'welfare')
       ))) AS active_simulated_subscriptions;

CREATE VIEW truepack_breed_demand AS
SELECT b.name AS breed, count(*) AS searches, count(DISTINCT e.actor) AS unique_visitors
FROM monetization_analyticsevent e
JOIN discovery_breed b ON b.id = e.breed_id
WHERE e.kind = 'breed' AND e.occurred_at >= now() - interval '30 days'
GROUP BY b.id, b.name;

CREATE VIEW truepack_category_demand AS
SELECT c.name AS category, count(*) AS selections, count(DISTINCT e.actor) AS unique_visitors
FROM monetization_analyticsevent e
JOIN discovery_providercategory c ON c.id = e.category_id
WHERE e.kind = 'category' AND e.occurred_at >= now() - interval '30 days'
GROUP BY c.id, c.name;

CREATE VIEW truepack_geographic_demand AS
SELECT c.name AS city, l.name AS locality, count(*) AS selections, count(DISTINCT e.actor) AS unique_visitors
FROM monetization_analyticsevent e
JOIN discovery_city c ON c.id = e.city_id
LEFT JOIN discovery_locality l ON l.id = e.locality_id
WHERE e.kind = 'location' AND e.occurred_at >= now() - interval '30 days'
GROUP BY c.id, c.name, l.id, l.name;

CREATE VIEW truepack_funnels AS
WITH searches AS (
    SELECT actor, min(occurred_at) AS started_at
    FROM monetization_analyticsevent
    WHERE kind = 'search' AND actor IS NOT NULL
      AND occurred_at >= now() - interval '37 days' AND occurred_at < now() - interval '7 days'
    GROUP BY actor
), profiles AS (
    SELECT actor, provider_id, min(occurred_at) AS started_at
    FROM monetization_analyticsevent
    WHERE kind = 'profile_view' AND account_actor
      AND occurred_at >= now() - interval '37 days' AND occurred_at < now() - interval '7 days'
    GROUP BY actor, provider_id
), stages AS (
    SELECT 'Search to profile' AS stage, count(*) AS started, count(*) FILTER (WHERE EXISTS (
        SELECT 1 FROM monetization_analyticsevent e
        WHERE e.actor = s.actor AND e.kind = 'profile_view'
          AND e.occurred_at >= s.started_at AND e.occurred_at < s.started_at + interval '7 days'
    )) AS converted FROM searches s
    UNION ALL
    SELECT 'Profile to inquiry', count(*), count(*) FILTER (WHERE EXISTS (
        SELECT 1 FROM monetization_analyticsevent e
        WHERE e.actor = p.actor AND e.kind = 'inquiry' AND e.provider_id = p.provider_id
          AND e.occurred_at >= p.started_at AND e.occurred_at < p.started_at + interval '7 days'
    )) FROM profiles p
)
SELECT stage, started, converted, round(converted::numeric / nullif(started, 0), 4) AS conversion_rate
FROM stages;

CREATE VIEW truepack_weekly_retention AS
WITH activity AS (
    SELECT DISTINCT actor, date_trunc('week', occurred_at AT TIME ZONE 'UTC')::date AS week
    FROM monetization_analyticsevent
    WHERE account_actor AND kind IN ('search','profile_view','save','compare','inquiry','review')
), tagged AS (
    SELECT actor, week, min(week) OVER (PARTITION BY actor) AS cohort_week
    FROM activity
), sizes AS (
    SELECT cohort_week, count(*) AS cohort_size
    FROM tagged WHERE week = cohort_week GROUP BY cohort_week
), returns AS (
    SELECT cohort_week, (week - cohort_week) / 7 AS weeks_since_first, count(*) AS active_accounts
    FROM tagged GROUP BY cohort_week, (week - cohort_week) / 7
)
SELECT s.cohort_week, n.weeks_since_first, s.cohort_size, coalesce(r.active_accounts, 0) AS active_accounts,
       round(coalesce(r.active_accounts, 0)::numeric / s.cohort_size, 4) AS retention_rate
FROM sizes s
CROSS JOIN generate_series(0, 8) AS n(weeks_since_first)
LEFT JOIN returns r USING (cohort_week, weeks_since_first)
WHERE s.cohort_week + n.weeks_since_first * 7 < date_trunc('week', now() AT TIME ZONE 'UTC')::date;

CREATE VIEW truepack_review_growth AS
SELECT date_trunc('week', published_at AT TIME ZONE 'UTC')::date AS week, count(*) AS published_reviews
FROM reputation_review WHERE status = 'published' GROUP BY 1;

CREATE VIEW truepack_rating_distribution AS
SELECT stars.rating, count(r.id) AS published_reviews
FROM generate_series(1, 5) AS stars(rating)
LEFT JOIN reputation_review r ON r.status = 'published' AND r.rating = stars.rating
GROUP BY stars.rating;

CREATE VIEW truepack_provider_response_rates AS
WITH summed AS (
    SELECT provider_id, count(*) AS inquiries, count(*) FILTER (WHERE EXISTS (
        SELECT 1 FROM discovery_inquiryevent e
        WHERE e.inquiry_id = i.id AND e.kind = 'message' AND e.actor_id <> i.consumer_id
    )) AS answered
    FROM discovery_inquiry i GROUP BY provider_id
)
SELECT p.id AS provider_id, p.name AS provider, s.inquiries, s.answered,
       round(s.answered::numeric / nullif(s.inquiries, 0), 4) AS response_rate
FROM summed s JOIN discovery_providerprofile p ON p.id = s.provider_id;

CREATE VIEW truepack_rating_patterns AS
SELECT p.id AS provider_id, p.name AS provider, (r.submitted_at AT TIME ZONE 'UTC')::date AS day,
       count(*) AS reviews, count(*) FILTER (WHERE r.burst_flagged) AS burst_flags,
       count(*) FILTER (WHERE r.incentive_disclosed) AS incentive_disclosures,
       count(*) FILTER (WHERE r.rating IN (1, 5)) AS extreme_ratings
FROM reputation_review r JOIN discovery_providerprofile p ON p.id = r.provider_id
WHERE r.submitted_at >= now() - interval '30 days'
GROUP BY p.id, p.name, (r.submitted_at AT TIME ZONE 'UTC')::date
HAVING count(*) >= 5 OR bool_or(r.burst_flagged OR r.incentive_disclosed)
    OR (count(*) >= 3 AND min(r.rating) = max(r.rating) AND min(r.rating) IN (1, 5));

CREATE VIEW truepack_campaign_performance AS
SELECT c.id AS campaign_id, c.name AS campaign, p.id AS provider_id, p.name AS provider,
       c.status, c.starts_at, c.ends_at, c.impression_allocation, c.impressions_used AS impressions,
       count(k.id) AS clicks, round(count(k.id)::numeric / nullif(c.impressions_used, 0), 4) AS ctr,
       count(a.id) AS attributed_inquiries
FROM monetization_promotioncampaign c
JOIN discovery_providerprofile p ON p.id = c.provider_id
LEFT JOIN monetization_promotionimpression i ON i.campaign_id = c.id
LEFT JOIN monetization_promotionclick k ON k.impression_id = i.id
LEFT JOIN monetization_attributedinquiry a ON a.click_id = k.id
GROUP BY c.id, p.id, p.name;
