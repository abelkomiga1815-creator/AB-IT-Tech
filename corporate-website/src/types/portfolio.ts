/**
 * Types for the Portfolio API integration.
 *
 * These types mirror the public API response structure for published projects
 * and project details. They are kept separate from the static project data
 * types in `src/data/projects.ts` because the two sources have different
 * shapes and the Corporate Website must not use mock data.
 */

export interface PortfolioCategory {
  name: string;
  slug: string;
}

export interface PortfolioProjectCard {
  id: number;
  title: string;
  slug: string;
  short_description: string;
  cover_image: string | null;
  cover_alt: string | null;
  category: PortfolioCategory | null;
  technologies: string[];
  project_status: string;
  is_featured: boolean;
  completion_date: string | null;
  published_at: string | null;
}

export interface PortfolioProjectImage {
  image_url: string | null;
  alt: string | null;
}

export interface PortfolioProjectDetail {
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
  category: PortfolioCategory | null;
  technologies: string[];
  project_status: string;
  is_featured: boolean;
  completion_date: string | null;
  live_demo_url: string | null;
  source_code_url: string | null;
  client_name: string | null;
  seo_title: string | null;
  seo_description: string | null;
  images: PortfolioProjectImage[];
  related_projects: PortfolioProjectCard[];
  created_at: string | null;
  updated_at: string | null;
}