"""Independent PDF imposition engine: points, not printer pixels."""
import math
import fitz

PAPERS={'A4':(595.276,841.890),'A5':(419.528,595.276),'A6':(297.638,419.528),'Letter':(612,792),'Legal':(612,1008),'A3':(841.890,1190.551),'B5':(498.898,708.661)}
GRIDS={1:(1,1),2:(1,2),4:(2,2),6:(2,3),9:(3,3),16:(4,4)}

def selected_pages(selections, parity='all', reverse=False):
    pairs=[(path,i) for path,indices in selections for i in indices if parity=='all' or (i+1)%2==(1 if parity=='odd' else 0)]
    return pairs[::-1] if reverse else pairs

def compose(selections, opts, size=None):
    pairs=selected_pages(selections,opts.get('parity','all'),opts.get('reverse',False))
    if not pairs: raise ValueError('Aucune page sélectionnée.')
    w,h=size or PAPERS[opts.get('paper','A4')]
    if size is None and opts.get('landscape'): w,h=h,w
    n=int(opts.get('nup',1)); cols,rows=GRIDS[n]
    if w>h: cols,rows=rows,cols
    margin=float(opts.get('margin',5))*72/25.4; gap=4 if n>1 else 0
    header=14 if opts.get('headers') else 0
    if w<=2*margin+gap*(cols-1) or h<=2*(margin+header)+gap*(rows-1): raise ValueError('Marges trop grandes pour ce papier.')
    cw=(w-2*margin-gap*(cols-1))/cols; ch=(h-2*(margin+header)-gap*(rows-1))/rows
    out=fitz.open(); docs={}
    try:
        for k,(path,index) in enumerate(pairs):
            if k%n==0:
                sheet=out.new_page(width=w,height=h)
                if header:
                    sheet.insert_text((margin+2,margin+10),'PrintStudio',fontsize=8)
                    sheet.insert_text((margin+2,h-margin-3),f'Page {k//n+1} / {math.ceil(len(pairs)/n)}',fontsize=8)
            if path not in docs: docs[path]=fitz.open(path)
            src=docs[path]; original=src[index].rect
            slot=k%n
            if opts.get('page_order')=='vertical': col,row=slot//rows,slot%rows
            else: col,row=slot%cols,slot//cols
            x=margin+col*(cw+gap); y=margin+header+row*(ch+gap)
            scale=min(cw/original.width,ch/original.height) if opts.get('scale_mode','fit')=='fit' else float(opts.get('scale',100))/100
            dw,dh=original.width*scale,original.height*scale
            # Clip to cell in source coordinates, never draw over another slot.
            visible_w=min(dw,cw); visible_h=min(dh,ch)
            target=fitz.Rect(x+(cw-visible_w)/2,y+(ch-visible_h)/2,x+(cw+visible_w)/2,y+(ch+visible_h)/2)
            clip=fitz.Rect(original.x0+(dw-visible_w)/2/scale, original.y0+(dh-visible_h)/2/scale,original.x1-(dw-visible_w)/2/scale,original.y1-(dh-visible_h)/2/scale)
            try: sheet.show_pdf_page(target,src,index,clip=clip)
            except ValueError as exc:
                if 'nothing to show' not in str(exc).lower(): raise
            if opts.get('border'): sheet.draw_rect(fitz.Rect(x,y,x+cw,y+ch),color=(.5,.5,.5),width=.5)
        return out
    except Exception:
        out.close(); raise
    finally:
        for doc in docs.values(): doc.close()
