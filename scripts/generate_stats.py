#!/usr/bin/env python3
"""Generates assets/stats.svg from live GitHub data.

With a token (GITHUB_TOKEN / GH_TOKEN) it uses GraphQL for contributions, PRs and streaks.
Without one it falls back to the public REST API (contribution numbers show as "-").
"""
import os, json, datetime, urllib.request

USER = os.environ.get("GH_USER", "ImIsmaiel")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "stats.svg")

SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "'SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
LANG_COLORS = {"JavaScript": "#f1e05a", "TypeScript": "#3178c6", "PHP": "#8892bf", "Vue": "#41b883",
               "HTML": "#e34c26", "CSS": "#563d7c", "Python": "#3572A5", "Blade": "#f7523f", "Dart": "#00B4AB"}


def api(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-stats"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    if data:
        req.add_header("Content-Type", "application/json")
    return json.load(urllib.request.urlopen(req, timeout=30))


QUERY = """query($login:String!){user(login:$login){
 contributionsCollection{totalPullRequestContributions contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}
 repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){totalCount nodes{stargazerCount
  languages(first:8, orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""


def from_graphql():
    r = api("https://api.github.com/graphql", json.dumps({"query": QUERY, "variables": {"login": USER}}).encode())
    u = r["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    today = datetime.date.today().isoformat()
    days = [d for d in days if d["date"] <= today]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    i, cur = len(days) - 1, 0
    if i >= 0 and days[i]["contributionCount"] == 0:
        i -= 1
    while i >= 0 and days[i]["contributionCount"] > 0:
        cur += 1
        i -= 1
    repos = u["repositories"]["nodes"]
    langs = {}
    for rp in repos:
        for e in rp["languages"]["edges"]:
            n = e["node"]
            langs.setdefault(n["name"], [0, n["color"] or "#8b949e"])
            langs[n["name"]][0] += e["size"]
    return dict(contrib=cc["contributionCalendar"]["totalContributions"],
                prs=cc["totalPullRequestContributions"], repos=u["repositories"]["totalCount"],
                stars=sum(rp["stargazerCount"] for rp in repos), cur=cur, longest=longest, langs=langs)


def from_rest():
    repos = [r for r in api(f"https://api.github.com/users/{USER}/repos?per_page=100") if not r["fork"]]
    langs = {}
    for r in repos:
        if r.get("language"):
            langs.setdefault(r["language"], [0, LANG_COLORS.get(r["language"], "#8b949e")])
            langs[r["language"]][0] += 1
    return dict(contrib=None, prs=None, repos=len(repos), stars=sum(r["stargazers_count"] for r in repos),
                cur=None, longest=None, langs=langs)


def get():
    if TOKEN:
        try:
            return from_graphql()
        except Exception as e:  # noqa
            print("GraphQL failed, using REST:", e)
    try:
        return from_rest()
    except Exception as e:  # noqa
        print("REST failed:", e)
        return dict(contrib=None, prs=None, repos=None, stars=None, cur=None, longest=None, langs={})


def fmt(v):
    return "-" if v is None else f"{v:,}"


def render(s):
    metrics = [("Contributions", "last 12 months", s["contrib"], "#f1f5f9"),
               ("Public repositories", "original work", s["repos"], "#f1f5f9"),
               ("Stars earned", "across repos", s["stars"], "#f1f5f9"),
               ("Pull requests", "last 12 months", s["prs"], "#38bdf8"),
               ("Current streak", "days", s["cur"], "#34d399"),
               ("Longest streak", "days, last 12 months", s["longest"], "#818cf8")]
    body = ""
    for i, (lab, sub, val, col) in enumerate(metrics):
        x, y = 48 + (i % 3) * 200, 104 + (i // 3) * 98
        body += (f'<text x="{x}" y="{y}" font-family="{SANS}" font-size="46" font-weight="800" fill="{col}">{fmt(val)}</text>'
                 f'<text x="{x}" y="{y+26}" font-family="{SANS}" font-size="14" font-weight="700" fill="#38bdf8">{lab}</text>'
                 f'<text x="{x}" y="{y+44}" font-family="{MONO}" font-size="11" fill="#94a3b8">{sub}</text>')
    langs = sorted(s["langs"].items(), key=lambda kv: -kv[1][0])[:5]
    total = sum(v[0] for _, v in s["langs"].items()) or 1
    top = (langs[0][1][0] / total) if langs else 1
    body += f'<text x="670" y="62" font-family="{SANS}" font-size="15" font-weight="700" fill="#f1f5f9">Most-used languages</text>'
    for i, (name, (size, color)) in enumerate(langs):
        y = 100 + i * 36
        pct = size / total * 100
        w = max(6, 150 * (size / total) / top)
        body += (f'<text x="670" y="{y+4}" font-family="{MONO}" font-size="12" fill="#cbd5e1">{name}</text>'
                 f'<rect x="760" y="{y-6}" width="150" height="10" rx="5" fill="#1e293b"/>'
                 f'<rect x="760" y="{y-6}" width="{w:.0f}" height="10" rx="5" fill="{color}"/>'
                 f'<text x="952" y="{y+4}" text-anchor="end" font-family="{MONO}" font-size="12" fill="#94a3b8">{pct:.1f}%</text>')
    today = datetime.date.today().strftime("%d %b %Y")
    body += (f'<text x="48" y="284" font-family="{MONO}" font-size="11" fill="#64748b">Languages by code size, public repositories only</text>'
             f'<circle cx="840" cy="280" r="3.5" fill="#34d399"/><text x="952" y="284" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">Updated {today}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="310" viewBox="0 0 1000 310" fill="none">'
           f'<rect x=".5" y=".5" width="999" height="309" rx="18" fill="#0b1220" stroke="#1e293b"/>'
           f'<path d="M620 36V250" stroke="#1e293b"/>{body}</svg>')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(svg)


if __name__ == "__main__":
    stats = get()
    render(stats)
    print("stats.svg written:", {k: v for k, v in stats.items() if k != "langs"})
