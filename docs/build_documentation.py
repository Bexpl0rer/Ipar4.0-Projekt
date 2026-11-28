from pathlib import Path
import csv, statistics, math, sys, types
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/'docs'; DOCS.mkdir(exist_ok=True)
# Load per-seed results saved by the reproducible analysis script.
with (DOCS/'monte_carlo_results.csv').open(encoding='utf-8',newline='') as f:
    mc=list(csv.DictReader(f))
by={mode:[r for r in mc if r['mode']==mode] for mode in ('single','average')}

def val(mode, field): return [float(r[field]) for r in by[mode]]
def mean_sd_ci(values):
    n=len(values); m=statistics.mean(values); sd=statistics.stdev(values)
    # same Cornish-Fisher t approximation as docs/monte_carlo.py
    z=statistics.NormalDist().inv_cdf(.975); df=n-1
    t=z+(z**3+z)/(4*df)+(5*z**5+16*z**3+3*z)/(96*df**2)+(3*z**7+19*z**5+17*z**3-15*z)/(384*df**3)
    d=t*sd/math.sqrt(n)
    return m,sd,m-d,m+d

def paired_ci(a,b): return mean_sd_ci([y-x for x,y in zip(a,b)])

# Figures are generated from project structure and the Monte Carlo output.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9})
fig,ax=plt.subplots(figsize=(12,3.0)); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis('off')
labels=[
    ('Talajmodell','3 zóna · vízkészlet'),
    ('Szimulált mérés','5 perc · ±0,5 pp'),
    ('MQTT publikáló','simulator.py'),
    ('MQTT broker','QoS 1 · lokális'),
    ('Vezérlő','single / average\n50% / 60%'),
    ('MQTT parancs','irrigation/command'),
    ('Szelep + léptetés','közös · szimulált'),
]
xs=[.01,.155,.30,.445,.59,.735,.88]; w=.112; y=.49; h=.30
for x,(title,sub) in zip(xs,labels):
    box=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.01,rounding_size=0.018',fc='#eaf2f8',ec='#234b68',lw=1.1)
    ax.add_patch(box)
    ax.text(x+w/2,y+h-.025,'«component»',ha='center',va='center',fontsize=5.3,color='#567084')
    ax.text(x+w/2,y+.19,title,ha='center',va='center',fontsize=8.2,fontweight='bold',color='#15354b')
    ax.text(x+w/2,y+.085,sub,ha='center',va='center',fontsize=7.2,color='#263746')
for i in range(len(xs)-1):
    ax.add_patch(FancyArrowPatch((xs[i]+w+.003,y+h/2),(xs[i+1]-.004,y+h/2),arrowstyle='-|>',mutation_scale=10,color='#34495e',lw=1.1))
# State feedback loop from simulated actuator back to model.
ax.add_patch(FancyArrowPatch((xs[-1]+w/2,y-.01),(xs[0]+w/2,y-.01),connectionstyle='arc3,rad=-.48',arrowstyle='-|>',mutation_scale=11,color='#17806a',lw=1.4))
ax.text(.5,.09,'A szimulátor minden érvényes, azonos futásazonosítóhoz és modellidőhöz tartozó parancs után lépteti a modellt; a CSV naplózza az állapotot és a döntést.',ha='center',va='center',fontsize=8,color='#263746')
ax.text(.5,.94,'UML komponensdiagram — zárt mérés–vezérlés–beavatkozás kör',ha='center',va='center',fontsize=10,fontweight='bold',color='#15354b')
fig.tight_layout(pad=.4); fig1=DOCS/'abra1_uml_architektura.png'; fig.savefig(fig1,dpi=220,bbox_inches='tight'); plt.close(fig)


# Level-0 dataflow diagram: one system process, external entities and data store.
fig,ax=plt.subplots(figsize=(9.7,4.5)); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis('off')
def dfd_box(x,y,w,h,title,sub,face='#edf3f8'):
    patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.012,rounding_size=.018',fc=face,ec='#234b68',lw=1.2)
    ax.add_patch(patch); ax.text(x+w/2,y+h*.63,title,ha='center',va='center',fontsize=9,fontweight='bold',color='#15354b'); ax.text(x+w/2,y+h*.30,sub,ha='center',va='center',fontsize=7.5,color='#263746')
dfd_box(.38,.38,.25,.24,'P0 · Öntözési CPS','talajmodell + virtuális mérés + vezérlő','#e7f2ee')
dfd_box(.03,.43,.22,.18,'E1 · Kezelő','indítás, mód, küszöbök')
dfd_box(.75,.43,.22,.18,'E2 · MQTT broker','AMQTT / Mosquitto')
ax.plot([.41,.59],[.15,.15],color='#234b68',lw=1.5); ax.plot([.41,.59],[.23,.23],color='#234b68',lw=1.5)
ax.text(.50,.19,'D1 · CSV futásnapló',ha='center',va='center',fontsize=8.3,color='#15354b',fontweight='bold')
def dfd_arrow(a,b,label,rad=0.0,shift=(0,0)):
    ax.add_patch(FancyArrowPatch(a,b,connectionstyle=f'arc3,rad={rad}',arrowstyle='-|>',mutation_scale=11,color='#34495e',lw=1.1))
    mx=(a[0]+b[0])/2+shift[0]; my=(a[1]+b[1])/2+shift[1]
    ax.text(mx,my,label,ha='center',va='center',fontsize=7.4,color='#263746',bbox=dict(facecolor='white',edgecolor='none',pad=1.2))
dfd_arrow((.25,.55),(.38,.55),'konfiguráció',shift=(0,.035))
dfd_arrow((.63,.56),(.75,.56),'irrigation/measurement\nJSON, MQTT',shift=(0,.075))
dfd_arrow((.75,.47),(.63,.47),'irrigation/command\nJSON, MQTT',shift=(0,-.07))
dfd_arrow((.43,.38),(.47,.24),'mérés, döntés,\nállapot',shift=(-.05,0))
dfd_arrow((.41,.18),(.25,.43),'CSV összesítés',rad=-.16,shift=(-.06,-.04))
ax.text(.50,.90,'0. szintű adatfolyamdiagram (DFD context diagram)',ha='center',va='center',fontsize=10,fontweight='bold',color='#15354b')
fig.tight_layout(pad=.3); fig2=DOCS/'abra2_dfd_0.png'; fig.savefig(fig2,dpi=220,bbox_inches='tight'); plt.close(fig)

