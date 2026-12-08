/**
 * Portfolio API integration service.
 *
 * Fetches published projects from the independent Portfolio backend.
 * The Portfolio API base URL is configured via the
 * PORTFOLIO_API_BASE_URL environment variable (e.g.
 * http://localhost:8000 or a production deployment URL).
 *
 * This service enforces the publication rule: only projects with
 * publication_status="published" are returned, because the Portfolio
 * backend's PublicProjectViewSet filters on publication_status=PUBLISHED.
 * Unpublished or archived projects can never appear, even if someone
 * manipulates frontend requests.
 */



const PORTFOLIO_API_BASE_URL =
  process.env.PORTFOLIO_API_BASE_URL ?? "http://localhost:8002";

if (!PORTFOLIO_API_BASE_URL) {
  throw new Error("PORTFOLIO_API_BASE_URL environment variable is not set.");
}

/** Build the full base path for API calls. */
function apiBase(): string {
  // Strip trailing slash so we can always append without double slashes.
  return PORTFOLIO_API_BASE_URL.replace(/\/$/, "");
}

/** Normalize an optional string – return null for empty/null/whitespace. */
function norm(s: string | null | undefined): string | null {
  if (s === null || s === undefined || s.trim() === "") return null;
  return s;
}

/** Normalize the technologies array from the API response. */
function normalizeTechnologies(techList: unknown): string[] {
  if (techList === undefined || techList === null) return [];
  if (Array.isArray(techList)) {
    return techList
      .map((t) => (typeof t === "string" ? t.trim() : String(t)).trim())
      .filter((t) => t !== "");
  }
  return [];
}

/** Normalize the category object from the API response. */
function normalizeCategory(cat: unknown): { name: string; slug: string } | null {
  if (!cat) return null;
  const name = (cat as { name: unknown }).name as string | null;
  const slug = (cat as { slug: unknown }).slug as string | null;
  return {
    name: name !== null ? name : "Unknown",
    slug: slug !== null ? slug : "unknown",
  };
}

/**
 * Response shape for the paginated projects listing.
 *
 * Matches the Portfolio API structure:
 * {
 *   count: number,
 *   next: string | null,
 *   previous: string | null,
 *   results: [ProjectCardData, ...]
 * }
 */
export interface PortfolioListingResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: ProjectCardData[];
}

/** Data shape for a project card – only the fields we need for the list view. */
export interface ProjectCardData {
  id: number;
  title: string;
  slug: string;
  short_description: string;
  cover_image: string | null;
  cover_alt: string | null;
  category: { name: string; slug: string } | null;
  technologies: string[];
  project_status: string;
  is_featured: boolean;
  completion_date: string | null;
  published_at: string | null;
}

/** Response shape for a single project detail endpoint. */
export interface PortfolioDetailResponse {
  id: number;
  title: string;
  slug: string;
  short_description: string;
  description: string | null;
  objectives: string | null;
  problem_statement: string | null;
  solution: string | null;
  cover_image: string | null;
  cover_alt: string | null;
  category: { name: string; slug: string } | null;
  technologies: string[];
  project_status: string;
  is_featured: boolean;
  completion_date: string | null;
  live_demo_url: string | null;
  source_code_url: string | null;
  client_name: string | null;
  seo_title: string | null;
  seo_description: string | null;
  images: Array<{
    image_url: string | null;
    alt: string | null;
  } | null> | null;
  related_projects: ProjectCardData[];
  created_at: string | null;
  updated_at: string | null;
}

/**
 * Fetch the paginated list of published projects from the Portfolio API.
 *
 * Returns normalized data plus pagination metadata.
 */
export async function fetchPortfolioProjects(
  path: string = "/api/v1/public/projects/",
): Promise<{
  data: ProjectCardData[];
  next: string | null;
  previous: string | null;
  count: number;
}> {
  const url = apiBase() + path;
  const urlStringForError = url;
  const response = await fetch(url, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
  });

  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(
      `Portfolio API request failed ${response.status} at ${new URL(urlStringForError).origin}${
        new URL(urlStringForError).pathname
      }: ${problem.detail || response.statusText}`,
    );
  }

  const body: PortfolioListingResponse = await response.json();

  // Normalize results into our internal card shape.
  const cardData = body.results.map((project): ProjectCardData => ({
    id: project.id,
    title: project.title,
    slug: project.slug,
    short_description: project.short_description,
    cover_image: project.cover_image ?? null,
    cover_alt: project.cover_alt ?? null,
    category: normalizeCategory(project.category),
    technologies: normalizeTechnologies(project.technologies),
    project_status: project.project_status,
    is_featured: project.is_featured ?? false,
    completion_date: norm(project.completion_date),
    published_at: norm(project.published_at),
  }));

  return {
    data: cardData,
    next: body.next ?? null,
    previous: body.previous ?? null,
    count: body.count ?? cardData.length,
  };
}

