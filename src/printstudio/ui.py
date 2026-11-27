from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
import os
import fitz
from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QThreadPool, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices, QIcon
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo, QPrintDialog, QAbstractPrintDialog
from PySide6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,
    QLabel,QPushButton,QComboBox,QSpinBox,QCheckBox,QLineEdit,QListWidget,QFileDialog,QMessageBox,
    QStackedWidget,QFrame,QScrollArea,QApplication,QListWidgetItem,QProgressBar)
from .settings import Settings
from .scanner import Scanner
from .documents import ScanSession, FORMATS, parse_pages
from .printing import printer_names, pixmap_image, print_documents

STYLE='''
QWidget { font-family: "Segoe UI", sans-serif; font-size: 13px; color: #23324a; }
QMainWindow, QWidget#workspace { background: #f3f6fa; }
QFrame#sidebar { background:#14233b; border:0; }
QFrame#sidebar QLabel { color:#d9e7f8; }
QFrame#sidebar QPushButton { text-align:left; color:#c7d7ed; background:transparent; border:0; padding:13px; }
QFrame#sidebar QPushButton:checked, QFrame#sidebar QPushButton:hover { background:#2a4263; color:white; }
QFrame#panel { background:white; border:1px solid #dce4ee; border-radius:12px; }
QLabel#heading { font-size:26px; font-weight:700; color:#14233b; }
QLabel#sub { color:#66768b; }
QLabel#section { font-size:16px; font-weight:600; }
QLabel#brand { font-size:23px; font-weight:700; color:white; }
QPushButton { background:#edf2f8; border:1px solid #d7e1ed; border-radius:7px; padding:9px 12px; font-weight:600; }
QPushButton:hover { background:#dae7f8; }
QPushButton#primary { background:#2563d8; color:white; border:0; padding:11px 15px; }
QPushButton#primary:hover { background:#1d4eb4; }
QPushButton:disabled { color:#8e9bad; background:#e4e9ef; }
QLineEdit,QComboBox,QSpinBox,QListWidget { background:white; border:1px solid #cfdae7; border-radius:6px; padding:6px; }
QListWidget::item { padding:5px; }
QListWidget::item:selected { background:#dceaff; color:#183b70; }
QCheckBox { spacing:7px; }
QLabel#drop { color:#345c95; background:#edf4fe; border:2px dashed #94b4e1; border-radius:10px; padding:22px; }
QLabel#preview { background:#e9eef5; border-radius:8px; }
QScrollArea { border:0; background:transparent; }
QProgressBar { border:0; background:#dce4ee; height:5px; }
QProgressBar::chunk { background:#2563d8; }
'''

def label(text, kind=None):
    w=QLabel(text); w.setWordWrap(True)
    if kind: w.setObjectName(kind)
    return w

def button(text, callback, primary=False):
    b=QPushButton(text); b.clicked.connect(callback)
    if primary: b.setObjectName('primary')
    return b

def panel():
    f=QFrame(); f.setObjectName('panel'); l=QVBoxLayout(f); l.setContentsMargins(18,18,18,18); l.setSpacing(12); return f,l

def combo(items):
    w=QComboBox()
    for title,value in items: w.addItem(title,value)
    return w

def choose(w,value):
    i=w.findData(value)
    if i>=0: w.setCurrentIndex(i)

def heading(layout,title,sub):
    layout.addWidget(label(title,'heading')); layout.addWidget(label(sub,'sub'))

class Signals(QObject):
    done=Signal(object); error=Signal(str)
class Job(QRunnable):
    def __init__(self,fn): super().__init__(); self.fn=fn; self.signals=Signals()
    def run(self):
        try: self.signals.done.emit(self.fn())
        except Exception as exc: self.signals.error.emit(str(exc))

class DropLabel(QLabel):
    files=Signal(list)
    def __init__(self):
        super().__init__('Déposez vos PDF ici\nou utilisez le bouton Parcourir'); self.setObjectName('drop'); self.setAlignment(Qt.AlignmentFlag.AlignCenter); self.setAcceptDrops(True)
    def dragEnterEvent(self,event):
        if any(u.isLocalFile() and Path(u.toLocalFile()).suffix.lower()=='.pdf' for u in event.mimeData().urls()): event.acceptProposedAction()
    def dropEvent(self,event):
        self.files.emit([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower()=='.pdf']); event.acceptProposedAction()