water_delta=paired_ci(val('single','water_l'),val('average','water_l'))
dry_delta=paired_ci(val('single','zone_3_dry_hours_below_40'),val('average','zone_3_dry_hours_below_40'))
fig,axs=plt.subplots(1,2,figsize=(9.2,3.4))
for ax,title,unit,res,color in [
    (axs[0],'Vízfelhasználás','L',water_delta,'#237a6b'),
    (axs[1],'3. zóna 40% alatti ideje','óra',dry_delta,'#3c6e9b')]:
    m,sd,lo,hi=res
    ax.axvline(0,color='#777',lw=1,ls='--')
    ax.errorbar(m,0,xerr=[[m-lo],[hi-m]],fmt='o',capsize=5,color=color,lw=2,markersize=7)
    ax.set_yticks([]); ax.set_xlabel(f'Páros különbség: average − single ({unit})')
    ax.set_title(title,fontweight='bold'); ax.grid(axis='x',alpha=.25)
    ax.text(.5,.73,f'{m:+.2f} [{lo:+.2f}; {hi:+.2f}]',transform=ax.transAxes,ha='center',va='bottom',fontsize=8,color=color)
fig.suptitle('100 párosított szimuláció, 95%-os konfidenciaintervallum',fontweight='bold',fontsize=10)
fig.subplots_adjust(top=.78,bottom=.22,wspace=.30); fig3=DOCS/'abra3_monte_carlo.png'; fig.savefig(fig3,dpi=220,bbox_inches='tight'); plt.close(fig)

# DOCX helpers.
doc=Document(); sec=doc.sections[0]
sec.page_width=Cm(21); sec.page_height=Cm(29.7)
sec.top_margin=Cm(2.1); sec.bottom_margin=Cm(2.0); sec.left_margin=Cm(2.35); sec.right_margin=Cm(2.25)
sec.header_distance=Cm(.85); sec.footer_distance=Cm(.85)
styles=doc.styles
normal=styles['Normal']; normal.font.name='Liberation Serif'; normal.font.size=Pt(10.5); normal.font.color.rgb=RGBColor(35,42,48)
normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Liberation Serif')
normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; normal.paragraph_format.space_after=Pt(5.5); normal.paragraph_format.line_spacing=1.12
for name,size,color in [('Heading 1',15,'173F5F'),('Heading 2',12,'20639B'),('Heading 3',10.5,'20639B')]:
    s=styles[name]; s.font.name='Liberation Sans'; s._element.rPr.rFonts.set(qn('w:eastAsia'),'Liberation Sans'); s.font.size=Pt(size); s.font.bold=True; s.font.color.rgb=RGBColor.from_string(color); s.paragraph_format.keep_with_next=True; s.paragraph_format.space_before=Pt(12); s.paragraph_format.space_after=Pt(5)
styles['Caption'].font.name='Liberation Serif'; styles['Caption'].font.size=Pt(9); styles['Caption'].font.italic=True
styles['Caption'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER; styles['Caption'].paragraph_format.space_after=Pt(8)

# Header/footer with page numbering field.
header=sec.header.paragraphs[0]; header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
r=header.add_run('IPAR 4.0  |  KIBERFIZIKAI RENDSZERTERVEZÉS'); r.font.name='Liberation Sans'; r.font.size=Pt(8); r.font.color.rgb=RGBColor(90,100,110)
footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=footer.add_run('Kristóf Bence  •  D1HUVI                                      '); r.font.size=Pt(8); r.font.color.rgb=RGBColor(100,100,100)
r=footer.add_run('Oldal '); r.font.size=Pt(8)
fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)

def shade(cell,fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),fill); tcPr.append(shd)
def set_repeat_table_header(row):
    trPr=row._tr.get_or_add_trPr(); tblHeader=OxmlElement('w:tblHeader'); tblHeader.set(qn('w:val'),'true'); trPr.append(tblHeader)
def set_cell_text(cell,text,bold=False,color=None,size=8.6):
    cell.text=''; p=cell.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.LEFT; p.paragraph_format.space_after=Pt(0); p.paragraph_format.line_spacing=1.0
    r=p.add_run(str(text)); r.font.name='Liberation Serif'; r.font.size=Pt(size); r.bold=bold
    if color: r.font.color.rgb=RGBColor.from_string(color)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER

def add_table(headers,rows,widths=None,fontsize=8.5):
    table=doc.add_table(rows=1,cols=len(headers)); table.alignment=WD_TABLE_ALIGNMENT.CENTER; table.style='Table Grid'; table.autofit=False
    set_repeat_table_header(table.rows[0])
    for i,h in enumerate(headers):
        set_cell_text(table.rows[0].cells[i],h,True,'FFFFFF',fontsize); shade(table.rows[0].cells[i],'173F5F')
    for ridx,row in enumerate(rows):
        cells=table.add_row().cells
        for i,v in enumerate(row):
            set_cell_text(cells[i],v,False,None,fontsize)
            if ridx%2==1: shade(cells[i],'F0F4F7')
    if widths:
        for row in table.rows:
            for i,width in enumerate(widths): row.cells[i].width=Cm(width)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return table

def p(text='',style=None,bold_start=None,align=None):
    para=doc.add_paragraph(style=style)
    if bold_start and text.startswith(bold_start):
        para.add_run(bold_start).bold=True; para.add_run(text[len(bold_start):])
    else: para.add_run(text)
    if align is not None: para.alignment=align
    return para

def caption(text):
    para=doc.add_paragraph(style='Caption'); para.add_run(text); return para

def hyperlink(paragraph, text, url):
    part=paragraph.part; r_id=part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True)
    link=OxmlElement('w:hyperlink'); link.set(qn('r:id'),r_id)
    run=OxmlElement('w:r'); rPr=OxmlElement('w:rPr'); color=OxmlElement('w:color'); color.set(qn('w:val'),'0563C1'); rPr.append(color); under=OxmlElement('w:u'); under.set(qn('w:val'),'single'); rPr.append(under)
    run.append(rPr); item=OxmlElement('w:t'); item.text=text; run.append(item); link.append(run); paragraph._p.append(link)
    return link

