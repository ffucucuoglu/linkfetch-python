# linkfetch-sdk

Python client for the [LinkFetch](https://linkfetch.io/data?utm_source=pypi&utm_medium=package&utm_campaign=linkfetch-sdk-python) API. Search LinkedIn jobs and companies, with salaries and full descriptions. No LinkedIn account, no browser, no dependencies.

```bash
pip install linkfetch-sdk
```

```python
from linkfetch import LinkFetch

lf = LinkFetch()  # reads LINKFETCH_API_KEY, or pass your key

jobs = lf.search_jobs("data engineer", country=["US", "DE"], posted="7d", salary=True)
for job in jobs["data"]:
    print(job["title"], job["company"]["name"], job["salary"])

print(lf.credits_remaining)
```

[Create a free API key](https://linkfetch.io/signup?utm_source=pypi&utm_medium=package&utm_campaign=linkfetch-sdk-python): 500 credits, no card. A search costs 1 credit whether it returns one row or fifty.

## Into pandas

```python
import pandas as pd

df = pd.json_normalize(list(lf.iter_jobs("analytics engineer", country="US", max_pages=4)))
df.groupby("company.name").size().nlargest(10)
```

`iter_jobs` reads pages of 50 and stops at `max_pages` (default 1), so it never spends more credits than you allow.

## Methods

| Method | What it does | Credits |
|---|---|---|
| `search_jobs(q, ...)` | Jobs by title, company, country, seniority, employment type, posted date, salary listed | 1 per page |
| `iter_jobs(q, max_pages=1, ...)` | The same, across pages | 1 per page |
| `get_job(id)` | One job with its full description | 1 |
| `search_companies(q, ...)` | Companies by name, industry, HQ country, minimum size, hiring now | 1 per page |
| `iter_companies(q, max_pages=1, ...)` | The same, across pages | 1 per page |
| `get_company(id_or_slug)` | One company and its newest jobs | 1 |
| `ai_score(records, criteria)` | Score up to 25 jobs or companies from 0 to 100 | 1 |
| `ai_classify(records, categories)` | Sort them into your categories | 1 |
| `ai_extract(records, fields)` | Pull out fields you name, such as tech stack | 1 |
| `request(method, path, ...)` | Any other endpoint in the [OpenAPI spec](https://linkfetch.io/openapi.json) | varies |

Failed requests raise `LinkFetchError` with `status` and `code`. 401 means a bad key and 402 means you are out of credits.

## No key? Start with the free dataset

10,000 LinkedIn postings from November 2026 and statistics for 41 countries, on [Kaggle](https://www.kaggle.com/datasets/fuatfc/linkedin-job-postings-2026-41-countries) and [GitHub](https://github.com/ffucucuoglu/linkedin-jobs-dataset).

## Related

- [linkfetch-sdk on npm](https://www.npmjs.com/package/linkfetch-sdk) for TypeScript and Node.js
- [linkfetch-mcp](https://www.npmjs.com/package/linkfetch-mcp) for Claude, Cursor and other AI agents

MIT licence. Not affiliated with LinkedIn.
