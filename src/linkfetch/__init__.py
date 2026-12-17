"""Python client for the LinkFetch API: LinkedIn jobs and company data."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterator, List, Optional, Sequence, Union
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

__version__ = "0.1.0"
__all__ = ["LinkFetch", "LinkFetchError"]

Json = Dict[str, Any]
OneOrMany = Union[str, Sequence[str]]


class LinkFetchError(Exception):
    """A failed request. ``status`` is the HTTP status: 401 bad key, 402 out of credits."""

    def __init__(self, message: str, status: int, code: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


class LinkFetch:
    """Client for https://linkfetch.io.

    ``api_key`` defaults to the ``LINKFETCH_API_KEY`` environment variable.
    """

    def __init__(self, api_key: Optional[str] = None, *, base_url: str = "https://linkfetch.io", timeout: float = 30) -> None:
        key = api_key or os.environ.get("LINKFETCH_API_KEY")
        if not key:
            raise ValueError("Pass api_key or set LINKFETCH_API_KEY. Create a key at https://linkfetch.io/app")
        self._key = key
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        #: Credits left after the last charged request, or None before the first one.
        self.credits_remaining: Optional[int] = None

    def search_jobs(
        self,
        q: Optional[str] = None,
        *,
        company: Optional[str] = None,
        country: Optional[OneOrMany] = None,
        seniority: Optional[OneOrMany] = None,
        employment: Optional[OneOrMany] = None,
        posted: Optional[str] = None,
        salary: bool = False,
        limit: int = 25,
        page: int = 1,
    ) -> Json:
        """Search jobs by title keywords and filters. 1 credit per page of up to 50.

        ``country`` takes ISO codes such as "US" or ["US", "DE"]. ``posted`` is
        "24h", "3d", "7d" or "30d". ``salary=True`` keeps only jobs that list pay.
        """
        return self.request("GET", "/v1/jobs", params={
            "q": q, "company": company, "country": country, "seniority": seniority, "employment": employment,
            "posted": posted, "salary": "1" if salary else None, "limit": limit, "page": page,
        })

    def iter_jobs(self, q: Optional[str] = None, *, max_pages: int = 1, **filters: Any) -> Iterator[Json]:
        """Yield jobs across pages. Each page of 50 costs 1 credit, so raise ``max_pages`` on purpose."""
        return self._iterate(lambda page, limit: self.search_jobs(q, page=page, limit=limit, **filters), max_pages, filters)

    def get_job(self, job_id: Union[int, str]) -> Json:
        """One job with its full description. 1 credit."""
        return self.request("GET", f"/v1/jobs/{quote(str(job_id), safe='')}")

    def search_companies(
        self,
        q: Optional[str] = None,
        *,
        industry: Optional[str] = None,
        country: Optional[OneOrMany] = None,
        size: Optional[int] = None,
        hiring: bool = False,
        limit: int = 25,
        page: int = 1,
    ) -> Json:
        """Search companies by name and filters. ``size`` is a minimum headcount. 1 credit per page."""
        return self.request("GET", "/v1/companies", params={
            "q": q, "industry": industry, "country": country, "size": size,
            "hiring": "1" if hiring else None, "limit": limit, "page": page,
        })

    def iter_companies(self, q: Optional[str] = None, *, max_pages: int = 1, **filters: Any) -> Iterator[Json]:
        """Yield companies across pages. Each page of 50 costs 1 credit."""
        return self._iterate(lambda page, limit: self.search_companies(q, page=page, limit=limit, **filters), max_pages, filters)

    def get_company(self, id_or_slug: Union[int, str]) -> Json:
        """One company and its newest jobs, by numeric id or linkedin.com/company slug. 1 credit."""
        return self.request("GET", f"/v1/companies/{quote(str(id_or_slug), safe='')}")

    def ai_score(self, records: List[Json], criteria: str) -> Json:
        """Score up to 25 records like ``{"type": "job", "id": 123}`` from 0 to 100."""
        return self.request("POST", "/v1/ai/score", body={"records": records, "criteria": criteria})

    def ai_classify(self, records: List[Json], categories: List[str], instructions: Optional[str] = None) -> Json:
        """Sort up to 25 records into 2 to 10 categories."""
        body: Json = {"records": records, "categories": categories}
        if instructions:
            body["instructions"] = instructions
        return self.request("POST", "/v1/ai/classify", body=body)

    def ai_extract(self, records: List[Json], fields: Dict[str, str]) -> Json:
        """Pull fields out of up to 25 records. ``fields`` maps a snake_case name to what it should hold."""
        return self.request("POST", "/v1/ai/extract", body={
            "records": records, "fields": [{"name": n, "description": d} for n, d in fields.items()],
        })

    def request(self, method: str, path: str, *, params: Optional[Json] = None, body: Optional[Json] = None) -> Any:
        """Call any endpoint in https://linkfetch.io/openapi.json."""
        url = self._base + path
        query = {k: v for k, v in (params or {}).items() if v is not None}
        if query:
            url += "?" + urlencode(query, doseq=True)
        headers = {"Authorization": f"Bearer {self._key}", "Accept": "application/json", "User-Agent": f"linkfetch-python/{__version__}"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        try:
            with urlopen(Request(url, data=data, headers=headers, method=method), timeout=self._timeout) as res:
                credits = res.headers.get("x-credits-remaining")
                if credits is not None:
                    self.credits_remaining = int(credits)
                return json.loads(res.read())
        except HTTPError as err:
            try:
                error = json.loads(err.read()).get("error") or {}
            except (ValueError, AttributeError):
                error = {}
            raise LinkFetchError(error.get("message") or f"HTTP {err.code}", err.code, error.get("code") or "http_error") from None

    @staticmethod
    def _iterate(load: Any, max_pages: int, filters: Json) -> Iterator[Json]:
        if "page" in filters or "limit" in filters:
            raise TypeError("iterators page for you: use max_pages instead of page or limit")
        for page in range(1, max_pages + 1):
            rows = load(page, 50)["data"]
            yield from rows
            if len(rows) < 50:
                return
