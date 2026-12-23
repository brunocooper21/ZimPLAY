"""Gera um ZIM real a partir de uma página própria e abre a mesma página sem rede."""
import tempfile, pathlib, subprocess, threading, sys, os, functools, json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from libzim.reader import Archive
from bs4 import BeautifulSoup
import struct,zlib
def png(path,w,h,rgb):
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress((b"\0"+bytes(rgb)*w)*h))+chunk(b"IEND",b""))
import fiel
from pathlib import Path

with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d); web=root/'web';web.mkdir(); dest=root/'dest';dest.mkdir()
    png(web/'desktop.png',800,250,(0,128,0))
    png(web/'mobile.png',300,120,(0,0,255))
    png(web/'bg.png',12,12,(255,255,0))
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=20','-t','1','-c:v','libx264',str(web/'clip.mp4')],check=True)
    (web/'style.css').write_text('''
      body{margin:0;background:#fff}main{width:1080px;margin:auto}
      #grade{display:grid;grid-template-columns:520px 520px;gap:16px}
      #grade>section{padding:8px}img{width:800px}
      #banner{height:30px;background:green}
      @media(max-width:720px){#banner{background-image:url(bg.png);background-color:blue}}
      table{width:900px}td{min-width:250px}
    ''')
    (web/'index.html').write_text('''<!doctype html><html><head>
      <meta charset=utf-8><meta name=viewport content="width=device-width">
      <title>Teste responsivo</title><link rel=stylesheet href=style.css></head>
      <body><main><h1>Conteúdo legível offline</h1><div id=banner></div>
      <div id=grade><section id=a>Primeira coluna</section><section id=b>Segunda coluna</section></div>
      <picture><source media="(max-width:720px)" srcset="mobile.png"><img src=desktop.png></picture>
      <video src="clip.mp4" width="900"></video>
      <table><tr><td>Coluna 1</td><td>Coluna 2</td><td>Coluna 3</td></tr></table>
      <form><input value=privado></form><script>/* removido */</script></main></body></html>''')
    requests={'video':0,'home':0,'fail_mobile':False}
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            if self.path=='/clip.mp4':requests['video']+=1
            if self.path=='/':
                requests['home']+=1
                if requests['fail_mobile'] and requests['home']>1:
                    self.send_error(503);return
            super().do_GET()
    srv=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(web)))
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        url=f'http://127.0.0.1:{srv.server_port}/'
        cases=[('pc',Path(__file__).with_name('motor.py').resolve(),[]),('mobile',Path(__file__).with_name('motor.py').resolve(),['--mobile'])]
        if os.environ.get('ZIMPLAY_BASELINE'):cases.insert(0,('old',Path(os.environ['ZIMPLAY_BASELINE']).resolve(),[]))
        for name,engine,flags in cases:
            dest=root/name;dest.mkdir()
            p=subprocess.run([sys.executable,'-I','-u',str(engine),'--url',url,'--dest',str(dest),'--faithful',*flags],capture_output=True,text=True,timeout=120)
            assert p.returncode==0,p.stdout+p.stderr
        # Same entry point the Windows app uses; two completion events and one media request.
        dest=root/'both';dest.mkdir();requests.update(video=0,home=0)
        env=dict(os.environ,ZIM_PROGRESS_TOKEN='@TEST@')
        cmd=[sys.executable,'-I','-u',str(Path(__file__).with_name('motor.py').resolve()),'--url',url,'--faithful','--both']
        p=subprocess.run([*cmd,'--dest',str(dest),'--compare-preview'],env=env,capture_output=True,text=True,timeout=120)
        assert p.returncode==0,p.stdout+p.stderr
        events=[json.loads(x[6:]) for x in p.stdout.splitlines() if x.startswith('@TEST@')]
        completed=[x['detail'] for x in events if x['stage']=='concluido']
        assert len(completed)==2 and '_Celular_' not in completed[0] and '_Celular_' in completed[1],completed
        assert requests['video']==1,requests
        assert 'Reaproveitando vídeo já verificado' in p.stdout
        assert any('1/2 PC' in x['detail'] for x in events) and any('2/2 Celular' in x['detail'] for x in events)
        assert len(list(dest.glob('*.txt')))==2 and len(list(dest.glob('*_comparacao_*.png')))==2
        assert not list(dest.rglob('retomar_v3.txt'))
        print('PC + Celular: 2 conclusões, 1 download de mídia, 2 relatórios e comparações.',flush=True)
        # Second capture intentionally unavailable; verified PC must still exist.
        dest=root/'failure';dest.mkdir();requests.update(video=0,home=0,fail_mobile=True)
        failure=subprocess.run([*cmd,'--dest',str(dest)],env=env,capture_output=True,text=True,timeout=120)
        assert failure.returncode!=0,failure.stdout
        files=list(dest.glob('*.zim'));assert len(files)==1 and '_Celular_' not in files[0].name
        assert Archive(files[0]).check() and files[0].with_suffix('.txt').is_file()
        assert list(dest.rglob('retomar_v3.txt'))
        print('Falha na segunda captura: PC preservado e cache de retomada presente.',flush=True)
        incompatible=subprocess.run([*cmd,'--mobile','--dest',str(dest)],capture_output=True)
        assert incompatible.returncode!=0
    finally:srv.shutdown();srv.server_close()
    archives={}
    for name,_,_ in cases:
        z=list((root/name).glob('*.zim'));assert len(z)==1 and '_parcial' not in z[0].name
        assert ('_Celular_' in z[0].name)==(name=='mobile')
        archive=Archive(z[0]);assert archive.check() and archive.has_fulltext_index
        archives[name]=archive
    def entry(a,name):return bytes(a.get_entry_by_path(name).get_item().content)
    if 'old' in archives:
        for name in ('index.html','sumario.html'):
            assert entry(archives['old'],name)==entry(archives['pc'],name),name
        print('PC HTML byte a byte igual à versão 1.3.3.',flush=True)
    dual={}
    for path in (root/'both').glob('*.zim'):
        name='mobile' if '_Celular_' in path.name else 'pc'
        dual[name]=Archive(path);assert dual[name].check()
        for f in ('index.html','sumario.html'):
            assert entry(dual[name],f)==entry(archives[name],f),(name,f)
    def video(a):
        src=BeautifulSoup(entry(a,'index.html'),'html.parser').video['src']
        return entry(a,src)
    assert video(dual['pc'])==video(dual['mobile'])
    archives.update(dual)
    blocked=[];base='https://zimplay.invalid/' 
    with fiel.playwright_api()() as pw:
        browser=fiel.browser_start(pw)
        for mode,width,height in [('pc',1366,900),('mobile',360,800),('mobile',390,844),('mobile',720,1280),('mobile',844,390)]:
            archive=archives[mode]
            soup=BeautifulSoup(entry(archive,'index.html'),'html.parser')
            assert not soup.find('form') and not soup.find('script')
            img=soup.img['src']
            assert entry(archive,img)==(web/('desktop.png' if mode=='pc' else 'mobile.png')).read_bytes()
            if mode=='pc':assert not soup.select('meta[name=viewport]') and not soup.find(id='grade').has_attr('data-zim-mobile-stack')
            else:assert len(soup.select('meta[name=viewport]'))==1 and soup.find(id='grade').has_attr('data-zim-mobile-stack')
            def serve(route):
                if not route.request.url.startswith(base):
                    blocked.append(route.request.url);return route.abort()
                path=route.request.url.split(base,1)[1] or 'index.html'
                item=archive.get_entry_by_path(path).get_item()
                route.fulfill(status=200,content_type=item.mimetype,body=bytes(item.content))
            ctx=browser.new_context(viewport={'width':width,'height':height},is_mobile=mode=='mobile',has_touch=mode=='mobile',java_script_enabled=False)
            ctx.route('**/*',serve)
            page=ctx.new_page();page.goto(base,wait_until='load')
            info=page.evaluate("""() => ({width:innerWidth, scroll:document.documentElement.scrollWidth,
               a:document.querySelector('#a').getBoundingClientRect().top,b:document.querySelector('#b').getBoundingClientRect().top,
               img:document.querySelector('img').currentSrc, imgWidth:document.querySelector('img').getBoundingClientRect().width,
               background:getComputedStyle(document.querySelector('#banner')).backgroundImage,
               videoWidth:document.querySelector('video').getBoundingClientRect().width,
               main:document.querySelector('main').getBoundingClientRect().width})""")
            print(mode,width,info,flush=True)
            assert info['width']==width and info['scroll']<=width+1 and info['videoWidth']<=width+1,info
            if mode=='pc':assert info['a']==info['b'] and info['main']==1080,info
            else:
                assert info['b']>info['a'] and info['imgWidth']<=width,info
                if width<=720:assert 'rec_' in info['background'],info
            page.get_by_text('Índice das páginas salvas').click();assert 'Índice offline' in page.title()
            ctx.close()
        browser.close()
    assert not blocked,blocked
print('OK: PC preservado; ZIM celular separado em quatro tamanhos, sem rede.')
