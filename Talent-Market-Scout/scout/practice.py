"""Fixed fictional scenarios for exercising the same graph without provider accounts."""

from datetime import datetime, timezone
from .models import Analysis, Intake, Match, Plan, Posting, Search


class PracticeModel:
    def intake(self, request, qa):
        if request == "Data Analyst, Bangalore":
            return Intake(role="Data Analyst", location="Bangalore", country="in")
        if qa:
            answers = list(qa[-1].values())
            if (
                len(answers) == 2
                and "software" in answers[0].lower()
                and "austin" in answers[1].lower()
            ):
                return Intake(role="Software Engineer", location="Austin", country="us")
        return Intake(
            role="Engineer",
            location="Texas",
            country="us",
            questions=[
                "Which discipline? (Practice answer: Software engineering)",
                "Which city? (Practice answer: Austin)",
            ],
        )

    def plan(self, intake):
        return Plan(titles=[intake["role"]], days=30, target=5)

    def searches(self, tool, state):
        return [
            Search(
                title=state["intake"]["role"],
                location=state["intake"]["location"],
                days=[30, 60, 90][state["rounds"]],
                page=1,
            )
        ]

    def analyse(self, intake, rows):
        return Analysis(
            matches=[
                Match(
                    id=p["id"],
                    relevant=True,
                    skills=p["description"]
                    .removeprefix("Requires ")
                    .rstrip(".")
                    .split(", "),
                )
                for p in rows
            ]
        )


def practice_fetch(title, location, days, page):
    analyst = location == "Bangalore"
    count = min(6 if analyst else 3, days // 10)
    base = 800000 if analyst else 105000
    result = []
    for n in range(count):
        skills = "SQL, Python, Postgres" if analyst else "Python, AWS, PostgreSQL"
        p = Posting(
            id=f"practice-{n+1}",
            title=title,
            location=location,
            employer=["Example North", "Example West", "Example East"][n % 3],
            description="Requires " + skills + ("." if n < 3 else ", Excel."),
            created=datetime.now(timezone.utc).date().isoformat() + "T00:00:00Z",
            url=f"https://example.invalid/jobs/{n+1}",
            salary_min=base * (1 + 0.1 * n) if n % 3 else None,
            salary_max=base * (1.2 + 0.1 * n) if n % 3 else None,
            disclosed=bool(n % 3),
        )
        result.append(p.model_dump())
    return result, ""
