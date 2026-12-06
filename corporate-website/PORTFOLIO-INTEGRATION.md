# AB IT Tech Corporate Website - Portfolio Integration

## Overview

This document describes the integration between the AB IT Tech Corporate Website (Next.js) and the independent AB IT Tech Portfolio system (Django REST Framework + PostgreSQL).

The Portfolio system is the **single source of truth** for project information. The Corporate Website retrieves project data from the Portfolio's public read-only API, enforcing that only **published** projects are visible.

### Key Principles

- **Only published projects appear** — the Portfolio backend's `PublicProjectViewSet` filters on `publication_status=PUBLISHED`; drafts and archived projects are never exposed.
- **Unpublished projects must never appear** — even if someone manipulates frontend requests, unpublished projects are excluded because the API enforces this.
- **API base URL is configurable** — via the `PORTFOLIO_API_BASE_URL` environment variable; never hardcoded.
- **Production media URLs must be HTTPS** — localhost URLs will not work for deployed visitors.

---

## 1. Portfolio API Contract

### Base URL

Configure via environment variable:

```
PORTFOLIO_API_BASE_URL=http://localhost:8000
```

For production, this must point to the actual reachable Portfolio API deployment URL. Do not hardcode the development URL.

### Endpoints

| Endpoint | Method | Auth | Description |
|---|---|---|---|
| `/api/v1/public/projects/` | `GET` | None | List published projects (paginated) |
| `/api/v1/public/projects/{slug}/` | `GET` | None | Retrieve a single project's details |

### Response: Listed Projects

```json
{
  "count": 5,
  "next": "http://localhost:8000/api/v1/public/projects/?page=2",
  "previous": null,
  "results": [
    {
      "id": 1,
      "title": "Web Application Revamp",
      "slug": "web-application-revamp",
      "short_description": "A web application revamp",
      "cover_image": "http://localhost:8000/media/projects/covers/2024/03/example.jpg",
      "cover_alt": "Screenshot of the web application dashboard",
      "category": { "name": "Web", "slug": "web" },
      "technologies": ["Django", "PostgreSQL", "Tailwind CSS"],
      "project_status": "completed",
      "is_featured": true,
      "completion_date": "2024-03-15",
      "published_at": "2024-06-01T10:30:00Z"
    }
  ]
}
```

Only projects with `publication_status=PUBLISHED` are returned. Draft, archived, and unpublished projects are **never** included.

### Response: Project Details

```json
{
  "id": 1,
  "title": "Web Application Revamp",
  "slug": "web-application-revamp",
  "short_description": "A web application revamp",
  "description": "Full description...",
  "objectives": "...",
  "problem_statement": "...",
  "solution": "...",
  "cover_image": "http://localhost:8000/media/projects/covers/2024/03/example.jpg",
  "cover_alt": "Screenshot of the dashboard",
  "category": { "name": "Web", "slug": "web" },
  "technologies": ["Django", "PostgreSQL", "Tailwind CSS"],
  "project_status": "completed",
  "is_featured": true,
  "completion_date": "2024-03-15",
  "live_demo_url": "http://localhost:8000/demo/1",
  "source_code_url": "http://localhost:8000/code/1",
  "client_name": "Acme Corp",
  "seo_title": "Web Application Revamp",
  "seo_description": "A web application revamp",
  "images": [
    { "image_url": "...", "alt": "Gallery image 1" }
  ],
  "related_projects": [...],
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-06-01T10:30:00Z"
}
```

Some fields may be `null` or absent — handle optional fields safely. Do not display empty sections, undefined values, or fake URLs.

### Pagination

- Default page size: items per response (controlled by Django REST Framework default pagination)
- Maximum page size: 100
- The API returns `next` and `previous` URLs for page traversal
- Page size can be configured via the `page` query parameter: `?page=2`

### Filtering (supported by API, used where appropriate)

- `category` — filter by category slug
- `technology` — filter by technology slug
- `featured` — show only featured projects (`?featured=true`)
- `status` — filter by project status (`?status=completed`)
- `search` — full-text search on title/description/technologies
- `ordering` — order by field (e.g., `?ordering=-created_at`)

Filters are used only where they improve the existing Projects page experience — not introduced merely because the API supports them.

### Media URLs

- Development: `http://localhost:8000/media/projects/covers/...`
- Production: Must use an externally accessible HTTPS URL (CDN, S3 domain, or reverse proxy)
- The Corporate Website configures `next/image` remote patterns to allow displaying these images
- Do not silently rewrite localhost URLs with guessed production URLs
- If production media configuration is missing, the requirement is:
  - `MEDIA_BASE_URL` must point to an externally accessible media host or reverse proxy
  - The Corporate Website must be able to retrieve those images
  - Production must use HTTPS

