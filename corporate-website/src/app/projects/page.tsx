import type { Metadata } from "next";
import { PageHero } from "@/components/PageHero";
import { ProjectCard } from "@/components/ProjectCard";
import { fetchPortfolioProjects } from "@/lib/portfolio-api";

export const metadata: Metadata = { title: "Projects" };

export default async function ProjectsPage() {
  const { data, next, count } = await fetchPortfolioProjects();

  const projectCards = data.map((project): ProjectCardProps => ({
    slug: project.slug,
    title: project.title,
    summary: project.short_description,
    category: project.category?.name || "Web",
    outcome: "",
    description: "",
    technologies: project.technologies,
    image: project.cover_image || "/projects/placeholder.jpg",
  }));

  return (
    <>
      <PageHero title="Projects" intro="A selection of the solutions we have delivered." />
      <section className="section">
        <div className="container">
          <div className="grid grid-3">
            {projectCards.map((project) => (
              <ProjectCard key={project.slug} project={project} />
            ))}
          </div>
        </div>
      </section>
      {next && (
        <nav aria-label="Projects pagination" className="mt-8">
          <div className="container">
            <p className="text-sm text-muted">
              {count} published projects{" "}
              {next !== null ? (
                "· more available via pagination"
              ) : (
                "· all projects shown"
              )}
            </p>
          </div>
        </nav>
      )}
    </>
  );
}
export const revalidate = 60; // ISR: revalidate at most once per 60 seconds

interface ProjectCardProps {
  slug: string;
  title: string;
  summary: string;
  category: string;
  outcome: string;
  description: string;
  technologies: string[];
  image: string;
}