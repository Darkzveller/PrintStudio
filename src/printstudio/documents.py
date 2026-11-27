from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import fitz
from PIL import Image

FORMATS = {'PDF':'.pdf','JPEG':'.jpg','PNG':'.png','TIFF':'.tiff','BMP':'.bmp'}

def parse_pages(text, count):
    if count < 1: raise ValueError('Document vide.')
    if not text.strip(): return list(range(count))
    out = []
    for token in text.split(','):
        values = token.strip().split('-')
        if len(values) not in (1,2) or not all(x.strip().isdigit() for x in values): raise ValueError('Pages : exemple 1-3,5.')
        a,b = int(values[0]), int(values[-1])
        if not 1 <= a <= b <= count: raise ValueError(f'Pages autorisées : 1 à {count}.')
        out.extend(range(a-1,b))
    return list(dict.fromkeys(out))

class ScanSession:
    def __init__(self): self.doc = fitz.open()
    def __len__(self): return len(self.doc)
    def append(self, path):
        with fitz.open(str(path)) as src:
            if not len(src): raise ValueError('Scan vide.')
            self.doc.insert_pdf(src)
    def clear(self):
        self.doc.close(); self.doc = fitz.open()
    def delete(self, index): self.doc.delete_page(index)
    def move(self, index, target):
        if 0 <= target < len(self):
            order = list(range(len(self))); order.insert(target,order.pop(index)); self.doc.select(order)
    def rotate(self,index):
        page = self.doc[index]; page.set_rotation((page.rotation+90)%360)
    def blank_candidates(self):
        indices=[]
        for page in self.doc:
            pix=page.get_pixmap(dpi=72,colorspace=fitz.csGRAY,alpha=False)
            img=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            hist=img.histogram()
            if sum(hist[:245])/(pix.width*pix.height) < .0002: indices.append(page.number)
        return indices
    def export(self, path, fmt, dpi, scanner=None, lang=None):
        if not len(self): raise ValueError('Aucune page à enregistrer.')
        path=Path(path).with_suffix(FORMATS[fmt]); path.parent.mkdir(parents=True, exist_ok=True)
        targets = [path] if fmt in ('PDF','TIFF') or len(self)==1 else [path.with_name(f'{path.stem}_{i+1:03d}{path.suffix}') for i in range(len(self))]
        if any(p.exists() for p in targets): raise FileExistsError('Un fichier de destination existe déjà. Choisissez un autre nom.')
        with TemporaryDirectory(prefix='printstudio-export-',dir=path.parent) as temp:
            temp=Path(temp); files=[temp/p.name for p in targets]
            if fmt=='PDF':
                if lang:
                    raw=temp/'_ocr_source'/'input.pdf'; raw.parent.mkdir(); self.doc.save(str(raw),garbage=4,deflate=True); scanner.ocr(raw,files[0],lang)
                else: self.doc.save(str(files[0]),garbage=4,deflate=True)
            else:
                def image(page):
                    p=page.get_pixmap(dpi=dpi,colorspace=fitz.csRGB,alpha=False)
                    return Image.frombytes('RGB',(p.width,p.height),p.samples)
                if fmt=='TIFF':
                    images=[image(p) for p in self.doc]
                    images[0].save(files[0],save_all=True,append_images=images[1:],compression='tiff_lzw',dpi=(dpi,dpi))
                    for im in images: im.close()
                else:
                    for page, target in zip(self.doc,files):
                        with image(page) as im:
                            extra={'quality':95,'subsampling':0} if fmt=='JPEG' else {}
                            im.save(target,format=fmt,dpi=(dpi,dpi),**extra)
            if any(p.exists() for p in targets): raise FileExistsError('Un fichier de destination est apparu.')
            for source,target in zip(files,targets):
                # Exclusive creation prevents silently overwriting another file.
                with target.open('xb') as dst, source.open('rb') as src: shutil.copyfileobj(src,dst)
        return targets