class Window(QMainWindow):
    def __init__(self,demo=False):
        super().__init__(); self.demo=demo; self.settings=Settings(demo); self.session=ScanSession(); self.pool=QThreadPool(self); self.busy=False; self.files=[]; self.ranges={}; self.source_key='glass'; self.loaded=False; self.scan_dpi=None
        self.setWindowTitle('PrintStudio'+(' — Démonstration' if demo else '')); self.resize(1180,790); self.setMinimumSize(900,650); self.setStyleSheet(STYLE)
        root=QWidget(); root.setObjectName('workspace'); self.setCentralWidget(root); outer=QHBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        side=QFrame(); side.setObjectName('sidebar'); side.setFixedWidth(210); sl=QVBoxLayout(side); sl.setContentsMargins(16,24,16,20); sl.addWidget(label('PrintStudio','brand')); sl.addWidget(label('ESPACE DOCUMENTS')); sl.addSpacing(25)
        self.nav=[]
        for i,title in enumerate(('Accueil','Imprimer','Numériser','Historique','Réglages')):
            b=button(title,lambda checked=False,n=i:self.navigate(n)); b.setCheckable(True); self.nav.append(b); sl.addWidget(b)
        sl.addStretch(); sl.addWidget(label('MODE DÉMO' if demo else 'Fonctionnement local')); sl.addWidget(label('Version 0.1.0')); outer.addWidget(side)
        workspace=QWidget(); wl=QVBoxLayout(workspace); wl.setContentsMargins(24,22,24,14); wl.setSpacing(10); outer.addWidget(workspace,1)
        self.stack=QStackedWidget(); wl.addWidget(self.stack,1)
        self.status=label('Prêt.','sub'); self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.setTextVisible(False); self.progress.hide(); wl.addWidget(self.progress); wl.addWidget(self.status)
        for builder in (self.home,self.print_page,self.scan_page,self.history_page,self.settings_page):
            page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(0,0,0,0); layout.setSpacing(12); builder(layout)
            scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(page); self.stack.addWidget(scroll)
        choose(self.source,self.settings.get('last_source','glass')); self.restore_scan(self.source.currentData()); self.loaded=True; self.refresh_printers(); self.navigate(0)

    def navigate(self,index):
        self.stack.setCurrentIndex(index)
        for i,b in enumerate(self.nav): b.setChecked(i==index)
        if index==3: self.refresh_history()
    def home(self,l):
        heading(l,'Vos documents, simplement.','Imprimez, numérisez et organisez vos fichiers depuis un espace unique.')
        if self.demo: l.addWidget(label('Démonstration : aucun appareil physique ne sera utilisé.','section'))
        grid=QGridLayout(); l.addLayout(grid)
        for i,(title,desc,action) in enumerate((('Imprimer','PDF, aperçu et paramètres du pilote Windows.',1),('Numériser','Vitre, chargeur, recto verso et PDF multipage.',2),('Historique','Retrouvez les derniers travaux réalisés.',3),('Réglages','Configurez le moteur de numérisation.',4))):
            f,c=panel(); c.addWidget(label(title,'section')); c.addWidget(label(desc,'sub')); c.addStretch(); c.addWidget(button('Ouvrir →',lambda checked=False,n=action:self.navigate(n),True)); grid.addWidget(f,i//2,i%2)
        l.addStretch()
    def print_page(self,l):
        heading(l,'Imprimer','Déposez vos documents PDF et sélectionnez les pages à imprimer.')
        self.drop=DropLabel(); self.drop.files.connect(self.add_files); l.addWidget(self.drop)
        row=QHBoxLayout(); row.addWidget(button('Parcourir…',self.browse_pdfs)); row.addWidget(button('Retirer',self.remove_file)); row.addStretch(); l.addLayout(row)
        body=QHBoxLayout(); l.addLayout(body,1)
        f,c=panel(); self.pdfs=QListWidget(); self.pdfs.currentRowChanged.connect(self.select_pdf); c.addWidget(label('Documents','section')); c.addWidget(self.pdfs); self.page_range=QLineEdit(); self.page_range.setPlaceholderText('Toutes, ou 1-3,5'); self.page_range.textEdited.connect(self.store_range); c.addWidget(label('Pages du document sélectionné')); c.addWidget(self.page_range)
        self.printer=QComboBox(); c.addWidget(label('Imprimante')); c.addWidget(self.printer); c.addWidget(button('Actualiser les imprimantes',self.refresh_printers)); c.addWidget(button('Imprimer…',self.do_print,True)); body.addWidget(f,1)
        f,c=panel(); c.addWidget(label('Aperçu','section')); self.print_preview=label('Aucun PDF','preview'); self.print_preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.print_preview.setMinimumSize(250,340); c.addWidget(self.print_preview,1); self.print_page_no=QSpinBox(); self.print_page_no.setMinimum(1); self.print_page_no.valueChanged.connect(self.render_pdf); c.addWidget(self.print_page_no); body.addWidget(f,1)
    def browse_pdfs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Choisir les PDF',self.settings.get('print_dir',str(Path.home())),'Documents PDF (*.pdf)'); self.add_files(paths)
    def add_files(self,paths):
        for path in paths:
            if path in self.files: continue
            try:
                with fitz.open(path) as d:
                    if d.needs_pass or not len(d): raise ValueError('PDF protégé ou vide.')
            except Exception as exc: self.fail(f'{path}: {exc}'); continue
            self.files.append(path); self.pdfs.addItem(Path(path).name); self.pdfs.item(self.pdfs.count()-1).setToolTip(path)
        if paths: self.settings.set('print_dir',str(Path(paths[0]).parent))
        if self.files and self.pdfs.currentRow()<0: self.pdfs.setCurrentRow(0)
    def remove_file(self):
        i=self.pdfs.currentRow()
        if i>=0: self.ranges.pop(self.files.pop(i),None); self.pdfs.takeItem(i)
    def select_pdf(self,index):
        if not 0<=index<len(self.files): self.print_preview.clear(); self.print_preview.setText('Aucun PDF'); self.page_range.clear(); return
        path=self.files[index]; self.page_range.setText(self.ranges.get(path,''))
        try:
            with fitz.open(path) as doc: self.print_page_no.setMaximum(len(doc)); self.print_page_no.setValue(1)
            self.render_pdf()
        except Exception as exc: self.fail(str(exc))
    def store_range(self,text):
        i=self.pdfs.currentRow()
        if 0<=i<len(self.files): self.ranges[self.files[i]]=text
    def render_pdf(self,*_):
        i=self.pdfs.currentRow()
        if 0<=i<len(self.files):
            try:
                with fitz.open(self.files[i]) as d: self.show_page(self.print_preview,d[self.print_page_no.value()-1])
            except Exception as exc: self.fail(str(exc))
    def refresh_printers(self):
        last=self.settings.get('printer',self.printer.currentText()); self.printer.clear(); self.printer.addItems(['Imprimante virtuelle'] if self.demo else printer_names())
        i=self.printer.findText(last)
        if i>=0: self.printer.setCurrentIndex(i)
        elif not self.demo:
            default=QPrinterInfo.defaultPrinterName(); i=self.printer.findText(default)
            if i>=0: self.printer.setCurrentIndex(i)
    def do_print(self):
        try:
            if not self.files: raise ValueError('Ajoutez au moins un PDF.')
            if not self.printer.currentText(): raise ValueError('Aucune imprimante Windows détectée.')
            selections=[]
            for path in self.files:
                with fitz.open(path) as d: selections.append((path,parse_pages(self.ranges.get(path,''),len(d))))
            if self.demo:
                QMessageBox.information(self,'Démo',f'{sum(len(i) for _,i in selections)} pages prêtes. Aucun travail envoyé.'); return
            p=QPrinter(QPrinter.PrinterMode.HighResolution); p.setPrinterName(self.printer.currentText()); p.setDocName('PrintStudio – '+Path(self.files[0]).name)
            previous=self.settings.get('print_options',{}).get(p.printerName(),{})
            if previous:
                p.setCopyCount(int(previous.get('copies',1))); p.setDuplex(QPrinter.DuplexMode(previous.get('duplex',0))); p.setColorMode(QPrinter.ColorMode(previous.get('color',1)))
                from PySide6.QtGui import QPageLayout,QPageSize
                if 'orientation' in previous: p.setPageOrientation(QPageLayout.Orientation(previous['orientation']))
                if 'paper' in previous: p.setPageSize(QPageSize(QPageSize.PageSizeId(previous['paper'])))
                if 'resolution' in previous: p.setResolution(previous['resolution'])
            dlg=QPrintDialog(p,self); dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintPageRange,False); dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintSelection,False)
            if not dlg.exec(): return
            self.settings.set('printer',p.printerName()); opts=self.settings.get('print_options',{}); opts[p.printerName()]={'copies':p.copyCount(),'duplex':p.duplex().value,'color':p.colorMode().value,'orientation':p.pageLayout().orientation().value,'paper':p.pageLayout().pageSize().id().value,'resolution':p.resolution()}; self.settings.set('print_options',opts)
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try: print_documents(p,selections)
            finally: QApplication.restoreOverrideCursor()
            self.settings.record('Impression envoyée',f'{p.printerName()} · {sum(len(x) for _,x in selections)} pages'); self.status.setText('Travail transmis à Windows. Vérifiez la file d’impression.')
        except Exception as exc: self.fail(str(exc))
    def scan_page(self,l):
        heading(l,'Numériser','Choisissez votre source, ajoutez des pages et enregistrez le document final.')
        row=QHBoxLayout(); l.addLayout(row,1)
        f,c=panel(); row.addWidget(f,1); form=QFormLayout(); c.addWidget(label('Configuration','section')); c.addLayout(form)
        self.source=combo([('Vitre (capot)','glass'),('Chargeur — recto','feeder'),('Chargeur — recto verso','duplex')]); form.addRow('Source',self.source)
        self.driver=combo([('TWAIN (Epson Scan 2)','twain'),('WIA (Windows)','wia'),('eSCL (réseau)','escl')]); form.addRow('Pilote',self.driver)
        self.device=QComboBox(); self.device.setEditable(True); form.addRow('Scanner',self.device); c.addWidget(button('Détecter les scanners',self.detect))
        self.dpi=QSpinBox(); self.dpi.setRange(50,2400); self.dpi.setSingleStep(50); self.dpi.setSuffix(' DPI'); form.addRow('Résolution',self.dpi)
        self.color=combo([('Couleur','color'),('Gris','gray'),('Noir et blanc','bw')]); form.addRow('Couleur',self.color)
        self.paper=combo([(x,x.lower()) for x in ('A4','A5','A6','Letter','Legal')]); form.addRow('Papier',self.paper)
        self.fmt=combo([(x,x) for x in FORMATS]); form.addRow('Sortie',self.fmt)
        self.deskew=QCheckBox('Redresser les pages inclinées'); self.ocr=QCheckBox('OCR — PDF recherchable'); self.lang=combo([('Français','fra'),('Anglais','eng'),('Français + anglais','fra+eng')]); c.addWidget(self.deskew); c.addWidget(self.ocr); form.addRow('Langue OCR',self.lang)
        self.folder=QLineEdit(); self.folder.setPlaceholderText('Dossier de destination'); h=QHBoxLayout(); h.addWidget(self.folder,1); h.addWidget(button('…',self.pick_folder)); c.addWidget(label('Destination')); c.addLayout(h)
        self.name=QLineEdit(); self.name.setPlaceholderText('Nom du fichier (facultatif)'); c.addWidget(self.name); c.addWidget(button('Numériser / ajouter des pages',self.start_scan,True)); c.addWidget(label('Résolution et formats papier : valeurs proposées, à valider par le pilote.','sub'))
        f,c=panel(); row.addWidget(f,1); c.addWidget(label('Pages numérisées','section')); self.pages=QListWidget(); self.pages.setMaximumHeight(115); self.pages.currentRowChanged.connect(self.render_scan); c.addWidget(self.pages)
        self.scan_preview=label('Aucune page','preview'); self.scan_preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.scan_preview.setMinimumSize(230,280); c.addWidget(self.scan_preview,1)
        h=QHBoxLayout();
        for text,fn in [('←',lambda:self.move_page(-1)),('→',lambda:self.move_page(1)),('Tourner',self.rotate_page),('Supprimer',self.delete_page)]: h.addWidget(button(text,fn))
        c.addLayout(h); c.addWidget(button('Détecter les pages blanches',self.remove_blanks)); h=QHBoxLayout(); h.addWidget(button('Nouveau',self.clear_scan)); h.addWidget(button('Enregistrer',self.save_scan,True)); c.addLayout(h)
        self.source.currentIndexChanged.connect(self.switch_source); self.fmt.currentIndexChanged.connect(self.ocr_availability)
        self.driver.currentIndexChanged.connect(self.driver_changed)
        for widget in (self.dpi,self.color,self.paper,self.fmt,self.deskew,self.ocr,self.lang,self.folder,self.device):
            signal=widget.valueChanged if isinstance(widget,QSpinBox) else widget.toggled if isinstance(widget,QCheckBox) else widget.textChanged if isinstance(widget,QLineEdit) else widget.currentTextChanged
            signal.connect(self.persist_scan)
    def scanner(self): return Scanner(self.settings.get('console',''),self.demo)
    def restore_scan(self,key):
        previous=self.loaded; self.loaded=False; self.source_key=key; opts=self.settings.get('scan_'+key,{})
        choose(self.driver,opts.get('driver','twain')); self.device.clear(); self.device.setEditText(opts.get('device','Scanner de démonstration (virtuel)' if self.demo else '')); self.dpi.setValue(opts.get('dpi',300)); choose(self.color,opts.get('color','color')); choose(self.paper,opts.get('paper','a4')); choose(self.fmt,opts.get('format','PDF')); self.deskew.setChecked(opts.get('deskew',key!='glass')); self.ocr.setChecked(opts.get('ocr',False)); choose(self.lang,opts.get('lang','fra')); self.folder.setText(opts.get('folder',str(Path.home()/'Documents'/'Scans'))); self.loaded=previous; self.ocr_availability()
    def scan_options(self):
        return {'source':self.source_key,'driver':self.driver.currentData(),'device':self.device.currentText().strip(),'dpi':self.dpi.value(),'color':self.color.currentData(),'paper':self.paper.currentData(),'format':self.fmt.currentData(),'deskew':self.deskew.isChecked(),'ocr':self.ocr.isChecked(),'lang':self.lang.currentData(),'folder':self.folder.text()}
    def persist_scan(self,*_):
        if self.loaded: self.settings.set('scan_'+self.source_key,self.scan_options())
    def switch_source(self,*_):
        if self.loaded:
            self.persist_scan(); self.restore_scan(self.source.currentData()); self.settings.set('last_source',self.source_key)
    def driver_changed(self,*_):
        if self.loaded:
            self.device.clear(); self.persist_scan()
    def ocr_availability(self,*_):
        self.ocr.setEnabled(self.fmt.currentData()=='PDF' and not self.demo); self.lang.setEnabled(self.ocr.isEnabled())
    def pick_folder(self):
        path=QFileDialog.getExistingDirectory(self,'Dossier de destination',self.folder.text());
        if path: self.folder.setText(path)
    def detect(self):
        scanner=self.scanner(); driver=self.driver.currentData(); old=self.device.currentText()
        def done(items):
            self.device.clear(); self.device.addItems(items)
            if old in items: self.device.setCurrentText(old)
            elif items: self.device.setCurrentIndex(next((i for i,s in enumerate(items) if 'epson' in s.lower()),0))
            self.status.setText(f'{len(items)} scanner(s) détecté(s).')
            if not items: QMessageBox.information(self,'Aucun scanner','Vérifiez le branchement et essayez un autre pilote.')
        self.run_job(lambda:scanner.devices(driver),done,'Recherche des scanners…')
    def start_scan(self):
        opts=self.scan_options(); scanner=self.scanner()
        if not opts['device']: self.fail('Détectez ou indiquez votre scanner.'); return
        if len(self.session) and self.scan_dpi!=opts['dpi']:
            self.fail('Pour un document multipage, conservez la même résolution ou commencez un nouveau document.'); return
        self.persist_scan()
        def work():
            with TemporaryDirectory(prefix='printstudio-scan-') as td:
                path=Path(td)/'scan.pdf'; scanner.scan(path,opts); return path.read_bytes()
        def done(data):
            with TemporaryDirectory() as td:
                p=Path(td)/'scan.pdf'; p.write_bytes(data); self.session.append(p)
            self.scan_dpi=opts['dpi']; self.refresh_pages(len(self.session)-1); self.status.setText(f'{len(self.session)} page(s) disponibles. Ajoutez des pages ou enregistrez.')
        self.run_job(work,done,'Numérisation en cours…')
    def refresh_pages(self,index=0):
        self.pages.clear()
        for i in range(len(self.session)): self.pages.addItem(f'Page {i+1}')
        if len(self.session): self.pages.setCurrentRow(max(0,min(index,len(self.session)-1)))
        else: self.scan_preview.clear(); self.scan_preview.setText('Aucune page')
    def show_page(self,widget,page):
        scale=min(420/max(page.rect.width,1),500/max(page.rect.height,1)); pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False); image=pixmap_image(pix); widget.setPixmap(QPixmap.fromImage(image).scaled(360,430,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def render_scan(self,index):
        if 0<=index<len(self.session): self.show_page(self.scan_preview,self.session.doc[index])
    def move_page(self,delta):
        i=self.pages.currentRow()
        if i>=0: self.session.move(i,i+delta); self.refresh_pages(i+delta)
    def rotate_page(self):
        i=self.pages.currentRow()
        if i>=0: self.session.rotate(i); self.render_scan(i)
    def delete_page(self):
        i=self.pages.currentRow()
        if i>=0: self.session.delete(i); self.refresh_pages(i)
    def remove_blanks(self):
        indices=self.session.blank_candidates()
        if not indices: QMessageBox.information(self,'Pages blanches','Aucune page presque entièrement blanche détectée.'); return
        if QMessageBox.question(self,'Pages blanches','Supprimer les pages probablement blanches : '+', '.join(str(i+1) for i in indices)+' ?')==QMessageBox.StandardButton.Yes:
            for i in reversed(indices): self.session.delete(i)
            self.refresh_pages()
    def clear_scan(self):
        if not len(self.session) or QMessageBox.question(self,'Nouveau document','Effacer les pages de la session actuelle ?')==QMessageBox.StandardButton.Yes:
            self.session.clear(); self.scan_dpi=None; self.refresh_pages()
    def save_scan(self):
        if not len(self.session): self.fail('Numérisez au moins une page.'); return
        opts=self.scan_options(); fmt=opts['format']; name=self.name.text().strip() or datetime.now().strftime('Scan_%Y%m%d_%H%M%S')
        if name in ('.','..') or any(c in name for c in '<>:"/\\|?*') or name.endswith(('.', ' ')) or not opts['folder'].strip(): self.fail('Vérifiez le nom et le dossier de destination.'); return
        suggested=Path(opts['folder'])/(name+FORMATS[fmt]); path,_=QFileDialog.getSaveFileName(self,'Enregistrer le document',str(suggested),f'{fmt} (*{FORMATS[fmt]})')
        if not path: return
        self.folder.setText(str(Path(path).parent)); self.persist_scan(); scanner=self.scanner(); lang=opts['lang'] if fmt=='PDF' and opts['ocr'] and not self.demo else None
        # Serialize the session on the GUI thread. Worker owns a separate document.
        data=self.session.doc.tobytes(); dpi=self.scan_dpi or opts['dpi']
        def work():
            s=ScanSession(); s.doc.close(); s.doc=fitz.open(stream=data,filetype='pdf')
            try: return s.export(path,fmt,dpi,scanner,lang)
            finally: s.doc.close()
        def done(paths):
            self.settings.record('Numérisation',f'{len(self.session)} page(s) · {paths[0]}'); self.status.setText(f'{len(paths)} fichier(s) enregistré(s).'); QMessageBox.information(self,'Enregistrement terminé','\n'.join(str(p) for p in paths[:8])+ ('\n…' if len(paths)>8 else ''))
        self.run_job(work,done,'Enregistrement du document…')
    def history_page(self,l):
        heading(l,'Historique','Dernières impressions envoyées et numérisations enregistrées.'); f,c=panel(); l.addWidget(f,1); self.history=QListWidget(); c.addWidget(self.history); c.addWidget(button('Effacer l’historique',self.clear_history))
    def refresh_history(self):
        self.history.clear()
        for h in self.settings.get('history',[]): self.history.addItem(f"{h['date'].replace('T',' ')}  |  {h['kind']}\n{h['detail']}")
    def clear_history(self):
        if QMessageBox.question(self,'Historique','Effacer uniquement l’historique local ?')==QMessageBox.StandardButton.Yes: self.settings.set('history',[]); self.refresh_history()
    def settings_page(self,l):
        heading(l,'Réglages','Configuration locale de PrintStudio.'); f,c=panel(); l.addWidget(f); c.addWidget(label('Moteur de numérisation NAPS2','section')); self.console=QLineEdit(self.settings.get('console','')); self.console.setPlaceholderText('Détection automatique si vide'); h=QHBoxLayout(); h.addWidget(self.console,1); h.addWidget(button('Parcourir…',self.pick_console)); c.addLayout(h); c.addWidget(button('Enregistrer le chemin',self.save_console,True)); c.addWidget(button('Télécharger NAPS2',lambda:QDesktopServices.openUrl(QUrl('https://www.naps2.com/download')))); c.addWidget(button('Pilotes Epson ET-3956',lambda:QDesktopServices.openUrl(QUrl('https://www.epson.fr/fr_FR/support/sc/ecotank-et-3956/s/s3330')))); c.addWidget(button('Installer les langues OCR FR + EN',self.install_ocr)); c.addWidget(label(f'Préférences : {self.settings.path}','sub')); l.addStretch()
    def pick_console(self):
        p,_=QFileDialog.getOpenFileName(self,'NAPS2.Console.exe',self.console.text(),'Exécutable (*.exe)');
        if p: self.console.setText(p)
    def save_console(self): self.settings.set('console',self.console.text().strip()); self.status.setText('Chemin enregistré.')
    def install_ocr(self):
        if self.demo: self.fail('Non disponible en démonstration.'); return
        scanner=self.scanner()
        def work():
            for lang in ('fra','eng'): scanner.command(['--install','ocr-'+lang],300)
        self.run_job(work,lambda _:self.status.setText('Langues OCR installées.'),'Téléchargement des langues OCR…')
    def run_job(self,fn,done,status):
        if self.busy: return
        self.busy=True; self.centralWidget().setEnabled(False); self.progress.show(); self.status.setText(status); job=Job(fn); self.active_job=job
        def complete(value):
            self.busy=False; self.centralWidget().setEnabled(True); self.progress.hide()
            try: done(value)
            except Exception as exc: self.fail(str(exc))
            self.active_job=None
        def error(message):
            self.busy=False; self.centralWidget().setEnabled(True); self.progress.hide(); self.fail(message); self.active_job=None
        # Queued connections to QObject-bound slots in the GUI thread.
        self.job_done=complete; self.job_error=error
        job.signals.done.connect(self.on_job_done,Qt.ConnectionType.QueuedConnection); job.signals.error.connect(self.on_job_error,Qt.ConnectionType.QueuedConnection); self.pool.start(job)
    def on_job_done(self,value): self.job_done(value)
    def on_job_error(self,message): self.job_error(message)
    def fail(self,message): self.status.setText('Opération non terminée.'); QMessageBox.warning(self,'PrintStudio',message)
    def closeEvent(self,event):
        if self.busy: event.ignore(); return
        if len(self.session) and QMessageBox.question(self,'Quitter','Les pages de la session seront fermées. Quitter ?')!=QMessageBox.StandardButton.Yes: event.ignore(); return
        self.session.doc.close(); event.accept()
