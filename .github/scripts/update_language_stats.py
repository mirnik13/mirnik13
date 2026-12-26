from collections import Counter
import json
import os
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

from language_chart import save_chart


API = "https://api.github.com"
LINGUIST_TYPES = (
    "https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"
)
START = "<!-- LANGUAGE STATS:START -->"
END = "<!-- LANGUAGE STATS:END -->"
ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
CHART = ROOT / "assets" / "language-stats.png"


def read_url(url, headers):
    request = Request(url, headers={"User-Agent": "profile-language-stats", **headers})
    with urlopen(request, timeout=15) as response:
        return response.read()


def source_languages():
    language = None
    included = set()
    for line in read_url(LINGUIST_TYPES, {}).decode("utf-8").splitlines():
        key = re.fullmatch(r"([^#\s].*):", line)
        if key:
            language = key[1].strip("'\"")
        if language and line in {"  type: programming", "  type: markup"}:
            included.add(language)

    # GitHub classifies RTF as markup, but the profile measures source files.
    included.discard("Rich Text Format")
    if not {"Python", "JavaScript", "HTML"}.issubset(included):
        raise RuntimeError("Could not read the GitHub Linguist language list")
    return included


def repository_stats(owner, token):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def api_json(path):
        return json.loads(read_url(f"{API}{path}", headers))

    included = source_languages()
    totals = Counter()
    owner_path = quote(owner, safe="")
    repo_count = 0
    page = 1

    while True:
        repositories = api_json(f"/users/{owner_path}/repos?type=owner&per_page=100&page={page}")
        for repo in repositories:
            if repo["fork"] or repo["private"]:
                continue
            repo_path = quote(repo["name"], safe="")
            languages = api_json(f"/repos/{owner_path}/{repo_path}/languages")
            source = {name: size for name, size in languages.items() if name in included and size > 0}
            if source:
                repo_count += 1
                totals.update(source)
        if len(repositories) < 100:
            return repo_count, totals
        page += 1


def decimal(value, digits):
    return f"{value:.{digits}f}".replace(".", ",")


def format_size(size):
    if size >= 1024 ** 2:
        return f"{decimal(size / 1024 ** 2, 1)} МиБ"
    if size >= 1024:
        return f"{decimal(size / 1024, 1)} КиБ"
    return f"{size} Б"


def format_share(size, total):
    share = 100 * size / total
    return "&lt;0,1%" if share < 0.1 else f"{decimal(share, 1)}%"



def plural(count, one, few, many):
    if 11 <= count % 100 <= 14:
        return many
    if count % 10 == 1:
        return one
    if count % 10 in (2, 3, 4):
        return few
    return many


def render_stats(repo_count, totals):
    title = "## Код в публичных репозиториях"
    if not totals:
        return f"{title}\n\nGitHub пока не определил языки в публичных репозиториях."

    languages = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    language_count = len(languages)
    total_size = sum(totals.values())
    repos = plural(repo_count, "репозиторий", "репозитория", "репозиториев")
    kinds = plural(language_count, "язык и формат", "языка и формата", "языков и форматов")
    leading, rest = languages[:9], languages[9:]
    rows = leading + ([("Другие", sum(size for _, size in rest))] if rest else [])

    save_chart(CHART, rows, total_size)
    lines = [
        title,
        "",
        f"**{repo_count} {repos} с кодом** · **{language_count} {kinds}** · **{format_size(total_size)}**",
        "",
        "![Цветная диаграмма с долями языков](./assets/language-stats.png)",
        "",
        "<details>",
        "<summary>Все языки и объёмы</summary>",
        "",
        "| Язык | Доля | Объём |",
        "| --- | ---: | ---: |",
    ]
    for name, size in languages:
        lines.append(f"| {name} | {format_share(size, total_size)} | {format_size(size)} |")
    lines.extend(["", "</details>", "", "Доли по объёму файлов, распознанных GitHub Linguist в публичных репозиториях без форков."])
    return "\n".join(lines)


def update_readme(path, stats):
    original = path.read_text(encoding="utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
        raise RuntimeError("README must contain one pair of language stats markers")

    before, _, remaining = original.partition(START)
    _, _, after = remaining.partition(END)
    updated = f"{before}{START}\n\n{stats}\n\n{END}{after}"
    if updated != original:
        path.write_text(updated, encoding="utf-8", newline="\n")
        return True
    return False


if __name__ == "__main__":
    owner = os.environ.get("PROFILE_OWNER", "mirnik13")
    count, stats = repository_stats(owner, os.environ.get("GITHUB_TOKEN"))
    changed = update_readme(README, render_stats(count, stats))
    print(f"Checked {count} repositories and {len(stats)} languages; README changed: {changed}")
