"""Tour script, print form. Reads the beat payload straight out of the built mock
so the document and the running tour cannot drift apart."""
import json, re
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle, KeepTogether, HRFlowable)

MOCK = 'aopwiki_explorer_story_mock.html'
OUT  = 'ponder_tour_script.pdf'
GRAPH = '/home/ladeira/Ponder/frontend/public/aopwiki_graph_data.json'

html = open(MOCK, encoding='utf-8').read()
i = html.index('const TOUR=') + len('const TOUR=')
j = html.index('\n', i)
TOUR = json.loads(html[i:j].rstrip().rstrip(';'))
D = json.load(open(GRAPH))
KER = {k['id']: k for k in D['ker']}; KE = {k['id']: k for k in D['ke']}
AOP = {a['id']: a for a in D['aop']}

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

INK, MUTED, RULE, ACCENT = colors.HexColor('#1f2328'), colors.HexColor('#5b6980'), colors.HexColor('#eceee9'), colors.HexColor('#4f7f3a')
def st(name, **kw):
    base = dict(fontName='Helvetica', fontSize=10, leading=14, textColor=INK)
    base.update(kw); return ParagraphStyle(name, **base)
H1   = st('H1', fontName='Helvetica-Bold', fontSize=19, leading=23, spaceAfter=3)
SUB  = st('SUB', fontSize=10.5, leading=15, textColor=MUTED, spaceAfter=2)
H2   = st('H2', fontName='Helvetica-Bold', fontSize=12, leading=15, spaceBefore=14, spaceAfter=6)
BODY = st('BODY', fontName='Times-Roman', fontSize=10.6, leading=15.2)
LAB  = st('LAB', fontName='Helvetica-Bold', fontSize=8.4, leading=11, textColor=colors.HexColor('#8a9188'))
BT   = st('BT', fontName='Helvetica-Bold', fontSize=13.2, leading=16, spaceBefore=1)
FIG  = st('FIG', fontName='Helvetica-Bold', fontSize=14, leading=17, textColor=ACCENT)
NAR  = st('NAR', fontName='Times-Roman', fontSize=11.4, leading=16.4, spaceBefore=4)
STG  = st('STG', fontName='Helvetica-Oblique', fontSize=8.8, leading=12.4, textColor=MUTED, spaceBefore=5)
SMALL= st('SMALL', fontSize=8.8, leading=12.4, textColor=MUTED)
CLOSE= st('CLOSE', fontName='Times-Italic', fontSize=11.6, leading=16.6, textColor=INK)

def hr(sp=7): return HRFlowable(width='100%', thickness=.6, color=RULE, spaceBefore=sp, spaceAfter=sp)

