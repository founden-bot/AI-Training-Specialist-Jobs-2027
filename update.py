#!/usr/bin/env python3
"""
Auto-refreshes open, direct-paying specialist AI training & evaluation roles from
AITraining.jobs live JSON feeds (/feeds/developers.json and /feeds/domain-experts.json).

Every link carries distinct attribution (utm_source=gh-specialists-2027) so resulting
visits, signups, and applications are cleanly distinguished from older sources.
Waitlists, closed roles, and non-paying listings are excluded upstream via direct=true.
"""
import csv
import json
import os
import urllib.request
from datetime import datetime, timezone

SOURCE_TAG = "gh-specialists-2027"
OPEN_ROLES_BASE = (
    "https://aitraining.jobs/open-roles"
    "?src=gh-specialists-2027&utm_source=gh-specialists-2027"
    "&utm_medium=github-repo&utm_campaign=specialist-openings-2027"
)
UA = "Mozilla/5.0 (compatible; AITrainingJobs-SpecialistDirectory/1.0; +https://aitraining.jobs/open-roles)"

DISCIPLINES = [
    ("coding", "Software, ML & Security Engineering", "software-engineering.md"),
    ("medicine-clinical", "Medicine, Nursing & Clinical Healthcare", "medicine-clinical.md"),
    ("finance-accounting", "Finance, Accounting, CPAs & Economics", "finance-accounting.md"),
    ("law-legal", "Law, Attorneys & Legal Practice", "law-legal.md"),
    ("stem-phd", "STEM PhDs, Physical & Life Sciences", "stem-phd.md"),
    ("bilingual-tier1", "Bilingual & Native Tier-1 Languages", "bilingual-tier1.md"),
]

COUNTRIES = [
    ("US", "United States"),
    ("GB", "United Kingdom"),
    ("CA", "Canada"),
    ("AU", "Australia"),
    ("DE", "Germany"),
    ("FR", "France"),
    ("IE", "Ireland"),
    ("NL", "Netherlands"),
    ("CH", "Switzerland"),
]


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def esc(text) -> str:
    if not text:
        return ""
    return str(text).replace("|", "\\|").replace("\n", " ").replace("\r", " ").strip()


def role_row(r: dict) -> str:
    title = esc(r.get("title") or "Untitled role")
    url = r.get("url") or OPEN_ROLES_BASE
    plat = esc(r.get("platform") or "")
    pay = esc(r.get("pay") or r.get("compensation_text") or "See listing")
    elig = esc(r.get("eligibility") or "See listing")
    screen = esc(r.get("screening_format") or "")
    return f"| [{title}]({url}) | {plat} | {pay} | {elig} | {screen} |"


