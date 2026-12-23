"""LIVE OpenAlex & CrossRef academic journal search + APA 7, IEEE, Harvard citation generator."""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Sequence

import httpx

from app.schemas.models import JournalArticle, JournalCitations

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
CROSSREF_WORKS_URL = "https://api.crossref.org/works"
POLITE_MAILTO = "halo@tuntasskripsi.id"
POLITE_USER_AGENT = f"TuntasSkripsi/0.1 (mailto:{POLITE_MAILTO})"
ETHICS_REMINDER = "Baca & pahami abstrak jurnal aslinya sebelum mengutip."

DOI_REGEX = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
TAG_STRIP_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")


class JournalUpstreamError(RuntimeError):
    """Raised when both OpenAlex and CrossRef upstream requests fail."""


def normalize_doi(raw_doi: Optional[str]) -> Optional[str]:
    """Normalize a raw DOI string and return None unless it matches a valid DOI format."""
    if not raw_doi:
        return None
    cleaned = raw_doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if cleaned.lower().startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
    cleaned = cleaned.rstrip(".,;)")
    if not DOI_REGEX.match(cleaned):
        return None
    return cleaned


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    unescaped = html.unescape(TAG_STRIP_RE.sub(" ", value))
    return WHITESPACE_RE.sub(" ", unescaped).strip()


