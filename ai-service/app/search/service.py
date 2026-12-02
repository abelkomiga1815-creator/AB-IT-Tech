"""Runs all providers, handles their failures separately, caches answers and merges duplicates."""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Sequence

from app.core.cache import TTLCache

from .http import ProviderRateLimited, ProviderUnavailable
from .models import Paper, ProviderReport, ProviderStatus, SearchOutcome
from .providers import Provider

log = logging.getLogger(__name__)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# One initial attempt plus this many retries for transient failures (timeouts / unavailability).
# Rate limiting is respected: a provider that asks us to slow down is not retried.
MAX_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 0.5


def _title_key(title: str) -> str:
    return _NON_ALNUM.sub("", title.lower())


def merge_papers(papers: Sequence[Paper]) -> list[Paper]:
    """One record per work: same DOI, or same normalised title, means the same paper."""
    by_doi: dict[str, int] = {}
    by_title: dict[str, int] = {}
    merged: list[Paper] = []
    for paper in papers:
        title_key = _title_key(paper.title)
        index = by_doi.get(paper.doi) if paper.doi else None
        if index is None and title_key:
            index = by_title.get(title_key)
        if index is None:
            merged.append(paper)
            index = len(merged) - 1
        else:
            merged[index] = merged[index].merged_with(paper)
        current = merged[index]
        if current.doi:
            by_doi[current.doi] = index
        if title_key:
            by_title[title_key] = index
    return merged


class SearchService:
    def __init__(
        self,
        providers: Sequence[Provider],
        cache: TTLCache[list[Paper]],
        provider_timeout: float = 10.0,
        max_total_results: int = 200,
        max_pages_per_provider: int = 1,
    ):
        self._providers = list(providers)
        self._cache = cache
        # hard ceiling per provider call, on top of the HTTP client's own timeout
        self._call_timeout = provider_timeout + 2.0
        self._max_attempts = MAX_ATTEMPTS
        self._backoff_base = BACKOFF_BASE_SECONDS
        # Hard ceiling on collected papers per analysis so a single run cannot
        # issue unlimited requests or consume unbounded memory.
        self._max_total_results = max_total_results
        # Number of pages to request per provider per query (1 = single page).
        self._max_pages_per_provider = max_pages_per_provider

    async def search(self, queries: Sequence[str], limit_per_provider: int) -> SearchOutcome:
        outcome = SearchOutcome(queries=list(queries))
        if not queries or not self._providers:
            return outcome
        results = await asyncio.gather(*(self._run_provider(p, queries, limit_per_provider) for p in self._providers))
        collected: list[Paper] = []
        for papers, report in results:
            collected.extend(papers)
            outcome.providers.append(report)
            outcome.parsed_records += report.papers_found
            outcome.raw_provider_records += report.papers_found
        outcome.papers = merge_papers(collected)
        # Cap the total collected papers so a single run stays bounded.
        if len(outcome.papers) > self._max_total_results:
            outcome.papers = outcome.papers[: self._max_total_results]
        return outcome

    async def _run_provider(
        self, provider: Provider, queries: Sequence[str], limit: int
    ) -> tuple[list[Paper], ProviderReport]:
        papers: list[Paper] = []
        raw_record_count = 0
        failure: ProviderStatus | None = None
        message = ""
        for query in queries:  # one query after the other: polite to the provider's rate limits
            key = (provider.name, query, limit)
            cached = self._cache.get(key)
            if cached is not None:
                raw_record_count += len(cached)
                papers.extend(cached)
                continue
            found, provider_error = await self._fetch_with_retries(provider, query, limit)
            if provider_error is not None:
                failure, message = provider_error
                break
            raw_record_count += len(found)
            self._cache.set(key, found)
            papers.extend(found)

        papers = merge_papers(papers)
        if failure is not None:
            suffix = f" {len(papers)} paper(s) were obtained before the problem." if papers else ""
            return papers, ProviderReport(provider.name, failure, raw_record_count, message + suffix)
        if not papers:
            return papers, ProviderReport(provider.name, ProviderStatus.NO_RESULTS, 0,
                                          "The provider answered but found no matching papers.")
        return papers, ProviderReport(provider.name, ProviderStatus.OK, raw_record_count)

    async def _fetch_with_retries(
        self, provider: Provider, query: str, limit: int
    ) -> tuple[list[Paper] | None, tuple[ProviderStatus, str] | None]:
        """Fetch one query, retrying transient failures with exponential backoff.

        Rate limiting (429) is respected: it is never retried and stops further queries for that
        provider. Transient failures (timeouts, unavailability) are retried up to ``_max_attempts``.
        """
        last_exc: Exception | None = None
        for attempt in range(self._max_attempts):
            try:
                found = await asyncio.wait_for(provider.search(query, limit), timeout=self._call_timeout)
                return found, None
            except ProviderRateLimited:
                # Respect the provider's rate limit: back off, do not retry this query.
                log.warning("Provider %s rate limited on query %r", provider.name, query)
                return None, (ProviderStatus.RATE_LIMITED, "The provider asked us to slow down.")
            except asyncio.TimeoutError as exc:
                last_exc = exc
                if attempt < self._max_attempts - 1:
                    delay = self._backoff_base * (2 ** attempt)
                    log.warning("Provider %s timed out on query %r (attempt %d/%d), retrying in %.1fs",
                                provider.name, query, attempt + 1, self._max_attempts, delay)
                    await asyncio.sleep(delay)
                    continue
                log.warning("Provider %s timed out after %d attempts on query %r",
                            provider.name, self._max_attempts, query)
                return None, (ProviderStatus.UNAVAILABLE, "The provider did not answer in time.")
            except ProviderUnavailable as exc:
                last_exc = exc
                if attempt < self._max_attempts - 1:
                    delay = self._backoff_base * (2 ** attempt)
                    log.warning("Provider %s unavailable on query %r (attempt %d/%d): %s, retrying in %.1fs",
                                provider.name, query, attempt + 1, self._max_attempts, exc, delay)
                    await asyncio.sleep(delay)
                    continue
                log.warning("Provider %s unavailable after %d attempts on query %r",
                            provider.name, self._max_attempts, query)
                return None, (ProviderStatus.UNAVAILABLE, "The provider could not be reached or returned an error.")
            except Exception:  # a bug in one provider must not take the whole analysis down
                log.exception("Unexpected error in provider %s on query %r", provider.name, query)
                return None, (ProviderStatus.UNAVAILABLE, "Unexpected error while querying the provider.")
        return None, (ProviderStatus.UNAVAILABLE, "The provider did not answer in time.")
