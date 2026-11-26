# Dashboard — Job Sources Overview

## Purpose

A fast overview of where the user's job listings come from (job boards /
recruitment sites), with per-source counts, distribution charts, and a
searchable paginated source table. Entry point in the sidebar as
**Dashboard** (`/dashboard`).

Backend: `GET /api/jobs/sources/stats`, `GET /api/jobs/sources/distribution`,
`GET /api/jobs/sources`, `GET /api/jobs/recommendations/distribution` and
`GET /api/jobs/tracking-status/distribution` (see
`docs/api/jobs/job-sources-dashboard.md`). The applications
`status-distribution` endpoint still exists for application-record counts but no
longer feeds this page.

## Design principles

- Real backend aggregates only — no client-side job fetching to compute counts.
- Source identity = canonical hostname of the job's URL (see backend doc for
  the canonicalization rules); jobs without a resolvable site land in the
  "Unknown" bucket.
- All widgets share one counting definition: non-deleted jobs of the current
  user, grouped by their source site.
- Application-status counts are user-scoped application records (one per
  tracked job), not job listings.

## High-level layout tree

```
└── /dashboard
    ├── MetricRow
    │   ├── Total listings
    │   ├── Total sources
    │   ├── Active sources
    │   └── Unknown-source listings
    ├── ApplicationStatusChart (doughnut: Not applied / Applied / Interview / Offer / Accepted / Rejected / Other statuses)
    ├── RecommendationChart (doughnut: Apply / Consider / Skip / No analysis)
    ├── SourceDistributionChart (doughnut, top 5 + Other + Unknown)
    ├── SourcesTable
    │   ├── Toolbar (search)
    │   ├── Columns: Source | Website | Jobs | Last activity
    │   └── Pagination (page n of m • total • per-page selector 10–100 step 10, default 10)
    └── RejectionInsightsPanel (full-width rejection-cause aggregate)
        ├── Header: title + "N rejected · M analyzed"
        ├── Top causes (horizontal bars per category)
        └── Recent analyses (job · company, cause badge, summary, first hint)
```

## Wireframe

```
┌────────────────────────────────────────────────────────────────────┐
│ Dashboard                                                          │
│                                                                    │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────┐ │
│ │ 1,258       │ │ 14          │ │ 12          │ │ 23              │ │
│ │ Total       │ │ Total       │ │ Active      │ │ Unknown source  │ │
│ │ listings    │ │ sources     │ │ sources     │ │ listings        │ │
│ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────────┘ │
│                                                                    │
│ ┌──────────────────────────────┐  ┌───────────────────────────────┐ │
│ │ Applications by status       │  │ Jobs by recommendation        │ │
│ │  (doughnut)                  │  │  (doughnut)                   │ │
│ │   ● Not applied  25  52%     │  │   ● Apply        12  55%      │ │
│ │   ● Applied      12  25%     │  │   ● Consider      7  32%      │ │
│ │   ● Interview     4   8%     │  │   ● Skip          3  14%      │ │
│ │   ● Offer         1   2%     │  │   22 total listings           │ │
│ │   ● Accepted      2   4%     │  └───────────────────────────────┘ │
│ │   ● Rejected      3   6%     │                                    │
│ │   ● Other statuses 1  2%     │  ┌───────────────────────────────┐ │
│ │   48 total jobs              │  │ Sources                       │ │
│ └──────────────────────────────┘  │ [ Search sources…        ]    │ │
│ ┌──────────────────────────────┐  │ ┌───────────────────────────┐ │ │
│ │ Listings by source           │  │ │ Source  │ Site  │Jobs│Seen │ │ │
│ │  (doughnut)                  │  │ ├───────────────────────────┤ │ │
│ │   ● Indeed      412  36%     │  │ │indeed.com (link) 412  Oct │ │ │
│ │   ● LinkedIn    284  25%     │  │ │linkedin.com (link) 284    │ │ │
│ │   ● StepStone   190  17%     │  │ │ …                         │ │ │
│ │   ● Other       182  16%     │  │ └───────────────────────────┘ │ │
│ │   ● Unknown     113  10%     │  │ Page 1 of 2 • 14 sources      │ │
│ └──────────────────────────────┘  │ [Prev] Page 1 [Next]          │ │
│                                   └───────────────────────────────┘ │
│ ┌──────────────────────────────────────────────────────────────────┐ │
│ │ Rejection insights                         3 rejected · 2 analyzed│ │
│ │ Skills not matching       ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ 2              │ │
│ │ ┌────────────────────────────────────────────────────────────┐   │ │
│ │ │ Kafka Engineer · Tech Corp     [Skills not matching]       │   │ │
│ │ │ Likely rejected due to the missing Kafka skill.            │   │ │
│ │ │ 💡 Build a Kafka portfolio project                         │   │ │
│ │ └────────────────────────────────────────────────────────────┘   │ │
│ │ 1 of 3 rejected applications have no cause analysis yet — run it │ │
│ │ from the application's Rejection section.                        │ │
│ └──────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────┘
```

