from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from urllib.parse import quote_plus

from app.nlp.context import build_context
from app.nlp.text import content_tokens


PLATFORMS = ("youtube", "tiktok", "instagram", "facebook", "github")


@dataclass(frozen=True)
class InnovationQuery:
    query: str
    angle: str
    reason: str


@dataclass(frozen=True)
class PlatformDiscovery:
    search_queries: tuple[InnovationQuery, ...]
    hashtags: tuple[str, ...]
    search_url: str


@dataclass(frozen=True)
class InnovationDiscovery:
    generation_status: str
    project_context: dict[str, str]
    platforms: dict[str, PlatformDiscovery]
    generated_at: str
    metadata: dict[str, str | int | bool]


def _domain_phrases(title: str, description: str) -> list[str]:
    text = f"{title} {description}".lower()
    phrases: list[str] = []
    rules = (
        ("concrete curing", ("concrete curing", "curing chamber")),
        ("concrete curing", ("concrete", "curing")),
        ("poultry brooding", ("chick", "brooder", "poultry", "brooding")),
        ("smart irrigation", ("irrigation", "soil moisture")),
        ("automation", ("automation", "automated")),
    )
    for phrase, terms in rules:
        if any(term in text for term in terms):
            if phrase not in phrases:
                phrases.append(phrase)
    if not phrases:
        title_tokens = [token for token in content_tokens(title) if len(token) > 3][:4]
        if title_tokens:
            phrases.append(" ".join(title_tokens))
        else:
            phrases.append(title.strip())
    return phrases


def _capability_phrases(title: str, description: str) -> list[str]:
    text = f"{title} {description}".lower()
    found: list[str] = []
    terms = (
        ("automatic temperature regulation", ("automatic temperature", "temperature regulation", "regulated automatically")),
        ("automatic temperature control", ("temperature control", "temperature controller")),
        ("soil moisture sensing", ("soil moisture",)),
        ("automatic irrigation control", ("automatic irrigation", "control water", "water supply")),
        ("feedback control", ("feedback", "pid")),
        ("IoT monitoring", ("iot", "monitoring")),
        ("microcontroller implementation", ("arduino", "esp32", "raspberry pi", "microcontroller")),
    )
    for phrase, indicators in terms:
        if any(indicator in text for indicator in indicators) and phrase not in found:
            found.append(phrase)
    return found


def _dedupe(items: list[InnovationQuery]) -> tuple[InnovationQuery, ...]:
    seen: set[str] = set()
    result: list[InnovationQuery] = []
    for item in items:
        key = " ".join(item.query.lower().split())
        if key not in seen:
            seen.add(key)
            result.append(item)
    return tuple(result[:8])


def _platform_url(platform: str, query: str) -> str:
    encoded = quote_plus(query)
    destinations = {
        "youtube": f"https://www.youtube.com/results?search_query={encoded}",
        "tiktok": f"https://www.tiktok.com/search?q={encoded}",
        "instagram": f"https://www.instagram.com/explore/search/keyword/?q={encoded}",
        "facebook": f"https://www.facebook.com/search/top/?q={encoded}",
        "github": f"https://github.com/search?q={encoded}&type=repositories",
    }
    return destinations[platform]


