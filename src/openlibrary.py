"""
Open Library integration — search music theory books and pull
concepts, metadata, and reference material for the generator.
Uses the Open Library Search & Subjects API (openlibrary.org).
"""
import requests
from typing import Optional


OL_BASE = "https://openlibrary.org"
OL_SEARCH = f"{OL_BASE}/search.json"
OL_SUBJECTS = f"{OL_BASE}/subjects"
_TIMEOUT = 12


class OpenLibraryClient:
    """Search Open Library's 5000+ music theory works."""

    @staticmethod
    def search_books(query: str, limit: int = 20) -> list[dict]:
        """Search books by query. Returns title, author, subjects, key."""
        try:
            r = requests.get(OL_SEARCH, params={
                "q": query, "limit": limit,
                "fields": "key,title,author_name,subject,first_publish_year",
            }, timeout=_TIMEOUT)
            r.raise_for_status()
            docs = r.json().get("docs", [])
            return [{
                "key": d.get("key", ""),
                "title": d.get("title", ""),
                "authors": d.get("author_name", []),
                "year": d.get("first_publish_year"),
                "subjects": d.get("subject", [])[:15],
                "url": f"{OL_BASE}{d['key']}" if d.get("key") else "",
            } for d in docs]
        except Exception as e:
            print(f"[openlibrary] Search error: {e}")
            return []

    @staticmethod
    def get_subject_books(subject: str, limit: int = 20) -> list[dict]:
        """Get books by Open Library subject tag."""
        try:
            r = requests.get(f"{OL_SUBJECTS}/{subject}.json",
                             params={"limit": limit}, timeout=_TIMEOUT)
            r.raise_for_status()
            works = r.json().get("works", [])
            return [{
                "key": w.get("key", ""),
                "title": w.get("title", ""),
                "authors": [a.get("name","") for a in w.get("authors",[])],
                "subjects": w.get("subject", [])[:15],
                "url": f"{OL_BASE}{w['key']}" if w.get("key") else "",
            } for w in works]
        except Exception as e:
            print(f"[openlibrary] Subject error: {e}")
            return []

    @staticmethod
    def get_theory_subjects() -> list[str]:
        """Return curated list of music theory subject tags on OL."""
        return [
            "music_theory", "harmony_(music)", "counterpoint",
            "musical_form", "chords_(music)", "musical_composition",
            "orchestration", "scales_(music)", "jazz_theory",
            "music_and_mathematics", "tonality", "musical_intervals_and_scales",
            "musical_meter_and_rhythm", "fugue", "canon_(music)",
        ]

    @staticmethod
    def search_theory_topic(topic: str) -> list[dict]:
        """Search specifically for a music theory topic."""
        return OpenLibraryClient.search_books(
            f"{topic} music theory harmony", limit=10)