The page fills the shared app-shell content area edge-to-edge with only a small
horizontal gutter (`px-2`, `lg:px-3`); there is no fixed max-width cap
(`docs/ux/app-shell.md`), so the metric row, chart panels and Sources table use
the full width on wide monitors.

## States

| State  | Behavior |
| ------ | -------- |
| Loading | Metric cards show pulse placeholders; charts/table show pulse or "Loading…" rows. |
| Empty  | Source/table charts say "No sources yet — import jobs to populate the dashboard."; the application chart says "No jobs yet — import jobs to populate this chart."; the rejection panel says "No rejected applications yet — when you mark one as rejected, its cause analysis appears in this panel." |
| Error  | Section shows the error message with a Retry button (per-widget retry, not page reload). The rejection panel shows its own message + Retry. |
| Chart zero dataset | Doughnut hidden; textual summary says no data. |

### Rejection insights panel

- Self-contained: fetches `GET /api/applications/rejection-insights` via
  `useRejectionInsightsQuery` (React Query); invalidated whenever applications
  change (status updates, notes, analysis runs).
- Header shows `N rejected · M analyzed`; `top_causes` render as horizontal
  bars (label, count; rose bars, longest = most frequent).
- `recent` shows up to 10 newest analyses (newest first — rule 7): job title +
  company, cause label badge, `primary_cause_label`, payload summary and the
  first preparation hint. Full details (evidence, gaps, all hints) live in the
  application's **Rejection** section.
- When `rejected_total > analyzed_total`, a hint line points users to run the
  missing analyses.

Full states/wireframe: `docs/ux/features/applications/rejection-analysis.md`.

## Chart rules

- Doughnut (recharts `PieChart` + `innerRadius`), top **5** sources individually,
  remainder merged into **Other**; Unknown shown as its own slice when present.
- Percentages use the **total non-deleted listings of the user** as denominator.
- Legend lists slice + count (accessible summary is a text list).
- Same data as the table (same endpoint constants and counting rules).

## Recommendation chart

- Second doughnut ("Jobs by recommendation") beside the status chart:
  one slice per bucket `apply | consider | skip | none` (jobs whose analysis
  produced that recommendation; `none` covers unprocessed jobs, absent
  recommendation, or legacy labels — `GET /api/jobs/recommendations/distribution`).
- Fixed semantic colors: green (apply), amber (consider), red (skip), gray (none).
- Zero-count buckets are hidden; empty dataset shows
  "No recommendations yet — process jobs to populate this chart."

## Application status chart

- First doughnut ("Applications by status"), top-left of the chart grid beside
  the recommendation chart:
  counts the current user's **non-deleted jobs** by application/tracking status
  (`GET /api/jobs/tracking-status/distribution`).
- **Not applied** (amber) leads the chart: one slice aggregating **every job that
  has not reached `applied` yet** — jobs with no application record
  (`not_applied`) plus the pre-submission statuses (`seen`, `preparing`,
  `ready_to_apply`). The legend therefore answers "how many jobs have I not
  applied to yet?", covering the whole pipeline rather than only tracked records.
- Then the five most important outcomes in fixed order — **Applied**
  (green), **Interview** (cyan), **Offer** (purple), **Accepted** (emerald),
  **Rejected** (red). Every remaining terminal status (`withdrawn`, `expired`)
  is folded into a single gray **Other statuses** slice so no tracked job is
  lost.
- Percentages use **all non-deleted jobs** as the denominator and the legend
  total reads "N total jobs". Zero-count slices are hidden; empty dataset shows
  "No jobs yet — import jobs to populate this chart."
- Counts are user-scoped and read-only; the endpoint creates no events.

## Sources table

- Server-side pagination (offset), default **10** rows, per-page selector in
  steps of 10 (10 / 20 / 30 / … / 100; changing it resets to page 1), search on
  name/normalized domain, sort by `job_count` (default `desc`), `name`, or
  `last_activity`.
- `Last activity` = newest job `created_at` for that source.
- Website column links to the actual canonical URL (no invented URLs).
- Responsive: cards collapse to a vertical list under 640px.

## Data flow

```mermaid
flowchart LR
  A[useSourceStats] --> B[GET /api/jobs/sources/stats]
  C[useSourceDistribution] --> D[GET /api/jobs/sources/distribution]
  R[useRecommendationDistribution] --> P[GET /api/jobs/recommendations/distribution]
  S[useApplicationStatusDistribution] --> T[GET /api/jobs/tracking-status/distribution]
  E[useSourcesList page/query/sort/page-size] --> F[GET /api/jobs/sources]
  B & D & P & T & F --> G[Dashboard widgets]
```
