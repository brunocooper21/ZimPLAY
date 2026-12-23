"""Regressão de integração: rode com ffmpeg e Chromium disponíveis."""
import functools
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from bs4 import BeautifulSoup
from libzim.reader import Archive
import motor

class Modes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.dest=self.root/'Saída'
        self.dest.mkdir()
        self.source=self.root/'Material da aula'
        self.source.mkdir()
        (self.source/'video').mkdir()
        self.video=self.source/'video'/'Exemplo.mp4'
        self.pixel=motor.ICON
        subprocess.run([motor.FF,'-v','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=20','-t','1.1','-c:v','libx264',str(self.video)],check=True)
    def generate(self,*args):
        env=os.environ.copy()
        env.pop('ZIMPLAY_BROWSER_PROXY',None)
        r=subprocess.run([sys.executable,'-I','-u',str(Path(__file__).with_name('motor.py').resolve()),*args,'--dest',str(self.dest)],
             text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=120)
        self.assertEqual(r.returncode,0,r.stdout)
        z=list(self.dest.glob('*.zim'));self.assertEqual(len(z),1,r.stdout)
        self.assertNotIn('_parcial',z[0].name)
        a=Archive(z[0]);self.assertTrue(a.check());self.assertTrue(a.has_fulltext_index)
        return a
    def read(self,a,key):
        return bytes(a.get_entry_by_path(key).get_item().content)
    def test_pasta(self):
        pic=self.source/'foto.png'
        pic.write_bytes(self.pixel)
        (self.source/'anotação.txt').write_text('Olá <script>ñ</script>',encoding='utf-8')
        (self.source/'nao.exe').write_bytes(b'ignored')
        if hasattr(os,'symlink') and os.name!='nt':(self.source/'link.txt').symlink_to('/etc/passwd')
        (self.source/'subpasta').mkdir()
        (self.source/'subpasta'/'anotação.txt').write_text('Outro texto no mesmo nome de arquivo',encoding='utf8')
        nested_out=self.source/'dentro'
        nested_out.mkdir()
        blocked=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('motor.py')), '--source-folder',str(self.source),'--dest',str(nested_out)],capture_output=True)
        self.assertNotEqual(blocked.returncode,0)
        self.assertFalse(any(nested_out.iterdir()))
        before=motor.filehash(self.video)
        a=self.generate('--source-folder',str(self.source))
        p=BeautifulSoup(self.read(a,'index.html'),'html.parser')
        self.assertEqual(len(p.select('a[href]')),4)
        seen=set()
        for link in p.select('a[href]'):
            data=self.read(a,link['href'])
            page=BeautifulSoup(data,'html.parser')
            if page.pre:
                self.assertIn(page.pre.get_text(),{'Olá <script>ñ</script>','Outro texto no mesmo nome de arquivo'});self.assertIsNone(page.script);seen.add('text')
            if page.img:
                self.assertEqual(self.read(a,page.img['src']),self.pixel);seen.add('img')
            if page.video:
                self.assertEqual(self.read(a,page.video['src'])[:4],b'\x1aE\xdf\xa3');seen.add('video')
                vid=self.root/'local.webm';vid.write_bytes(self.read(a,page.video['src']))
                self.assertEqual(motor.local_geometry(vid),(1280,720))
        self.assertEqual(seen,{'text','img','video'})
        self.assertEqual(len({a['href'] for a in p.find_all('a',string='anotação.txt')}),2)
        self.assertEqual(before,motor.filehash(self.video))
    def test_pasta_reaproveita_e_limita_taxa(self):
        # Low-bitrate HD reproduces the previous large expansion.
        subprocess.run([motor.FF,'-v','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=24',
                        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','5',
                        '-c:v','libx264','-crf','37','-c:a','aac','-b:a','48k',str(self.video)],check=True)
        webm=self.source/'video'/'Compatível.webm'
        subprocess.run([motor.FF,'-v','error','-y','-i',str(self.video),'-t','1',
                        '-c:v','libvpx-vp9','-b:v','0','-crf','36','-an',str(webm)],check=True)
        before=motor.filehash(self.video)
        a=self.generate('--source-folder',str(self.source))
        for link in BeautifulSoup(self.read(a,'index.html'),'html.parser').select('a[href]'):
            page=BeautifulSoup(self.read(a,link['href']),'html.parser')
            data=self.read(a,page.video['src'])
            if 'Compatível.webm' in link.get_text():
                self.assertEqual(data,webm.read_bytes())
            else:
                out=self.root/'converted.webm'
                out.write_bytes(data)
                self.assertEqual(motor.local_geometry(out),(1280,720))
                self.assertEqual(motor.probe(out)[:2],('vp8','opus'))
                print(f'Taxa local: {self.video.stat().st_size} bytes → {len(data)} bytes',flush=True)
                self.assertLess(len(data),self.video.stat().st_size*1.18)
        self.assertEqual(before,motor.filehash(self.video))

    def test_fiel(self):
        web=self.source
        visits=[]
        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                visits.append(self.path)
                return super().do_GET()
            def log_message(self,*args):pass
        port=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(web)))
        thread=threading.Thread(target=port.serve_forever,daemon=True);thread.start()
        self.addCleanup(port.server_close);self.addCleanup(port.shutdown)
        (web/'foto.png').write_bytes(self.pixel)
        (web/'visual.css').write_text('h1{color:#1f582a;background:url(foto.png)}',encoding='utf-8')
        (web/'index.html').write_text('''<!doctype html><meta charset=utf-8><title>Início</title><link rel=stylesheet href=visual.css>
             <script>document.addEventListener('DOMContentLoaded',()=>document.querySelector('h1').textContent='Horta renderizada')</script>
             <main><h1>Horta</h1><a href="modulo.html">Módulo</a><img src="foto.png">
             <form action="/enviar"><input value="não incluir"></form>
             <iframe title="Formulário de teste" src="/frame.html"></iframe>
             <a href="https://docs.google.com/forms/d/e/teste">formulário</a>
             <video src="/video/Exemplo.mp4"></video></main>''',encoding='utf-8')
        (web/'modulo.html').write_text('<!doctype html><meta charset=utf-8><title>Módulo</title><main>Material do módulo</main>',encoding='utf-8')
        a=self.generate('--url',f'http://127.0.0.1:{port.server_port}/','--faithful','--compare-preview')
        p=BeautifulSoup(self.read(a,'index.html'),'html.parser')
        self.assertEqual(p.h1.get_text(),'Horta renderizada')
        self.assertIsNone(p.iframe);self.assertIsNone(p.script);self.assertIsNone(p.form)
        self.assertNotIn('/frame.html',visits);self.assertNotIn('/enviar',visits)
        self.assertEqual(self.read(a,p.img['src']),self.pixel)
        self.assertIn(p.img['src'].encode(),self.read(a,p.link['href']))
        self.assertIn('Módulo'.encode(),self.read(a,p.find('a',string='Módulo')['href']))
        self.assertEqual(self.read(a,p.video['src'])[:4],b'\x1aE\xdf\xa3')
        vid=self.root/'web.webm';vid.write_bytes(self.read(a,p.video['src']))
        self.assertEqual(motor.local_geometry(vid),(640,360))
        self.assertEqual(len(list(self.dest.glob('*comparacao*.png'))),2)

if __name__=='__main__':unittest.main(verbosity=2)
