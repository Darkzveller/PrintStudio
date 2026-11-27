import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import fitz
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from printstudio.layout import compose,selected_pages
from printstudio.documents import ScanSession
from printstudio.scanner import Scanner

class ExtendedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.source=self.root/'source.pdf'
        with fitz.open() as doc:
            for i in range(5): doc.new_page().insert_text((60,70),f'Page source {i+1}',fontsize=24)
            doc.save(self.source)
        self.selection=[(str(self.source),list(range(5)))]
    def test_nup(self):
        with compose(self.selection,{'nup':2,'paper':'A4'}) as doc:
            self.assertEqual(len(doc),3); self.assertIn('Page source 1',doc[0].get_text()); self.assertIn('Page source 2',doc[0].get_text()); self.assertIn('Page source 5',doc[-1].get_text())
    def test_parity_reverse(self):
        self.assertEqual([i for _,i in selected_pages(self.selection,'odd',True)],[4,2,0]); self.assertEqual([i for _,i in selected_pages(self.selection,'even')],[1,3])
    def test_layout_landscape_and_scale(self):
        with compose(self.selection,{'nup':4,'paper':'A5','landscape':True,'scale_mode':'custom','scale':150,'margin':10,'border':True,'headers':True}) as doc:
            self.assertEqual(len(doc),2); self.assertGreater(doc[0].rect.width,doc[0].rect.height); self.assertIn('PrintStudio',doc[0].get_text())
        with self.assertRaises(ValueError): compose(self.selection,{'paper':'A6','margin':100})
    def test_split_and_metadata(self):
        s=ScanSession(); self.addCleanup(s.doc.close); s.append(self.source)
        files=s.export(self.root/'split','PDF',100,split=True,title='Archives',author='Test'); self.assertEqual(len(files),5)
        with fitz.open(files[0]) as d: self.assertEqual(len(d),1); self.assertEqual(d.metadata['title'],'Archives')
    def test_reorder(self):
        s=ScanSession(); self.addCleanup(s.doc.close); s.append(self.source); s.delete(4); s.reorder('interleave'); self.assertIn('Page source 3',s.doc[1].get_text()); s.reorder('deinterleave'); self.assertIn('Page source 2',s.doc[1].get_text()); s.reorder('reverse'); self.assertIn('Page source 4',s.doc[0].get_text())
    def test_edit_import_and_tiff(self):
        s=ScanSession(); self.addCleanup(s.doc.close); image=self.root/'image.png'; Image.new('RGB',(200,300),'white').save(image,dpi=(100,100)); s.append_any(image); s.adjust(0,100,contrast=120,crop=10,angle=3); self.assertLess(s.doc[0].rect.width,144); files=s.export(self.root/'tiff','TIFF',100,tiff_comp='group4');
        with Image.open(files[0]) as im: self.assertEqual(im.mode,'1')
    def test_profile_and_rotation_cli(self):
        scanner=Scanner(); path=self.root/'scan.pdf'; opts={'source':'duplex','driver':'twain','device':'EPSON','dpi':300,'paper':'a4','color':'gray','deskew':True,'profile':'Archives','rotate':180}
        def fake(args):
            self.assertEqual(args[args.index('--profile')+1],'Archives'); self.assertEqual(args[args.index('--rotate')+1],180); self.assertNotIn('--noprofile',args); path.touch()
        with patch.object(scanner,'command',side_effect=fake): scanner.scan(path,opts)
if __name__=='__main__': unittest.main()
