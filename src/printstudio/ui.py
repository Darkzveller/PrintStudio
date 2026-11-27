from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
import os
import subprocess
import fitz
from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QThreadPool, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices, QIcon, QPageLayout
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo, QPrintDialog, QAbstractPrintDialog
from PySide6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,
    QLabel,QPushButton,QComboBox,QSpinBox,QCheckBox,QLineEdit,QListWidget,QFileDialog,QMessageBox,
    QStackedWidget,QFrame,QScrollArea,QApplication,QListWidgetItem,QProgressBar,QGroupBox,QDialog,QDialogButtonBox)
from .settings import Settings
from .scanner import Scanner
from .documents import ScanSession, FORMATS, parse_pages
from .printing import printer_names, pixmap_image, configure, print_document
from .layout import compose, PAPERS, GRIDS
from .visuals import VisualChoice, DUPLEX, SOURCE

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
QToolButton { background:#f8faff; border:1px solid #cbd9e9; border-radius:8px; padding:5px; }
QToolButton:hover { background:#edf4ff; }
QToolButton:checked { background:#e3efff; border:2px solid #2563d8; }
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
        sl.addStretch(); sl.addWidget(label('MODE DÉMO' if demo else 'Fonctionnement local')); sl.addWidget(label('Version 0.3.0')); outer.addWidget(side)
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
        heading(l,'Imprimer','Importez vos PDF, configurez la mise en page et vérifiez le résultat avant impression.')
        self.print_loaded=False; self.print_key=''; self.print_controls={}
        self.drop=DropLabel(); self.drop.files.connect(self.add_files); l.addWidget(self.drop)
        row=QHBoxLayout(); row.addWidget(button('Parcourir…',self.browse_pdfs)); row.addWidget(button('Retirer',self.remove_file)); row.addStretch(); l.addLayout(row)
        body=QHBoxLayout(); l.addLayout(body,1)
        f,c=panel(); body.addWidget(f,1); self.pdfs=QListWidget(); self.pdfs.setMaximumHeight(100); self.pdfs.currentRowChanged.connect(self.select_pdf); c.addWidget(label('Documents','section')); c.addWidget(self.pdfs)
        self.page_range=QLineEdit(); self.page_range.setPlaceholderText('Vide = toutes ; exemple : 1-3,5'); self.page_range.textEdited.connect(self.store_range); c.addWidget(label('Pages du document sélectionné')); c.addWidget(self.page_range)
        self.printer=QComboBox(); c.addWidget(label('Destination')); c.addWidget(self.printer); c.addWidget(button('Actualiser les imprimantes',self.refresh_printers)); self.printer.currentIndexChanged.connect(self.restore_print)
        form=QFormLayout(); c.addLayout(form)
        def add(key,title,widget):
            self.print_controls[key]=widget; form.addRow(title,widget)
            sig=widget.valueChanged if isinstance(widget,QSpinBox) else widget.toggled if isinstance(widget,QCheckBox) else widget.currentIndexChanged
            sig.connect(self.print_changed)
        def spin(lo,hi,value,suffix=''):
            w=QSpinBox(); w.setRange(lo,hi); w.setValue(value); w.setSuffix(suffix); return w
        add('color','Couleur',VisualChoice('color',[('Couleur','color','Imprimer les couleurs du document.'),('Gris','gray','Imprimer sans couleurs, avec des nuances de gris.')],2))
        add('duplex','Faces',VisualChoice('duplex',DUPLEX))
        add('copies','Copies',spin(1,999,1)); add('collate','Assembler les copies',QCheckBox())
        add('landscape','Orientation',VisualChoice('orientation',[('Portrait',False,'Feuille verticale.'),('Paysage',True,'Feuille horizontale.')],2))
        advanced=QGroupBox('Mise en page et qualité'); advanced_form=QFormLayout(advanced); toggle=button('Plus de paramètres ▾',lambda:advanced.setVisible(not advanced.isVisible())); c.addWidget(toggle); c.addWidget(advanced); advanced.hide(); form=advanced_form
        add('paper','Papier',combo([(x,x) for x in PAPERS]))
        add('parity','Pages',combo([('Toutes','all'),('Impaires','odd'),('Paires','even')]))
        add('nup','Pages par face',VisualChoice('nup',[(str(x),x,f'{x} page(s) du document sur une seule face de papier.') for x in GRIDS]))
        add('page_order','Ordre sur la feuille',combo([('Ligne par ligne','horizontal'),('Colonne par colonne','vertical')]))
        add('margin','Marges',spin(0,50,5,' mm'))
        add('scale_mode','Échelle',combo([('Ajuster à la zone','fit'),('Personnalisée','custom')]))
        add('scale','Échelle personnalisée',spin(10,200,100,' %'))
        add('resolution','Qualité / DPI',combo([('Défaut du pilote',0)]+[(str(x)+' DPI',x) for x in (150,300,600,1200)]))
        add('reverse','Ordre inversé',QCheckBox()); add('border','Cadre des pages',QCheckBox()); add('headers','En-tête / pagination',QCheckBox())
        self.native=QCheckBox('Afficher le dialogue Windows avant impression (bac, papier, sans bordure…)'); self.native.toggled.connect(self.print_changed); c.addWidget(self.native)
        c.addWidget(button('Imprimer',self.do_print,True)); c.addWidget(button('Enregistrer la mise en page en PDF',self.export_print))
        f,c=panel(); body.addWidget(f,1); c.addWidget(label('Aperçu de la feuille','section')); self.print_preview=label('Aucun PDF','preview'); self.print_preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.print_preview.setMinimumSize(250,340); c.addWidget(self.print_preview,1)
        self.print_page_no=QSpinBox(); self.print_page_no.setMinimum(1); self.print_page_no.valueChanged.connect(self.render_pdf); c.addWidget(self.print_page_no); self.print_summary=label('','sub'); c.addWidget(self.print_summary)
        self.print_loaded=True
    def print_options(self):
        return {k:(w.value() if isinstance(w,QSpinBox) else w.isChecked() if isinstance(w,QCheckBox) else w.currentData()) for k,w in self.print_controls.items()}
    def restore_print(self,*_):
        if not self.print_loaded: return
        self.print_loaded=False; self.print_key=self.printer.currentText(); opts=self.settings.get('print_v2',{}).get(self.print_key,{})
        defaults={'copies':1,'margin':5,'scale':100,'collate':True,'color':'color','duplex':'simplex','paper':'A4','landscape':False,'parity':'all','nup':1,'scale_mode':'fit','resolution':0,'reverse':False,'border':False,'headers':False,'page_order':'horizontal'}
        for k,w in self.print_controls.items():
            v=opts.get(k,defaults[k])
            if isinstance(w,QSpinBox): w.setValue(v)
            elif isinstance(w,QCheckBox): w.setChecked(v)
            else: choose(w,v)
        self.native.setChecked(opts.get('native',False)); self.print_loaded=True; self.print_changed()
    def print_changed(self,*_):
        if not self.print_loaded: return
        opts=self.print_options(); self.print_controls['scale'].setEnabled(opts['scale_mode']=='custom'); self.print_controls['duplex'].set_landscape(opts['landscape']); self.print_controls['nup'].set_landscape(opts['landscape'])
        all_opts=self.settings.get('print_v2',{}); all_opts[self.printer.currentText()]={**opts,'native':self.native.isChecked()}; self.settings.set('print_v2',all_opts); self.settings.set('printer',self.printer.currentText()); self.render_pdf()
    def selections(self):
        selections=[]
        for path in self.files:
            with fitz.open(path) as d: selections.append((path,parse_pages(self.ranges.get(path,''),len(d))))
        return selections
    def export_print(self):
        try:
            path,_=QFileDialog.getSaveFileName(self,'Enregistrer la mise en page',str(Path.home()/'Document.pdf'),'PDF (*.pdf)')
            if not path: return
            path=Path(path).with_suffix('.pdf')
            if any(path.resolve()==Path(f).resolve() for f in self.files): raise ValueError('Choisissez un autre fichier que le document original.')
            if path.exists() and QMessageBox.question(self,'Remplacer le fichier',f'Remplacer {path.name} ?')!=QMessageBox.StandardButton.Yes: return
            opts=self.print_options()
            with compose(self.selections(),opts) as doc:
                if opts['color']=='gray':
                    with fitz.open() as gray:
                        for page in doc:
                            pix=page.get_pixmap(dpi=300,colorspace=fitz.csGRAY); gray.new_page(width=page.rect.width,height=page.rect.height).insert_image(page.rect,pixmap=pix)
                        gray.save(str(path),deflate=True)
                else: doc.save(str(path),garbage=4,deflate=True)
            self.status.setText('PDF de mise en page enregistré (une copie numérique).')
        except Exception as exc: self.fail(str(exc))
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
        self.render_pdf()
    def remove_file(self):
        i=self.pdfs.currentRow()
        if i>=0: self.ranges.pop(self.files.pop(i),None); self.pdfs.takeItem(i); self.render_pdf()
    def select_pdf(self,index):
        if not 0<=index<len(self.files): self.page_range.clear(); self.render_pdf(); return
        self.page_range.setText(self.ranges.get(self.files[index],'')); self.render_pdf()
    def store_range(self,text):
        i=self.pdfs.currentRow()
        if 0<=i<len(self.files): self.ranges[self.files[i]]=text; self.render_pdf()
    def render_pdf(self,*_):
        if not hasattr(self,'print_preview'): return
        if not self.files:
            self.print_preview.clear(); self.print_preview.setText('Aucun PDF'); self.print_summary.clear(); return
        try:
            opts=self.print_options()
            with compose(self.selections(),opts) as doc:
                self.print_page_no.blockSignals(True); self.print_page_no.setMaximum(len(doc)); self.print_page_no.blockSignals(False)
                page=doc[self.print_page_no.value()-1]; scale=min(420/page.rect.width,500/page.rect.height)
                pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY if opts['color']=='gray' else fitz.csRGB)
                self.print_preview.setPixmap(QPixmap.fromImage(pixmap_image(pix)).scaled(360,430,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                faces=len(doc); sheets=(faces+1)//2 if opts['duplex']!='simplex' else faces
                self.print_summary.setText(f'{faces} face(s) / {sheets} feuille(s) par copie · {sheets*opts["copies"]} feuille(s) au total · {opts["copies"]} copie(s) · marges physiques selon le pilote')
        except Exception as exc: self.print_preview.clear(); self.print_preview.setText('Aperçu indisponible'); self.print_summary.setText(str(exc))
    def refresh_printers(self):
        last=self.settings.get('printer',self.printer.currentText()); self.printer.blockSignals(True); self.printer.clear(); self.printer.addItems(['Imprimante virtuelle'] if self.demo else printer_names())
        i=self.printer.findText(last)
        if i<0 and not self.demo: i=self.printer.findText(QPrinterInfo.defaultPrinterName())
        if i>=0: self.printer.setCurrentIndex(i)
        self.printer.blockSignals(False); self.restore_print()
    def do_print(self):
        try:
            if not self.files: raise ValueError('Ajoutez au moins un PDF.')
            if not self.printer.currentText(): raise ValueError('Aucune imprimante Windows détectée.')
            selections=self.selections(); opts=self.print_options(); self.print_changed()
            if self.demo:
                with compose(selections,opts) as doc: QMessageBox.information(self,'Démo',f'{len(doc)} face(s) prêtes. Aucun travail envoyé.')
                return
            p=QPrinter(QPrinter.PrinterMode.HighResolution); p.setPrinterName(self.printer.currentText()); p.setDocName('PrintStudio – '+Path(self.files[0]).name); configure(p,opts)
            if self.native.isChecked():
                dlg=QPrintDialog(p,self); dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintPageRange,False); dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintSelection,False); dlg.setOption(QAbstractPrintDialog.PrintDialogOption.PrintToFile,False)
                if not dlg.exec(): return
            else:
                info=QPrinterInfo.printerInfo(p.printerName())
                requested_duplex={'long':QPrinter.DuplexMode.DuplexLongSide,'short':QPrinter.DuplexMode.DuplexShortSide}.get(opts['duplex']); modes=info.supportedDuplexModes()
                if requested_duplex is not None and (p.duplex()!=requested_duplex or (modes and requested_duplex not in modes and QPrinter.DuplexMode.DuplexAuto not in modes)): raise ValueError('Recto verso non annoncé par le pilote. Vérifiez les propriétés avancées.')
                if opts['color']=='color' and info.supportedColorModes() and QPrinter.ColorMode.Color not in info.supportedColorModes(): raise ValueError('Couleur non annoncée par le pilote.')
            rect=p.pageLayout().fullRect(QPageLayout.Unit.Point); gray=p.colorMode()==QPrinter.ColorMode.GrayScale
            with compose(selections,opts,(rect.width(),rect.height())) as doc:
                if QMessageBox.question(self,'Confirmer l’impression',f'{len(doc)} face(s) par copie · {p.copyCount()} copie(s) · {p.printerName()}\nEnvoyer le travail ?')!=QMessageBox.StandardButton.Yes: return
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try: print_document(p,doc,gray)
                finally: QApplication.restoreOverrideCursor()
                self.settings.record('Impression envoyée',f'{p.printerName()} · {len(doc)} face(s)'); self.status.setText('Travail transmis à Windows. Vérifiez la file d’impression.')
        except Exception as exc: self.fail(str(exc))
    def scan_page(self,l):
        heading(l,'Numériser','Choisissez votre source, ajoutez des pages et enregistrez le document final.')
        row=QHBoxLayout(); l.addLayout(row,1)
        f,c=panel(); row.addWidget(f,1); form=QFormLayout(); c.addWidget(label('Configuration','section')); c.addLayout(form)
        self.source=VisualChoice('source',SOURCE,3); form.addRow('Source',self.source)
        self.driver=combo([('TWAIN (Epson Scan 2)','twain'),('WIA (Windows)','wia'),('eSCL (réseau)','escl')]); form.addRow('Pilote',self.driver)
        self.device=QComboBox(); self.device.setEditable(True); form.addRow('Scanner',self.device); c.addWidget(button('Détecter les scanners',self.detect))
        self.dpi=QSpinBox(); self.dpi.setRange(50,2400); self.dpi.setSingleStep(50); self.dpi.setSuffix(' DPI'); form.addRow('Résolution',self.dpi)
        self.color=combo([('Couleur','color'),('Gris','gray'),('Noir et blanc','bw')]); form.addRow('Couleur',self.color)
        self.paper=combo([(x,x.lower()) for x in ('A4','A5','A6','Letter','Legal')]); self.paper.setEditable(True); form.addRow('Papier (ou 210x297mm)',self.paper)
        self.fmt=combo([(x,x) for x in FORMATS]); form.addRow('Sortie',self.fmt)
        self.deskew=QCheckBox('Redresser les pages inclinées'); self.deskew.setToolTip('Corrige les petites inclinaisons, sans récupérer le contenu coupé au scan.'); self.ocr=QCheckBox('OCR — PDF recherchable'); self.lang=combo([('Français','fra'),('Anglais','eng'),('Français + anglais','fra+eng'),('Allemand','deu'),('Espagnol','spa'),('Italien','ita'),('Arabe','ara'),('Chinois simplifié','chi_sim')]); c.addWidget(self.deskew); c.addWidget(self.ocr); form.addRow('Langue OCR',self.lang)
        advanced=QGroupBox('Options avancées de numérisation et export'); af=QFormLayout(advanced); c.addWidget(advanced)
        self.profile=QLineEdit(); self.profile.setPlaceholderText('Facultatif : nom exact du profil NAPS2'); self.profile.setToolTip('Options non exposées en ligne de commande : recadrage automatique, correction du bruit, alignement et compatibilité.'); af.addRow('Profil NAPS2',self.profile)
        af.addRow(button('Configurer les profils / options du pilote',self.open_naps2))
        self.scan_rotate=combo([(str(x)+'°',x) for x in (0,90,180,270)]); af.addRow('Rotation à l’acquisition',self.scan_rotate)
        self.auto_blank=QCheckBox('Suggérer les pages blanches après scan'); af.addRow(self.auto_blank)
        self.jpeg_quality=QSpinBox(); self.jpeg_quality.setRange(1,100); af.addRow('Qualité JPEG',self.jpeg_quality)
        self.tiff_comp=combo([('LZW sans perte','tiff_lzw'),('Sans compression','raw'),('CCITT G4 noir et blanc','group4')]); af.addRow('Compression TIFF',self.tiff_comp)
        self.split=QCheckBox('Un fichier par page (PDF/TIFF)'); af.addRow(self.split)
        self.pdf_title=QLineEdit(); self.pdf_author=QLineEdit(); af.addRow('Titre PDF',self.pdf_title); af.addRow('Auteur PDF',self.pdf_author)
        self.pdf_subject=QLineEdit(); self.pdf_keywords=QLineEdit(); af.addRow('Sujet PDF',self.pdf_subject); af.addRow('Mots-clés PDF',self.pdf_keywords)
        self.pdf_standard=combo([('PDF standard','default'),('PDF/A-1b','A1-b'),('PDF/A-2b','A2-b'),('PDF/A-3b','A3-b'),('PDF/A-3u','A3-u')]); af.addRow('Archivage PDF',self.pdf_standard)
        self.pdf_password=QLineEdit(); self.pdf_password.setEchoMode(QLineEdit.EchoMode.Password); self.pdf_password.setPlaceholderText('Facultatif, jamais mémorisé'); af.addRow('Mot de passe PDF',self.pdf_password)
        self.pdf_standard.setToolTip('PDF/A : format pour archivage de longue durée. Nécessite NAPS2, incompatible avec un mot de passe.')
        self.folder=QLineEdit(); self.folder.setPlaceholderText('Dossier de destination'); h=QHBoxLayout(); h.addWidget(self.folder,1); h.addWidget(button('…',self.pick_folder)); c.addWidget(label('Destination')); c.addLayout(h)
        self.name=QLineEdit(); self.name.setPlaceholderText('Nom du fichier (facultatif)'); c.addWidget(self.name); c.addWidget(button('Numériser / ajouter des pages',self.start_scan,True)); c.addWidget(label('Résolution et formats papier : valeurs proposées, à valider par le pilote.','sub'))
        f,c=panel(); row.addWidget(f,1); c.addWidget(label('Pages numérisées','section')); self.pages=QListWidget(); self.pages.setMaximumHeight(115); self.pages.currentRowChanged.connect(self.render_scan); c.addWidget(self.pages)
        self.scan_preview=label('Aucune page','preview'); self.scan_preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.scan_preview.setMinimumSize(230,280); c.addWidget(self.scan_preview,1)
        h=QHBoxLayout();
        for text,fn in [('←',lambda:self.move_page(-1)),('→',lambda:self.move_page(1)),('Tourner',self.rotate_page),('Supprimer',self.delete_page)]: h.addWidget(button(text,fn))
        c.addLayout(h); c.addWidget(button('Détecter les pages blanches',self.remove_blanks)); c.addWidget(button('Importer PDF / images',self.import_scan)); c.addWidget(button('Retoucher la page sélectionnée…',self.adjust_scan)); self.order_mode=combo([('Inverser','reverse'),('Entrelacer rectos / versos','interleave'),('Entrelacer versos inversés','altinterleave'),('Désentrelacer','deinterleave'),('Désentrelacer avec inversion','altdeinterleave')]); h=QHBoxLayout(); h.addWidget(self.order_mode,1); h.addWidget(button('Appliquer',self.reorder_scan)); c.addLayout(h); h=QHBoxLayout(); h.addWidget(button('Nouveau',self.clear_scan)); h.addWidget(button('Enregistrer',self.save_scan,True)); c.addLayout(h)
        self.source.currentIndexChanged.connect(self.switch_source); self.fmt.currentIndexChanged.connect(self.ocr_availability)
        self.driver.currentIndexChanged.connect(self.driver_changed)
        for widget in (self.dpi,self.color,self.paper,self.fmt,self.deskew,self.ocr,self.lang,self.folder,self.device,self.profile,self.scan_rotate,self.auto_blank,self.jpeg_quality,self.tiff_comp,self.split,self.pdf_title,self.pdf_author,self.pdf_subject,self.pdf_keywords,self.pdf_standard):
            signal=widget.valueChanged if isinstance(widget,QSpinBox) else widget.toggled if isinstance(widget,QCheckBox) else widget.textChanged if isinstance(widget,QLineEdit) else widget.currentTextChanged
            signal.connect(self.persist_scan)
    def scanner(self): return Scanner(self.settings.get('console',''),self.demo)
    def restore_scan(self,key):
        previous=self.loaded; self.loaded=False; self.source_key=key; opts=self.settings.get('scan_'+key,{})
        choose(self.driver,opts.get('driver','twain')); self.device.clear(); self.device.setEditText(opts.get('device','Scanner de démonstration (virtuel)' if self.demo else '')); self.dpi.setValue(opts.get('dpi',300)); choose(self.color,opts.get('color','color')); choose(self.paper,opts.get('paper','a4')); self.paper.setEditText(self.paper.itemText(self.paper.findData(opts.get('paper','a4'))) if self.paper.findData(opts.get('paper','a4'))>=0 else opts.get('paper','a4'));  choose(self.fmt,opts.get('format','PDF')); self.deskew.setChecked(opts.get('deskew',key!='glass')); self.ocr.setChecked(opts.get('ocr',False)); choose(self.lang,opts.get('lang','fra')); self.folder.setText(opts.get('folder',str(Path.home()/'Documents'/'Scans'))); self.profile.setText(opts.get('profile','')); choose(self.scan_rotate,opts.get('rotate',0)); self.auto_blank.setChecked(opts.get('auto_blank',False)); self.jpeg_quality.setValue(opts.get('jpeg_quality',95)); choose(self.tiff_comp,opts.get('tiff_comp','tiff_lzw')); self.split.setChecked(opts.get('split',False)); self.pdf_title.setText(opts.get('title','')); self.pdf_author.setText(opts.get('author','')); self.pdf_subject.setText(opts.get('subject','')); self.pdf_keywords.setText(opts.get('keywords','')); choose(self.pdf_standard,opts.get('standard','default')); self.pdf_password.clear(); self.loaded=previous; self.ocr_availability()
    def scan_options(self):
        return {'source':self.source_key,'driver':self.driver.currentData(),'device':self.device.currentText().strip(),'dpi':self.dpi.value(),'color':self.color.currentData(),'paper':self.paper.currentText().strip().lower(),'format':self.fmt.currentData(),'deskew':self.deskew.isChecked(),'ocr':self.ocr.isChecked(),'lang':self.lang.currentData(),'folder':self.folder.text(),'profile':self.profile.text().strip(),'rotate':self.scan_rotate.currentData(),'auto_blank':self.auto_blank.isChecked(),'jpeg_quality':self.jpeg_quality.value(),'tiff_comp':self.tiff_comp.currentData(),'split':self.split.isChecked(),'title':self.pdf_title.text(),'author':self.pdf_author.text(),'subject':self.pdf_subject.text(),'keywords':self.pdf_keywords.text(),'standard':self.pdf_standard.currentData()}
    def persist_scan(self,*_):
        if self.loaded: self.settings.set('scan_'+self.source_key,self.scan_options())
    def switch_source(self,*_):
        if self.loaded:
            self.persist_scan(); self.restore_scan(self.source.currentData()); self.settings.set('last_source',self.source_key)
    def driver_changed(self,*_):
        if self.loaded:
            self.device.clear(); self.persist_scan()
    def ocr_availability(self,*_):
        pdf=self.fmt.currentData()=='PDF'; self.ocr.setEnabled(pdf and not self.demo); self.lang.setEnabled(self.ocr.isEnabled()); self.pdf_standard.setEnabled(pdf and not self.demo); self.pdf_password.setEnabled(pdf)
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
            if opts['auto_blank']: self.remove_blanks()
        self.run_job(work,done,'Numérisation en cours…')
    def open_naps2(self):
        if self.demo: self.fail('Les profils réels nécessitent NAPS2 hors démonstration.'); return
        scanner=self.scanner()
        if not scanner.console: self.fail('Installez NAPS2 ou configurez son chemin.'); return
        exe=Path(scanner.console).with_name('NAPS2.exe')
        if not exe.is_file(): self.fail('NAPS2.exe introuvable.'); return
        try: subprocess.Popen([str(exe)])
        except OSError as exc: self.fail(str(exc))
    def import_scan(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Ajouter des documents',self.folder.text(),'Documents (*.pdf *.jpg *.jpeg *.png *.tif *.tiff *.bmp)')
        try:
            for path in paths: self.session.append_any(path)
            if paths: self.scan_dpi=self.scan_dpi or self.dpi.value(); self.refresh_pages(len(self.session)-1)
        except Exception as exc: self.refresh_pages(); self.fail(str(exc))
    def reorder_scan(self):
        try: self.session.reorder(self.order_mode.currentData()); self.refresh_pages()
        except Exception as exc: self.fail(str(exc))
    def adjust_scan(self):
        i=self.pages.currentRow()
        if i<0: return
        dlg=QDialog(self); dlg.setWindowTitle('Retoucher la page'); form=QFormLayout(dlg); fields={}
        for key,title,lo,hi,value in [('brightness','Luminosité (%)',0,200,100),('contrast','Contraste (%)',0,200,100),('saturation','Saturation (%)',0,200,100),('sharpness','Netteté (%)',0,300,100),('crop','Recadrer chaque bord (%)',0,40,0),('angle','Rotation fine (°)',-45,45,0)]:
            w=QSpinBox(); w.setRange(lo,hi); w.setValue(value); fields[key]=w; form.addRow(title,w)
        form.addRow(label('La retouche rasterise la page et remplace son contenu. Conservez une copie si nécessaire.','sub'))
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); form.addRow(buttons)
        if dlg.exec():
            try: self.session.adjust(i,self.scan_dpi or self.dpi.value(),**{k:w.value() for k,w in fields.items()}); self.render_scan(i)
            except Exception as exc: self.fail(str(exc))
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
        opts=self.scan_options(); fmt=opts['format']; password=self.pdf_password.text() if fmt=='PDF' else ''; standard=opts['standard'] if fmt=='PDF' and not self.demo else 'default'
        if password and standard!='default': self.fail('Le PDF/A ne peut pas être protégé par mot de passe.'); return
        name=self.name.text().strip() or datetime.now().strftime('Scan_%Y%m%d_%H%M%S')
        if name in ('.','..') or any(c in name for c in '<>:"/\\|?*') or name.endswith(('.', ' ')) or not opts['folder'].strip(): self.fail('Vérifiez le nom et le dossier de destination.'); return
        suggested=Path(opts['folder'])/(name+FORMATS[fmt]); path,_=QFileDialog.getSaveFileName(self,'Enregistrer le document',str(suggested),f'{fmt} (*{FORMATS[fmt]})')
        if not path: return
        self.folder.setText(str(Path(path).parent)); self.persist_scan(); scanner=self.scanner(); lang=opts['lang'] if fmt=='PDF' and opts['ocr'] and not self.demo else None
        # Serialize the session on the GUI thread. Worker owns a separate document.
        data=self.session.doc.tobytes(); dpi=self.scan_dpi or opts['dpi']
        def work():
            s=ScanSession(); s.doc.close(); s.doc=fitz.open(stream=data,filetype='pdf')
            try: return s.export(path,fmt,dpi,scanner,lang,opts['jpeg_quality'],opts['tiff_comp'],opts['split'],opts['title'],opts['author'],opts['subject'],opts['keywords'],standard,password)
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
