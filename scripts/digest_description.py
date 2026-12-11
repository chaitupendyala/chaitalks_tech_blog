"""Build a unique, search-friendly description for a weekly digest."""

MAX_LEN = 160
PREFIX = "This week in tech: "


def build_description(titles):
    """Return a description naming the week's top stories, kept under MAX_LEN."""
    titles = [t.strip().rstrip(".") for t in titles if t and t.strip()]
    if not titles:
        return "A curated weekly roundup of the most interesting stories in tech"
    for count in (3, 2, 1):
        body = ", ".join(titles[:count])
        text = f"{PREFIX}{body}, and more."
        if len(text) <= MAX_LEN:
            return text
    short = titles[0][: MAX_LEN - len(PREFIX) - 4].rstrip()
    return f"{PREFIX}{short}..."
