from typing import Literal, TypedDict
from pydantic import BaseModel, Field

# Adzuna markets supported by this version, with local salary currency.
CURRENCIES = {
    "us": "USD",
    "gb": "GBP",
    "in": "INR",
    "ca": "CAD",
    "au": "AUD",
    "de": "EUR",
    "fr": "EUR",
}


class Intake(BaseModel):
    role: str
    location: str
    country: str = Field(
        description="Supported Adzuna country code, or empty if unknown"
    )
    preferences: str = ""
    questions: list[str] = Field(default_factory=list, max_length=3)


class Search(BaseModel):
    title: str = Field(min_length=1)
    location: str = Field(min_length=1)
    days: int = Field(ge=1, le=90)
    page: int = Field(ge=1, le=5)


class Plan(BaseModel):
    titles: list[str] = Field(min_length=1, max_length=4)
    days: int = Field(ge=1, le=90)
    target: int = Field(ge=1, le=250)


class Posting(BaseModel):
    id: str
    title: str
    employer: str
    location: str
    created: str
    url: str
    description: str
    salary_min: float | None = None
    salary_max: float | None = None
    disclosed: bool = False


class Match(BaseModel):
    id: str
    relevant: bool
    skills: list[str]


class Analysis(BaseModel):
    matches: list[Match]


class Insight(BaseModel):
    category: Literal["market", "salary", "employer", "skill"] = "market"
    label: str = ""
    finding: str
    confidence: Literal["Low", "Medium", "High"]
    posting_ids: list[str]
    count: int


class Brief(BaseModel):
    summary: str
    insights: list[Insight]
    suggested_title: str
    salary_band: str
    skills: list[str]
    outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    notes: list[str]
    sources: dict[str, str]


class State(TypedDict, total=False):
    request: str
    intake: dict
    qa: list[dict]
    plan: dict
    timings: dict[str, float]
    rounds: int
    searches: list[dict]
    postings: dict[str, dict]
    matches: dict[str, list[str]]
    inspected: list[str]
    notes: list[str]
    brief: dict