/** Fetch a single project's details by slug from the Portfolio API. */
export async function fetchPortfolioProjectBySlug(
  slug: string,
): Promise<ProjectDetailData> {
  const url = apiBase() + `/api/v1/public/projects/${slug}/`;
  const urlStringForError = url;
  const response = await fetch(url, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
  });

  if (response.status === 404) {
    throw new Error("not_found");
  }

  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(
      `Portfolio API request failed ${response.status} at ${new URL(urlStringForError).origin}${
        new URL(urlStringForError).pathname
      }: ${problem.detail || response.statusText}`,
    );
  }

  const body: PortfolioDetailResponse = await response.json();

  // Normalize images – each entry may have image_url and alt.
  interface ImageEntry {
    image_url: string | null;
    alt: string | null;
  }
  const normalizedImages: ImageEntry[] = [];
  if (body.images) {
    for (const img of body.images as Array<{ image_url: string | null; alt: string | null }>) {
      normalizedImages.push({
        image_url: img.image_url!,
        alt: norm(img.alt),
      });
    }
  }

  return {
    id: body.id,
    title: body.title,
    slug: body.slug,
    short_description: body.short_description,
    description: norm(body.description),
    objectives: norm(body.objectives),
    problem_statement: norm(body.problem_statement),
    solution: norm(body.solution),
    cover_image: body.cover_image ?? null,
    cover_alt: norm(body.cover_alt),
    category: normalizeCategory(body.category),
    technologies: normalizeTechnologies(body.technologies),
    project_status: body.project_status,
    is_featured: body.is_featured ?? false,
    completion_date: norm(body.completion_date),
    live_demo_url: norm(body.live_demo_url),
    source_code_url: norm(body.source_code_url),
    client_name: norm(body.client_name),
    seo_title: norm(body.seo_title),
    seo_description: norm(body.seo_description),
    images: normalizedImages,
    related_projects: body.related_projects || [],
    created_at: norm(body.created_at),
    updated_at: norm(body.updated_at),
  };
}

/** Build query string from optional filter/param objects. */
function buildQueryString(params: Record<string, string | number | boolean | undefined>): string {
  const entries: [string, string][] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null) {
      entries.push([key, `${encodeURIComponent(String(key))}=${encodeURIComponent(String(value))}`]);
    }
  }
  return entries.join("&");
}

/** Fetch a paginated, filtered list of published projects. */
export async function fetchPortfolioProjectsFiltered(
  params: {
    category?: string;
    technology?: string;
    featured?: boolean;
    status?: string;
    search?: string;
    page?: number;
  } = {},
): Promise<{
  data: ProjectCardData[];
  next: string | null;
  previous: string | null;
  count: number;
}> {
  const base = apiBase() + "/api/v1/public/projects/";
  const queryParams = {
    category: params.category,
    technology: params.technology,
    featured: params.featured ? "1" : undefined,
    status: params.status,
    search: params.search,
    page: params.page ?? 1,
  };

  const url = base + "?" + buildQueryString(queryParams);

  const urlStringForError = url;
  const response = await fetch(url, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
  });

  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error(
      `Portfolio API request failed ${response.status} at ${new URL(urlStringForError).origin}${
        new URL(urlStringForError).pathname
      }: ${problem.detail || response.statusText}`,
    );
  }

  const body: PortfolioListingResponse = await response.json();

  const cardData = body.results.map((project): ProjectCardData => ({
    id: project.id,
    title: project.title,
    slug: project.slug,
    short_description: project.short_description,
    cover_image: project.cover_image ?? null,
    cover_alt: project.cover_alt ?? null,
    category: normalizeCategory(project.category),
    technologies: normalizeTechnologies(project.technologies),
    project_status: project.project_status,
    is_featured: project.is_featured ?? false,
    completion_date: norm(project.completion_date),
    published_at: norm(project.published_at),
  }));

  return {
    data: cardData,
    next: body.next ?? null,
    previous: body.previous ?? null,
    count: body.count ?? cardData.length,
  };
}

/** The full project detail data shape returned by fetchPortfolioProjectBySlug. */
export interface ProjectDetailData {
  id: number;
  title: string;
  slug: string;
  short_description: string;
  description: string | null;
  objectives: string | null;
  problem_statement: string | null;
  solution: string | null;
  cover_image: string | null;
  cover_alt: string | null;
  category: { name: string; slug: string } | null;
  technologies: string[];
  project_status: string;
  is_featured: boolean;
  completion_date: string | null;
  live_demo_url: string | null;
  source_code_url: string | null;
  client_name: string | null;
  seo_title: string | null;
  seo_description: string | null;
  images: Array<{ image_url: string | null; alt: string | null }>;
  related_projects: ProjectCardData[];
  created_at: string | null;
  updated_at: string | null;
}