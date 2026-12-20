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


ICONS = {
    "commit": '<circle cx="10" cy="10" r="3.5"/><path d="M0 10H6.5M13.5 10H20"/>',
    "repo": '<path d="M4 17V4a1 1 0 0 1 1-1h11v14H6a2 2 0 0 0-2 2"/>',
    "star": '<path d="M10 2l2.4 5 5.4.7-4 3.8 1 5.4L10 14.3 5.2 16.9l1-5.4-4-3.8 5.4-.7z" stroke-linejoin="round"/>',
    "pr": '<circle cx="5" cy="4" r="2"/><circle cx="5" cy="16" r="2"/><circle cx="15" cy="16" r="2"/><path d="M5 6v8M15 14V8a2 2 0 0 0-2-2h-3"/>',
    "flame": '<path d="M10 2c1 3 5 5 5 9a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-8z" stroke-linejoin="round"/>',
    "trophy": '<path d="M6 3h8v5a4 4 0 0 1-8 0zM6 5H3v1a3 3 0 0 0 3 3M14 5h3v1a3 3 0 0 1-3 3M10 12v3M7 17h6" stroke-linejoin="round"/>',
}


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(s, live=True):
    W, H = 1000, 350
    tiles = [("Contributions", "last 12 months", s["contrib"], "#38bdf8", "commit"),
             ("Repositories", "public, original", s["repos"], "#818cf8", "repo"),
             ("Stars earned", "across all repos", s["stars"], "#fbbf24", "star"),
             ("Pull requests", "last 12 months", s["prs"], "#34d399", "pr"),
             ("Current streak", "consecutive days", s["cur"], "#fb923c", "flame"),
             ("Longest streak", "days, last 12 months", s["longest"], "#f472b6", "trophy")]
    style = ("@keyframes up{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
             "@keyframes pulse{50%{opacity:.25}}.t{animation:up .6s ease both}.d{animation:pulse 1.8s infinite}")
    body = (f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="18" fill="#0b1220" stroke="#1e293b"/>'
            f'<rect x="32" y="26" width="4" height="20" rx="2" fill="#38bdf8"/>'
            f'<text x="46" y="42" font-family="{SANS}" font-size="18" font-weight="700" fill="#f1f5f9">GitHub statistics</text>'
            f'<text x="{W-32}" y="42" text-anchor="end" font-family="{MONO}" font-size="12" fill="#94a3b8">@{USER}</text>')
    for i, (lab, sub, val, col, ic) in enumerate(tiles):
        x, y = 32 + (i % 3) * 200, 70 + (i // 3) * 112
        num_col = "#f1f5f9" if val is not None else "#475569"
        body += (f'<g class="t" style="animation-delay:{i*0.08:.2f}s" transform="translate({x},{y})">'
                 f'<rect x=".5" y=".5" width="179" height="99" rx="14" fill="#0f172a" stroke="#1e293b"/>'
                 f'<rect x="18" y="0" width="144" height="2" rx="1" fill="{col}" fill-opacity=".8"/>'
                 f'<circle cx="34" cy="30" r="18" fill="{col}" fill-opacity=".12"/>'
                 f'<g transform="translate(24,20)" stroke="{col}" stroke-width="1.7" stroke-linecap="round" fill="none">{ICONS[ic]}</g>'
                 f'<text x="62" y="27" font-family="{SANS}" font-size="13" font-weight="700" fill="#e2e8f0">{lab}</text>'
                 f'<text x="62" y="43" font-family="{MONO}" font-size="10.5" fill="#94a3b8">{sub}</text>'
                 f'<text x="16" y="84" font-family="{SANS}" font-size="32" font-weight="800" fill="{num_col}">{fmt(val)}</text></g>')
    # languages panel
    px, pw = 660, 308
    body += (f'<path d="M634 70V282" stroke="#1e293b"/>'
             f'<text x="{px}" y="84" font-family="{SANS}" font-size="14" font-weight="700" fill="#f1f5f9">Most-used languages</text>')
    langs = sorted(s["langs"].items(), key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in langs)
    if total:
        top = langs[:5]
        rest = total - sum(v[0] for _, v in top)
        segs = [(n, c, sz) for n, (sz, c) in top] + ([("Other", "#475569", rest)] if rest > 0 else [])
        body += f'<clipPath id="bar"><rect x="{px}" y="100" width="{pw}" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">'
        x = px
        for n, c, sz in segs:
            w = pw * sz / total
            body += f'<rect x="{x:.1f}" y="100" width="{w+0.6:.1f}" height="12" fill="{c}"/>'
            x += w
        body += "</g>"
        for i, (n, c, sz) in enumerate(segs):
            y = 144 + i * 26
            body += (f'<circle cx="{px+5}" cy="{y-4}" r="5" fill="{c}"/>'
                     f'<text x="{px+20}" y="{y}" font-family="{MONO}" font-size="12.5" fill="#cbd5e1">{esc(n)}</text>'
                     f'<text x="{px+pw}" y="{y}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="#94a3b8">{sz/total*100:.1f}%</text>')
    else:
        body += f'<rect x="{px}" y="100" width="{pw}" height="12" rx="6" fill="#1e293b"/>'
        for i, w in enumerate([210, 160, 120, 90]):
            y = 140 + i * 26
            body += f'<rect x="{px}" y="{y-9}" width="{w}" height="10" rx="5" fill="#172033"/>'
        body += f'<text x="{px}" y="262" font-family="{MONO}" font-size="11" fill="#64748b">Loads after the first workflow run</text>'
    today = datetime.date.today().strftime("%d %b %Y")
    body += (f'<path d="M32 304H{W-32}" stroke="#1e293b"/>'
             f'<text x="32" y="328" font-family="{MONO}" font-size="11" fill="#64748b">Languages by code size · public repositories only</text>'
             f'<circle cx="{W-172}" cy="324" r="3.5" fill="#34d399" class="d"/>'
             f'<text x="{W-32}" y="328" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">Updated {today}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" data-live="{str(live).lower()}">'
           f'<style>{style}</style>{body}</svg>')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(svg)


if __name__ == "__main__":
    stats = get()
    live = any(stats[k] is not None for k in ("contrib", "repos", "stars"))
    if not live and os.path.exists(OUT) and 'data-live="true"' in open(OUT, encoding="utf-8").read():
        print("No fresh data; keeping the last good stats.svg")
        raise SystemExit(0)
    render(stats, live)
    print("stats.svg written:", {k: v for k, v in stats.items() if k != "langs"})
