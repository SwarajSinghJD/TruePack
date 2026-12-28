# Pune pilot launch checklist

Leave this checklist open until the owner has reviewed the evidence and approved the public deployment. Assign a named owner and date to each launch task.

## Product and data

- [ ] Identify a real Pune pilot cohort. Set expected provider volume, cities/localities, support hours and category coverage. Use a fresh production database with the reference catalog. Keep fictional accounts, example reviews, campaigns and simulated traffic in local development or a private rehearsal.
- [ ] Verify each participating organization’s name, location, contact channel and category. Obtain permission to publish provider details and gallery images. Approve or reject listings through the existing staff workflow. Review photo rights and use the [asset inventory](ASSET_LICENSES.md).
- [ ] Agree on review and reply moderation criteria, review times, abuse reports and appeals. Exercise handling of incentives and suspicious rating bursts. Publish a support and grievance contact with a realistic response target and a manual route for urgent welfare reports.
- [ ] Keep breeder profiles, listings, images and inquiry entry points disabled. Confirm there are no cross-category listings from commercial breeders. Revisit approval only after the [commercial breeder requirements](BREEDER_LAUNCH_REQUIREMENTS.md) have been met and signed off.
- [ ] Verify that production offers return an empty list and no payment or checkout flow exists. Keep simulated campaigns visibly disclosed in private exercises. Obtain separate pricing, disclosure, compliance and payment approval before introducing a public commercial programme.

## Privacy, moderation and consumer protection

- [ ] Have local counsel confirm the obligations and commencement dates that apply to the pilot. Publish privacy, provider and consumer terms. Explain contact disclosure, pseudonymous analytics, any permissions/consents, purpose, retention periods, how to request access or deletion, and where to submit a complaint. [MeitY’s DPDP Rules notification](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) · [Consumer Protection E-Commerce Rules](https://consumeraffairs.gov.in/public/upload/files/E%20commerce%20rules_1732703966.pdf)
- [ ] Establish a staffed welfare escalation process for suspected cruelty, unsafe listings and urgent reports. Confirm the current contacts and procedures with the relevant Maharashtra and Pune authorities. [Maharashtra Animal Welfare Board](https://dahd.maharashtra.gov.in/en/organization/maharashtra-animal-welfare-board/) · [Animal Welfare Board of India rules](https://www.awbi.gov.in/Document/rules)
- [ ] Assign narrowly scoped staff roles. Restrict Admin to trusted source networks and require an independently controlled MFA access path or private operator access. Maintain account recovery, staff offboarding and verification evidence access procedures.
- [ ] Record an evidence-retention period and deletion procedure for expired or rejected cases, including archived copies; train reviewers to request redacted images. Review a representative audit record and confirm access fails for an unrelated provider.

## Operational release gate

- [ ] Run the CI checks and container rehearsal. Verify real HTTPS, DNS, approved source network restrictions for staff, a production-equivalent relay and domain authentication, alert delivery, and browser accessibility on mobile and desktop.
- [ ] Take an encrypted offsite backup and time a full restore into an isolated environment. Verify database ownership and evidence file modes after restoration. Confirm disk and spend alerts, a named on-call owner, and credential/key rotation procedures.
- [ ] Rehearse incidents involving private evidence, unapproved listings, spam and a service outage. Record how to suspend publication and respond to reports. Agree on who can pause rollout and release user communications.
- [ ] Review SEO snippets, canonical URLs, sitemap counts and listing visibility using real approved profiles. Enable indexing only after public launch approval. Check the sitemap again after any removals.
- [ ] Obtain explicit approval for the provider cohort, expected monthly spend, production deployment and public indexing.

Launch blockers include the real provider cohort and documented permissions, legal/privacy sign-off, a staff access and on-call plan, configured SMTP, an executed backup/restore drill, container rehearsal results on the target host and the owner’s approval.
