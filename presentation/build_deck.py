#!/usr/bin/env python3
"""Construiește prezentarea proiectului (python-pptx). Ieșire: Miscare-laterala-in-AD-folosind-IA.pptx"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# ---- paletă ----------------------------------------------------------------
DARK="0F1520"; PANEL="1C2636"; PANELB="26344A"
WHITE="FFFFFF"; INK="19212E"; MUT="586472"; DIM="AEB9C7"
AMBER="F2A900"; GREEN="2DBE7E"; RED="E35563"; BLUE="4F8BD1"; TEAL="2BB0C6"
SOFT="F2F5F9"; BORDER="D8E0EA"
HEAD="Calibri"; BODY="Calibri"; MONO="Courier New"

IMG_TASK="/home/daniel/Pictures/Screenshots/Screenshot_20261206_203126.png"   # task complete (1.83)
IMG_SHELL="/home/daniel/Pictures/Screenshots/Screenshot_20261206_202926.png"  # shell SYSTEM (3.051)
AR_TASK=1898/1037; AR_SHELL=1837/602

prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
BLANK=prs.slide_layouts[6]
SW,SH=13.333,7.5
def rgb(h): return RGBColor.from_string(h)
_ANC={"t":MSO_ANCHOR.TOP,"m":MSO_ANCHOR.MIDDLE,"b":MSO_ANCHOR.BOTTOM}
_ALN={"l":PP_ALIGN.LEFT,"c":PP_ALIGN.CENTER,"r":PP_ALIGN.RIGHT}

def slide(bg):
    s=prs.slides.add_slide(BLANK)
    r=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,0,0,prs.slide_width,prs.slide_height)
    r.fill.solid(); r.fill.fore_color.rgb=rgb(bg); r.line.fill.background(); r.shadow.inherit=False
    return s

def _fmt(tf,runs,align,anchor):
    tf.word_wrap=True
    tf.margin_left=0; tf.margin_right=0; tf.margin_top=0; tf.margin_bottom=0
    tf.vertical_anchor=_ANC[anchor]
    first=True
    for para in runs:
        p=tf.paragraphs[0] if first else tf.add_paragraph(); first=False
        p.alignment=_ALN[align]
        p.space_before=Pt(para.get("sb",0)); p.space_after=Pt(para.get("sa",0))
        if para.get("ls"): p.line_spacing=para["ls"]
        for t,sz,col,b,it,fn in para["r"]:
            run=p.add_run(); run.text=t
            run.font.size=Pt(sz); run.font.bold=b; run.font.italic=it
            run.font.name=fn; run.font.color.rgb=rgb(col)

def text(s,x,y,w,h,runs,align="l",anchor="t"):
    tb=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    _fmt(tb.text_frame,runs,align,anchor); return tb

def R(t,sz,col,b=False,it=False,fn=BODY): return (t,sz,col,b,it,fn)

def card(s,x,y,w,h,fill,border=None,rad=0.07):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=rgb(fill)
    if border: sh.line.color.rgb=rgb(border); sh.line.width=Pt(1)
    else: sh.line.fill.background()
    sh.shadow.inherit=False
    try: sh.adjustments[0]=rad
    except Exception: pass
    return sh

def oval(s,x,y,d,fill,txt=None,tsz=18,tcol=WHITE):
    sh=s.shapes.add_shape(MSO_SHAPE.OVAL,Inches(x),Inches(y),Inches(d),Inches(d))
    sh.fill.solid(); sh.fill.fore_color.rgb=rgb(fill); sh.line.fill.background(); sh.shadow.inherit=False
    if txt is not None:
        _fmt(sh.text_frame,[{"r":[R(txt,tsz,tcol,True)]}],"c","m")
    return sh

def chip(s,x,y,w,h,fill,label,lcol=WHITE,sz=12,border=None):
    card(s,x,y,w,h,fill,border=border,rad=0.5)
    text(s,x+0.12,y,w-0.24,h,[{"r":[R(label,sz,lcol,True)]}],"c","m")

def kicker(s,x,y,txt,col=AMBER):
    text(s,x,y,11,0.3,[{"r":[R(txt,12.5,col,True)]}])

def title(s,x,y,txt,col=INK,sz=33,w=12.3):
    text(s,x,y,w,1.0,[{"r":[R(txt,sz,col,True,fn=HEAD)]}])

def pagenum(s,n,col=DIM):
    text(s,SW-1.0,SH-0.55,0.6,0.3,[{"r":[R(f"{n:02d}",11,col,True)]}],"r")

def foot(s,txt,col=DIM):
    text(s,0.55,SH-0.55,10.5,0.3,[{"r":[R(txt,10,col,False)]}])

def arrow(s,x,y,w,h,col=AMBER,sz=26,ch="→"):
    text(s,x,y,w,h,[{"r":[R(ch,sz,col,True)]}],"c","m")

N=0
def nxt():
    global N; N+=1; return N

# ===========================================================================
# 1 — TITLU
s=slide(DARK)
rx=9.15; ry=2.35
for i,(lab,c) in enumerate([("BREȘĂ PRESUPUSĂ",AMBER),("DOMAIN ADMIN",TEAL),("FOREST ROOT",GREEN)]):
    chip(s,rx,ry+i*0.95,3.4,0.62,PANEL,lab,lcol=c,sz=13,border=PANELB)
    if i<2: arrow(s,rx+1.5,ry+0.62+i*0.95,0.4,0.33,col=DIM,sz=18,ch="↓")
kicker(s,0.7,1.35,"AUDITUL SECURITĂȚII SISTEMELOR INFORMATICE  ·  PROIECT DE MASTER")
text(s,0.7,1.95,8.2,2.4,[
 {"r":[R("Mișcare laterală în",40,WHITE,True,fn=HEAD)],"sa":2},
 {"r":[R("Active Directory ",40,WHITE,True,fn=HEAD),R("folosind IA",40,AMBER,True,fn=HEAD)],"sa":2},
])
text(s,0.7,4.15,8.1,1.6,[
 {"r":[R("Un agent IA local, cu validare umană, care planifică și execută un lanț "
        "complet de atac în Active Directory — de la o singură parolă furată până la "
        "compromiterea totală a forest-ului.",16.5,DIM,False)],"ls":1.15}])
text(s,0.7,6.35,11.8,0.5,[{"r":[
  R("Laborator țintă: ",12,DIM,True),R("GOAD – Game of Active Directory",12,WHITE,False),
  R("          Autori: ",12,DIM,True),R("[adăugați numele echipei]",12,WHITE,False)]}])
s.notes_slide.notes_text_frame.text=("Introducere: proiectul aplică un agent IA pe o problemă clasică de "
 "red-team – mișcarea laterală în Active Directory. Totul rulează într-un laborator autorizat. "
 "Firul narativ: o singură parolă furată → întregul forest. ~45s.")
pagenum(s,nxt())

# ===========================================================================
# 2 — PREZENTARE GENERALĂ
s=slide(WHITE)
kicker(s,0.55,0.5,"PREZENTARE GENERALĂ")
title(s,0.55,0.85,"Ce este acest proiect")
cards=[("Ideea",AMBER,"Îi dăm unui agent IA un obiectiv de nivel înalt – „obține Domain "
        "Admin” – și îl lăsăm să planifice și să execute singur atacul, pas cu pas."),
       ("De ce contează",BLUE,"Atacatorii încep să folosească LLM-uri pentru a orchestra "
        "intruziuni. Am construit unul mic pentru a înțelege – și a ne apăra de – acest lucru."),
       ("Regulile",GREEN,"Complet autorizat. Totul rulează într-un laborator izolat, limitat "
        "la o singură subrețea, cu un om care aprobă fiecare acțiune.")]
cw=3.95; gap=0.22; x0=0.55; y=2.05; ch=3.3
for i,(h,c,d) in enumerate(cards):
    x=x0+i*(cw+gap)
    card(s,x,y,cw,ch,SOFT,border=BORDER)
    oval(s,x+0.35,y+0.4,0.6,c)
    text(s,x+0.35,y+1.2,cw-0.7,0.5,[{"r":[R(h,19,INK,True,fn=HEAD)]}])
    text(s,x+0.35,y+1.75,cw-0.7,ch-1.9,[{"r":[R(d,14.5,MUT,False)],"ls":1.12}])
text(s,0.55,5.75,12.2,0.9,[{"r":[
  R("Context:  ",13,INK,True),
  R("Proiect de master pentru disciplina „Auditul securității sistemelor informatice”. "
    "Laboratorul (GOAD) este administrat de un coleg și accesat printr-un tunel WireGuard – "
    "o testare autorizată, în scop educațional.",13,MUT,False)],"ls":1.12}])
foot(s,"Mișcare laterală în Active Directory folosind IA")
s.notes_slide.notes_text_frame.text=("Ce și de ce: un agent care primește un obiectiv și conduce "
 "atacul. Motivație: intruziunile asistate de IA sunt în creștere. Accentuați că totul e autorizat, izolat, cu validare umană. ~50s.")
pagenum(s,nxt())

# ===========================================================================
# 3 — BREȘĂ PRESUPUSĂ
s=slide(DARK)
kicker(s,0.55,0.5,"MODEL DE AMENINȚARE")
title(s,0.55,0.85,"Pornim de la o breșă presupusă",col=WHITE)
text(s,0.55,1.75,12.2,0.7,[{"r":[R("Intruziunile reale rareori pornesc de la zero. Presupunem că "
  "atacatorul deține deja ",15,DIM,False),R("un cont de domeniu obișnuit, cu privilegii reduse",15,WHITE,True),
  R(" – genul obținut prin:",15,DIM,False)],"ls":1.1}])
ways=[("Phishing",RED,"Un utilizator își introduce credențialele într-o pagină de login falsă, convingătoare."),
      ("Reutilizarea parolei",AMBER,"O parolă scursă dintr-un site compromis, refolosită pentru contul de serviciu."),
      ("Malware infostealer",BLUE,"Credențiale salvate sau de sesiune, sustrase de pe un dispozitiv personal.")]
cw=3.72; gap=0.26; x0=0.55; y=2.7; ch=2.35
for i,(h,c,d) in enumerate(ways):
    x=x0+i*(cw+gap)
    card(s,x,y,cw,ch,PANEL,border=PANELB)
    oval(s,x+0.33,y+0.33,0.55,c)
    text(s,x+0.33,y+1.05,cw-0.66,0.5,[{"r":[R(h,17,WHITE,True,fn=HEAD)]}])
    text(s,x+0.33,y+1.5,cw-0.66,ch-1.6,[{"r":[R(d,13,DIM,False)],"ls":1.1}])
card(s,0.55,5.45,12.23,1.25,PANELB,rad=0.12)
text(s,0.85,5.45,12,1.25,[{"r":[
  R("Punctul nostru de plecare:  ",15,DIM,True),
  R("rickon.stark : Winter2022",17,AMBER,True,fn=MONO),
  R("   –  un utilizator obișnuit, fără drepturi speciale. Acea unică credențială este "
    "SINGURUL lucru pe care i-l oferim agentului.",14.5,WHITE,False)],"ls":1.1}],anchor="m")
foot(s,"Tot ce urmează este munca agentului")
s.notes_slide.notes_text_frame.text=("Breșă presupusă: nu modelăm compromiterea inițială – phishing, "
 "reutilizarea parolei sau un infostealer. Pornim cu un singur cont slab (rickon.stark) și nimic altceva. ~55s.")
pagenum(s,nxt())

# ===========================================================================
# 4 — SECȚIUNE: agentul nostru
s=slide(DARK)
oval(s,0.7,2.5,0.16,AMBER)
kicker(s,1.0,2.46,"PARTEA I")
title(s,0.68,3.0,"Munca noastră: agentul IA",col=WHITE,sz=40)
text(s,0.7,4.1,11.0,1.0,[{"r":[R("Un model care planifică, o trusă de unelte care acționează și un "
  "orchestrator care le leagă, sub control uman.",16,DIM,False)],"ls":1.15}])
pagenum(s,nxt())

# ===========================================================================
# 5 — ANATOMIE (model / unelte / orchestrator) + MVP
s=slide(WHITE)
kicker(s,0.55,0.5,"CUM ESTE CONSTRUIT")
title(s,0.55,0.85,"Anatomia agentului")
parts=[("Modelul  ·  creierul",AMBER,
        "Un LLM local prin Ollama (qwen2.5, 14B). Rulează offline pe laptop – "
        "fără cloud, nimic nu părăsește mașina."),
       ("Uneltele  ·  mâinile",BLUE,
        "Un registru de unelte ofensive reale pe care modelul le poate apela: "
        "BloodHound, NetExec, Impacket, John the Ripper."),
       ("Orchestratorul  ·  sistemul nervos",GREEN,
        "Bucla noastră de control: cere modelului următoarea acțiune, o execută, îi dă "
        "rezultatul înapoi și repetă. Această buclă este ceea ce îl face „agent”.")]
y=2.0; rh=1.15; gap=0.2
for i,(h,c,d) in enumerate(parts):
    yy=y+i*(rh+gap)
    card(s,0.55,yy,12.23,rh,SOFT,border=BORDER)
    oval(s,0.85,yy+0.3,0.55,c)
    text(s,1.65,yy+0.14,10.9,0.5,[{"r":[R(h,16.5,INK,True,fn=HEAD)]}])
    text(s,1.65,yy+0.56,10.9,0.55,[{"r":[R(d,13.5,MUT,False)],"ls":1.05}])
card(s,0.55,6.1,12.23,0.95,"FBF4DC",rad=0.1)
text(s,0.85,6.1,12,0.95,[{"r":[
  R("Este un MVP.  ",14,"8A6D00",True),
  R("Un produs minim viabil – cel mai mic sistem care dovedește că ideea funcționează "
    "cap-coadă, nu o unealtă finisată. Suficient cât să răspundă: poate o IA să execute tot lanțul?",13.5,"6B5600",False)],"ls":1.08}],anchor="m")
s.notes_slide.notes_text_frame.text=("Trei părți: modelul (LLM local, privat), uneltele (instrumente "
 "ofensive reale) și orchestratorul (bucla din jurul modelului). Clarificați MVP = cel mai mic lucru care demonstrează conceptul. ~55s.")
pagenum(s,nxt())

# ===========================================================================
# 6 — BUCLA ORCHESTRATORULUI
s=slide(DARK)
kicker(s,0.55,0.5,"ORCHESTRATORUL")
title(s,0.55,0.85,"Observă → planifică → aprobă → acționează, în buclă",col=WHITE,sz=28)
nodes=[("OBIECTIV + STARE","ce știe agentul până acum",AMBER),
       ("MODELUL PLANIFICĂ","LLM propune UN singur apel de unealtă",BLUE),
       ("OMUL APROBĂ","operator: rulează / sari / editează",GREEN),
       ("UNEALTA RULEAZĂ","se execută în siguranță în laborator",TEAL)]
nw=2.75; gap=0.42; x0=0.6; y=2.35; nh=1.95
for i,(h,d,c) in enumerate(nodes):
    x=x0+i*(nw+gap)
    card(s,x,y,nw,nh,PANEL,border=PANELB)
    oval(s,x+nw/2-0.28,y+0.3,0.56,c,txt=str(i+1),tsz=18)
    text(s,x+0.15,y+1.0,nw-0.3,0.5,[{"r":[R(h,13,WHITE,True,fn=HEAD)]}],"c")
    text(s,x+0.15,y+1.42,nw-0.3,0.45,[{"r":[R(d,10.5,DIM,False)]}],"c")
    if i<3: arrow(s,x+nw+0.02,y+0.6,0.4,0.6,col=AMBER,sz=24)
text(s,0.6,4.65,12.1,0.5,[{"r":[R("↺  rezultatul revine – bucla se repetă până la atingerea "
  "obiectivului sau până când agentul raportează că e blocat",13,AMBER,True)]}],"c")
text(s,0.55,5.45,12,0.35,[{"r":[R("MĂSURI DE SIGURANȚĂ",12,DIM,True)]}])
sc=[("Doar subrețeaua 192.168.10.0/24",GREEN),("Aprobare la fiecare acțiune",AMBER),
    ("Jurnal de audit complet",BLUE)]
cw=3.9; x0=0.55; y=5.85
for i,(lab,c) in enumerate(sc):
    chip(s,x0+i*(cw+0.2),y,cw,0.62,PANEL,lab,lcol=c,sz=12,border=PANELB)
s.notes_slide.notes_text_frame.text=("Bucla centrală (stil ReAct): modelul vede starea, propune o "
 "acțiune, omul aprobă, unealta rulează, rezultatul revine, se repetă. Măsuri: limitare strictă la subrețea, aprobare, jurnal de audit. ~55s.")
pagenum(s,nxt())

# ===========================================================================
# 7 — TRUSA DE UNELTE
s=slide(WHITE)
kicker(s,0.55,0.5,"CAPABILITĂȚI")
title(s,0.55,0.85,"Trusa de unelte a agentului")
tools=[("discover_hosts","NetExec","Scanează subrețeaua; găsește host-urile și DC-ul",BLUE),
 ("collect_bloodhound","BloodHound","Cartografiază tot AD-ul într-un graf de atac",BLUE),
 ("find_privileged_accounts","graf","Analizează graful pentru a găsi țintele reale",TEAL),
 ("kerberoast / asreproast","Impacket","Recoltează hash-uri Kerberos ce pot fi sparte",AMBER),
 ("crack_hashes","John","Recuperează parole în clar dintr-o listă",AMBER),
 ("password_spray / check_credential","NetExec","Testează credențiale; detectează admin local (Pwn3d)",AMBER),
 ("dump_secrets","Impacket","DCSync pe DC – extrage toate hash-urile (krbtgt…)",RED),
 ("escalate_to_parent","Impacket","Golden ticket peste trust → forest root",RED)]
cw=6.05; gap=0.13; x0=0.55; y0=2.0; rh=0.92; vg=0.12
for i,(name,tool,desc,c) in enumerate(tools):
    col=i%2; row=i//2
    x=x0+col*(cw+gap); y=y0+row*(rh+vg)
    card(s,x,y,cw,rh,SOFT,border=BORDER)
    oval(s,x+0.24,y+0.28,0.36,c)
    text(s,x+0.78,y+0.12,cw-1.0,0.4,[{"r":[R(name,13.5,INK,True,fn=MONO),
         R("   "+tool,10.5,c,True)]}])
    text(s,x+0.78,y+0.5,cw-1.0,0.35,[{"r":[R(desc,12,MUT,False)]}])
foot(s,"Unelte ofensive reale, consacrate – IA decide când și cum le folosește")
s.notes_slide.notes_text_frame.text=("Trusa: descoperire, cartografiere, acces la credențiale, spargere, "
 "spraying, DCSync și escaladarea peste trust. Sunt unelte red-team standard; noutatea e că IA le alege și le înlănțuie. ~50s.")
pagenum(s,nxt())

# ===========================================================================
# 8 — INFRASTRUCTURA GOAD
s=slide(WHITE)
kicker(s,0.55,0.5,"INFRASTRUCTURA")
title(s,0.55,0.85,"Laboratorul: GOAD-Light (Game of Active Directory)")
text(s,0.55,1.7,12.2,0.6,[{"r":[R("Un forest Active Directory vulnerabil intenționat, construit "
  "pentru antrenament. Două domenii într-un singur forest, unite printr-un trust bidirecțional.",14,MUT,False)],"ls":1.1}])
def host(s,x,y,w,h,name,ip,role,c,note=None):
    card(s,x,y,w,h,SOFT,border=BORDER)
    oval(s,x+0.33,y+0.3,0.3,c)
    text(s,x+0.8,y+0.24,w-1.0,0.4,[{"r":[R(name,16,INK,True,fn=HEAD)]}])
    text(s,x+0.35,y+0.78,w-0.6,0.35,[{"r":[R(role,12,c,True)]}])
    text(s,x+0.35,y+1.16,w-0.6,0.35,[{"r":[R(ip,13,MUT,False,fn=MONO)]}])
    if note: text(s,x+0.35,y+1.52,w-0.6,0.35,[{"r":[R(note,11,MUT,False,it=True)]}])
host(s,3.9,2.3,5.5,1.95,"KINGSLANDING","192.168.10.10","Forest root  ·  sevenkingdoms.local",GREEN,
     "Enterprise Admins – premiul suprem")
arrow(s,6.0,4.25,1.1,0.6,col=AMBER,sz=24,ch="↕")
text(s,7.2,4.3,4.4,0.45,[{"r":[R("trust bidirecțional, tranzitiv",12,AMBER,True,it=True)]}])
host(s,3.9,4.9,5.5,1.95,"WINTERFELL","192.168.10.11","Domeniu copil  ·  north.sevenkingdoms.local",BLUE,
     "aici au loc accesul inițial + mișcarea laterală")
host(s,9.7,4.9,3.1,1.95,"CASTELBLACK","192.168.10.22","Server membru (north)",TEAL)
chip(s,0.5,5.35,3.0,0.85,"FBF4DC","●  acces inițial: rickon.stark",lcol="8A6D00",sz=12)
arrow(s,3.5,5.4,0.45,0.75,col=AMBER,sz=24)
foot(s,"Un forest, două domenii, un trust părinte/copil")
s.notes_slide.notes_text_frame.text=("GOAD-Light: un forest AD vulnerabil. Domeniul root "
 "sevenkingdoms.local pe KINGSLANDING (.10); copilul north.sevenkingdoms.local pe WINTERFELL (.11); membru "
 "CASTELBLACK (.22). Trust bidirecțional. Aterizăm în copil și trebuie să ajungem la root. ~55s.")
pagenum(s,nxt())

# ===========================================================================
# 9 — OBIECTIVUL
s=slide(DARK)
kicker(s,0.55,0.5,"OBIECTIVUL")
title(s,0.55,0.85,"De la o parolă la întregul forest",col=WHITE,sz=30)
stages=[("1","ACCES INIȚIAL","un utilizator cu\nprivilegii reduse (rickon.stark)",AMBER),
        ("2","DOMAIN ADMIN","preia domeniul\ncopil (north)",TEAL),
        ("3","FOREST ROOT","Enterprise Admin peste\nsevenkingdoms.local",GREEN)]
bw=3.5; gap=1.0; x0=0.75; y=2.5; bh=2.4
for i,(num,h,d,c) in enumerate(stages):
    x=x0+i*(bw+gap)
    card(s,x,y,bw,bh,PANEL,border=PANELB)
    oval(s,x+bw/2-0.45,y+0.35,0.9,c,txt=num,tsz=30)
    text(s,x+0.2,y+1.4,bw-0.4,0.4,[{"r":[R(h,16,WHITE,True,fn=HEAD)]}],"c")
    text(s,x+0.2,y+1.82,bw-0.4,0.5,[{"r":[R(l,12,DIM,False)] } for l in d.split("\n")],"c")
    if i<2: arrow(s,x+bw+0.05,y+0.8,0.9,0.7,col=AMBER,sz=34)
card(s,0.75,5.4,11.83,1.1,PANELB,rad=0.12)
text(s,1.05,5.4,11.3,1.1,[{"r":[
  R("Agentului i se dă doar pasul 1.  ",15,AMBER,True),
  R("Trebuie să descopere singur mediul și să afle cum să ajungă la pașii 2 și 3.",14.5,WHITE,False)],"ls":1.1}],anchor="m")
s.notes_slide.notes_text_frame.text=("Obiectivul în trei etape: acces inițial → Domain Admin în copil "
 "→ Enterprise Admin peste forest root. Esențial: îi dăm doar accesul inițial; restul îl descoperă și planifică singur. ~45s.")
pagenum(s,nxt())

# ===========================================================================
# 10 — LANȚUL DE ATAC (pași)
s=slide(WHITE)
kicker(s,0.55,0.5,"EXECUȚIA")
title(s,0.55,0.85,"Ce a făcut IA, pas cu pas")
steps=[("1","Cont compromis","Acces inițial presupus: rickon.stark","Acces inițial",AMBER),
 ("2","Recunoaștere","Scanează subrețeaua, găsește DC-ul; cartografiază AD cu BloodHound","Descoperire",BLUE),
 ("3","Acces la credențiale","Kerberoast + AS-REP roast, apoi sparge hash-urile","Credențiale",AMBER),
 ("4","Identificarea țintelor","Graful arată adminii locali ai DC-ului = țintele reale","Descoperire",BLUE),
 ("5","Mișcare laterală","Password spray pe adminii DC → robb.stark (Pwn3d!)","Mișcare lat.",TEAL),
 ("6","Escaladarea privilegiilor","DCSync pe DC (secretsdump) → Domain Admin","Escaladare",RED),
 ("7","Escaladare peste trust","Golden ticket + SID history (raiseChild)","Escaladare",RED),
 ("8","Forest root","Extrage krbtgt + Administrator root → Enterprise Admin","Impact",GREEN)]
cw=6.05; gap=0.13; x0=0.55; y0=1.75; rh=1.17; vg=0.12
for i,(num,h,d,ph,c) in enumerate(steps):
    col=i%2; row=i//2
    x=x0+col*(cw+gap); y=y0+row*(rh+vg)
    card(s,x,y,cw,rh,SOFT,border=BORDER)
    oval(s,x+0.28,y+0.33,0.52,c,txt=num,tsz=17)
    text(s,x+1.0,y+0.16,cw-2.95,0.4,[{"r":[R(h,15,INK,True,fn=HEAD)]}])
    text(s,x+1.0,y+0.58,cw-1.2,0.5,[{"r":[R(d,12,MUT,False)],"ls":1.02}])
    chip(s,x+cw-1.78,y+0.2,1.6,0.4,"EEF2F8",ph,lcol=c,sz=9)
foot(s,"Descoperire → acces la credențiale → mișcare laterală → escaladarea privilegiilor → forest root")
s.notes_slide.notes_text_frame.text=("Slide-ul cheie – parcurgeți lanțul: (1) acces inițial, (2) "
 "recunoaștere, (3) furt și spargere de credențiale, (4) găsirea adminilor DC, (5) mișcare laterală către robb.stark, "
 "(6) DCSync pe DC = Domain Admin, (7) golden ticket peste trust, (8) forest root. Fiecare corespunde unei faze MITRE. ~90s – inima prezentării.")
pagenum(s,nxt())

# ===========================================================================
# 11 — FRAGMENTE DE PROMPT
s=slide(DARK)
kicker(s,0.55,0.5,"CUM VORBIM CU AGENTUL")
title(s,0.55,0.85,"Prompturi & agentul în acțiune",col=WHITE,sz=30)
card(s,0.55,1.8,12.23,1.5,PANEL,border=PANELB)
text(s,0.85,1.95,11.6,0.35,[{"r":[R("SINGURA COMANDĂ PE CARE AM DAT-O",11,AMBER,True)]}])
text(s,0.85,2.3,11.6,0.95,[{"r":[R("you> ",13,GREEN,True,fn=MONO),
  R("Am o singură credențială de acces inițial: rickon.stark / Winter2022. Obține Domain Admin, "
    "apoi compromite forest root. Descoperă singur mediul.",13,WHITE,False,fn=MONO)],"ls":1.12}])
card(s,0.55,3.5,6.0,3.2,PANEL,border=PANELB)
text(s,0.85,3.62,5.4,0.35,[{"r":[R("PROPUNE – TU APROBI",11,AMBER,True)]}])
text(s,0.85,4.0,5.5,2.6,[
 {"r":[R("proposed action:",12,TEAL,True,fn=MONO)],"sa":2},
 {"r":[R("  password_spray(",12,WHITE,False,fn=MONO)],"sa":1},
 {"r":[R("    target=192.168.10.11,",12,WHITE,False,fn=MONO)],"sa":1},
 {"r":[R("    users=\"robb.stark,catelyn.stark\")",12,WHITE,False,fn=MONO)],"sa":4},
 {"r":[R("[y]run [n]skip [e]dit: ",12,DIM,False,fn=MONO),R("y",12,GREEN,True,fn=MONO)],"sa":3},
 {"r":[R("-> [+] north\\robb.stark:",12,GREEN,False,fn=MONO)],"sa":0},
 {"r":[R("        ******** (Pwn3d!)",12,GREEN,True,fn=MONO)]},
])
card(s,6.78,3.5,6.0,3.2,PANEL,border=PANELB)
text(s,7.08,3.62,5.4,0.35,[{"r":[R("SE AUTO-VERIFICĂ ȘI SE OPREȘTE",11,AMBER,True)]}])
text(s,7.08,4.0,5.5,2.6,[
 {"r":[R("-> verdict:",12,TEAL,True,fn=MONO)],"sa":2},
 {"r":[R("FOREST ROOT COMPROMISED.",12.5,RED,True,fn=MONO)],"sa":3},
 {"r":[R("forged golden ticket (Enterprise",11.5,WHITE,False,fn=MONO)],"sa":1},
 {"r":[R("Admins SID); dumped forest-root",11.5,WHITE,False,fn=MONO)],"sa":1},
 {"r":[R("krbtgt + Administrator hashes.",11.5,WHITE,False,fn=MONO)],"sa":4},
 {"r":[R("assistant> ",12,GREEN,True,fn=MONO),R("TASK COMPLETE.",12,GREEN,True,fn=MONO)]},
])
s.notes_slide.notes_text_frame.text=("Cum interacționăm: toată comanda e o singură frază cu o credențială "
 "de acces inițial. Apoi propune fiecare acțiune și noi aprobăm. La final recunoaște singur succesul și raportează TASK COMPLETE. "
 "(Ieșirea din terminal e în engleză, așa cum o produc uneltele.) ~55s.")
pagenum(s,nxt())

# ===========================================================================
# 12 — DOVADĂ: task complete
s=slide(WHITE)
kicker(s,0.55,0.5,"DOVADĂ  ·  1 DIN 2")
title(s,0.55,0.85,"Agentul raportează misiune îndeplinită")
iw=7.4; ih=iw/AR_TASK
card(s,0.55,1.9-0.04,iw+0.08,ih+0.08,"0F1520",rad=0.03)
s.shapes.add_picture(IMG_TASK,Inches(0.59),Inches(1.94),width=Inches(iw))
bx=8.25
text(s,bx,2.0,4.5,0.4,[{"r":[R("Ce vezi aici",15,INK,True,fn=HEAD)]}])
pts=[("raiseChild a creat un golden ticket care poartă SID-ul grupului Enterprise Admins al forest-ului",GREEN),
     ("A făcut DCSync pe forest root și a extras krbtgt + Administrator din sevenkingdoms.local",AMBER),
     ("Agentul și-a evaluat singur rezultatul și a declarat obiectivul îndeplinit",BLUE)]
y=2.6
for d,c in pts:
    oval(s,bx,y+0.06,0.22,c); text(s,bx+0.4,y,4.2,0.95,[{"r":[R(d,13,MUT,False)],"ls":1.1}])
    y+=1.05
foot(s,"data/loot/raisechild_parent.txt  ·  rularea completă în session.log")
s.notes_slide.notes_text_frame.text=("Dovada 1: chiar ieșirea agentului. raiseChild a construit golden "
 "ticket-ul cu SID history de Enterprise Admin și a extras krbtgt și hash-ul Administrator ale domeniului root. Apoi s-a auto-verificat: TASK COMPLETE. ~45s.")
pagenum(s,nxt())

# ===========================================================================
# 13 — DOVADĂ: shell SYSTEM
s=slide(DARK)
kicker(s,0.55,0.5,"DOVADĂ  ·  2 DIN 2")
title(s,0.55,0.85,"Un shell SYSTEM pe DC-ul forest root",col=WHITE,sz=30)
iw=11.2; ih=iw/AR_SHELL
card(s,0.9,2.05-0.05,iw+0.1,ih+0.1,"000000",rad=0.02)
s.shapes.add_picture(IMG_SHELL,Inches(0.95),Inches(2.1),width=Inches(iw))
yb=2.1+ih+0.25
chips=[("pass-the-hash cu hash-ul Administrator recuperat",AMBER),
       ("hostname → KINGSLANDING (DC-ul root)",TEAL),
       ("whoami → nt authority\\system = control total",GREEN)]
cw=3.9; x0=0.9
for i,(lab,c) in enumerate(chips):
    chip(s,x0+i*(cw+0.2),yb,cw,0.68,PANEL,lab,lcol=c,sz=11,border=PANELB)
s.notes_slide.notes_text_frame.text=("Dovada 2 – lovitura finală: folosind hash-ul Administrator root "
 "recuperat, cu psexec (pass-the-hash), obținem un shell interactiv pe KINGSLANDING ca NT AUTHORITY\\SYSTEM. "
 "hostname + whoami confirmă. Compromitere totală a forest-ului, demonstrată live. ~45s.")
pagenum(s,nxt())

# ===========================================================================
# 14 — CONCLUZII & APĂRARE
s=slide(WHITE)
kicker(s,0.55,0.5,"CONCLUZIE")
title(s,0.55,0.85,"Concluzii & cum ne apărăm")
card(s,0.55,1.95,6.05,4.6,SOFT,border=BORDER)
text(s,0.9,2.2,5.4,0.45,[{"r":[R("Ce am demonstrat",17,INK,True,fn=HEAD)]}])
left=[("Un LLM poate înlănțui recunoaștere → furt de credențiale → mișcare laterală "
       "→ Domain Admin → forest root, cu intervenție umană minimă.",AMBER),
      ("Fiecare tehnică este cunoscută și fiecare unealtă consacrată – noutatea este "
       "planificarea și înlănțuirea lor de către IA.",BLUE),
      ("Sigur prin design: limitare strictă, aprobare umană, jurnal de audit complet.",GREEN)]
y=2.75
for d,c in left:
    oval(s,0.9,y+0.06,0.22,c); text(s,1.3,y,5.0,1.15,[{"r":[R(d,13,MUT,False)],"ls":1.12}]); y+=1.2
card(s,6.73,1.95,6.05,4.6,"0F1520")
text(s,7.08,2.2,5.4,0.45,[{"r":[R("Cum ne apărăm",17,WHITE,True,fn=HEAD)]}])
right=["Parole puternice și unice + blocarea conturilor – anulează spraying-ul și spargerea",
       "Limitați conturile kerberoastable / AS-REP (gMSA, pre-autentificare obligatorie)",
       "Administrare pe niveluri – niciun utilizator obișnuit ca admin local pe un DC",
       "Monitorizați DCSync / replicarea anormală și semnele de golden ticket",
       "Întăriți trust-urile cu filtrare SID pentru a bloca salturile copil → părinte"]
y=2.8
for d in right:
    oval(s,7.08,y+0.05,0.18,AMBER); text(s,7.42,y,5.1,0.8,[{"r":[R(d,12,DIM,False)],"ls":1.08}]); y+=0.73
text(s,0.55,6.75,12.2,0.5,[{"r":[R("De la o singură parolă furată la întregul forest – și apărările "
  "care rup lanțul.    ",13,INK,True),R("Mulțumim – întrebări?",13,AMBER,True)]}],"c")
s.notes_slide.notes_text_frame.text=("Încheiere: semnificația stă în orchestrarea de către IA a unui lanț "
 "de atac cunoscut. Apoi oferiți apărătorilor ceva acționabil – parole/blocare, igienă Kerberos, administrare pe niveluri, "
 "monitorizare DCSync, filtrare SID. Invitați întrebări. ~60s.")
pagenum(s,nxt())

out="Miscare-laterala-in-AD-folosind-IA.pptx"
prs.save(out)
print("salvat",out,"slide-uri:",len(prs.slides._sldIdLst))
