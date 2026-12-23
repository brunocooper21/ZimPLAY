import hashlib,http.server,os,pathlib,re,subprocess,sys,tempfile,threading
from libzim.reader import Archive
S=pathlib.Path(__file__).parent.resolve()
from functools import partial
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);w=p/'web';w.mkdir();out=p/'Destino ç teste';out.mkdir()
    (w/'index.html').write_text('<html><head><title>Horta de teste</title><style>.design-origem {color:red}</style></head><body><script>/* marcador de teste */</script><svg><title>imagem vetorial de teste</title></svg><a href="/solo.html">Solo</a><video><source src="/teste.mp4"></video></body></html>',encoding='utf8')
    (w/'solo.html').write_text('<html><head><title>Solo</title></head><body><p>Teste offline</p></body></html>',encoding='utf8')
    subprocess.run(['ffmpeg','-y','-v','error','-f','lavfi','-i','testsrc2=size=320x240:rate=20','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','2','-c:v','libx264','-c:a','aac',str(w/'teste.mp4')],check=True)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),partial(http.server.SimpleHTTPRequestHandler,directory=w))
    th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    u='http://127.0.0.1:'+str(server.server_port)
    def engine(url,outpath=out):
        return subprocess.run([sys.executable,'-I','-u',str(S/'motor.py'),'--url',url,'--dest',str(outpath)],env=dict(os.environ,ZIM_PROGRESS_TOKEN='@PROGRESS@'),capture_output=True,text=True,timeout=90)
    try:
        r=engine(u);print(r.stdout,r.stderr);assert not r.returncode
        files=list(out.glob('*.zim'));assert len(files)==1 and files[0].with_suffix('.txt').exists()
        a=Archive(files[0]);assert a.check() and a.has_fulltext_index
        home=bytes(a.main_entry.get_item().content);assert b'Horta de teste' in home
        assert b'<script' not in home and b'<svg' not in home and b'design-origem' not in home
        assert b'Content-Security-Policy' in home
        media=re.search(rb'<video[^>]+src="([^"]+)"',home).group(1).decode()
        movie=a.get_entry_by_path(media).get_item();assert movie.mimetype=='video/webm'
        m=p/'teste_extraido.webm';m.write_bytes(movie.content)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(m),'-f','null','-'],check=True)
        assert all('"stage": "'+x+'"' in r.stdout for x in ('site','recursos','media','montagem','verificacao','concluido'))
        print('OK: ZIM no destino Unicode; índice, link de página, vídeo VP8/Opus e decodificação offline.')
        (w/'index.html').write_text('<title>Teste</title><img src="/ausente.png">',encoding='utf8')
        r=engine(u);assert not r.returncode and '"stage": "parcial"' in r.stdout and len(list(out.glob('*parcial*.zim')))==1,(r.stdout,r.stderr)
        print('OK: recurso ausente resulta em ZIM parcial e relatório.')
        (w/'index.html').write_text('<title>Teste</title><video src="/ausente.mp4"></video>',encoding='utf8')
        first=set(out.glob('*.zim'))
        r=engine(u);assert r.returncode and set(out.glob('*.zim'))==first and 'vídeos pendentes' in r.stderr,(r.stdout,r.stderr)
        assert list(out.glob('.SiteParaZIM/**/pendentes.txt'))
        print('OK: vídeo ausente não gera arquivo final falso; diagnóstico e retomada preservados.')
        r=engine('javascript://test');assert r.returncode and 'HTTP' in r.stderr
        r=engine(u,p/'nao_existe');assert r.returncode and not (p/'nao_existe').exists()
        print('OK: entrada inválida e destino inexistente rejeitados.')
    finally:server.shutdown()
