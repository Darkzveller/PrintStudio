from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import fitz
from PIL import Image, ImageEnhance, ImageOps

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
    def append_any(self,path):
        path=Path(path)
        if path.suffix.lower()=='.pdf': return self.append(path)
        from PIL import ImageSequence
        from io import BytesIO
        with Image.open(path) as im:
            dpi=im.info.get('dpi',(300,300)); dx,dy=(max(1,float(x)) for x in dpi)
            for frame in ImageSequence.Iterator(im):
                rgb=ImageOps.exif_transpose(frame).convert('RGB'); buf=BytesIO(); rgb.save(buf,format='PNG')
                page=self.doc.new_page(width=rgb.width*72/dx,height=rgb.height*72/dy); page.insert_image(page.rect,stream=buf.getvalue())
    def reorder(self,mode):
        n=len(self); order=list(range(n))
        if not n: return
        if mode=='reverse': order.reverse()
        elif mode in ('interleave','altinterleave'):
            if n%2: raise ValueError('L’entrelacement requiert deux lots de même taille (nombre pair de pages).')
            half=n//2; back=order[half:]
            if mode=='altinterleave': back.reverse()
            order=[i for pair in zip(order[:half],back) for i in pair]
        elif mode in ('deinterleave','altdeinterleave'):
            back=order[1::2]
            if mode=='altdeinterleave': back.reverse()
            order=order[::2]+back
        else: raise ValueError('Ordre inconnu.')
        self.doc.select(order)
    def adjust(self,index,dpi,brightness=100,contrast=100,saturation=100,sharpness=100,crop=0,angle=0):
        from io import BytesIO
        page=self.doc[index]; pix=page.get_pixmap(dpi=dpi,colorspace=fitz.csRGB,alpha=False)
        im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        for cls,value in ((ImageEnhance.Brightness,brightness),(ImageEnhance.Contrast,contrast),(ImageEnhance.Color,saturation),(ImageEnhance.Sharpness,sharpness)):
            if value!=100: im=cls(im).enhance(value/100)
        if angle: im=im.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=False,fillcolor='white')
        if crop:
            x=int(im.width*crop/100); y=int(im.height*crop/100); im=im.crop((x,y,im.width-x,im.height-y))
        width,height=im.width*72/dpi,im.height*72/dpi; buf=BytesIO(); im.save(buf,format='PNG')
        # Insert before original, remove original only after successful insertion.
        new=self.doc.new_page(pno=index,width=width,height=height)
        try: new.insert_image(new.rect,stream=buf.getvalue())
        except Exception: self.doc.delete_page(index); raise
        self.doc.delete_page(index+1)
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
    def export(self, path, fmt, dpi, scanner=None, lang=None, jpeg_quality=95, tiff_comp="tiff_lzw", split=False, title="", author="", subject="", keywords="", standard="default", password=""):
        if not len(self): raise ValueError('Aucune page à enregistrer.')
        if standard!='default' and password: raise ValueError('Le standard PDF/A interdit le chiffrement.')
        if standard!='default' and (fmt!='PDF' or scanner is None): raise ValueError('PDF/A nécessite NAPS2 et le format PDF.')
        path=Path(path).with_suffix(FORMATS[fmt]); path.parent.mkdir(parents=True, exist_ok=True)
        targets = [path] if (fmt in ('PDF','TIFF') and not split) or len(self)==1 else [path.with_name(f'{path.stem}_{i+1:03d}{path.suffix}') for i in range(len(self))]
        if any(p.exists() for p in targets): raise FileExistsError('Un fichier de destination existe déjà. Choisissez un autre nom.')
        with TemporaryDirectory(prefix='printstudio-export-',dir=path.parent) as temp:
            temp=Path(temp); files=[temp/p.name for p in targets]
            if fmt=='PDF':
                for i,target in enumerate(files):
                    with fitz.open() as part:
                        if len(files)>1: part.insert_pdf(self.doc,from_page=i,to_page=i)
                        else: part.insert_pdf(self.doc)
                        part.set_metadata({'title':title,'author':author,'subject':subject,'keywords':keywords})
                        if standard!='default':
                            raw=temp/f'_raw_{i}.pdf'; part.save(str(raw),garbage=4,deflate=True); scanner.convert_pdf(raw,target,lang,standard)
                        elif lang:
                            raw=temp/f'_ocr_{i}.pdf'; part.save(str(raw),garbage=4,deflate=True); scanner.ocr(raw,target,lang)
                            if title or author or subject or keywords:
                                with fitz.open(target) as processed:
                                    meta=processed.metadata; meta.update(title=title,author=author,subject=subject,keywords=keywords); processed.set_metadata(meta); processed.saveIncr()
                        else: part.save(str(target),garbage=4,deflate=True)
                    if password:
                        encrypted=temp/f'_encrypted_{i}.pdf'
                        with fitz.open(target) as source:
                            source.save(str(encrypted),encryption=fitz.PDF_ENCRYPT_AES_256,user_pw=password,owner_pw=__import__('secrets').token_urlsafe(24),permissions=fitz.PDF_PERM_PRINT|fitz.PDF_PERM_COPY|fitz.PDF_PERM_ACCESSIBILITY)
                        encrypted.replace(target)
            else:
                def image(page):
                    p=page.get_pixmap(dpi=dpi,colorspace=fitz.csRGB,alpha=False)
                    return Image.frombytes('RGB',(p.width,p.height),p.samples)
                if fmt=='TIFF' and len(files)==1:
                    images=[image(p) for p in self.doc]
                    if tiff_comp=='group4': images=[im.convert('1') for im in images]
                    images[0].save(files[0],save_all=True,append_images=images[1:],compression=tiff_comp,dpi=(dpi,dpi))
                    for im in images: im.close()
                else:
                    for page, target in zip(self.doc,files):
                        with image(page) as im:
                            extra={'quality':jpeg_quality,'subsampling':0} if fmt=='JPEG' else {'compression':tiff_comp} if fmt=='TIFF' else {}
                            if fmt=='TIFF' and tiff_comp=='group4': im.convert('1').save(target,format=fmt,dpi=(dpi,dpi),**extra)
                            else: im.save(target,format=fmt,dpi=(dpi,dpi),**extra)
            if any(p.exists() for p in targets): raise FileExistsError('Un fichier de destination est apparu.')
            for source,target in zip(files,targets):
                # Exclusive creation prevents silently overwriting another file.
                with target.open('xb') as dst, source.open('rb') as src: shutil.copyfileobj(src,dst)
        return targets
