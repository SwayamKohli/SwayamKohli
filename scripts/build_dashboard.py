#!/usr/bin/env python3
"""Builds stats/dashboard.svg from your public GitHub data. Standard library only.
Run by .github/workflows/profile-stats.yml. Needs GITHUB_TOKEN and USERNAME env vars."""
import html, json, os, sys, urllib.request, datetime

NAVY0="#07111F"; NAVY1="#0C2038"; NAVY2="#12304F"; LINE="#23476B"
GOLD="#F5C242"; CRIM="#D7263D"; TEAL="#2EC4B6"; PARCH="#F2E3C0"; CHALK="#E8EEF6"; MUTE="#93A9C4"
SERIF="Georgia, 'Times New Roman', serif"; SANS="'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
HEAT=["#112A44","#17566B","#2EC4B6","#F5C242","#F26A4B"]
LANG_COLORS=[TEAL,GOLD,CRIM,PARCH,"#7C9CD6","#F26A4B"]
esc=lambda s: html.escape(str(s), quote=True)

QUERY="""
query($login:String!){ user(login:$login){
  repos: repositories(ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, first:100){
    totalCount
    nodes{ stargazerCount languages(first:8, orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name } } } } }
  contributionsCollection{ contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } } } }"""

def fetch(login, token):
    req=urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query":QUERY,"variables":{"login":login}}).encode(),
        headers={"Authorization":f"bearer {token}","Content-Type":"application/json","User-Agent":"profile-dashboard"})
    with urllib.request.urlopen(req, timeout=30) as r: d=json.load(r)
    if "errors" in d: raise RuntimeError(d["errors"])
    return d["data"]["user"]

def summarise(u):
    cal=u["contributionsCollection"]["contributionCalendar"]
    days=[d for w in cal["weeks"] for d in w["contributionDays"]]
    counts=[d["contributionCount"] for d in days]
    longest=run=0
    for c in counts:
        run=run+1 if c>0 else 0; longest=max(longest,run)
    cur=0; i=len(counts)-1
    if i>=0 and counts[i]==0: i-=1          # today may not have commits yet
    while i>=0 and counts[i]>0: cur+=1; i-=1
    langs={}
    for r in u["repos"]["nodes"]:
        for e in r["languages"]["edges"]: langs[e["node"]["name"]]=langs.get(e["node"]["name"],0)+e["size"]
    tot=sum(langs.values()) or 1
    top=sorted(langs.items(), key=lambda kv:-kv[1])[:6]
    return dict(weeks=cal["weeks"], total=cal["totalContributions"], cur=cur, longest=longest,
        repos=u["repos"]["totalCount"], stars=sum(r["stargazerCount"] for r in u["repos"]["nodes"]),
        langs=[(n,v/tot*100) for n,v in top])

def level(c, mx):
    if c==0: return 0
    q=c/mx if mx else 0
    return 1 if q<=.25 else 2 if q<=.5 else 3 if q<=.75 else 4

