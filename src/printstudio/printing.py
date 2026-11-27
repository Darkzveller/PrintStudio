import fitz
from PySide6.QtGui import QImage, QPainter
from PySide6.QtCore import QRectF, Qt
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

def printer_names(): return QPrinterInfo.availablePrinterNames()

def pixmap_image(pix):
    return QImage(pix.samples,pix.width,pix.height,pix.stride,QImage.Format.Format_RGB888).copy()

def print_documents(printer, selections):
    # Keep the native printer driver's settings; send one job for all selected pages.
    painter=QPainter()
    if not painter.begin(printer): raise RuntimeError('Impossible de démarrer le travail d’impression.')
    try:
        first=True
        for path, indices in selections:
            with fitz.open(path) as doc:
                for index in indices:
                    if not first and not printer.newPage(): raise RuntimeError('Impossible de créer la page suivante.')
                    first=False
                    page=doc[index]
                    dpi=min(600,max(150,printer.resolution()))
                    pix=page.get_pixmap(dpi=dpi,colorspace=fitz.csRGB,alpha=False)
                    image=pixmap_image(pix)
                    area=printer.pageRect(QPrinter.Unit.DevicePixel)
                    scale=min(area.width()/image.width(),area.height()/image.height())
                    w,h=image.width()*scale,image.height()*scale
                    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    painter.drawImage(QRectF((area.width()-w)/2,(area.height()-h)/2,w,h),image)
    finally:
        painter.end()
    if printer.printerState() in (QPrinter.PrinterState.Error,QPrinter.PrinterState.Aborted): raise RuntimeError('Travail d’impression interrompu.')
