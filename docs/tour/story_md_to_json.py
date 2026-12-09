"""Read the edited Markdown script back into handoff/story_v3.json (the file the
mock builder consumes). Every beat must still be there, with its three fields."""
import json, re, sys
MD=sys.argv[1] if len(sys.argv)>1 else 'ponder_tour_script.md'
OUT='handoff/story_v3.json'
txt=open(MD,encoding='utf-8').read()
title=re.search(r'^- \*\*Title:\*\* (.+)$', txt, re.M).group(1).strip()
sub  =re.search(r'^- \*\*Subtitle:\*\* (.+)$', txt, re.M).group(1).strip()
close=re.search(r'## Closing line\s*\n+\*(.+?)\*\s*\n', txt, re.S).group(1).strip()
blocks=re.split(r'^## Beat ', txt, flags=re.M)[1:]
beats=[]
for blk in blocks:
    head=re.match(r'(\d+) of (\d+) — (.+)', blk.split('\n',1)[0])
    n, tot, btitle = int(head.group(1)), int(head.group(2)), head.group(3).strip()
    fig = re.search(r'^- \*\*On screen:\*\* (.+)$', blk, re.M).group(1).strip()
    dwell = int(re.search(r'^- \*\*Dwell:\*\* (\d+) s', blk, re.M).group(1))
    after = blk.split('- **Stage:**',1)[1].split('\n',1)[1]
    body = next(p.strip() for p in after.split('\n\n') if p.strip() and not p.lstrip().startswith(('-','#','---','|')))
    beats.append(dict(n=n, title=btitle, body=body,
                      figure=None if fig in ('—','-','') else fig, dwell_ms=dwell*1000))
assert len(beats)==tot==13 and [b['n'] for b in beats]==list(range(1,14)), 'beat set incomplete'
json.dump(dict(opening_title=title, opening_subtitle=sub, beats=beats, closing_line=close),
          open(OUT,'w'), indent=1)
print('parsed %d beats -> %s' % (len(beats), OUT))
