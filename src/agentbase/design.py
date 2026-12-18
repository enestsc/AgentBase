"""Combine sanitized viewport measurements, without executing any submitted code."""

from .fs import AgentBaseError, read_json

KEYS = {"overflow", "language", "heading", "duplicate", "alt", "broken", "label", "target", "order", "motion"}


def validate(files):
    if not 1 <= len(files) <= 30:
        raise AgentBaseError("Use 1 to 30 browser measurement files.")
    result = []
    for path in files:
        row = read_json(path)
        if (not isinstance(row, dict) or set(row) != {"schema", "width", "height", "reduced", "controls", "issues"}
                or type(row["schema"]) is not int or row["schema"] != 1 or type(row["reduced"]) is not bool
                or not isinstance(row["issues"], dict) or not row["issues"].keys() <= KEYS
                or any(type(n) is not int or n < 0 or n > 1_000_000
                       for n in (row["width"], row["height"], row["controls"], *row["issues"].values()))
                or min(row["width"], row["height"]) < 100):
            raise AgentBaseError("Invalid browser measurements.")
        result.append(row)
    coverage = {"mobile": any(r["width"] <= 420 for r in result), "desktop": any(r["width"] >= 1024 for r in result),
                "reduced_motion": any(r["reduced"] for r in result)}
    return {"ok": all(coverage.values()) and not any(any(r["issues"].values()) for r in result),
            "coverage": coverage, "samples": result,
            "manual_review": ["keyboard and focus", "contrast and typography", "project-specific layout", "loading and error states"]}