def bullet(text):
    para=doc.add_paragraph(style='List Bullet'); para.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; para.paragraph_format.space_after=Pt(3); para.add_run(text); return para

def num_item(text):
    para=doc.add_paragraph(style='List Number'); para.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; para.paragraph_format.space_after=Pt(3); para.add_run(text); return para

# Cover page.
for _ in range(3): doc.add_paragraph()
t=doc.add_paragraph(); t.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=t.add_run('IPAR 4.0 · KIBERFIZIKAI RENDSZERTERVEZÉS'); r.bold=True; r.font.name='Liberation Sans'; r.font.size=Pt(14); r.font.color.rgb=RGBColor(32,99,155)
doc.add_paragraph()
t=doc.add_paragraph(); t.alignment=WD_ALIGN_PARAGRAPH.CENTER; t.paragraph_format.space_after=Pt(14)
r=t.add_run('Az egy- és hárompontos talajnedvesség-mérés hatása egy szimulált üvegházi ágyás vízfelhasználására és kiszáradására'); r.bold=True; r.font.name='Liberation Serif'; r.font.size=Pt(23); r.font.color.rgb=RGBColor(23,63,95)
t=doc.add_paragraph(); t.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=t.add_run('Műszaki dokumentáció és reprodukálható összehasonlító vizsgálat'); r.italic=True; r.font.size=Pt(13)
for _ in range(3): doc.add_paragraph()
for line in ['Készítette: Kristóf Bence  |  Neptun-kód: D1HUVI','Szak: IVIN_BMI  |  Oktatási félév: 2026/27-1','Vizsgált adatút: szimulált folyamat → MQTT → vezérlő → szimulált beavatkozás','Repository: https://github.com/Bexpl0rer/Ipar4.0-Projekt']:
    para=doc.add_paragraph(); para.alignment=WD_ALIGN_PARAGRAPH.CENTER; para.paragraph_format.space_after=Pt(6); rr=para.add_run(line); rr.font.size=Pt(11)
for _ in range(4): doc.add_paragraph()
para=doc.add_paragraph(); para.alignment=WD_ALIGN_PARAGRAPH.CENTER
rr=para.add_run('2026. november'); rr.font.size=Pt(10); rr.font.color.rgb=RGBColor(90,100,110)
doc.add_page_break()

doc.add_heading('Tartalomjegyzék',level=1)
for title,page in [('Összefoglaló','3'),('1. Cél, probléma és rendszerhatár','3'),('2. CPS-komponensek és adatút','4'),('3. Talajmodell, jelek és mérnöki feltételezések','4'),('4. Vezérlési változatok és vizsgált mutatók','5'),('5. Kísérleti elrendezés és reprodukálhatóság','5'),('6. Verifikáció és időzítési facet','7'),('7. Eredmények és értelmezés','7'),('7.4. Videós működésbemutató','9'),('8. Mérnöki érték, korlátok és érvényesség','9'),('9. Következtetés','10'),('Irodalomjegyzék','10')]:
    para=doc.add_paragraph(); para.paragraph_format.space_after=Pt(2); para.paragraph_format.tab_stops.add_tab_stop(Cm(16.0),alignment=WD_TAB_ALIGNMENT.RIGHT,leader=WD_TAB_LEADER.DOTS); run=para.add_run(title+'\t'+page); run.font.size=Pt(9.5)
doc.add_heading('Ábrajegyzék',level=2)
for title,page in [('1. UML komponensdiagram és adatút','3'),('2. 0. szintű adatfolyamdiagram','4'),('3. Párosított Monte Carlo különbségek 95%-os intervallummal','9')]:
    para=doc.add_paragraph(); para.paragraph_format.space_after=Pt(2); para.paragraph_format.tab_stops.add_tab_stop(Cm(16.0),alignment=WD_TAB_ALIGNMENT.RIGHT,leader=WD_TAB_LEADER.DOTS); run=para.add_run(title+'\t'+page); run.font.size=Pt(9.5)
doc.add_page_break()

# Main text.
doc.add_heading('Összefoglaló',level=1)
p('A dokumentum szerkezete és műszaki tartalma a tárgyi követelményrendszert követi [1].')
p('A dokumentáció egy háromzónás, közös szeleppel öntözött üvegházi ágyás szimulált kiberfizikai rendszerét írja le. A kísérlet a középső zóna önálló mérésén alapuló vezérlést hasonlítja össze azzal, amikor a vezérlő mindhárom zóna méréseinek számtani átlagát használja. A szimulátor öt modellpercenként mérést publikál MQTT-n; a vezérlő 50% és 60% közötti hiszterézises küszöbökkel állítja a közös szelepet. A mérési százalék a modell 30 mm-es tárolókapacitásához viszonyított vízkészlet, nem kalibrált talajnedvesség-érzékelő kimenete [2], [3].')
p('A seed 42-vel készült CSV-k alapján a single változat 59 L vizet használt, a 3. zóna pedig 42,17 órát töltött a modell szerinti 40% alatti tartományban. Az average változat 69 L-t használt, és a 3. zóna 6,67 órát töltött a küszöb alatt. A modell és a vezérlési szabályok 100 párosított véletlenmaggal végzett ismételt szimulációja ugyanilyen irányú átváltást mutatott: a hárompontos átlag több vizet használt, de a 3. zóna száraz idejét csökkentette. A kapott eredmények kizárólag a leírt modellfeltételezésekre érvényesek; valós növényre vagy üvegházra közvetlenül nem általánosíthatók.')

