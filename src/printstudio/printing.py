import fitz
from PySide6.QtGui import QImage,QPainter,QPageLayout,QPageSize
from PySide6.QtCore import QRectF,Qt
from PySide6.QtPrintSupport import QPrinter,QPrinterInfo

def printer_names(): return QPrinterInfo.availablePrinterNames()

def pixmap_image(pix):
    fmt=QImage.Format.Format_Grayscale8 if pix.n==1 else QImage.Format.Format_RGB888
    return QImage(pix.samples,pix.width,pix.height,pix.stride,fmt).copy()

def configure(printer, opts):
    printer.setPageSize(QPageSize(QPageSize.PageSizeId[opts['paper']]))
    printer.setPageOrientation(QPageLayout.Orientation.Landscape if opts['landscape'] else QPageLayout.Orientation.Portrait)
    printer.setColorMode(QPrinter.ColorMode.Color if opts['color']=='color' else QPrinter.ColorMode.GrayScale)
    printer.setDuplex({'simplex':QPrinter.DuplexMode.DuplexNone,'long':QPrinter.DuplexMode.DuplexLongSide,'short':QPrinter.DuplexMode.DuplexShortSide}[opts['duplex']])
    if opts['resolution']: printer.setResolution(opts['resolution'])
    printer.setCopyCount(opts['copies']); printer.setCollateCopies(opts['collate'])

def print_document(printer, doc, grayscale=False):
    # Layout is already imposed. Map whole sheet to physical paper; native driver clips unprintable edges.
    printer.setFullPage(True)
    copies=max(1,printer.copyCount()); collate=printer.collateCopies(); hardware=printer.supportsMultipleCopies()
    duplex=printer.duplex()!=QPrinter.DuplexMode.DuplexNone
    if copies>1 and duplex and not collate:
        raise ValueError('Pour plusieurs copies recto verso, activez Assemblage.')
    if not hardware: printer.setCopyCount(1)
    if hardware: order=list(range(len(doc)))
    elif collate:
        one=list(range(len(doc)))+([None] if duplex and len(doc)%2 and copies>1 else [])
        order=one*copies
        if order and order[-1] is None: order.pop()
    else: order=[i for i in range(len(doc)) for _ in range(copies)]
    painter=QPainter()
    if not painter.begin(printer): raise RuntimeError('Impossible de démarrer le travail d’impression.')
    try:
        for j,index in enumerate(order):
            if j and not printer.newPage(): raise RuntimeError('Impossible de créer la page suivante.')
            if index is None: continue
            dpi=min(600,max(150,printer.resolution())); pix=doc[index].get_pixmap(dpi=dpi,colorspace=fitz.csGRAY if grayscale else fitz.csRGB,alpha=False)
            area=printer.paperRect(QPrinter.Unit.DevicePixel)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(QRectF(0,0,area.width(),area.height()),pixmap_image(pix))
    finally: painter.end()
    if printer.printerState() in (QPrinter.PrinterState.Error,QPrinter.PrinterState.Aborted): raise RuntimeError('Travail d’impression interrompu.')
