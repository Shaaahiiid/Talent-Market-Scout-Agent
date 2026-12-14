from collections import defaultdict
from datetime import datetime, timezone, timedelta
from statistics import median, quantiles
import re
from .models import Brief, Insight, CURRENCIES


def build_brief(s, demo=False, now=None):
    now = now or datetime.now(timezone.utc)
    intake, matches = s["intake"], s["matches"]
    ids = list(matches)
    notes = list(dict.fromkeys(s["notes"]))
    if s.get("timings"):
        notes.append(
            "Processing time by stage (excludes time answering questions): "
            + ", ".join(
                f"{stage} {seconds:.2f}s" for stage, seconds in s["timings"].items()
            )
            + "."
        )
    if demo:
        notes.insert(
            0, "Offline practice run with fictional ads and scripted model decisions."
        )
    rows = [s["postings"][i] for i in ids]
    insights = []

    def add(text, evidence, cap=False, category="market", label=""):
        n = len(evidence)
        tag = "Low" if n < 5 else "Medium" if n < 20 or cap else "High"
        insights.append(
            Insight(
                category=category,
                label=label,
                finding=text,
                confidence=tag,
                count=n,
                posting_ids=evidence,
            )
        )

    employers, skills = defaultdict(list), defaultdict(list)
    disclosed, pay, recent = [], {}, []
    aliases = {
        "postgres": "postgresql",
        "ms excel": "excel",
        "microsoft excel": "excel",
        "powerbi": "power bi",
        "python3": "python",
    }
    labels = {
        "sql": "SQL",
        "postgresql": "PostgreSQL",
        "power bi": "Power BI",
        "aws": "AWS",
    }
    for p in rows:
        i = p["id"]
        if p["employer"]:
            employers[p["employer"]].append(i)
        normalized = {" ".join(x.casefold().split()) for x in matches[i] if x.strip()}
        for skill in {aliases.get(x, x) for x in normalized}:
            skills[skill].append(i)
        try:
            date = datetime.fromisoformat(p["created"].replace("Z", "+00:00"))
            if now - timedelta(days=7) <= date <= now:
                recent.append(i)
        except (ValueError, TypeError):
            pass
        if p["disclosed"]:
            disclosed.append(i)
            lo, hi = p["salary_min"], p["salary_max"]
            # Conservative: exclude hourly/weekly ads and one-sided bounds from band.
            if (
                lo
                and hi
                and lo <= hi
                and not re.search(
                    r"(per|an|each|/)\s*(hour|hr|day|week|month)|\bhourly\b",
                    p["description"],
                    flags=re.I,
                )
            ):
                pay[i] = (lo + hi) / 2
    add(f"{len(ids)} relevant, deduplicated ads in this search.", ids)
    add(f"{len(recent)} ads dated within seven days of analysis.", recent)
    for company, members in sorted(employers.items(), key=lambda x: -len(x[1]))[:3]:
        unit = "opening" if len(members) == 1 else "openings"
        add(
            f"{company} advertised {len(members)} matching {unit}.",
            members,
            category="employer",
            label=company,
        )
    top = sorted(skills, key=lambda k: (-len(skills[k]), k))[:5]
    names = [labels.get(k, k.title()) for k in top]
    for name, k in zip(names, top):
        unit = "ad" if len(skills[k]) == 1 else "ads"
        add(
            f"{name} appears in {len(skills[k])} {unit}.",
            skills[k],
            category="skill",
            label=name,
        )
    band = (
        "No salary band available. None of the matching ads disclosed pay."
        if ids and not disclosed
        else "Too few comparable annual salary ranges to recommend a band."
    )
    if ids:
        add(
            f"{len(disclosed)}/{len(ids)} matching ads disclose pay ({len(disclosed)/len(ids):.0%}).",
            ids,
            category="salary",
        )
    if len(pay) >= 2:
        low, _, high = quantiles(pay.values(), n=4, method="inclusive")
        currency = CURRENCIES[intake["country"]]
        band = f"{currency} {low:,.0f}–{high:,.0f} per year"
        add(
            f"Median advertised midpoint: {currency} {median(pay.values()):,.0f}/year. Middle 50%: {band}.",
            list(pay),
            cap=len(pay) < len(ids) / 2,
            category="salary",
        )
    outlook = (
        "Hard to fill"
        if len(ids) >= 30 and len(employers) >= 12
        else (
            "Favourable"
            if len(ids) >= 5 and len(employers) in (1, 2)
            else "Competitive"
        )
    )
    reason = {
        "Hard to fill": "Many employers are advertising similar roles in this sample.",
        "Favourable": "Observed competing demand is concentrated among few employers.",
        "Competitive": "The sample does not establish unusually high or low competing demand.",
    }[outlook]
    if len(ids) < 5:
        reason = (
            "Provisional default: too little evidence to assess competition reliably."
        )
    notes += [
        f"Request: {s['request']}",
        f"As of {now.date()}; {len(s['postings'])} unique ads fetched, "
        f"{len(s['inspected'])} classified, {len(ids)} relevant; {s['rounds']} search rounds.",
        "Salary uses unpredicted, two-sided Adzuna annual ranges in local currency; no FX conversion.",
        "Hiring outlook estimates competition from ads. Candidate supply was not measured.",
    ]
    if len(ids) < s["plan"]["target"]:
        notes.append(
            f"Search target of {s['plan']['target']} relevant ads was not reached."
        )
    for turn in s.get("qa", []):
        notes.extend(f"{q} — {a}" for q, a in turn.items())
    return Brief(
        summary=f"{intake['role']} in {intake['location']}: {len(ids)} matching ads across "
        f"{len(employers)} named employers. Posted in the last seven days: {len(recent)}.",
        insights=insights,
        suggested_title=intake["role"],
        salary_band=band,
        skills=names,
        outlook=outlook,
        outlook_reason=reason,
        notes=notes,
        sources={p["id"]: p["url"] for p in rows},
    )


def markdown(b):
    lines = ["# Talent market brief", "", b["summary"]]
    lines += [
        "",
        "## Recommendation",
        "",
        f"- Job title: {b['suggested_title']}",
        f"- Salary: {b['salary_band']}",
        "- Lead skills: " + (", ".join(b["skills"]) or "Insufficient evidence"),
        "",
        f"**Hiring outlook: {b['outlook']}** — {b['outlook_reason']}",
        "",
    ]

    def cell(value):
        return str(value).replace("|", r"\|").replace("\n", " ")

    for category, title, label in [
        ("skill", "Requested skills", "Skill"),
        ("employer", "Top employers", "Employer"),
        ("market", "Posting evidence", "Finding"),
        ("salary", "Salary evidence", "Finding"),
    ]:
        rows = [v for v in b["insights"] if v.get("category", "market") == category]
        if rows:
            lines += [
                "",
                "## " + title,
                "",
                f"| {label} | Supporting ads | Confidence |",
                "|---|---:|---|",
            ]
            for v in rows:
                lines.append(
                    f"| {cell(v.get('label') or v['finding'])} | {v['count']} | {v['confidence']} |"
                )
    lines += ["", "## Run notes", ""]
    lines.extend("- " + x for x in b["notes"])
    lines += ["", "## Evidence references", ""]
    for v in b["insights"]:
        lines.append(
            f"- {v.get('label') or v['finding']} — "
            + (", ".join(v["posting_ids"]) or "No matching IDs")
        )
    lines += ["", "## Posting sources", ""]
    lines.extend(f"- {i}: {url}" for i, url in b["sources"].items())
    return "\n".join(lines) + "\n"