total = sum(b['dwell'] for b in TOUR['beats']) / 1000.0
F = []
F += [Paragraph("Ponder&rsquo;s AOP-Wiki Explorer &mdash; guided tour", H1),
      Paragraph("Narration script, revision 14 &middot; AOP-Wiki release 2026-10-01 &middot; "
                "13 beats, about %d minutes %d seconds unattended" % (total//60, total % 60), SUB),
      hr(9),
      Paragraph("How it runs", H2),
      Paragraph("A <b>Tour</b> button sits beside the Network / Data switch. Pressing it drops a "
                "semi-transparent dark grey scrim over the header and the control panel and lifts the "
                "stage above it, so the lit part of the page carries the eye. One card at a time appears "
                "bottom right carrying the beat number, the on-screen figure, a title and the narration "
                "below; each card change moves the page itself &mdash; camera, tab, open card, donut "
                "selection. The tour plays unattended with a progress bar, and <b>Back</b>, <b>Pause</b>, <b>Restart</b> "
                "and <b>Next</b> or the arrow keys, space and Escape take it over at any point. Leaving "
                "the tour restores the view and every panel exactly as it was.", BODY),
      Paragraph("Dwell times below are the unattended reading allowance for each beat, scaled to its "
                "length. Nothing in the tour is drawn by a second renderer: every move calls the "
                "explorer&rsquo;s own camera, cards and panels.", BODY),
      hr(9),
      Paragraph(TOUR['title'], st('TT', fontName='Helvetica-Bold', fontSize=14, leading=18)),
      Paragraph(TOUR['subtitle'], SUB)]

for b in TOUR['beats']:
    blk = [Paragraph("BEAT %d of %d &nbsp;&middot;&nbsp; %d s" % (b['n'], len(TOUR['beats']),
                     round(b['dwell']/1000)), LAB),
           Paragraph(b['title'], BT)]
    if b['figure']:
        blk.append(Paragraph("on screen &nbsp;&nbsp;<font color='#4f7f3a'>%s</font>" % b['figure'],
                             st('F2', fontSize=8.4, leading=16, textColor=colors.HexColor('#8a9188'))))
    blk.append(Paragraph(b['body'], NAR))
    blk.append(Paragraph("STAGE &nbsp;&nbsp;" + STAGE[b['n']], STG))
    if b['n'] == len(TOUR['beats']):
        blk += [Spacer(1, 5), Paragraph(TOUR['closing'], CLOSE)]
    blk.append(hr())
    F.append(KeepTogether(blk))

# ---- appendix A: the three relationships, read back from the release file
def row(kid):
    k = KER[kid]
    chars = k['bp'] + k['em'] + k['qu'] + k['un']
    return [str(kid),
            '%s &rarr; %s' % (KE[k['u']]['n'], KE[k['d']]['n']),
            '%s / %s' % (k['w'], k['q']),
            '%d of 8' % k['nf'],
            '{:,}'.format(chars),
            ', '.join('%d%s' % (a, '*' if AOP[a]['s'] == 'WPHA/WNT Endorsed' else '') for a in k['ao'])]

data = [['KER', 'Upstream &rarr; downstream key event', 'WoE / QU', 'Fields', 'Characters', 'AOPs']]
data += [row(2815), row(1718), row(2548)]
tbl = Table([[Paragraph(c, SMALL) for c in r] for r in data],
            colWidths=[14*mm, 64*mm, 22*mm, 15*mm, 21*mm, 31*mm])
tbl.setStyle(TableStyle([('GRID', (0,0), (-1,-1), .5, RULE),
                         ('VALIGN', (0,0), (-1,-1), 'TOP'),
                         ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f7f8f6')),
                         ('LEFTPADDING', (0,0), (-1,-1), 5), ('RIGHTPADDING', (0,0), (-1,-1), 5),
                         ('TOPPADDING', (0,0), (-1,-1), 4), ('BOTTOMPADDING', (0,0), (-1,-1), 4)]))
F += [Paragraph("The three relationships on screen", H2), tbl,
      Paragraph("* OECD WPHA/WNT Endorsed. Characters are the sum of biological plausibility, "
                "empirical support, quantitative understanding and uncertainties as counted in the "
                "2026-10-01 release; ratings are the best across each relationship&rsquo;s parent AOPs.",
                SMALL),
      Paragraph("No relationship cited by an endorsed AOP is empty in this release &mdash; 242 are fully "
                "assessed and 17 partly written &mdash; so the third example necessarily comes from AOPs "
                "carrying no OECD status. In all 17 partly written ones the field still open is the same, "
                "quantitative understanding.", SMALL),
      Paragraph("\u2018Every relationship assessed\u2019 follows the donut\u2019s own rule, reproduced exactly on this release: biological plausibility, empirical support and quantitative understanding all written, and neither weight of evidence nor quantitative understanding left as Not Specified. 54 of the 599 pathways meet it, and AOP 478, with 22 relationships, is the largest of them.", SMALL),
      Paragraph("Where the figures come from", H2),
      Paragraph("Every number spoken in the tour is measured from the AOP-Wiki release of 2026-10-01 as "
                "loaded by the explorer, or from its 35-release census running back to 2018-01-29: the "
                "release counts (1,602 key events, 2,381 relationships, 599 AOPs, 134 unconnected key "
                "events, 42 endorsed pathways), the three assessment-level splits read by the donuts "
                "(AOPs 114 / 262 / 169 / 54; key events 953 / 79 / 570; relationships 1,608 / 381 / 392), "
                "the corpus figures (741 relationships carrying text, median 4,110 characters) and the "
                "growth rates (relationships 1,054 to 2,381, about 153 a year; full assessments 152 to "
                "392, or 27.7 a year, from which the ~58 years follows). Ponder&rsquo;s own description "
                "&mdash; sixteen topics, four rated with the OECD Developers&rsquo; Handbook descriptors "
                "&mdash; is taken from the product&rsquo;s About page.", BODY)]

doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=21*mm, rightMargin=21*mm,
                      topMargin=20*mm, bottomMargin=18*mm, title='Ponder tour script',
                      author='Ponder')
def deco(canv, d):
    canv.saveState()
    canv.setFont('Helvetica', 7.6); canv.setFillColor(colors.HexColor('#8a9188'))
    canv.drawString(21*mm, 11*mm, "Ponder \u2014 AOP-Wiki Explorer guided tour \u00b7 narration script, revision 14")
    canv.drawRightString(A4[0]-21*mm, 11*mm, str(canv.getPageNumber()))
    canv.restoreState()
doc.addPageTemplates([PageTemplate(id='p', frames=[Frame(21*mm, 18*mm, A4[0]-42*mm, A4[1]-38*mm, id='f')],
                                   onPage=deco)])
doc.build(F)
print('wrote', OUT, 'beats', len(TOUR['beats']), 'runtime_s', total)
