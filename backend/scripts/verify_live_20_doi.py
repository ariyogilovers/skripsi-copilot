"""LIVE verification script: 10 cross-major thesis topics x 2 top articles = 20/20 verified DOIs."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.journal_service import POLITE_USER_AGENT, search_live_journals

# Exact 10 cross-major Indonesian thesis topics from Maudy's UX Guide (H2-H3)
MAUDY_10_TOPICS = [
    ("1. Manajemen / UMKM", "social media marketing SMEs digital payment purchase intention Indonesia"),
    ("2. Hukum", "consumer protection personal data e-commerce law Indonesia"),
    ("3. Keperawatan / Kesehatan", "family support medication adherence type 2 diabetes mellitus nursing"),
    ("4. Pendidikan", "project-based learning critical thinking secondary school students"),
    ("5. Teknik / Informatika", "sentiment analysis machine learning Indonesian user reviews NLP"),
    ("6. Ilmu Komunikasi", "crisis communication social media brand trust Generation Z"),
    ("7. Psikologi", "academic burnout peer social support anxiety undergraduate students"),
    ("8. Pertanian", "liquid organic fertilizer drip irrigation chili pepper yield dryland"),
    ("9. Akuntansi", "corporate governance profitability firm value manufacturing companies"),
    ("10. Administrasi Publik", "e-government digital public service quality citizen satisfaction local government"),
]


def verify_doi_crossref(client: httpx.Client, doi: str) -> tuple[int, str]:
    """Verify DOI registration directly via CrossRef Works API (returns HTTP 200 for registered DOIs)."""
    url = f"https://api.crossref.org/works/{quote(doi, safe='')}"
    try:
        res = client.get(url, timeout=15.0)
        if res.status_code == 200:
            return 200, "crossref_api"
    except Exception:
        pass
    # Fallback: check doi.org handle resolution API
    handle_url = f"https://doi.org/api/handles/{quote(doi, safe='')}"
    res2 = client.get(handle_url, timeout=15.0)
    return res2.status_code, "doi_handle_api"


def main() -> int:
    results_report = []
    verified_count = 0
    total_articles = 0

    with httpx.Client(
        timeout=20.0,
        headers={"User-Agent": POLITE_USER_AGENT},
        follow_redirects=True,
    ) as client:
        for major, query in MAUDY_10_TOPICS:
            articles = search_live_journals(
                query=query,
                limit=2,
                year_from=2020,
                sort_by="relevance",
                http_client=client,
            )
            if len(articles) < 2:
                # Expand year window if narrow
                articles = search_live_journals(
                    query=query,
                    limit=2,
                    year_from=2015,
                    sort_by="relevance",
                    http_client=client,
                )

            topic_entries = []
            for art in articles[:2]:
                total_articles += 1
                status_code, verifier = verify_doi_crossref(client, art.doi)
                ok = status_code == 200
                if ok:
                    verified_count += 1
                topic_entries.append(
                    {
                        "title": art.title,
                        "year": art.year,
                        "journal": art.journalName,
                        "doi": art.doi,
                        "doiUrl": art.doiUrl,
                        "source": art.source,
                        "verifyHttp": status_code,
                        "verifier": verifier,
                        "apa7Sample": art.citations.apa7,
                    }
                )
            results_report.append({"major": major, "query": query, "articles": topic_entries})
            print(
                f"{major}: {len(topic_entries)}/2 found | "
                + ", ".join(f"{e['doi']} (HTTP {e['verifyHttp']})" for e in topic_entries)
            )

    summary = {
        "total_topics": len(MAUDY_10_TOPICS),
        "total_articles": total_articles,
        "verified_http_200": verified_count,
        "hallucinations": total_articles - verified_count,
        "topics": results_report,
    }
    report_path = BACKEND_DIR / "data" / "live_20_doi_verification.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSUMMARY: {verified_count}/{total_articles} DOI VERIFIED HTTP 200")
    return 0 if (total_articles == 20 and verified_count == 20) else 1


if __name__ == "__main__":
    raise SystemExit(main())
