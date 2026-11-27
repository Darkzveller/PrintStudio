import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from printstudio.settings import Settings
from printstudio.scanner import Scanner
from printstudio.documents import ScanSession, parse_pages

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.root=Path(self.temp.name)
        self.opts={'source':'glass','driver':'twain','device':'EPSON','dpi':150,'paper':'a4','color':'color','deskew':True}
    def test_settings(self):
        s=Settings(directory=self.root); s.set('scan_glass',{'dpi':600}); s.set('scan_feeder',{'dpi':150}); s.record('Scan','test')
        s=Settings(directory=self.root); self.assertEqual(s.get('scan_glass')['dpi'],600); self.assertEqual(s.get('scan_feeder')['dpi'],150); self.assertEqual(len(s.get('history')),1)
    def test_page_ranges(self):
        self.assertEqual(parse_pages('1-3,5,2',5),[0,1,2,4]); self.assertEqual(parse_pages('',2),[0,1])
        for bad in ('0','4-2','1,','abc','6'):
            with self.assertRaises(ValueError): parse_pages(bad,5)
    def test_scanner_args(self):
        scanner=Scanner(); path=self.root/'test.pdf'
        def fake(args):
            self.assertIn('--deskew',args); self.assertIn('--disableocr',args); self.assertEqual(args[args.index('--source')+1],'glass'); path.touch()
        with patch.object(scanner,'command',side_effect=fake): scanner.scan(path,self.opts)
    def test_demo_and_exports(self):
        scanner=Scanner(demo=True); p=self.root/'scan.pdf'; scanner.scan(p,self.opts); s=ScanSession(); self.addCleanup(s.doc.close); s.append(p)
        self.opts['source']='feeder'; scanner.scan(self.root/'batch.pdf',self.opts); s.append(self.root/'batch.pdf'); self.assertEqual(len(s),4)
        s.rotate(1); s.move(1,0); self.assertEqual(s.doc[0].rotation,90); s.delete(3); self.assertEqual(len(s),3)
        pdf=s.export(self.root/'final.pdf','PDF',150)[0]
        with fitz.open(pdf) as d: self.assertEqual(len(d),3)
        for fmt in ('JPEG','PNG','BMP'):
            paths=s.export(self.root/('test_'+fmt),fmt,100); self.assertEqual(len(paths),3)
            with Image.open(paths[0]) as image: self.assertGreater(image.width,100)
        tiff=s.export(self.root/'test_tiff','TIFF',100)[0]
        with Image.open(tiff) as image: self.assertEqual(image.n_frames,3)
        with self.assertRaises(FileExistsError): s.export(pdf,'PDF',150)
    def test_blank(self):
        s=ScanSession(); self.addCleanup(s.doc.close); s.doc.new_page(); s.doc.new_page().insert_text((40,40),'A real document '+ 'abc '*20)
        self.assertEqual(s.blank_candidates(),[0])

if __name__=='__main__': unittest.main()