doc.add_heading('1. Cél, probléma és rendszerhatár',level=1)
p('A vizsgált probléma az, hogy egy ágyás zónái eltérő ütemben veszíthetik el a tárolt vizet. Egyetlen, középső pontot figyelő vezérlés későn reagálhat a gyorsabban száradó zónára. A hárompontos átlag több helyi állapotot vesz figyelembe, ugyanakkor a közös szelep miatt az egyik zóna igénye az egész ágyás öntözését is elindíthatja. A vizsgálat célja ennek a vízfelhasználás és a szárazsági küszöb alatt töltött idő közötti kompromisszumnak a számszerű összehasonlítása, a jóváhagyott témaválasztó lappal összhangban [2].')
p('A rendszerhatár a talajállapot szimulált frissítésétől az MQTT mérési üzeneten, a broker közvetítésén és a vezérlő döntésén át a szelep szimulált működtetéséig tart. A rendszer nem tartalmaz valódi talajérzékelőt, fizikai szelepet, növényt vagy üvegházi kísérletet. A külső broker a MQTT-kommunikáció infrastruktúrája; a vízháztartás modellje a folyamat helyettesítője. A tervezés UML komponensdiagramot és 0. szintű adatfolyamdiagramot használ. Az 1. ábra a szoftveres komponenseket és a visszacsatolt adatút fő elemeit mutatja; a 2. ábra a rendszerhatárt, külső kapcsolatokat és adatforrásokat foglalja össze.')
doc.add_picture(str(fig1),width=Inches(6.5)); caption('1. ábra. UML komponensdiagram a szimulált mérés, MQTT-kommunikáció, vezérlés és beavatkozás kapcsolatáról. Forrás: saját szerkesztés a projekt simulator.py, controller.py, mqtt_link.py és soil_model.py fájljai alapján [3].')
doc.add_picture(str(fig2),width=Inches(6.15)); caption('2. ábra. 0. szintű adatfolyamdiagram; P0 a teljes szimulált öntözési CPS, E1 a kezelő, E2 a helyi MQTT broker, D1 a CSV futásnapló. Forrás: saját szerkesztés [3].')
p('A megoldás a témaválasztó adatlap fókuszát megtartja: egyetlen szenzorpont és hárompontos átlag összehasonlítása. A korábban mérlegelt, zónánként külön vezérlő harmadik stratégiát ez a vizsgálat nem tartalmazza [2].')

doc.add_heading('2. CPS-komponensek és adatút',level=1)
p('A szimulált CPS a folyamatot, a jelfeldolgozást, a hálózati közvetítést, a vezérlési döntést és a beavatkozást egy visszacsatolt rendszerben köti össze. A komponensek és megvalósításuk szerepe a következő táblázatban látható.')
add_table(['Komponensosztály','Rendszerelem','Szerep a kísérletben'],[
('Fizikai folyamat modellje','Három talajzóna és a közös vízkijuttatás','A zónánkénti tárolt vízmennyiség változtatása veszteséggel és öntözéssel.'),
('Jelátalakító / érzékelő','Virtuális nedvességmérés','A modell vízkészletét százalékos jellé alakítja, majd zónánként ±0,5 százalékpontos zajt ad hozzá.'),
('Logikai / kommunikációs','Szimulátor, MQTT publikáló, broker, vezérlő feliratkozó','Az üzenetek létrehozása, továbbítása, ellenőrzése, a döntés kiszámítása és naplózása. A README Mosquitto környezetet ír le; a videó AMQTT 0.12.2 brokeren futott.'),
('Beavatkozó','Közös szelep szimulált állapota','Nyitott állapotban öt modellpercen keresztül vizet juttat mindhárom zónához.'),
('Emberi','Felhasználó / kísérletet futtató személy','Broker és programok indítása, mód és paraméterek kiválasztása, CSV és eredmény ellenőrzése.'),
('Futtatókörnyezet','Python 3.9+ képes számítógép','A projekt nem használ fizikai mikrokontrollert vagy SoC-t; a szenzor és szelep szerepét a szoftver szimulálja.'),
],widths=[3.1,4.1,8.2])
p('A fizikai összeállítás szimulációs: a futtató számítógép végzi a talajmodell, a virtuális érzékelő és a szelep logikáját; nem kapcsolódik Arduino, STM32, SoC, valódi szenzor vagy fizikai aktuátor. A hálózati szolgáltatás a helyi MQTT broker, amely a measurement és command adatút közti közvetítő. A mérési csatorna témája irrigation/measurement, a vezérlési csatornáé irrigation/command. Az üzenetek JSON objektumok, QoS 1 szinttel publikálva. A mérés futásazonosítót, modellpercet, korábbi szelepállapotot és egy vagy három nedvességértéket tartalmaz. A vezérlő az érvényes üzeneteket ellenőrzi, majd azonos futásazonosítóval és modellperccel válaszol. A szimulátor csak az adott időponthoz illő vezérlőparancs után léptet tovább [3].')

doc.add_heading('3. Talajmodell, jelek és mérnöki feltételezések',level=1)
p('Minden zóna területe 1 m², induló vízkészlete 18 mm, tárolási korlátja 30 mm. A százalékos érték W/30×100 képlettel számított tárolókapacitás-arány. Így az induló 18 mm 60%-nak felel meg, a 40%-os szárazsági határ pedig 12 mm modellbeli vízkészletnek. Ez az arány nem térfogati nedvességszázalék, és a 40% nem növényfajhoz kalibrált élettani küszöb.')
p('A modell 168 órát fed le, 2016 darab, egyenként öt modellperces lépéssel. A szimuláció 07:00-kor indul; nappali veszteségi rátái a három zónában 0,23 / 0,24 / 0,30 mm/óra, éjjel 0,04 / 0,04 / 0,05 mm/óra. A hét nappali veszteségét az időjárási szorzók (1,00; 0,75; 0,65; 1,00; 1,10; 1,05; 0,80) módosítják. Eső, mélybeszivárgás, oldalirányú vízmozgás és külön növénymodell nincs. A veszteségek összevont, rögzített modellparaméterek, nem mért párolgási vagy növényi transzspirációs adatok [3].')
p('A teljes ágyás szelepe 0,1 L/perc térfogatárammal működik. Nyitott ötperces lépésben 0,5 L víz kerül az ágyásba, egyenlő eloszlást feltételezve zónánként 1/6 mm. A térfogatáram és a zónaterület rögzített; a modell a teljes kijuttatott mennyiséget vízfogyasztásnak számolja akkor is, ha a tároló a kapacitás miatt már nem képes mindet megtartani.')
add_table(['Jel / naplómező','Egység és jelentés','Forrás és időalap','Bizonytalanság / megjegyzés'],[
('zone_n_before_percent','%, modellkapacitás-arány a lépés előtt','Talajmodell állapota; 5 modellpercenként','Zajmentes referenciaállapot, nem fizikai szenzoradat.'),
('zone_n_measured_percent','%, zajos mérési érték','Virtuális szenzor; 5 modellpercenként','Zónánként független, egyenletes ±0,5 százalékpontos zaj; 0–100% közé korlátozva.'),
('decision_moisture_percent','%, vezérlési döntési érték','Egy mért érték (single) vagy három érték átlaga (average)','A mérési zaj a döntési értékre is hat.'),
('valve_open / irrigation_minutes','logikai állapot / modellperc','Vezérlő parancsa és szimulált szelep','Egy nyitott modelllépés 5 perc; valós idejű folyamatperiódust nem jelent.'),
('applied_water_l','liter / lépés','Térfogatáram × nyitvatartás','0,1 L/perc rögzített térfogatáram.'),
('zone_n_after_percent','%, modellkapacitás-arány a lépés után','Talajmodell, vízmérleg frissítése','Zajmentes modellállapot.'),
],widths=[3.7,4.0,4.0,3.7],fontsize=8.1)

