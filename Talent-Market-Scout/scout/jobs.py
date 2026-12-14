import math
import os
import re
import time
from html import unescape
import httpx
from langchain_core.tools import tool
from .models import Posting, Search


def salary(value):
    try:
        number = float(value)
        return number if math.isfinite(number) and number > 0 else None
    except (ValueError, TypeError):
        return None


def clean(value):
    return " ".join(unescape(re.sub("<[^>]+>", " ", str(value or ""))).split())


def make_tool(country, fetch=None):
    @tool(args_schema=Search)
    def search_jobs(title: str, location: str, days: int, page: int):
        """Fetch a page of Adzuna jobs for a title, location and maximum age in days."""
        if fetch:
            return fetch(title, location, days, page)
        params = dict(
            app_id=os.environ["ADZUNA_APP_ID"],
            app_key=os.environ["ADZUNA_APP_KEY"],
            what=title,
            where=location,
            max_days_old=days,
            results_per_page=50,
        )
        endpoint = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
        for attempt in range(2):
            try:
                response = httpx.get(endpoint, params=params, timeout=12)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == 0:
                        time.sleep(1)
                        continue
                if response.status_code != 200:
                    return [], f"Jobs API returned HTTP {response.status_code}."
                data = response.json()["results"]
                if not isinstance(data, list):
                    raise ValueError("Invalid results")
                result = []
                for row in data:
                    if (
                        not isinstance(row, dict)
                        or not row.get("id")
                        or not row.get("title")
                    ):
                        continue
                    low, high = salary(row.get("salary_min")), salary(
                        row.get("salary_max")
                    )
                    result.append(
                        Posting(
                            id=str(row["id"]),
                            title=clean(row["title"]),
                            employer=clean(
                                (row.get("company") or {}).get("display_name")
                            ),
                            location=clean(
                                (row.get("location") or {}).get("display_name")
                            ),
                            description=clean(row.get("description"))[:1800],
                            created=clean(row.get("created")),
                            url=clean(row.get("redirect_url")),
                            salary_min=low,
                            salary_max=high,
                            disclosed=str(row.get("salary_is_predicted")) == "0"
                            and bool(low or high),
                        ).model_dump()
                    )
                return result, ""
            except httpx.RequestError:
                if attempt:
                    return [], "Jobs API network error after two attempts."
            except (KeyError, TypeError, ValueError, AttributeError):
                return [], "Jobs API returned an unreadable response."
        return [], "Jobs API unavailable."

    return search_jobs