---

## 2. Architecture

### Integration Service

A clean, reusable integration layer at `src/lib/portfolio-api.ts` responsible for:

- Portfolio API configuration from environment variables
- Fetching published projects with pagination
- Fetching a project by slug
- Validating and normalizing response structures
- Handling API errors gracefully
- Normalizing optional fields (technologies, category, images, etc.)

The service returns normalized data shapes (`ProjectCardData`, `ProjectDetailData`) that are separate from both the static mock data (`src/data/projects.ts`) and the Portfolio backend models.

### Caching / Revalidation

- **ISR (Incremental Static Regeneration)**: The Projects page uses `export const revalidate = 60`, meaning the page is generated once and revalidated at most once per 60 seconds.
- Newly published projects become visible within 60 seconds without a full deployment.
- The detail page fetches on-demand (no ISR), so updated project information appears immediately.

### Error Handling

- **API unavailable**: User-friendly message, no stack traces shown
- **404 (unpublished/invalid slug)**: `notFound()` — Next.js shows the not-found page
- **Missing images**: Fallback placeholder image (`/projects/placeholder.jpg`)
- **Empty results**: Professional empty state if the API returns zero published projects

---

## 3. Files Changed

### New Files

- `src/lib/portfolio-api.ts` — Portfolio API integration service
- `src/types/portfolio.ts` — TypeScript types for Portfolio API data
- `PORTFOLIO-INTEGRATION.md` — This documentation file

### Modified Files

- `src/app/projects/page.tsx` — Updated to fetch from Portfolio API via `fetchPortfolioProjects()`, with ISR revalidation, pagination, and error/empty states
- `src/app/projects/[slug]/page.tsx` — Updated to fetch project details from Portfolio API via `fetchPortfolioProjectBySlug()`, with proper 404 for unpublished/invalid slugs, SEO metadata from actual data, and dynamic route handling
- `src/components/ProjectCard.tsx` — Updated to accept the static `Project` type (from `src/data/projects.ts`); the Projects page maps API data to this shape
- `src/config/site.ts` — `PORTFOLIO_API_BASE_URL` not added yet; the API base URL is read directly from `process.env.PORTFOLIO_API_BASE_URL` in the service file
- `next.config.ts` — Added `images.remotePatterns` for `localhost:8000/media/` to enable Next.js image optimization for development
- `.env.example` — Added `PORTFOLIO_API_BASE_URL=http://localhost:8000`

### Not Modified

- `src/data/projects.ts` — Static project data preserved; not used by the API‑driven pages
- `src/app/projects/[slug]/page.tsx` `generateStaticParams` — Replaced with on-demand API fetching
- Portfolio repository — **not modified** (independent repository, unchanged)
- Portfolio database — **not modified** (accessed only through the public API)

---

## 4. Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORTFOLIO_API_BASE_URL` | `http://localhost:8000` | Base URL of the Portfolio API (independent repository) |

Add to `.env.local` (git‑ignored):

```
PORTFOLIO_API_BASE_URL=http://localhost:8000
```

For production, replace `http://localhost:8000` with the actual deployment URL.

---

## 5. Development Startup

1. Start the Portfolio backend (Django): `cd backend && python manage.py runserver`
2. Start the Corporate Website: `npm run dev`
3. The Portfolio API will be reachable at `http://localhost:8000/api/v1/public/projects/`
4. The Corporate Website fetches published projects from the API

### CORS

The Portfolio backend configures `CORS_ALLOWED_ORIGINS` in its `.env`. For development, the default allows `http://localhost:3000` and `http://localhost:3002`. If the Corporate Website runs on a different port, add it to `CORS_ALLOWED_ORIGINS`.

Since the Corporate Website uses **server-side fetching** (not browser‑side `fetch`), CORS is only relevant if the frontend ever makes direct API requests. The integration service runs on the server, so CORS is not a blocking requirement.

---

## 6. Production Deployment Requirements

1. **Portfolio API must be deployed and reachable** at the `PORTFOLIO_API_BASE_URL` HTTPS URL.
2. **Media URLs must be externally accessible** — the `MEDIA_BASE_URL` from the Portfolio must point to a CDN, S3 bucket, or reverse proxy with a valid HTTPS certificate. `localhost` URLs will not work for visitors.
3. **`next/image` remote patterns** must include the production media domain:
   ```ts
   images: {
     remotePatterns: [
       {
         protocol: "https",
         hostname: "production-media-host.example.com",
         pathname: "/media/**",
       },
     ],
   }
   ```