def reconstruct_openalex_abstract(
    inverted_index: Optional[Dict[str, List[int]]],
    max_chars: int = 380,
) -> Optional[str]:
    """Rebuild readable abstract snippet from OpenAlex abstract_inverted_index."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return None
    positioned: List[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int):
                positioned.append((pos, word))
    if not positioned:
        return None
    positioned.sort(key=lambda item: item[0])
    text = _clean_text(" ".join(word for _, word in positioned))
    if not text:
        return None
    if len(text) > max_chars:
        return text[: max_chars - 3].rstrip() + "..."
    return text


def _split_author_name(full_name: str) -> tuple[str, List[str]]:
    cleaned = _clean_text(full_name)
    if not cleaned:
        return "Anonim", []
    if "," in cleaned:
        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
        surname = parts[0]
        given_tokens = parts[1].split() if len(parts) > 1 else []
        return surname, given_tokens
    tokens = cleaned.split()
    if len(tokens) == 1:
        return tokens[0], []
    return tokens[-1], tokens[:-1]


def _format_apa_author(full_name: str) -> str:
    surname, given_tokens = _split_author_name(full_name)
    initials = " ".join(f"{tok[0].upper()}." for tok in given_tokens if tok)
    return f"{surname}, {initials}".strip(", ") if initials else surname


def _format_ieee_author(full_name: str) -> str:
    surname, given_tokens = _split_author_name(full_name)
    initials = " ".join(f"{tok[0].upper()}." for tok in given_tokens if tok)
    return f"{initials} {surname}".strip() if initials else surname


def _surname_only(full_name: str) -> str:
    surname, _ = _split_author_name(full_name)
    return surname


def build_citations(
    title: str,
    authors: Sequence[str],
    year: Optional[int],
    journal_name: str,
    doi: str,
    ieee_index: int = 1,
) -> JournalCitations:
    """Generate deterministic APA 7, IEEE, and Harvard citations (reference + in-text)."""
    clean_title = _clean_text(title).rstrip(".")
    clean_journal = _clean_text(journal_name) or "Jurnal Ilmiah"
    author_list = [_clean_text(a) for a in authors if _clean_text(a)] or ["Anonim"]
    year_str = str(year) if year else "n.d."
    doi_url = f"https://doi.org/{doi}"

    # --- APA 7 ---
    apa_authors = [_format_apa_author(a) for a in author_list]
    if len(apa_authors) == 1:
        apa_author_str = apa_authors[0]
        apa_in_text = f"({_surname_only(author_list[0])}, {year_str})"
    elif len(apa_authors) == 2:
        apa_author_str = f"{apa_authors[0]}, & {apa_authors[1]}"
        apa_in_text = f"({_surname_only(author_list[0])} & {_surname_only(author_list[1])}, {year_str})"
    else:
        if len(apa_authors) <= 20:
            apa_author_str = ", ".join(apa_authors[:-1]) + f", & {apa_authors[-1]}"
        else:
            apa_author_str = ", ".join(apa_authors[:19]) + f", ... {apa_authors[-1]}"
        apa_in_text = f"({_surname_only(author_list[0])} et al., {year_str})"
    apa7_ref = f"{apa_author_str} ({year_str}). {clean_title}. {clean_journal}. {doi_url}"

    # --- IEEE ---
    ieee_authors = [_format_ieee_author(a) for a in author_list]
    if len(ieee_authors) == 1:
        ieee_author_str = ieee_authors[0]
    elif len(ieee_authors) == 2:
        ieee_author_str = f"{ieee_authors[0]} and {ieee_authors[1]}"
    elif len(ieee_authors) <= 6:
        ieee_author_str = ", ".join(ieee_authors[:-1]) + f", and {ieee_authors[-1]}"
    else:
        ieee_author_str = f"{ieee_authors[0]} et al."
    ieee_in_text = f"[{ieee_index}]"
    ieee_ref = f'[{ieee_index}] {ieee_author_str}, "{clean_title}," {clean_journal}, {year_str}, doi: {doi}.'

    # --- Harvard ---
    if len(apa_authors) == 1:
        harvard_author_str = apa_authors[0]
        harvard_in_text = f"({_surname_only(author_list[0])}, {year_str})"
    elif len(apa_authors) == 2:
        harvard_author_str = f"{apa_authors[0]} and {apa_authors[1]}"
        harvard_in_text = f"({_surname_only(author_list[0])} and {_surname_only(author_list[1])}, {year_str})"
    else:
        harvard_author_str = ", ".join(apa_authors[:-1]) + f" and {apa_authors[-1]}"
        harvard_in_text = f"({_surname_only(author_list[0])} et al., {year_str})"
    harvard_ref = (
        f"{harvard_author_str} ({year_str}) '{clean_title}', {clean_journal}. "
        f"Available at: {doi_url}."
    )

    return JournalCitations(
        apa7=apa7_ref,
        apa7InText=apa_in_text,
        ieee=ieee_ref,
        ieeeInText=ieee_in_text,
        harvard=harvard_ref,
        harvardInText=harvard_in_text,
    )


def _parse_openalex_item(item: Dict[str, Any], ieee_index: int) -> Optional[JournalArticle]:
    doi = normalize_doi(item.get("doi"))
    title = _clean_text(item.get("display_name") or item.get("title"))
    if not doi or not title:
        return None

    authors: List[str] = []
    for authorship in item.get("authorships") or []:
        author_obj = authorship.get("author") or {}
        name = _clean_text(author_obj.get("display_name"))
        if name:
            authors.append(name)

    primary_loc = item.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    journal_name = _clean_text(source_obj.get("display_name")) or "Jurnal Ilmiah"

    year = item.get("publication_year")
    year_int = int(year) if isinstance(year, int) else None
    cited_by = int(item.get("cited_by_count") or 0)
    openalex_url = item.get("id")
    abstract_snippet = reconstruct_openalex_abstract(item.get("abstract_inverted_index"))

    return JournalArticle(
        title=title,
        authors=authors or ["Anonim"],
        year=year_int,
        journalName=journal_name,
        doi=doi,
        doiUrl=f"https://doi.org/{doi}",
        openalexUrl=str(openalex_url) if openalex_url else None,
        citedByCount=cited_by,
        abstractSnippet=abstract_snippet,
        source="openalex",
        citations=build_citations(
            title=title,
            authors=authors or ["Anonim"],
            year=year_int,
            journal_name=journal_name,
            doi=doi,
            ieee_index=ieee_index,
        ),
    )


def _parse_crossref_item(item: Dict[str, Any], ieee_index: int) -> Optional[JournalArticle]:
    doi = normalize_doi(item.get("DOI"))
    titles = item.get("title") or []
    title = _clean_text(titles[0]) if titles else ""
    if not doi or not title:
        return None

    authors: List[str] = []
    for author_obj in item.get("author") or []:
        given = _clean_text(author_obj.get("given"))
        family = _clean_text(author_obj.get("family"))
        combined = f"{given} {family}".strip() or _clean_text(author_obj.get("name"))
        if combined:
            authors.append(combined)

    container_titles = item.get("container-title") or []
    journal_name = _clean_text(container_titles[0]) if container_titles else "Jurnal Ilmiah"

    year_int: Optional[int] = None
    for date_key in ("published-print", "published-online", "issued", "created"):
        parts = (item.get(date_key) or {}).get("date-parts") or []
        if parts and parts[0] and isinstance(parts[0][0], int):
            year_int = int(parts[0][0])
            break

    cited_by = int(item.get("is-referenced-by-count") or 0)
    raw_abstract = item.get("abstract")
    abstract_snippet = _clean_text(raw_abstract) if raw_abstract else None
    if abstract_snippet and len(abstract_snippet) > 380:
        abstract_snippet = abstract_snippet[:377].rstrip() + "..."

    return JournalArticle(
        title=title,
        authors=authors or ["Anonim"],
        year=year_int,
        journalName=journal_name,
        doi=doi,
        doiUrl=f"https://doi.org/{doi}",
        openalexUrl=None,
        citedByCount=cited_by,
        abstractSnippet=abstract_snippet,
        source="crossref",
        citations=build_citations(
            title=title,
            authors=authors or ["Anonim"],
            year=year_int,
            journal_name=journal_name,
            doi=doi,
            ieee_index=ieee_index,
        ),
    )


def _query_openalex(
    client: httpx.Client,
    query: str,
    limit: int,
    year_from: Optional[int],
    sort_by: str,
) -> List[Dict[str, Any]]:
    filters = ["has_doi:true"]
    if year_from is not None:
        filters.append(f"publication_year:>={year_from}")

    params: Dict[str, Any] = {
        "search": query,
        "filter": ",".join(filters),
        "per-page": min(max(limit * 3, 10), 25),
        "mailto": POLITE_MAILTO,
    }
    if sort_by == "newest":
        params["sort"] = "publication_year:desc"
    elif sort_by == "most_cited":
        params["sort"] = "cited_by_count:desc"

    response = client.get(OPENALEX_WORKS_URL, params=params)
    response.raise_for_status()
    payload = response.json()
    return list(payload.get("results") or [])


def _query_crossref(
    client: httpx.Client,
    query: str,
    limit: int,
    year_from: Optional[int],
    sort_by: str,
) -> List[Dict[str, Any]]:
    filters = ["type:journal-article"]
    if year_from is not None:
        filters.append(f"from-pub-date:{year_from}-01-01")

    params: Dict[str, Any] = {
        "query": query,
        "rows": min(max(limit * 2, 10), 20),
        "filter": ",".join(filters),
        "mailto": POLITE_MAILTO,
    }
    if sort_by == "newest":
        params["sort"] = "published"
        params["order"] = "desc"
    elif sort_by == "most_cited":
        params["sort"] = "is-referenced-by-count"
        params["order"] = "desc"

    response = client.get(CROSSREF_WORKS_URL, params=params)
    response.raise_for_status()
    payload = response.json()
    return list((payload.get("message") or {}).get("items") or [])


def search_live_journals(
    query: str,
    limit: int = 5,
    year_from: Optional[int] = None,
    sort_by: str = "relevance",
    timeout_seconds: float = 15.0,
    http_client: Optional[httpx.Client] = None,
) -> List[JournalArticle]:
    """Query OpenAlex LIVE (with CrossRef fallback) and return ONLY verified-DOI articles."""
    cleaned_query = _clean_text(query)
    if not cleaned_query:
        return []

    own_client = http_client is None
    client = http_client or httpx.Client(
        timeout=timeout_seconds,
        headers={"User-Agent": POLITE_USER_AGENT},
        follow_redirects=True,
    )

    articles: List[JournalArticle] = []
    seen_dois: set[str] = set()
    openalex_failed = False
    crossref_failed = False

    try:
        try:
            oa_items = _query_openalex(client, cleaned_query, limit, year_from, sort_by)
            for item in oa_items:
                if len(articles) >= limit:
                    break
                parsed = _parse_openalex_item(item, ieee_index=len(articles) + 1)
                if parsed and parsed.doi.lower() not in seen_dois:
                    seen_dois.add(parsed.doi.lower())
                    articles.append(parsed)
        except Exception:
            openalex_failed = True

        # Fallback / enrichment via CrossRef if OpenAlex returned fewer than requested
        if len(articles) < limit:
            try:
                cr_items = _query_crossref(client, cleaned_query, limit, year_from, sort_by)
                for item in cr_items:
                    if len(articles) >= limit:
                        break
                    parsed = _parse_crossref_item(item, ieee_index=len(articles) + 1)
                    if parsed and parsed.doi.lower() not in seen_dois:
                        seen_dois.add(parsed.doi.lower())
                        articles.append(parsed)
            except Exception:
                crossref_failed = True

        if openalex_failed and crossref_failed and not articles:
            raise JournalUpstreamError(
                "Katalog jurnal sedang sedikit melambat. Tenang, kredit Anda tidak terpotong. "
                "Tunggu sebentar lalu coba klik cari lagi."
            )
    finally:
        if own_client:
            client.close()

    return articles