doc.add_heading('4. Vezérlési változatok és vizsgált mutatók',level=1)
p('A kezdő szelepállapot zárt. A vezérlő 50%-nál vagy az alatt nyit, 60%-nál vagy afelett zár; a két küszöb közötti sávban megtartja az előző állapotot. Ez 10 százalékpontos hiszterézist hoz létre, csökkentve a küszöb körüli sűrű ki-be kapcsolást. A ±0,5 százalékpontos zaj kisebb a hiszterézisnél, de közvetlenül az 50% vagy 60% határ közelében néhány modelllépéssel előbbre vagy későbbre tolhat egy váltást.')
add_table(['Változat','Döntési érték','Szelep és beavatkozás'],[
('single','A 2. zóna mért nedvessége.','Egy közös szelep; a teljes ágyás mindhárom zónája vizet kap.'),
('average','Az 1., 2. és 3. zóna mért nedvességének számtani átlaga.','Ugyanaz a közös szelep és vízkijuttatás.'),
],widths=[2.2,7.0,6.2])
p('A vízfogyasztás a kijuttatott literek összege. A szárazsági mutató zónánként az ötperces lépések elején mért valódi modellállapot 40% alatti időtartamának összege. Ezért az idő ötperces felbontású közelítés. A mérőpontok zajos értéke nem alkalmas e mutató meghatározására: a szárazsági időt a modellállapotból kell számolni. A 40%-os határt a projekt modellbeli küszöbként használja; nem állítja, hogy minden növény számára megfelelő öntözési célérték.')

doc.add_heading('5. Kísérleti elrendezés és reprodukálhatóság',level=1)
p('A két mellékelt CSV azonos kezdeti vízkészlettel, veszteségi profilokkal, 50% / 60% vezérlési küszöbökkel és 42-es véletlenmaggal készült. A szenzorzaj amplitúdója ±0,5 százalékpont. Mindkét napló 2016 rekordot tartalmaz 0 és 10075 modellperc között, ötperces lépésekben [4]. A stratégiai összevetésben változó tényező a vezérlőnek átadott mérési pontok száma és azokból képzett döntési érték.')
p('A statisztikai összehasonlításhoz további 100 párosított, offline modellfutás készült 0–99 seedekkel. Minden seednél mindkét stratégiát ugyanarról az induló állapotról futtattuk, azonos modellparaméterekkel. A Python Random azonos magból indul, és a mérési zajt zónánként, mindkét stratégiánál azonos módon generáljuk. A program a projekt saját soil_model.py és controller.py függvényeit hívja, MQTT broker nélkül; ezért ez az ismétlés a modell és a döntési logika zajérzékenységét vizsgálja, nem a hálózati adatút késleltetését [3], [5].')
p('Az eredményeket átlaggal és szórással foglaljuk össze. A páros különbség konfidenciaintervalluma a 100 seedenkénti különbség átlagára készült, kétoldali 95%-os t-intervallum közelítő kritikus értékével. Az intervallumok az adott modellben, a választott zajeloszlás mellett fellépő szimulációs variabilitást jellemzik; a fizikai paraméterek bizonytalanságát és valós üvegházak közötti eltérést nem fedik le.')

# Reproducibility instructions.
p('A futások újraindításához a repository README.md ad teljes folyamatot [3]. A lényegi lépések:')
for line in [
    'Python 3.9+ környezetben a projekt gyökeréből telepítsd a rögzített függőséget: python -m pip install -r requirements.txt.',
    'Indíts helyi Mosquitto MQTT brokert. Windows alatt, ha a szolgáltatás már fut, ne indíts második példányt ugyanarra a portra.',
    'Külön terminálban indítsd a vezérlőt: python -m controller --lower-threshold 50 --upper-threshold 60.',
    'Futtasd a két módot azonos seed mellett: python -m simulator --mode single --seed 42 --noise-pp 0.5 --output single.csv; majd python -m simulator --mode average --seed 42 --noise-pp 0.5 --output average.csv.',
    'A 100 seedes, broker nélküli statisztikai ismétléshez: python docs/monte_carlo.py --runs 100 --first-seed 0 --csv docs/monte_carlo_results.csv.',
    'A videóban szereplő 48 órás MQTT demo naplóihoz futtasd mindkét módot --hours 48 kapcsolóval és docs/mqtt_demo_single.csv / docs/mqtt_demo_average.csv kimenettel; ezután: python docs/make_demo_video.py.',
    'A tesztfájlok futtatásához a README útmutatása szerint indítsd a brokert, majd futtasd: python -m unittest discover -v.'
]: num_item(line)
p('A kötelező működési videó a repository docs/rendszerbemutato.mp4 fájlja. A 48 modellórás demo futásainak CSV-naplói és a videót előállító script szintén a docs könyvtárban vannak. A videó vizuális napló-visszajátszás, nem valós szenzorfelvétel és nem hálózati késleltetésmérés.')
para=doc.add_paragraph(); hyperlink(para,'Videó megnyitása a GitHub-repóban','https://github.com/Bexpl0rer/Ipar4.0-Projekt/blob/main/docs/rendszerbemutato.mp4')