def render(d, synced=""):
    W,H=840,470
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t"><title id="t">GitHub telemetry</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{NAVY1}"/><stop offset="1" stop-color="{NAVY0}"/></linearGradient>
<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="{LINE}" stroke-width=".6" opacity=".45"/></pattern></defs>
<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18" fill="url(#bg)" stroke="{LINE}" stroke-width="2"/><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18" fill="url(#grid)"/>
<text x="40" y="62" font-family="{SERIF}" font-size="30" fill="{PARCH}">Telemetry</text>
<rect x="40" y="74" width="64" height="3" fill="{CRIM}"/><rect x="110" y="74" width="24" height="3" fill="{GOLD}"/>
<text x="152" y="79" font-family="{SANS}" font-size="17" fill="{MUTE}">public activity, last 12 months</text>
'''
    vals=[("Contributions",d["total"] if d else "-"),("Current streak",f'{d["cur"]} days' if d else "-"),("Longest streak",f'{d["longest"]} days' if d else "-"),("Public repos",d["repos"] if d else "-"),("Stars earned",d["stars"] if d else "-")]
    tw=(W-80-4*12)/5
    for i,(lab,v) in enumerate(vals):
        x=40+i*(tw+12)
        s+=f'<rect x="{x:.1f}" y="100" width="{tw:.1f}" height="78" rx="12" fill="{NAVY2}" stroke="{LINE}" stroke-width="1.2"/><text x="{x+tw/2:.1f}" y="140" text-anchor="middle" font-family="{SERIF}" font-size="26" fill="{GOLD}">{esc(v)}</text><text x="{x+tw/2:.1f}" y="164" text-anchor="middle" font-family="{SANS}" font-size="14" fill="{MUTE}">{esc(lab)}</text>'
    weeks=d["weeks"] if d else [{"contributionDays":[{"contributionCount":0}]*7}]*53
    mx=max([x["contributionCount"] for w in weeks for x in w["contributionDays"]]+[1])
    cell,gap=11,3; gx=(W-len(weeks)*(cell+gap)+gap)/2
    for wi,w in enumerate(weeks):
        for di,day in enumerate(w["contributionDays"]):
            s+=f'<rect x="{gx+wi*(cell+gap):.1f}" y="{204+di*(cell+gap)}" width="{cell}" height="{cell}" rx="2.5" fill="{HEAT[level(day["contributionCount"],mx)]}"/>'
    lx=W-40-5*14-70
    s+=f'<text x="{lx-8}" y="318" text-anchor="end" font-family="{SANS}" font-size="13" fill="{MUTE}">Less</text>'
    for i,c in enumerate(HEAT): s+=f'<rect x="{lx+i*14}" y="308" width="11" height="11" rx="2.5" fill="{c}"/>'
    s+=f'<text x="{lx+5*14+4}" y="318" font-family="{SANS}" font-size="13" fill="{MUTE}">More</text>'
    s+=f'<text x="40" y="318" font-family="{SANS}" font-size="16" fill="{CHALK}">Languages by code size, public repos</text>'
    if d and d["langs"]:
        x=40; 
        for i,(n,p) in enumerate(d["langs"]):
            w=max(4,768*p/sum(q for _,q in d["langs"]))
            s+=f'<rect x="{x:.1f}" y="334" width="{w:.1f}" height="16" fill="{LANG_COLORS[i%6]}"/>'; x+=w
        s=s.replace(f'<rect x="40.0" y="334"',f'<rect rx="8" x="40.0" y="334"',1)
        lx2=40; ly=382
        for i,(n,p) in enumerate(d["langs"]):
            t=f"{n} {p:.1f}%"; wd=len(t)*8.4+34
            if lx2+wd>W-40: lx2=40; ly+=26
            s+=f'<circle cx="{lx2+6}" cy="{ly-5}" r="6" fill="{LANG_COLORS[i%6]}"/><text x="{lx2+20}" y="{ly}" font-family="{SANS}" font-size="15" fill="{CHALK}">{esc(t)}</text>'; lx2+=wd
    else:
        s+=f'<rect x="40" y="334" width="768" height="16" rx="8" fill="{NAVY2}"/><text x="40" y="384" font-family="{SANS}" font-size="15" fill="{MUTE}">Waiting for the first sync. Run the "Profile telemetry" workflow once from the Actions tab.</text>'
    s+=f'<text x="{W-40}" y="{H-26}" text-anchor="end" font-family="{SANS}" font-size="13" fill="{MUTE}">{esc("Synced "+synced if synced else "Not synced yet")}</text></svg>'
    return s

def main():
    token=os.environ.get("GITHUB_TOKEN"); login=os.environ.get("USERNAME")
    if not token or not login: sys.exit("GITHUB_TOKEN and USERNAME are required")
    d=summarise(fetch(login,token))
    os.makedirs("stats",exist_ok=True)
    open("stats/dashboard.svg","w",encoding="utf-8").write(render(d, datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")))
    print("stats/dashboard.svg written")
if __name__=="__main__": main()