def generate_innovation_discovery(title: str, description: str | None) -> InnovationDiscovery:
    title = title.strip()
    description = description.strip() if description else ""
    context = build_context(title, description or None)
    domain = _domain_phrases(title, description)
    capabilities = _capability_phrases(title, description)

    domain_text = domain[0]
    capability = capabilities[0] if capabilities else "practical implementation"
    secondary = capabilities[1] if len(capabilities) > 1 else None

    youtube_items = [
        InnovationQuery(f"{domain_text} {capability} project", "Direct implementation", "Find complete projects implementing the same intended function."),
        InnovationQuery(f"{domain_text} prototype demonstration", "Prototype demonstration", "Find working demonstrations and prototype build methods."),
        InnovationQuery(f"{domain_text} system architecture tutorial", "Architecture", "Find component layouts and system walkthroughs."),
        InnovationQuery(f"{domain_text} sensor feedback control", "Components and control", "Find practical sensing and feedback-control implementations."),
        InnovationQuery(f"{domain_text} real-world testing", "Evaluation", "Find practical testing, calibration, or operating-condition demonstrations."),
    ]
    tiktok_items = [
        InnovationQuery(f"{domain_text} {capability} project", "Direct implementation", "Find short demonstrations of comparable student or DIY projects."),
        InnovationQuery(f"{domain_text} prototype", "Prototype", "Discover compact build and assembly demonstrations."),
        InnovationQuery(f"{domain_text} DIY {capability}", "DIY implementation", "Find creator-style implementation ideas."),
        InnovationQuery(f"{domain_text} automation", "Automation", "Find concise examples of automated operation."),
    ]
    instagram_items = [
        InnovationQuery(f"{domain_text} project showcase", "Project showcase", "Find engineering prototypes and project presentations."),
        InnovationQuery(f"{domain_text} prototype innovation", "Innovation", "Discover alternative physical or software implementations."),
        InnovationQuery(f"{domain_text} {capability} system", "Technical implementation", "Find implemented components and system configurations."),
        InnovationQuery(f"{domain_text} engineering project", "Student engineering", "Find comparable student and maker engineering work."),
    ]
    facebook_items = [
        InnovationQuery(f"{domain_text} project group implementation", "Project community", "Find community discussions about comparable implementations."),
        InnovationQuery(f"{domain_text} DIY {capability}", "DIY experience", "Find practical build discussions and local project-sharing communities."),
        InnovationQuery(f"{domain_text} prototype alternative solution", "Alternative solution", "Find alternative approaches shared by practical users."),
        InnovationQuery(f"{domain_text} testing and project implementation", "Real-world implementation", "Find implementation experiences and testing discussions."),
    ]
    github_items = [
        InnovationQuery(f"{domain_text} {capability} open source", "Open-source implementation", "Find repositories implementing the intended function."),
        InnovationQuery(f"{domain_text} sensor control", "Control subsystem", "Find sensing and control code that may be reusable."),
        InnovationQuery(f"{domain_text} microcontroller prototype", "Prototype architecture", "Find hardware-controller projects and supporting code."),
        InnovationQuery(f"{domain_text} feedback control algorithm", "Algorithm", "Find feedback and control implementations."),
        InnovationQuery(f"{domain_text} automation system", "Alternative architecture", "Find alternative system integrations and open-source designs."),
    ]
    if secondary:
        github_items.append(InnovationQuery(f"{domain_text} {secondary}", "Technical variant", "Explore an explicitly supported technical variant from the project context."))

    def platform(name: str, items: list[InnovationQuery], hashtags: tuple[str, ...] = ()) -> PlatformDiscovery:
        queries = _dedupe(items)
        primary = queries[0].query if queries else domain_text
        return PlatformDiscovery(queries, hashtags, _platform_url(name, primary))

    platforms = {
        "youtube": platform("youtube", youtube_items),
        "tiktok": platform(
            "tiktok",
            tiktok_items,
            (
                f"#{''.join(word.title() for word in domain_text.split())}"[:60],
                "#EngineeringProjects",
                "#AutomationProject",
            ),
        ),
        "instagram": platform(
            "instagram",
            instagram_items,
            (
                f"#{''.join(word.title() for word in domain_text.split())}"[:60],
                "#EngineeringPrototype",
                "#InnovationProject",
            ),
        ),
        "facebook": platform("facebook", facebook_items),
        "github": platform("github", github_items),
    }

    main_problem = "Manual or limited control of the proposed process"
    intended_function = capability
    if "temperature" in f"{title} {description}".lower():
        main_problem = "Manual temperature regulation" if "manual" in f"{title} {description}".lower() else "Inconsistent or unautomated temperature control"
        intended_function = "Automatic temperature regulation"
    if "irrigation" in f"{title} {description}".lower():
        main_problem = "Manual or poorly scheduled water supply"
        intended_function = "Automatic soil-moisture-based irrigation control"

    project_context = {
        "problemDomain": domain_text,
        "mainProblem": main_problem,
        "intendedFunction": intended_function,
    }
    result = InnovationDiscovery(
        generation_status="generated",
        project_context=project_context,
        platforms=platforms,
        generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        metadata={
            "descriptionProvided": bool(description),
            "generationMethod": "context_rules",
            "externalDiscoveryPerformed": False,
            "queryCount": sum(len(p.search_queries) for p in platforms.values()),
        },
    )
    return result


def innovation_discovery_to_api(discovery: InnovationDiscovery) -> dict:
    return {
        "generationStatus": discovery.generation_status,
        "projectContext": discovery.project_context,
        "platforms": {
            name: {
                "searchQueries": [
                    {"query": item.query, "angle": item.angle, "reason": item.reason}
                    for item in platform.search_queries
                ],
                "hashtags": list(platform.hashtags),
                "searchUrl": platform.search_url,
            }
            for name, platform in discovery.platforms.items()
        },
        "generatedAt": discovery.generated_at,
        "metadata": discovery.metadata,
    }