doc.add_page_break()
doc.add_heading('6. Verifikáció és időzítési facet',level=1)
p('A kiválasztott mérnöki facet az időzítés és az egy ciklushoz tartozó döntésintegritás. Követelményként a szimulált állapot minden öt modellperc után egyszer léphet tovább, mégpedig csak az aktuális modellperchez és futáshoz illő parancs alapján. Megvalósításként a szimulátor a run_id és minute mezőt ellenőrzi, a QoS 1 MQTT üzenetet használja, és az érvényes válaszra legfeljebb 5 valós másodpercet vár. A szimulációs öt perc gyorsított modellidő, nem öt perc falióra szerinti várakozás.')
add_table(['Facet elem','Rögzített állítás','Bizonyíték / állapot'],[
('Követelmény','Öt modellpercenként mérés és egy döntés; az állapot ne lépjen tovább érvényes válasz nélkül.','A simulator.py csak matching run_id/minute parancs után hívja az advance_step függvényt; hiányzó parancsra timeoutot ad [3].'),
('Megvalósítás','MQTT measurement → controller → command; QoS 1; 5 s valós idejű válaszkorlát.','A brokerkapcsolat és a timeout beállítása a projekt forrásában szerepel [3].'),
('Megfigyelt bizonyíték','A CSV ötperces rácsa 2016 rekordból áll; a kimeneti számítások logikailag egyeznek a modell újrajátszásával.','Mindkét CSV minden ellenőrzött rekordmezője eltérés nélkül újraszámolható; 12 modell- és vezérlőlogikai egységteszt sikeres.'),
('Korlát','Falióra szerinti késleltetés és jitter nincs eltárolva.','A jelenlegi CSV nem tartalmaz publish/receive időbélyegeket; az end-to-end brokeres teszt ebben az ellenőrzési környezetben nem futott le.'),
],widths=[2.7,6.6,6.1],fontsize=8.0)
doc.add_heading('6.1. Tesztesetek és eredmények',level=2)
p('A tesztkészlet a fizikai modell lépését, a vezérlő határfeltételeit, az üzenet hiányát, a naplók újrajátszását és a két működési stratégiát vizsgálja. Az 1–6. esetek elvárt és ellenőrzött viselkedését az alábbi táblázat részletezi.')
add_table(['ID / teszt','Bemenet / beállítás','Elvárt viselkedés','Ellenőrzés'],[
('T1 · vízmérleg','18 mm induló készlet; szelep nyitva; 5 modellperc.','0,5 L kijuttatás; zónánként veszteség + 1/6 mm hozzáadás.','test_five_minute_water_balance: sikeres.'),
('T2 · hiszterézis','49,9%; 55% előző zárt/nyitott állapottal; 60%.','50%-nál nyit, köztes tartományban megtart, 60%-nál zár.','test_hysteresis_boundaries_and_memory: sikeres.'),
('T3 · hiányzó parancs','Szimulátor vezérlőválasz nélkül.','Timeout; a modell nem lép tovább és nem ír részleges adatrekordot.','Korábbi brokeres integrációs teszt sikeres; a demo érvényes parancsokkal futott.'),
('T4 · napló-visszajátszás','Seed 42; 168 h; mindkét stratégia.','2016 ötperces sor; minden döntés, állapot, öntözési perc és liter a modell szerint egyezzen.','Mindkét feltöltött CSV minden vizsgált mezője eltérés nélkül újraszámolható.'),
('T5 · MQTT demo','Seed 42; 48 h; Paho 2.1.0 + AMQTT 0.12.2.','Mindkét mód 576 rekorddal, measurement → broker → controller → command hurokkal fusson le.','Mindkét futás sikeres; 17,5 L single és 19,0 L average.'),
('T6 · statisztikai ismétlés','100 közös seed: 0–99.','A páros különbség 95%-os intervalluma és futásonkénti adatkimenet reprodukálható legyen.','docs/monte_carlo.py és eredmény CSV; számok a 7. fejezetben [5].'),
],widths=[2.6,4.1,5.4,4.0],fontsize=7.7)
p('A nyolc talajmodell-egységteszt és a négy tiszta vezérlési logikai teszt most is sikeres volt. A projekt korábbi ellenőrzési futásában a teljes 14 tesztes csomag — köztük két Mosquitto brokeres integrációs teszt — sikeres volt. A jelenlegi demonstrációs futások egy MQTT 3.1.1-kompatibilis helyi AMQTT 0.12.2 brokerrel és a projekt Paho 2.1.0 kliensével futottak végig, így a teljes adatút működését ebben a munkamenetben is ellenőriztük. A CSV-fájlokban nincs publish/receive időbélyeg, ezért a falióra szerinti késleltetés és jitter mérése nem része az eredménynek [3].')

doc.add_heading('7. Eredmények és értelmezés',level=1)
p('Az eredményfejezet először a feltöltött, 42-es véletlenmagú MQTT-szimulációkat közli, majd a 100 párosított futás statisztikai összevetését és az Excel-összesítő auditját adja meg.')
doc.add_heading('7.1. A mellékelt seed 42 futások',level=2)
p('Az első táblázat a két CSV-ből újraszámolt vízfogyasztást, szelepnyitási időt és a zónánkénti, modellállapot szerinti 40% alatti időt mutatja.')
add_table(['Változat','Víz','Szelep nyitva','1. zóna <40%','2. zóna <40%','3. zóna <40%'],[
('single','59 L','590 perc','0,00 óra','0,00 óra','42,17 óra'),
('average','69 L','690 perc','0,00 óra','0,00 óra','6,67 óra'),
],widths=[2.0,1.6,2.6,3.0,3.0,3.0],fontsize=8.3)
p('A 42-es seedű futásban az átlagos mérés 10 L-lel, vagyis 17,0%-kal több vizet juttatott ki a single futáshoz képest. A harmadik zóna 40% alatti ideje 35,50 órával rövidebb lett (42,17 óráról 6,67 órára), ami e futásban 84,2%-os csökkenés. A két másik zóna egyik módban sem esett 40% alá. Az eredmény a modellben megadott, harmadik zónára nagyobb veszteségi rátával magyarázható; ez nem mérési bizonyíték valós növényállományra.')

