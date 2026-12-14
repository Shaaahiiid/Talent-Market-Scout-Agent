"""Capture both assessment runs, or reproduce the labelled practice examples."""

import argparse
import json
from pathlib import Path
from uuid import uuid4
from langgraph.types import Command
from app import KEYS, LiveModel, PracticeModel, build_graph, markdown, practice_fetch
import os


def capture(mode, directory):
    live = mode == "live"
    if live and not all(os.getenv(k) for k in KEYS):
        raise SystemExit(
            "Set GROQ_API_KEY, ADZUNA_APP_ID and ADZUNA_APP_KEY in .env first."
        )
    for slug, request in [
        ("clear", "Data Analyst, Bangalore"),
        ("ambiguous", "Engineer, Texas"),
    ]:
        graph = build_graph(
            LiveModel() if live else PracticeModel(),
            None if live else practice_fetch,
            not live,
        )
        config = {"configurable": {"thread_id": uuid4().hex}}
        state = graph.invoke({"request": request}, config)
        while state.get("__interrupt__"):
            qs = state["__interrupt__"][0].value
            answers = (
                [input(q + " ") for q in qs]
                if live
                else ["Software engineering", "Austin"]
            )
            state = graph.invoke(Command(resume=answers), config)
        dest = directory / mode / slug
        dest.mkdir(parents=True, exist_ok=True)
        for name, value in [
            ("brief", state["brief"]),
            (
                "run",
                {
                    "request": request,
                    "qa": state.get("qa", []),
                    "plan": state["plan"],
                    "searches": state["searches"],
                    "postings": state["postings"],
                    "matches": state["matches"],
                },
            ),
        ]:
            (dest / (name + ".json")).write_text(
                json.dumps(value, indent=2, ensure_ascii=False) + "\n"
            )
        (dest / "brief.md").write_text(markdown(state["brief"]))
        print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["live", "practice"], default="live")
    capture(parser.parse_args().mode, Path("samples"))
