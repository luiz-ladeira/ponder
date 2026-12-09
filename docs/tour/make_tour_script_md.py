"""Tour script in Markdown, generated from the built mock so the two cannot drift.
This file is the editable source: story_md_to_json.py reads it back."""
import json
MOCK='aopwiki_explorer_story_mock.html'; OUT='ponder_tour_script.md'
GRAPH='/home/ladeira/Ponder/frontend/public/aopwiki_graph_data.json'
h=open(MOCK,encoding='utf-8').read()
i=h.index('const TOUR=')+len('const TOUR='); j=h.index('\n',i)
T=json.loads(h[i:j].rstrip().rstrip(';'))
D=json.load(open(GRAPH)); KER={k['id']:k for k in D['ker']}; KE={k['id']:k for k in D['ke']}
AOP={a['id']:a for a in D['aop']}
STAGE={
 1:'Network view, whole release fitted to the stage. Nothing singled out. The page dims; the canvas stays lit.',
 2:'Camera flies in to AOP 478. Its 10 key events and 22 relationships hold full opacity, the rest of the map falls to 10%.',
 3:'Camera closes on the two key events of KER 1977. The relationship card opens, shifted left; the camera offsets right so the lit pair clears it.',
 4:'Camera travels to KER 1718; its card replaces the previous one; the lit pair changes with it.',
 5:'Camera travels to KER 2548; its card replaces the previous one.',
 6:'Highlight released, card closed, camera returns to the fitted whole map.',
 7:'Whole map held. The nodes drop to flat grey at low opacity and every edge thickens, so the relationships are the subject. Only the 392 written-through ones carry the green; the rest stay grey. The colour is flat - nothing animates.',
 8:'As before, with the amber 381 carrying the colour instead.',
 9:'As before, with the pale red 1,608 carrying the colour instead. The last network beat before the charts.',
 10:'Data tab. AOP assessment level donut alone on the stage; the other donuts and all bar panels are off.',
 11:'Data tab. Key event description level donut alone.',
 12:'Data tab. Relationship level donut alone.',
 13:'Data tab. The two stacked bar panels, AOP assessment level and relationship level, one above the other across all 35 releases; the donuts are off.',
 14:'Data tab, AOP assessment level alone. The chart moves in on the newest column - the viewBox narrows to 1.55x, so the plot keeps its proportions and stays centred in the panel, showing the last 25 releases - and only the 2026-10-01 bar’s yellow, red and grey segments stay at full strength, with a small card beside them reading "Ponder can help here". The y-axis labels sit outside the window while it is zoomed.',
 15:'Back to the network and the scrim lifts, but the map opens flat grey at 5x zoom, centred. Relationships then light green once each, running from the centre outwards with a little scatter - three at a time for the first two seconds, accelerating to six - while each key event regains its colour as one of its relationships fires and the camera pulls back to the fitted whole map over exactly the span of the sweep, about 11 seconds. The 134 key events no relationship can light then sparkle on their own, in random order, one flash each over a further 3.4 seconds, until the whole diagram is in colour. Skipped straight to the finished state when the browser asks for reduced motion.',
}
tot=sum(b['dwell'] for b in T['beats'])/1000.0
L=[]
L.append("# Ponder's AOP-Wiki Explorer — guided tour\n")
L.append("Narration script, revision 14 · AOP-Wiki release 2026-10-01 · %d beats · "
         "about %d min %02d s unattended\n" % (len(T['beats']), tot//60, tot%60))
L.append("> **This file is the editable source of the tour.** Change a *title*, an *on screen* "
         "figure, a *dwell* or a *narration* paragraph here, then run "
         "`python story_md_to_json.py && python build_story_mock.py` to rebuild the mock, and "
         "`python make_tour_script_pdf.py` for the print version. Keep the headings and the "
         "`- **field:**` lines as they are — the parser reads them. The *stage* lines describe what "
         "the page does and are not read back; changing one is a request, not a change.\n")
L.append("## How it runs\n")
L.append("A **Tour** button sits beside the Network / Data switch. Pressing it drops a "
         "semi-transparent dark grey scrim over the header and the control panel and lifts the stage "
         "above it, so the lit part of the page carries the eye. One card at a time appears bottom "
         "right with the beat number, the on-screen figure, a title and the narration; each card "
         "change moves the page itself — camera, tab, open card, donut selection. The tour plays "
         "unattended with a progress bar, and **Back**, **Pause**, **Restart** and **Next**, or the arrow keys, "
         "space and Escape, take it over at any point. Leaving the tour restores the view and every "
         "panel exactly as it was. Nothing is drawn by a second renderer: every move calls the "
         "explorer's own camera, cards and panels.\n")
L.append("## Opening card\n")
L.append("- **Title:** %s" % T['title'])
L.append("- **Subtitle:** %s\n" % T['subtitle'])
for b in T['beats']:
    L.append("---\n")
    L.append("## Beat %d of %d — %s\n" % (b['n'], len(T['beats']), b['title']))
    L.append("- **On screen:** %s" % (b['figure'] or '—'))
    L.append("- **Dwell:** %d s" % round(b['dwell']/1000))
    L.append("- **Stage:** *%s*\n" % STAGE[b['n']])
    L.append("%s\n" % b['body'])
L.append("---\n")
L.append("## Closing line\n")
L.append("*%s*\n" % T['closing'])
L.append("## The three relationships on screen\n")
L.append("| KER | Upstream → downstream key event | WoE / QU | Fields | Characters | AOPs |")
L.append("|---|---|---|---|---|---|")
for kid in (2815,1718,2548):
    k=KER[kid]; ch=k['bp']+k['em']+k['qu']+k['un']
    aops=', '.join('%d%s'%(a,'*' if AOP[a]['s']=='WPHA/WNT Endorsed' else '') for a in k['ao'])
    L.append("| %d | %s → %s | %s / %s | %d of 8 | %s | %s |" %
             (kid, KE[k['u']]['n'], KE[k['d']]['n'], k['w'], k['q'], k['nf'], format(ch,','), aops))
L.append("\n\\* OECD WPHA/WNT Endorsed. Characters are biological plausibility, empirical support, "
         "quantitative understanding and uncertainties summed, as counted in the 2026-10-01 release; "
         "ratings are the best across each relationship's parent AOPs.\n")
L.append("No relationship cited by an endorsed AOP is empty in this release — 242 are fully assessed "
         "and 17 partly written — so the third example necessarily comes from AOPs carrying no OECD "
         "status. In all 17 partly written ones the field still open is the same, quantitative "
         "understanding.\n")
L.append("## Where the figures come from\n")
L.append("Every number spoken in the tour is measured from the AOP-Wiki release of 2026-10-01 as "
         "loaded by the explorer, or from its 35-release census running back to 2018-01-29: the "
         "release counts (1,602 key events, 2,381 relationships, 599 AOPs, 134 unconnected key "
         "events, 42 endorsed pathways), the three assessment-level splits read by the donuts "
         "(AOPs 114 / 262 / 169 / 54; key events 953 / 79 / 570; relationships 1,608 / 381 / 392), "
         "the corpus figures (741 relationships carrying text, median 4,110 characters) and the "
         "growth rates (relationships 1,054 to 2,381, about 153 a year; full assessments 152 to 392, "
         "or 27.7 a year, from which the ~58 years follows). Ponder's own description — sixteen "
         "topics, four rated with the OECD Developers' Handbook descriptors — comes from the "
         "product's About page.\n")
L.append("'Every relationship assessed' follows the donut's own rule, reproduced exactly on this "
         "release: biological plausibility, empirical support and quantitative understanding all "
         "written, and neither weight of evidence nor quantitative understanding left as Not "
         "Specified. 54 of the 599 pathways meet it, and AOP 478, with 22 relationships, is the "
         "largest of them.\n")
open(OUT,'w',encoding='utf-8',newline='\n').write('\n'.join(L))
print('wrote',OUT)
