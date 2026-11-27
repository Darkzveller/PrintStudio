import os
import shutil
import subprocess
from pathlib import Path
import fitz

DRIVERS = ('twain', 'wia', 'escl')
SOURCES = ('glass', 'feeder', 'duplex')

def find_console(custom=''):
    if custom:
        return str(Path(custom)) if Path(custom).is_file() else None
    found = shutil.which('NAPS2.Console.exe') or shutil.which('naps2.console')
    if found: return found
    for key in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        base = os.getenv(key)
        if base:
            for relative in ('NAPS2/NAPS2.Console.exe', 'Programs/NAPS2/NAPS2.Console.exe'):
                candidate = Path(base) / relative
                if candidate.is_file(): return str(candidate)
    return None

class Scanner:
    def __init__(self, custom='', demo=False):
        self.console = find_console(custom)
        self.demo = demo

    def command(self, args, timeout=900):
        if not self.console:
            raise RuntimeError('NAPS2.Console.exe introuvable. Installez NAPS2 ou indiquez son chemin dans Réglages.')
        try:
            result = subprocess.run([self.console, *map(str,args)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('Délai de communication dépassé. Vérifiez le scanner.') from exc
        if result.returncode:
            raise RuntimeError((result.stderr + '\n' + result.stdout).strip() or f'NAPS2 : erreur {result.returncode}')
        return result.stdout

    def devices(self, driver):
        if driver not in DRIVERS: raise ValueError('Pilote invalide')
        if self.demo: return ['Scanner de démonstration (virtuel)']
        return [x.strip() for x in self.command(['--listdevices','--driver',driver], 60).splitlines() if x.strip()]

    def scan(self, output, opts):
        if opts['source'] not in SOURCES or opts['driver'] not in DRIVERS: raise ValueError('Source ou pilote invalide')
        if not opts['device']: raise ValueError('Sélectionnez le scanner.')
        if self.demo:
            with fitz.open() as doc:
                for i in range({'glass':1,'feeder':3,'duplex':4}[opts['source']]):
                    p = doc.new_page(width=595,height=842)
                    p.insert_text((45,75), 'PRINTSTUDIO / DEMONSTRATION', fontsize=24)
                    p.insert_text((45,120), f'Page {i+1} | {opts["dpi"]} DPI | {opts["source"]}', fontsize=14)
                    for y in range(170,420,25): p.draw_line((45,y),(535,y),color=(.5,.6,.7),width=.8)
                doc.save(str(output))
            return
        args = ['-o',output,*(['--profile',opts['profile']] if opts.get('profile') else ['--noprofile']),'--driver',opts['driver'],'--device',opts['device'],'--source',opts['source'],'--dpi',opts['dpi'],'--pagesize',opts['paper'],'--bitdepth',opts['color'],'--disableocr','-n','1']
        if opts.get('rotate'): args += ['--rotate',opts['rotate']]
        if opts['deskew']: args += ['--deskew']
        self.command(args)
        if not Path(output).is_file(): raise RuntimeError('Aucun PDF reçu du scanner.')

    def convert_pdf(self, input_path, output_path, lang=None, standard='default'):
        if self.demo: raise RuntimeError('Conversion NAPS2 indisponible en démonstration.')
        args=['-i',input_path,'-o',output_path,'-n','0','--pdfcompat',standard]
        args += ['--ocrlang',lang] if lang else ['--disableocr']
        self.command(args)
        if not Path(output_path).is_file(): raise RuntimeError('Aucun PDF produit.')

    def ocr(self, input_path, output_path, lang):
        if self.demo: raise RuntimeError('OCR indisponible en démonstration : aucun moteur réel utilisé.')
        self.command(['-i',input_path,'-o',output_path,'-n','0','--ocrlang',lang])
        if not Path(output_path).is_file(): raise RuntimeError('Aucun PDF OCR produit.')