doc.add_heading('7.2. Párosított 100 seedes vizsgálat',level=2)
p('A következő táblázat a 0–99 seedekből számolt átlagot és szórást, továbbá a párosított average–single eltérés 95%-os konfidenciaintervallumát összegzi.')
add_table(['Mutató','Single átlag (szórás)','Average átlag (szórás)','Páros eltérés: Average − Single (95% CI)'],[
('Víz (L)','59,480 (1,007)','68,305 (1,903)','+8,825 [+8,427; +9,223] L'),
('3. zóna <40% (óra)','39,343 (3,808)','7,639 (4,347)','−31,703 [−32,791; −30,616] óra'),
],widths=[3.0,3.2,3.2,6.2],fontsize=8.2)
p('A 100 ismétlésben az average stratégia átlagosan 8,825 L-rel (14,8%-kal) növelte a vízfelhasználást, miközben a 3. zóna 40% alatti idejét átlagosan 31,703 órával (a single átlaghoz viszonyítva 80,6%-kal) csökkentette. A páros különbségek 95%-os intervallumai egyik mutatónál sem tartalmazzák a nullát. Ez alátámasztja, hogy a beállított modellben az eltérés nem csupán a 42-es seed véletlen eredménye. A két mutató páros különbségét és 95%-os intervallumát a 3. ábra szemlélteti. Az eredmény ettől még csak a modell megadott paramétereire érvényes.')
doc.add_page_break()
doc.add_picture(str(fig3),width=Inches(6.25)); caption('3. ábra. A háromzónás átlag és az egyetlen zóna mérésén alapuló vezérlés páros különbsége 100 szimulációban; a vízérték növekmény, a küszöb alatti idő csökkenés. Forrás: saját számítás a projekt modell- és vezérlőkódjával; futásonkénti adatok: docs/monte_carlo_results.csv [3], [5].')

doc.add_heading('7.3. Az Excel-összesítő ellenőrzése',level=2)
p('Az Analízis.xlsx single és average munkalapjainak összes CSV adatrekordja celláról cellára egyezik a feltöltött CSV-kkel. A vízfogyasztási összesítések is helyesek: a single lapon 59 L, az average lapon 69 L szerepel. A szárazsági oszlopok képletei azonban nem a projektben használt szárazsági mutatót számolják. A képletek 50% alatti, zajos zone_n_measured_percent méréseket számolnak; a kísérlet definiált mutatója ezzel szemben a valódi, lépés előtti zone_n_before_percent modellállapot 40% alatti ideje. Az Excelben tárolt, jelenlegi szárazóra-értékek ezért nem használhatók a 40%-os eredményként [6].')
p('A mérési zaj miatt 50% alattinak látszó szenzorérték nem feltétlenül jelenti, hogy a modell állapota 50% alá került. Emellett az összesítő „Száraz” oszlopa a három zóna száraz óráit összeadja, vagyis összes zónaórát mutat, nem zónánkénti átlagos időt. A 40%-os, modellállapot szerinti újraszámítás helyes képletelve zónánként: COUNTIF(single[zone_1_before_percent],"<40")/12, majd ugyanez a másik két zónára és az average táblára. A 12-es osztó az óránkénti tizenkét ötperces mintát váltja órára.')
p('A jelenlegi Excel-képlet szerinti, 50%-os mért értékekből számolt „Száraz” összeg a cached érték alapján single esetén 127,42 zónaóra, average esetén 109,92 zónaóra. Ez a megadottan helyes, 40%-os modellmutatóval nem összevethető. Az average Excel-tábla tartománya a használt adatsorokat pontosan lefedi; a single tábla tartománya A1:P2018, miközben a CSV fejléc és az adatsorok együtt 2017 sort adnak, így a tartomány egy üres sort is magában foglal. Ez az üres sor nem módosította a vízösszeget, de érdemes a táblázattartományt A1:P2017-re igazítani [4], [6].')

doc.add_heading('7.4. Videós működésbemutató',level=2)
p('A 25 másodperces videó a 48 modellórás single és average futás teljes idővonalát rövidített tempóban mutatja. A rögzített MQTT-adatutat Paho MQTT 2.1.0 kliens és AMQTT 0.12.2 helyi broker használatával futtattuk; mindkét futás 576 érvényes ötpereces ciklust naplózott. A videó a talajállapot modellértékeit folytonos vonallal, a zajos szenzorértékeket ritkított pontokkal jeleníti meg. A [7] videó és a [8] demonstrációs CSV-k a repository-ban elérhetők.')
para=doc.add_paragraph(); hyperlink(para,'Működési videó a repository-ban','https://github.com/Bexpl0rer/Ipar4.0-Projekt/blob/main/docs/rendszerbemutato.mp4')

doc.add_heading('8. Mérnöki érték, korlátok és érvényesség',level=1)
p('A rendszer az öntözési stratégiák közötti átváltást teszi mérhetővé: egyetlen pont alapján kevesebb víz fogyott, de a gyorsabban száradó harmadik zóna hosszabb ideig volt a modellbeli 40%-os határ alatt. A hárompontos átlag a vizsgált esetben több vizet használt, és mérsékelte ezt az időt. Ez a fajta kísérlet döntéstámogatást adhat érzékelők elhelyezéséhez és az öntözési stratégia kiválasztásához; valós alkalmazás előtt azonban mért talajadatokkal és az adott termesztési célhoz kalibrált küszöbbel kellene ellenőrizni.')
for x in [
    'A nedvesség százaléka a modell víztároló kapacitására vonatkozik, nem helyszíni volumetrikus víztartalomra.',
    'A 40%-os szárazsági küszöb modellfeltételezés; a vizsgálatban nincs külön növényfaj vagy élettani stresszmodell.',
    'A veszteségráták, az időjárási profil, a zónaterület és a vízáram rögzített paraméterek; ezek bizonytalansága nem része a 100 seedes statisztikának.',
    'Nincs valódi érzékelő, szelep, víznyomásváltozás, egyenetlen vízeloszlás, eső, vízelvezetés vagy zónák közötti talajvíz-áramlás.',
    'A két stratégia közös szelepet használ, ezért az átlag egy zónára reagálva a teljes ágyást öntözi; nincs zónánkénti külön vezérlés.',
    'A CSV-k modellperceket és folyamatértékeket tartalmaznak, de valós MQTT késleltetést, jittert és brokeroldali eseménynaplót nem.'
]: bullet(x)

