import json, sys, time, urllib.request, os
out = sys.argv[1]
U="https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates={y}&seasontype={st}&week={w}&groups=80&limit=400"
teams={}
for y in range(2005, 2027):
    games={}
    for st,weeks in ((2,range(1,17)),(3,[1])):
        for w in weeks:
            for a in range(3):
                try:
                    d=json.load(urllib.request.urlopen(U.format(y=y,st=st,w=w),timeout=30)); break
                except Exception as e:
                    time.sleep(2); d={'events':[]}
            for e in d.get('events',[]):
                if not e.get('competitions'): continue
                c=e['competitions'][0]
                if len(c.get('competitors',[]))!=2 or any(t.get('score') in (None,'') for t in c['competitors']): continue
                if not c['status']['type'].get('completed'): continue
                cs=c['competitors']
                h=[t for t in cs if t['homeAway']=='home'][0]; a_=[t for t in cs if t['homeAway']=='away'][0]
                for t in cs:
                    tm=t['team']; teams.setdefault(tm['id'],{'name':tm.get('location') or tm['displayName'],'full':tm['displayName'],'abbr':tm.get('abbreviation'),'color':tm.get('color'),'alt':tm.get('alternateColor')})
                games[e['id']]=dict(d=e['date'][:10],h=h['team']['id'],a=a_['team']['id'],hs=int(h['score']),as_=int(a_['score']),n=bool(c.get('neutralSite')),st=st,hc=h['team'].get('conferenceId'),ac=a_['team'].get('conferenceId'))
            time.sleep(0.15)
    json.dump(list(games.values()),open(f"{out}/{y}.json","w"))
    print(y,len(games),flush=True)
json.dump(teams,open(f"{out}/teams.json","w"))
