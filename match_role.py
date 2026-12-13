"""Suggest a resume track from a job title and description."""
import argparse
import re

TRACKS = {
    "product": ("product manager", "product management", "associate product", "product roadmap", "product analyst"),
    "founders-office": ("founder's office", "founders office", "founders' office", "chief of staff", "founder office"),
    "tech": ("software engineer", "forward deployed", "backend engineer", "machine learning engineer", "ai engineer", "software developer"),
    "quant": ("quantitative researcher", "quantitative analyst", "quant trader", "quantitative trader", "derivatives pricing", "quant developer"),
}

def normalize(text):
    return re.sub(r"\s+", " ", text.lower().replace("’", "'").replace("-", " "))

def suggest(title, description):
    title, description = normalize(title), normalize(description)
    scores = {}
    for track, terms in TRACKS.items():
        scores[track] = sum(3 if term in title else int(term in description) for term in terms)
    best = max(scores.values())
    return [track for track, score in scores.items() if best and score == best]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title")
    parser.add_argument("description", nargs="?", default="")
    args = parser.parse_args()
    print(", ".join(suggest(args.title, args.description)) or "Review manually")