def write_table(path: str, heading: str, intro: str, roles: list, live_link: str, updated: str):
    lines = [
        f"# {heading}",
        "",
        intro,
        "",
        f"**Last refreshed:** {updated} | **Open roles:** {len(roles)} | [Filter live by country on AITraining.jobs]({live_link})",
        "",
        "| Role | Platform | Advertised Pay | Eligibility | Screening |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in roles:
        lines.append(role_row(r))
    lines.extend([
        "",
        "---",
        "Some of the links are from our partners. We might earn a commission if you click one.",
        "Updated twice daily from live hourly platform reads on [AITraining.jobs](" + OPEN_ROLES_BASE + ").",
        "",
    ])
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    dev_all = fetch_json(
        f"https://aitraining.jobs/feeds/developers.json?direct=true&source={SOURCE_TAG}&limit=250"
    )
    exp_all = fetch_json(
        f"https://aitraining.jobs/feeds/domain-experts.json?direct=true&source={SOURCE_TAG}&limit=250"
    )

    # Fetch each domain-expert track individually so none are truncated by the 250-item feed cap.
    all_roles = []
    seen = set()

    for r in dev_all.get("roles", []):
        if r["id"] not in seen:
            seen.add(r["id"])
            r["discipline"] = "coding"
            all_roles.append(r)

    for key, _label, _fname in DISCIPLINES[1:]:
        d = fetch_json(
            f"https://aitraining.jobs/feeds/domain-experts.json?direct=true&track={key}&source={SOURCE_TAG}&limit=250"
        )
        for r in d.get("roles", []):
            if r["id"] not in seen:
                seen.add(r["id"])
                r["discipline"] = key
                all_roles.append(r)

    updated = dev_all.get("updated") or exp_all.get("updated") or now_utc

    # 1. Write discipline Markdown files
    os.makedirs("disciplines", exist_ok=True)
    disc_counts = {}
    for key, label, fname in DISCIPLINES:
        subset = [r for r in all_roles if r["discipline"] == key]
        disc_counts[key] = len(subset)
        live_link = f"{OPEN_ROLES_BASE}&discipline={key}&utm_content={key}"
        write_table(
            os.path.join("disciplines", fname),
            f"{label}: Open AI Training Roles",
            f"Current remote AI evaluation, rubric, and training contracts in **{label}** with direct applications (waitlists excluded).",
            subset,
            live_link,
            updated,
        )

    # 2. Write country Markdown files using live server-side affirmative country eligibility
    os.makedirs("countries", exist_ok=True)
    country_counts = {}
    for code, cname in COUNTRIES:
        c_dev = fetch_json(
            f"https://aitraining.jobs/feeds/developers.json?direct=true&country={code}&source={SOURCE_TAG}&limit=250"
        )
        c_seen = set()
        c_roles = []
        for r in c_dev.get("roles", []):
            if r["id"] not in c_seen:
                c_seen.add(r["id"])
                c_roles.append(r)
        for key, _lbl, _fn in DISCIPLINES[1:]:
            c_exp = fetch_json(
                f"https://aitraining.jobs/feeds/domain-experts.json?direct=true&track={key}&country={code}&source={SOURCE_TAG}&limit=250"
            )
            for r in c_exp.get("roles", []):
                if r["id"] not in c_seen:
                    c_seen.add(r["id"])
                    c_roles.append(r)
        country_counts[code] = len(c_roles)
        live_link = f"{OPEN_ROLES_BASE}&country={code}&utm_content=country-{code.lower()}"
        write_table(
            os.path.join("countries", f"{code}.md"),
            f"Open Specialist AI Training Roles in {cname} ({code})",
            f"Verified current remote specialist AI training openings affirmatively open to residents of **{cname}** (waitlists and payout-excluded platforms removed).",
            c_roles,
            live_link,
            updated,
        )

    # 3. Write machine-readable JSON & CSV
    os.makedirs("data", exist_ok=True)
    with open("data/open-roles.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "updated": updated,
                "refreshed_utc": now_utc,
                "source": OPEN_ROLES_BASE,
                "total_open": len(all_roles),
                "by_discipline": disc_counts,
                "by_country": country_counts,
                "roles": [
                    {
                        "id": r["id"],
                        "title": r["title"],
                        "discipline": r["discipline"],
                        "track": r.get("track"),
                        "platform": r.get("platform"),
                        "pay": r.get("pay"),
                        "pay_hourly_low": r.get("pay_hourly_low"),
                        "pay_hourly_high": r.get("pay_hourly_high"),
                        "eligibility": r.get("eligibility"),
                        "screening_format": r.get("screening_format"),
                        "url": r.get("url"),
                    }
                    for r in all_roles
                ],
            },
            f,
            indent=2,
        )

    with open("data/open-roles.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "discipline", "title", "platform", "pay", "eligibility", "screening_format", "url"])
        for r in all_roles:
            w.writerow([
                r["id"],
                r["discipline"],
                r["title"],
                r.get("platform") or "",
                r.get("pay") or r.get("compensation_text") or "",
                r.get("eligibility") or "",
                r.get("screening_format") or "",
                r.get("url") or "",
            ])

    # 4. Write root README.md
    readme = [
        "# Open Specialist AI Training & Evaluation Jobs (2027)",
        "",
        "A twice-daily auto-updated directory of **current, direct-paying remote AI training contracts** for practicing specialists: software and ML engineers, physicians, nurses, attorneys, CPAs, STEM PhDs, and bilingual reviewers.",
        "",
        f"**Last refreshed:** {updated} | **Total open direct roles:** {len(all_roles)} | **[Filter live by field and country on AITraining.jobs]({OPEN_ROLES_BASE})**",
        "",
        "Every listing is read hourly from hiring platforms' own job boards with closed postings, waitlists, and payout-excluded jurisdictions removed automatically.",
        "",
        "## Browse by Discipline",
        "",
        "| Discipline | Open Roles | Directory File | Live Interactive Board |",
        "| --- | ---: | --- | --- |",
    ]
    for key, label, fname in DISCIPLINES:
        live_link = f"{OPEN_ROLES_BASE}&discipline={key}&utm_content={key}"
        readme.append(
            f"| **{label}** | {disc_counts[key]} | [disciplines/{fname}](disciplines/{fname}) | [Open live roles]({live_link}) |"
        )

    readme.extend([
        "",
        "## Browse by Country Eligibility",
        "",
        "| Country | Verified Eligible Roles | Directory File | Live Interactive Board |",
        "| --- | ---: | --- | --- |",
    ])
    for code, cname in COUNTRIES:
        live_link = f"{OPEN_ROLES_BASE}&country={code}&utm_content=country-{code.lower()}"
        readme.append(
            f"| **{cname} ({code})** | {country_counts[code]} | [countries/{code}.md](countries/{code}.md) | [Open {code} roles]({live_link}) |"
        )

    readme.extend([
        "",
        "## Sample Current Openings (Top 20)",
        "",
        "| Role | Platform | Advertised Pay | Eligibility | Screening |",
        "| --- | --- | --- | --- | --- |",
    ])
    for r in all_roles[:20]:
        readme.append(role_row(r))

    readme.extend([
        "",
        "## Machine-Readable Data & Live Feeds",
        "",
        "- JSON snapshot: [`data/open-roles.json`](data/open-roles.json)",
        "- CSV snapshot: [`data/open-roles.csv`](data/open-roles.csv)",
        "- Live 2027 Specialist Platform Shortlist (coding, medicine, law, finance, STEM, languages): `https://aitraining.jobs/best-ai-training-platforms?src=gh-specialists-2027&utm_source=github&utm_medium=repo&utm_campaign=q1-2027-shortlist`",
        "- Live hourly Developer JSON / RSS: `https://aitraining.jobs/feeds/developers.json?direct=true` | `https://aitraining.jobs/feeds/developers.xml?direct=true`",
        "- Live hourly Domain Expert JSON / RSS: `https://aitraining.jobs/feeds/domain-experts.json?direct=true` | `https://aitraining.jobs/feeds/domain-experts.xml?direct=true`",
        "- Keyless Remote MCP Server (Streamable HTTP, v1.12.0, zero auth): `https://aitraining.jobs/api/mcp` (discovery: `https://aitraining.jobs/.well-known/mcp.json`, Official MCP Registry `jobs.aitraining/ai-training-jobs`). Use `get_role_brief` or `get_specialist_ai_training_guide` for live role briefs, requirements, screening steps, and payout schedules across Turing, AfterQuery, Terac, Fleet AI, SME Careers, and 60+ platforms.",
        "",
        "---",
        "Some of the links are from our partners. We might earn a commission if you click one.",
        f"Maintained automatically via GitHub Actions from [AITraining.jobs]({OPEN_ROLES_BASE}). Licensed CC BY 4.0.",
        "",
    ])
    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(readme))

    # 5. Refresh sitemap.xml for GitHub Pages search discovery
    today_iso = updated[:10]
    pages_base = "https://founden-bot.github.io/AI-Training-Specialist-Jobs-2027"
    sm_urls = [f"{pages_base}/"] + [
        f"{pages_base}/disciplines/{fname.replace(".md", ".html")}" for _, _, fname in DISCIPLINES
    ] + [
        f"{pages_base}/countries/{code}.html" for code, _ in COUNTRIES
    ]
    sm_xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
        + "\n".join(f"  <url><loc>{u}</loc><lastmod>{today_iso}</lastmod></url>" for u in sm_urls)
        + "\n</urlset>\n"
    )
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sm_xml)

    print(f"Generated {len(all_roles)} roles across {len(DISCIPLINES)} disciplines and {len(COUNTRIES)} countries.")


if __name__ == "__main__":
    main()