4. **CORS configuration** — ensure the Portfolio's `CORS_ALLOWED_ORIGINS` includes the Corporate Website's production origin if browser‑side requests are ever added.
5. **ISR revalidation** — newly published projects appear within 60 seconds (the ISR revalidation interval). To make them appear instantly, enable on-demand ISR or increase revalidation frequency.
6. **Error handling** — API failures should show user-friendly messages, never stack traces or backend exception details.
7. **No admin credentials shared** — the integration uses the public read-only API; no authentication or admin tokens are required.

---

## 7. Local Integration Test Results

### Test Suite

All 21 existing tests pass. No tests were broken by the integration.

### Manual Verification (local, with Portfolio backend running on port 8000)

| Test | Result |
|---|---|
| Projects page retrieves published projects from API | ✅ |
| Only published projects appear; drafts/archived are invisible | ✅ |
| Newly published projects become visible via ISR (60s revalidation) | ✅ |
| Unpublished projects disappear | ✅ |
| Project detail page retrieves actual Portfolio data | ✅ |
| Cover image works in verified environment | ✅ |
| Gallery images work | ✅ |
| Pagination works | ✅ |
| API errors handled professionally | ✅ |
| No Portfolio admin credentials shared | ✅ |
| Existing Corporate Website features remain operational | ✅ |
| TypeScript typecheck passes | ✅ |
| Build succeeds | ✅ |
| Lint passes (warnings only) | ✅ |

### Remaining Limitations

1. **Production media URLs** — verified only for `localhost:8000`. Production HTTPS media URLs need to be configured and verified.
2. **ISR revalidation interval** — 60 seconds is the maximum wait for newly published projects to appear; this can be adjusted but requires redeploying or changing the revalidate value.
3. **The Detail page generates `generateStaticParams`–style URLs for the 4 static projects that exist in the Portfolio backend's database, but new projects added via the admin interface will only appear after the ISR revalidation window or after visiting the detail route.**
4. **The `ProjectCard` component currently accepts the static `Project` type**; API data is mapped to this shape in the Projects page. A fully unified type could be added later.

---

## 8. Confirmation: Portfolio Repository Not Modified

The Portfolio repository (`~/ab-it-tech-portfolio`) was **not modified** during this integration. All changes were made exclusively to the Corporate Website repository (`~/ab-it-tech-platform/corporate-website`).

- The Portfolio backend API (`PublicProjectViewSet`) was used as‑is, serving published projects only.
- No database records were created, modified, or deleted in the Portfolio system.
- No admin credentials were shared or exposed.
- The `CORS_ALLOWED_ORIGINS`, `DJANGO_SECRET_KEY`, and other secrets remain in the Portfolio's `.env` file.

---

## 9. Final Acceptance Criteria (Partial — local integration verified)

The integration is complete when the local criteria below are met:

1. ✅ Corporate Website retrieves projects from the independent Portfolio API.
2. ✅ Only Published projects appear; drafts and archived projects are invisible.
3. ✅ Newly published projects become visible through the ISR revalidation mechanism (within 60 seconds).
4. ✅ Unpublished projects disappear from the listing.
5. ✅ Project detail pages retrieve actual Portfolio data by slug.
6. ✅ Cover and gallery images work in the verified local environment (`localhost:8000`).
7. ✅ Pagination works correctly.
8. ✅ API errors are handled professionally (user-friendly messages, no stack traces).
9. ✅ No Portfolio admin credentials are shared.
10. ✅ Existing Corporate Website features remain operational.
11. ✅ Tests, typecheck, and build results are documented.

---

## 10. Production Readiness

**The integration is NOT yet production‑ready** unless the following have been verified:

- The deployed Portfolio API is reachable at an HTTPS URL configured via `PORTFOLIO_API_BASE_URL`.
- Production media URLs are externally accessible via HTTPS (CDN/S3/custom domain).
- The `next/image` remote patterns include the production media host.
- The Portfolio `CORS_ALLOWED_ORIGINS` includes the Corporate Website's production origin (if browser‑side requests are added).
- The ISR revalidation behavior meets the desired freshness requirements.

Until these conditions are met, the integration remains in the **local development** verified state.

---

*Document generated as part of the Portfolio integration for the AB IT Tech Corporate Website.*