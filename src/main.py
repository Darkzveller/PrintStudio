import argparse
import sys

def main():
    parser=argparse.ArgumentParser(description='PrintStudio')
    parser.add_argument('--demo',action='store_true',help='Scanner virtuel ; aucune impression physique')
    parser.add_argument('--doctor',action='store_true')
    args=parser.parse_args()
    if args.doctor:
        import importlib.metadata as md
        from printstudio.settings import Settings
        from printstudio.scanner import Scanner
        settings=Settings()
        for name in ('PySide6','PyMuPDF','Pillow'): print(name,md.version(name))
        scanner=Scanner(settings.get('console',''))
        print('NAPS2:',scanner.console or 'INTROUVABLE')
        if scanner.console:
            for driver in ('twain','wia','escl'):
                try: print(driver,scanner.devices(driver))
                except Exception as exc: print(driver,exc)
        return
    from PySide6.QtWidgets import QApplication
    from printstudio.ui import Window
    app=QApplication(sys.argv[:1]); app.setApplicationName('PrintStudio')
    win=Window(args.demo); win.show(); sys.exit(app.exec())

if __name__=='__main__': main()
