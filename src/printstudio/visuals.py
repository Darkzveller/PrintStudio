"""Original, locally drawn diagrams for accessible printing/scanning choices."""
from PySide6.QtCore import Qt, QSize, Signal, QRectF
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen, QFont, QIcon
from PySide6.QtWidgets import QWidget, QGridLayout, QVBoxLayout, QToolButton, QLabel
from .layout import GRIDS

BLUE='#2864ce'; INK='#253a57'; LIGHT='#dce9ff'; PAPER='#ffffff'

def artwork(kind, value, landscape=False):
    pix=QPixmap(180,112); pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    def rect(x,y,w,h,fill=PAPER,stroke=INK,r=3):
        p.setPen(QPen(QColor(stroke),1.5)); p.setBrush(QColor(fill)); p.drawRoundedRect(QRectF(x,y,w,h),r,r)
    def line(x,y,x2,y2,c=INK,width=2):
        p.setPen(QPen(QColor(c),width)); p.drawLine(int(x),int(y),int(x2),int(y2))
    def words(x,y,w,h,flip=False):
        for i in range(4):
            yy=y+h*(.23+i*.15); line(x+w*.18,yy,x+w*(.72 if i==3 else .85),yy,'#94a5bd',2)
        p.setPen(QColor(BLUE)); p.setFont(QFont('Segoe UI',9,QFont.Weight.Bold)); p.drawText(QRectF(x,y,w,h*.22),Qt.AlignmentFlag.AlignCenter,'2' if flip else '1')
    def page(x,y,w,h,back=False): rect(x,y,w,h); words(x,y,w,h,back)
    if kind=='duplex':
        w,h=(64,47) if landscape else (46,68); y=(112-h)/2
        if value=='simplex':
            page(90-w/2,y,w,h)
        else:
            x=16 if landscape else 27; page(x,y,w,h); page(164-w if landscape else 107,y,w,h,True)
            vertical=(value=='long') != landscape
            if vertical:
                line(x,y,x,y+h,BLUE,5); line(164-w if landscape else 107,y,164-w if landscape else 107,y+h,BLUE,5)
            else:
                line(x,y,x+w,y,BLUE,5); line(164-w if landscape else 107,y,164 if landscape else 107+w,y,BLUE,5)
            line(80,56,100,56,BLUE); line(95,51,100,56,BLUE); line(95,61,100,56,BLUE)
    elif kind=='orientation':
        w,h=(92,62) if value else (62,92); page((180-w)/2,(112-h)/2,w,h)
    elif kind=='nup':
        w,h=(116,82) if landscape else (75,100); x=(180-w)/2; y=(112-h)/2; rect(x,y,w,h)
        cols,rows=GRIDS[value]; cols,rows=(rows,cols) if landscape else (cols,rows)
        cw=(w-10)/cols; ch=(h-10)/rows
        for i in range(value):
            xx=x+5+(i%cols)*cw; yy=y+5+(i//cols)*ch; rect(xx+1,yy+1,cw-2,ch-2,LIGHT,'#8ea9d2',1)
            p.setPen(QColor(INK)); p.setFont(QFont('Segoe UI',8 if value<=6 else 6)); p.drawText(QRectF(xx,yy,cw,ch),Qt.AlignmentFlag.AlignCenter,str(i+1))
    elif kind=='color':
        rect(51,9,78,94); cols=['#3478e5','#e0a52c','#d7547b'] if value=='color' else ['#505050','#888888','#b5b5b5']
        for i,c in enumerate(cols): rect(62+i*19,27,16,37,c,c,1)
        for i in range(3): line(62,74+i*7,117,74+i*7,'#8292aa')
    elif kind=='source':
        rect(28,54,124,38,'#dce5f0'); rect(41,47,98,14,'#b4d1ec')
        if value=='glass':
            rect(42,31,97,10,'#f1f5fa'); line(42,47,42,31,BLUE,3); rect(63,43,48,9,PAPER,BLUE,1)
        else:
            rect(66,9,48,51,PAPER,BLUE); rect(73,5,48,50,PAPER,INK); line(94,56,94,70,BLUE,3); line(88,64,94,70,BLUE); line(100,64,94,70,BLUE)
            if value=='duplex': line(120,15,120,46,BLUE,3)
        rect(63,80,54,21,PAPER); line(73,87,107,87,'#92a3b8'); line(73,94,103,94,'#92a3b8')
    p.end(); return QIcon(pix)

DUPLEX=[('Recto','simplex','Une seule face imprimée par feuille.'),('Bord long','long','Retourner la feuille sur son bord le plus long.'),('Bord court','short','Retourner la feuille sur son bord le plus court.')]
SOURCE=[('Vitre / capot','glass','Soulever le capot et poser le document sur la vitre.'),('Chargeur recto','feeder','Numériser une pile de feuilles, une face par feuille.'),('Chargeur recto verso','duplex','Numériser les deux faces si le scanner le permet.')]

class VisualChoice(QWidget):
    currentIndexChanged=Signal(int)
    def __init__(self,kind,items,columns=3):
        super().__init__(); self.kind=kind; self.items=items; self.index=0; self.landscape=False; self.buttons=[]
        root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(6); grid=QGridLayout(); grid.setSpacing(5); root.addLayout(grid)
        for i,(name,value,desc) in enumerate(items):
            b=QToolButton(); b.setText(name); b.setCheckable(True); b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon); b.setIconSize(QSize(72,46)); b.setMinimumHeight(73); b.setToolTip(desc); b.setAccessibleName(name); b.setAccessibleDescription(desc); b.clicked.connect(lambda checked=False,j=i:self.setCurrentIndex(j)); self.buttons.append(b); grid.addWidget(b,i//columns,i%columns)
        self.detail=QLabel(); self.detail.setWordWrap(True); self.detail.setObjectName('sub'); root.addWidget(self.detail); self.refresh()
    def currentData(self): return self.items[self.index][1]
    def findData(self,value): return next((i for i,x in enumerate(self.items) if x[1]==value),-1)
    def setCurrentIndex(self,i):
        if not 0<=i<len(self.items): return
        changed=i!=self.index; self.index=i; self.refresh()
        if changed: self.currentIndexChanged.emit(i)
    def set_landscape(self,value):
        if self.landscape!=value: self.landscape=value; self.refresh()
    def refresh(self):
        for i,b in enumerate(self.buttons):
            name,v,desc=self.items[i]
            if self.kind=='duplex' and v!='simplex':
                book=(v=='long')!=self.landscape
                name=('Livre' if book else 'Bloc-notes')+'\n'+name
                desc=('Tourner de gauche à droite, comme un livre.' if book else 'Retourner de bas en haut, comme un calendrier.')
            b.setText(name); b.setToolTip(desc); b.setAccessibleDescription(desc); b.setChecked(i==self.index); b.setIcon(artwork(self.kind,v,self.landscape))
            if i==self.index: self.detail.setText(desc)