doc.add_heading('9. Következtetés',level=1)
p('A projekt a témaválasztó lapon kijelölt összehasonlítást valósítja meg: a középső zóna mérését a három zóna átlagával veti össze egy háromzónás, közös szelepes szimulációban. A CSV-k 2016 soros kimenete a kód alapján teljesen reprodukálható; a seed 42 futásokban az average mód 10 L többletvízzel 35,50 órával csökkentette a 3. zóna 40% alatti idejét. A 100 párosított ismétlés a különbség irányát és statisztikai stabilitását is alátámasztotta az alkalmazott modellfeltételezések mellett.')
p('A beadás előtti tartalmi javítás az Excel szárazsági képleteinek a 40%-os, lépés előtti modellállapotra cserélése. A repository tartalmazza a működési videót, a 48 órás MQTT-naplókat és a reprodukciós útmutatót; a demonstráció helyi AMQTT brokerrel készült, fizikai érzékelő és késleltetésmérés nélkül. A projekt korábbi teljes tesztfuttatása Mosquitto brokerrel sikeres volt. Az eredményeket a megadott modellparaméterekkel végzett szimulációs összehasonlításként kell értelmezni, nem valós termesztési ajánlásként.')

p('A hivatkozások számozása és a dokumentum formai kialakítása az IEEE hivatkozási útmutatóját, valamint a SZE esszé-stilisztikai követelményeit követi [9], [10].')
doc.add_heading('Irodalomjegyzék',level=1)
p('A hivatkozások számozása és a dokumentum formai kialakítása az IEEE hivatkozási útmutatóját, valamint a SZE esszé-stilisztikai követelményeit követi [9], [10].')
refs=[
'[1] C. Hajdu, Témaajánlatok a megajánlott jegyhez, Széchenyi István Egyetem, Informatika Tanszék, Ipar 4.0 kurzusanyag, 2026/27. félév. Felhasználó által megadott PDF, hozzáférés: 2026. nov. 28.',
'[2] B. Kristóf, Az egy- és hárompontos talajnedvesség-mérés hatása egy szimulált üvegházi ágyás vízfelhasználására és kiszáradására, Ipar 4.0 témaválasztó adatlap, Széchenyi István Egyetem, 2026/27-1. félév, 2026.',
'[3] B. Kristóf, Ipar4.0-Projekt, GitHub repository, main branch, forráskód és README [Online]. Elérhető: https://github.com/Bexpl0rer/Ipar4.0-Projekt. Hozzáférés: 2026. nov. 28.',
'[4] B. Kristóf, single.csv és average.csv, seed 42 szimulációs kimenetek, ötperces vízmérleg naplója, 2016 rekord/mód, felhasználó által szolgáltatott adatok, 2026.',
'[5] B. Kristóf, docs/monte_carlo.py és docs/monte_carlo_results.csv, 100 párosított offline szimulációs futás és adatkimenet; Ipar4.0-Projekt, GitHub repository [Online]. Elérhető: https://github.com/Bexpl0rer/Ipar4.0-Projekt/blob/main/docs/monte_carlo.py. Hozzáférés: 2026. nov. 28.',
'[6] B. Kristóf, Analízis.xlsx, single, average és összesítő munkalapot tartalmazó Excel-munkafüzet, felhasználó által szolgáltatott adatfájl, 2026.',
'[7] B. Kristóf, Ipar 4.0 üvegházi öntözőrendszer működési bemutató, 25 s, MP4 videó, GitHub repository, docs/rendszerbemutato.mp4, 2026. Elérhető: https://github.com/Bexpl0rer/Ipar4.0-Projekt/blob/main/docs/rendszerbemutato.mp4. Hozzáférés: 2026. nov. 28.',
'[8] B. Kristóf, mqtt_demo_single.csv és mqtt_demo_average.csv, 48 modellórás MQTT demonstrációs naplók, seed 42, Paho MQTT 2.1.0 kliens és AMQTT 0.12.2 helyi broker, Ipar4.0-Projekt, 2026 [Online]. Elérhető: https://github.com/Bexpl0rer/Ipar4.0-Projekt/tree/main/docs. Hozzáférés: 2026. nov. 28.',
'[9] Széchenyi István Egyetem, Ipar 4.0 tárgy: esszé házi feladat stilisztikai és formai követelményei, Moodle kurzusoldal [Online]. Elérhető: https://szelearning.sze.hu/mod/page/view.php?id=339039. Hozzáférés: 2026. nov. 28.',
'[10] IEEE DataPort, IEEE Citation Guidelines, hivatkozási útmutató [Online]. Elérhető: https://ieee-dataport.org/sites/default/files/analysis/27/IEEE%20Citation%20Guidelines.pdf. Hozzáférés: 2026. nov. 28.'
]
for ref in refs:
    para=doc.add_paragraph(); para.paragraph_format.left_indent=Cm(.65); para.paragraph_format.first_line_indent=Cm(-.65); para.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; para.paragraph_format.space_after=Pt(4); para.add_run(ref)

# Keep tables and captions together where possible, and set document metadata.
doc.core_properties.title='Az egy- és hárompontos talajnedvesség-mérés hatása egy szimulált üvegházi ágyás vízfelhasználására és kiszáradására'
doc.core_properties.subject='Ipar 4.0 / CPS műszaki dokumentáció'
doc.core_properties.author='Kristóf Bence'
doc.core_properties.keywords='Ipar 4.0, CPS, MQTT, öntözés, szimuláció'
out=DOCS/'beadando_dokumentacio.docx'; doc.save(out)
print(out)
