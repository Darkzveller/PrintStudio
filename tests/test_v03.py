import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from printstudio.documents import ScanSession
from printstudio.layout import compose
from printstudio.scanner import Scanner

class V03Tests(unittest.TestCase):
    def test_encryption_and_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            s=ScanSession(); s.doc.new_page().insert_text((30,40),'test')
            try:
                path=s.export(Path(td)/'secure','PDF',150,subject='Cours',keywords='PDF',password='test123')[0]
                with fitz.open(path) as d:
                    self.assertTrue(d.needs_pass); self.assertFalse(d.authenticate('bad')); self.assertTrue(d.authenticate('test123')); self.assertEqual(d.metadata['subject'],'Cours')
                with self.assertRaises(ValueError): s.export(Path(td)/'invalid','PDF',150,standard='A2-b',password='x')
            finally: s.doc.close()
    def test_pdfa_cli(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'out.pdf'; scanner=Scanner()
            with patch.object(scanner,'command',side_effect=lambda args:p.touch()) as cmd:
                scanner.convert_pdf('in.pdf',p,'fra','A2-b')
                self.assertIn('A2-b',cmd.call_args.args[0]); self.assertIn('--ocrlang',cmd.call_args.args[0])
    def test_vertical_layout(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'in.pdf'
            with fitz.open() as d:
                for n in range(4): d.new_page().insert_text((40,40),f'P{n+1}')
                d.save(p)
            with compose([(str(p),[0,1,2,3])],{'nup':4,'page_order':'vertical'}) as d:
                a=d[0].search_for('P1')[0]; b=d[0].search_for('P2')[0]; c=d[0].search_for('P3')[0]
                self.assertAlmostEqual(a.x0,b.x0,places=2); self.assertGreater(b.y0,a.y0); self.assertGreater(c.x0,a.x0)
