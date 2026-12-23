
import os,sys,re,json,shutil,subprocess,datetime,html,io,base64,hashlib,time,uuid
from html import escape as esc
from pathlib import Path
from collections import deque
from urllib.parse import urlsplit,urldefrag,urljoin,quote,unquote
from urllib.request import Request,HTTPRedirectHandler,build_opener
from urllib.error import URLError
from bs4 import BeautifulSoup,Comment
from libzim.writer import Creator,Item,Hint,StringProvider,FileProvider
from libzim.reader import Archive
import openpyxl
LIMIT=100
class WebRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not normalize(newurl):
            raise ValueError('Redirecionamento fora de HTTP/HTTPS.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)
urlopen=build_opener(WebRedirect()).open
def digest(v):return hashlib.sha256(v.encode()).hexdigest()[:18]
def normalize(url,base=''):
    try:
        p=urlsplit(urljoin(base,url.strip()))
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:return ''
        return p._replace(fragment='',netloc=p.netloc.lower(),path=quote(p.path or '/',safe="/%:@!$&'()*+,;=-._~"),query=quote(p.query,safe="/%?:@!$&'()*+,;=-._~")).geturl()
    except ValueError:return ''
def fetch(url,limit=12000000):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; ArquivoPessoal/1.0)'})
    with urlopen(req,timeout=18) as res:
        data=res.read(limit+1)
        if len(data)>limit:raise ValueError('Recurso grande demais')
        return data,res.headers.get_content_type(),normalize(res.url),res.headers.get_content_charset()
def crawl(start):
    queue=deque([start]);seen={start};pages={};alias={};problems=[];found={};host=''
    while queue and len(pages)<LIMIT and len(alias)+len(problems)<LIMIT*2:
        url=queue.popleft()
        print(f'Página {len(pages)+1} | {url}',flush=True)
        try:
            data,mime,actual,enc=fetch(url)
            if 'html' not in mime:raise ValueError('Não é HTML')
            if not host:host=urlsplit(actual).netloc
            if urlsplit(actual).netloc!=host:continue
            alias[url]=actual
            if actual in pages:continue
            text=data.decode(enc or 'utf-8','replace')
            refs=info(text,actual,found)
            pages[actual]=text
            if sum(map(len,pages.values()))>64000000:raise MemoryError("Limite de HTML")
            seen.add(actual)
            for href in refs:
                u=normalize(href,actual)
                if not u or u in seen or urlsplit(u).netloc!=host:continue
                path=urlsplit(u).path.lower()
                if re.search(r'\.(?:png|jpe?g|gif|svg|webp|zip|gz|exe|mp[34]|webm|pdf|xlsx?|docx?|xml|rss|css|js|woff2?)$',path):continue
                if re.search(r'(?i)(?:logout|signout|delete|remove|add-to-cart|wp-admin|wp-login|[?&]replytocom=)',u):continue
                if len(seen)<LIMIT*5:queue.append(u);seen.add(u)
        except MemoryError:raise
        except Exception as e:
            if not pages:raise RuntimeError(f'Não consegui abrir a página inicial. {e}')
            problems.append(f'Página | {url} | {e}')
        time.sleep(.25)
    if queue or len(seen)>=LIMIT*5:problems.append('Limite de páginas atingido. Há links pendentes.')
    return pages,alias,found,problems
def sheeturl(src):
    m=re.match(r'https://docs\.google\.com/spreadsheets/d/([\w-]+)',src)
    return 'https://docs.google.com/spreadsheets/d/'+m[1]+'/export?format=xlsx' if m else None
ID=r'[a-zA-Z0-9_-]{11}'
PAT=re.compile(r'(?i:(?:(?:youtube(?:-nocookie)?\.com|youtube\.fuzzy\.replayweb\.page)/(?:watch\?(?:[^"\'<>\s#]*?&)?v=|(?:embed|shorts|live|v)/)|youtu\.be/))('+ID+r')(?![\w-])')
def ids(txt):
    x=html.unescape(txt.replace(r'\/','/').replace(r'\u0026','&').replace(r'\u003d','='))
    if '%' in x:x=unquote(x)
    return list(dict.fromkeys(PAT.findall(x)))
def link(v):return 'https://www.youtube.com/watch?v='+v
def info(txt,page,found):
    soup=BeautifulSoup(txt,'html.parser')
    title=soup.title.get_text(strip=True) if soup.title else page
    for t in soup.select('[src],[href],[data-src],[data-url],[data-video-id]'):
        for key in ['src','href','data-src','data-url','data-video-id']:
            val=t.get(key,'')
            for v in ([val] if key=='data-video-id' and re.fullmatch(ID,val) else ids(val)):
                label=t.get('aria-label') or t.get('title') or t.get_text(' ',strip=True) or title
                found.setdefault(v,{'titulo':label[:220],'paginas':[]})
                if page not in found[v]['paginas']:found[v]['paginas'].append(page)
    for v in ids(txt):
        found.setdefault(v,{'titulo':title,'paginas':[]})
        if page not in found[v]['paginas']:found[v]['paginas'].append(page)
    return [t['href'] for t in soup.select('a[href]')]
class Entry(Item):
    def __init__(self,path,title,mime,data):
        super().__init__()
        self.path,self.title,self.mime,self.data=path,title,mime,data
    def get_path(self):return self.path
    def get_title(self):return self.title
    def get_mimetype(self):return self.mime
    def get_contentprovider(self):return FileProvider(str(self.data)) if isinstance(self.data,Path) else StringProvider(self.data)
    def get_hints(self):return {Hint.FRONT_ARTICLE:self.mime.startswith(('text/html','application/xhtml+xml')),Hint.COMPRESS:self.mime.startswith(('text/','application/javascript','application/json','image/svg'))}

LOG=Path('diagnostico_videos.txt')
def note(msg):
    print(msg,flush=True)
    with LOG.open('a',encoding='utf8') as out:out.write(msg+'\n')
def startlog():
    LOG.write_text('Verificação de vídeos\n',encoding='utf-8-sig')
    note('Pasta do projeto: '+str(Path.cwd()))
    for name in ('ffmpeg','ffprobe','deno','yt-dlp'):note(name+': '+('disponível' if shutil.which(name) else 'não localizado no PATH'))
def filehash(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').digest()
def sheet(data):
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        if sum(x.file_size for x in bundle.infolist())>64*1024*1024 or len(bundle.infolist())>1200:
            raise ValueError('Planilha compactada acima do limite de leitura')
    wb=openpyxl.load_workbook(io.BytesIO(data),read_only=True,data_only=True)
    out=''
    for s in wb:
        if s.sheet_state!='visible':continue
        if (s.max_row or 0)>5000 or (s.max_column or 0)>100:raise ValueError('Planilha acima de 5000 linhas ou 100 colunas')
        out+='<h3>'+esc(s.title)+'</h3><div class="scroll"><table>'
        for n,row in enumerate(s.values):
            if n>=5000:raise ValueError('Limite de linhas')
            if all(c is None for c in row):continue
            tag='th' if not n else 'td'
            out+='<tr>'+''.join(f'<{tag}>{esc(str(c)) if c is not None else ""}</{tag}>' for c in row[:100])+'</tr>'
        out+='</table></div>'
    wb.close()
    return out
ICON=base64.b64decode(b'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAIAAADYYG7QAAABBklEQVR4nO3XvQ3CMBCGYYIoqZiEAehpaGkZgIYFKLNAmgxAS8sIDMAwDEDh5mRH/u7PIoru7QLIfkTkC3S742E1p9b/BuQFCBUgVIBQG8e1Xo8zvTxdnopFOpfBmFFoUpbDLato4LtlVhBnP5HJBOLvxP/k7E5ZgFDLAvFnDP+T1m+Is5NoNja/ZdJJbX2WOT40UiYQ1ei2L1M+XPtx2G/f9JXPN1/nfr21BfXjQC8pqNRk8XEsUEaRakQsACopag2TVTv2kxodgrMsBlVKJqNsMv1gbKFZ1UG6cwurL6s8ZS0oKf0ccqek9JPaEUHz+V/m2LJ+MbYoQKgAoQKEChAqQKgAoX4i2FHa5KPHHgAAAABJRU5ErkJggg==')

import tempfile,zipfile,mimetypes
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
PROGRESS_TOKEN = os.environ.get('ZIM_PROGRESS_TOKEN', '')
def progress(stage, done=0, total=0, detail=''):
    if PROGRESS_TOKEN:
        print(PROGRESS_TOKEN+json.dumps(dict(stage=stage,done=done,total=total,detail=detail),ensure_ascii=False),flush=True)
FF=shutil.which('ffmpeg')
if not FF:
    import imageio_ffmpeg
    FF=imageio_ffmpeg.get_ffmpeg_exe()
MiB=1024*1024
reserve=768*MiB
def space(extra=0):
    free=shutil.disk_usage('.').free
    if free < reserve+extra:raise OSError(f'Espaço livre insuficiente. Disponível {free//MiB} MB. Reserva mínima {reserve//MiB} MB.')
def run(cmd):
    with tempfile.TemporaryFile(mode='w+b',dir=tmp) as output:
        p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
        try:
            while p.poll() is None:
                space()
                time.sleep(.4)
        finally:
            if p.poll() is None:p.kill();p.wait()
        output.seek(max(0,output.tell()-3000))
        lines=output.read().decode('utf8','replace').strip().splitlines()
        if p.returncode:
            err=' '.join(lines[-4:]) or str(p.returncode)
            raise RuntimeError(re.sub(r'https?://\S+','[URL]',err)[-650:])
def probe(f):
    r=subprocess.run([FF,'-nostdin','-hide_banner','-protocol_whitelist','file,pipe','-i',str(f.resolve())],capture_output=True,timeout=45,creationflags=NO_WINDOW)
    text=r.stderr.decode('utf8','replace')
    def stream(t):
        m=re.search(r'Stream #\d+:\d+.*?: '+t+r': ([^ ,\n]+)',text)
        return m[1] if m else ''
    m=re.search(r'Duration: (\d+):(\d+):([\d.]+)',text)
    duration=int(m[1])*3600+int(m[2])*60+float(m[3]) if m else 0
    return stream('Video'),stream('Audio'),duration
def locate(found):
    out={}
    candidates=[Path('videos'),DEST/'videos']
    for folder in dict.fromkeys(candidates):
        if not folder.is_dir():continue
        for file in folder.iterdir():
            if file.suffix.lower() not in ('.mp4','.webm','.mkv','.mov') or not file.is_file():continue
            m=re.search(r'\[('+ID+r')\]$',file.stem)
            v=m[1] if m else file.stem
            if v in found and v not in out:out[v]=file.resolve()
    return out
def obtain(v,source,local):
    if v in local:
        return local[v]
    opts=[sys.executable,'-I','-m','yt_dlp','--ignore-config','--no-playlist','--no-progress','--no-overwrites','--continue','--windows-filenames','--retries','2','--socket-timeout','25','--extractor-retries','1','-P',str(tmp),'-o',v+'.%(ext)s']
    opts+=['--no-js-runtimes']
    if shutil.which('deno'):opts+=['--js-runtimes','deno']
    fmt='b[height<=720]/b'
    if shutil.which('ffmpeg'):fmt='bv[height<=720]+ba/'+fmt
    if source==link(v):opts+=['-f',fmt]
    if source!=link(v) and urlsplit(source).path.lower().endswith(('.mp4','.webm','.mov','.m4v')):
        dest=tmp/(v+Path(urlsplit(source).path).suffix.lower())
        if not dest.exists():
            part=tmp/(v+'.part')
            with urlopen(Request(source,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as inp,part.open('wb') as stream:
                space(int(inp.headers.get('Content-Length') or 0))
                while chunk:=inp.read(MiB):
                    space(MiB);stream.write(chunk)
            part.replace(dest)
        return dest
    run(opts+['--',source])
    for ext in ('.webm','.mp4','.mkv','.mov','.m4v'):
        if (tmp/(v+ext)).is_file():return tmp/(v+ext)
    raise RuntimeError('Download terminou sem arquivo de mídia compatível.')
def convert(v,source,local):
    ready=tmp/(v+'.kiwix.webm')
    if ready.exists() and probe(ready)[:2]==('vp8','opus'):return ready
    original=obtain(v,source,local)
    vc,ac,d=probe(original)
    if not vc or d<=0:raise ValueError('Vídeo indisponível ou incompleto.')
    if vc=='vp8' and ac=='opus' and original.suffix.lower()=='.webm':return original
    space(int(d*50000))
    note(f'Convertendo {int(d//60)} min para VP8 + Opus, até 360p...')
    part=tmp/(v+'.convertendo.webm')
    cmd=[FF,'-nostdin','-loglevel','error','-xerror','-y','-threads','2','-protocol_whitelist','file,pipe','-i',str(original.resolve())]
    if not ac:cmd+=['-f','lavfi','-i','anullsrc=channel_layout=mono:sample_rate=48000','-shortest']
    cmd+=['-map','0:v:0','-map','0:a:0' if ac else '1:a:0','-vf',"fps=20,scale=w='min(640,iw)':h='min(360,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",'-c:v','libvpx','-threads','2','-deadline','realtime','-cpu-used','10','-g','80','-b:v','310k','-crf','13','-pix_fmt','yuv420p','-c:a','libopus','-b:a','48k','-ac','1','-cluster_time_limit','2000',str(part)]
    run(cmd)
    vc2,ac2,d2=probe(part)
    if vc2!='vp8' or ac2!='opus' or abs(d-d2)>max(1,d*.001):raise ValueError('Duração ou formato final divergente.')
    part.replace(ready)
    return ready
def download(found):
    avail={}
    local=locate(found)
    missing=[]
    for n,(v,meta) in enumerate(found.items(),1):
        progress('media',n-1,len(found),f'Vídeo {n} de {len(found)}')
        note(f'Vídeo {n} de {len(found)} | '+meta['titulo'][:96])
        source=meta.get('url',link(v))
        try:
            space()
            avail[v]=convert(v,source,local)
            note(f'{v} pronto | {avail[v].stat().st_size/MiB:.1f} MB')
        except URLError as error:
            note('Pendente: '+v+' | '+str(error))
            missing.append(source)
        except OSError as error:
            if error.errno is not None or getattr(error,'winerror',None) is not None or 'Espaço livre insuficiente' in str(error):raise
            note('Pendente: '+v+' | '+str(error))
            missing.append(source)
        except Exception as error:
            note('Pendente: '+v+' | '+str(error))
            missing.append(source)
    Path('pendentes.txt').write_text('\n'.join(missing),encoding='utf8')
    if missing:raise ValueError('Há vídeos pendentes. O progresso foi salvo. Veja diagnostico_videos.txt e repita com a mesma URL.')
    progress('media',len(found),len(found),'Vídeos concluídos')
    return avail

def source_of(t,base):
    src=t.get('data-src') or t.get('src') or t.get('href') or t.get('data-url') or ''
    if t.name=='video' and not src:
        child=t.select_one('source[src]')
        if child:src=child['src']
    return normalize(src,base) if src else ''
def identify(t,base):
    u=source_of(t,base)
    vs=ids(u)
    if vs:return vs[0],None
    if re.fullmatch(ID,t.get('data-video-id','')):return t['data-video-id'],None
    if u and (t.name=='video' or re.search(r'\.(?:webm|mp4|mov|m4v)$',urlsplit(u).path,re.I)):
        return 'filme_'+digest(u),u
    return None,None
def direct(pages,found):
    for u,text in pages.items():
        soup=BeautifulSoup(text,'html.parser')
        base=normalize(soup.base.get('href',''),u) if soup.base else u
        for t in soup.select('video,a[href],iframe'):
            v,src=identify(t,base)
            if not v:continue
            meta=found.setdefault(v,{'titulo':t.get('title') or t.get_text(' ',strip=True) or (soup.title.text if soup.title else v),'paginas':[]})
            if src:meta['url']=src
            if u not in meta['paginas']:meta['paginas'].append(u)
def assemble(pages,alias,found,warnings):
    entries={}
    names={u:('index.html' if not i else f'p{i}.html') for i,u in enumerate(pages)}
    names.update({u:names[real] for u,real in alias.items() if real in names})
    saved={}
    def asset(u):
        if not u:return ''
        if u in saved:return saved[u]
        saved[u]=''
        try:
            space(40*MiB)
            data,kind,actual,enc=fetch(u,32*MiB)
            if kind not in ('image/png','image/jpeg','image/gif','image/webp','application/pdf'):
                raise ValueError('tipo não arquivado: '+kind)
            ext=mimetypes.guess_extension(kind) or '.bin'
            key='obj_'+digest(u)+ext
            f=tmp/key
            f.write_bytes(data);entries[key]=(key,kind,f)
            saved[u]=key
        except Exception as e:warnings.append(f'Recurso | {u} | {e}')
        return saved[u]
    def insert_video(v):
        return BeautifulSoup(f'<video class="zim-video" controls playsinline preload="metadata" src="{v}.webm"></video>','html.parser')
    for i,(u,txt) in enumerate(pages.items()):
        progress('recursos',i,len(pages),f'Página {i+1} de {len(pages)}')
        note('Preparando '+names[u])
        s=BeautifulSoup(txt,'html.parser')
        title=s.title.get_text(' ',strip=True) if s.title else u
        base=normalize(s.base.get('href',''),u) if s.base else u
        root=s.body or s
        for t in root.select('script,style,object,embed,template,link,meta,base,head,input,button,textarea,select,track,svg,math'):t.decompose()
        for t in root.select('form,noscript'):t.unwrap()
        seen=set()
        for t in list(root.find_all(True)):
            if not t.name or not t.parent:continue
            url=source_of(t,base)
            v,_=identify(t,base)
            if v in found and t.name in ('iframe','video','a','div','img'):
                seen.add(v)
                if t.name=='a' and t.get_text(strip=True):t.insert_before(t.get_text(' ',strip=True))
                t.replace_with(insert_video(v));continue
            if t.name=='iframe':
                if sheeturl(url):
                    try:
                        table=sheet(fetch(sheeturl(url))[0])
                        t.replace_with(BeautifulSoup(table,'html.parser'));continue
                    except Exception as e:warnings.append(f'Planilha | {url} | {e}')
                warnings.append('Quadro externo não capturado | '+url)
                t.replace_with('Conteúdo externo indisponível offline.');continue
            if t.name=="source":t.decompose();continue
            if t.name in ("video","audio"):
                warnings.append('Mídia indisponível | '+u);t.decompose();continue
            if t.name not in {'article','section','div','span','p','h1','h2','h3','h4','h5','h6','main','header','footer','nav','aside','a','img','figure','figcaption','ul','ol','li','dl','dt','dd','table','caption','thead','tbody','tfoot','tr','td','th','strong','em','b','i','u','s','br','hr','pre','code','blockquote','small','sup','sub','details','summary','time','mark','wbr','picture'}:
                t.unwrap();continue
            attrs={k:t[k] for k in ('id','alt','title','colspan','rowspan','width','height','open','dir','start') if k in t.attrs}
            if t.name=='img':
                raw=t.get('src','')
                ref=raw if raw.startswith(('data:image/png;','data:image/jpeg;','data:image/webp;')) else asset(url)
                if not ref:t.replace_with(t.get('alt',''));continue
                attrs['src']=ref
            if t.name=='a' and url:
                frag=urldefrag(t.get('href',''))[1]
                ref=names.get(url,'')
                if not ref and urlsplit(url).path.lower().endswith(('.pdf','.jpg','.png','.jpeg','.webp')):ref=asset(url)
                if ref:attrs['href']=ref+('#'+frag if frag else '')
            t.attrs=attrs
        for v,d in found.items():
            if u in d['paginas'] and v not in seen:root.append(insert_video(v))
        head='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'self\' data:; script-src \'none\'; style-src \'self\' \'unsafe-inline\'; connect-src \'none\'; object-src \'none\'; frame-src \'none\'; form-action \'none\'; base-uri \'none\'"><title>'+esc(title)+'</title>'
        style='<style>html,body{overflow:auto!important;height:auto!important}img{max-width:100%}.zim-video{width:100%!important;display:block!important;max-height:85vh;background:black;position:relative;z-index:1}.scroll{overflow:auto}td,th{padding:7px;border:1px solid #999}#zim-links{display:flex;gap:20px;padding:14px;background:#164736;font:16px sans-serif;position:relative;z-index:99999}#zim-links a{color:white}</style>'
        body='<nav id="zim-links"><a href="index.html">Início</a><a href="sumario.html">Índice offline</a></nav>'+root.decode_contents()
        entries[names[u]]=(title,'text/html',(head+style+'</head><body>'+body+'</body></html>').encode())
    toc='<!doctype html><meta charset="utf-8"><title>Índice offline</title><main style="font:18px/1.7 system-ui;max-width:850px;margin:4% auto"><h1>Índice offline</h1><ol>'
    for u in pages:toc+=f'<li><a href="{names[u]}">{esc(entries[names[u]][0])}</a></li>'
    toc+='</ol><h2>Vídeos</h2>'
    for v,d in found.items():toc+=f'<p><a href="{names[d["paginas"][0]]}">{esc(d["titulo"])}</a></p>'
    entries['sumario.html']=('Índice offline','text/html',(toc+'</main>').encode())
    return entries

def pack(start,entries,movies,warnings):
    for v,f in movies.items():entries[v+'.webm']=(v,'video/webm',f)
    title=entries['index.html'][0][:85] or urlsplit(start).hostname
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:5]
    target=DEST/(re.sub('[^a-zA-Z0-9.-]','_',urlsplit(start).hostname)[:55]+'_WebM'+('_parcial' if warnings else '')+'_'+stamp+'.zim')
    partial=tmp/'montagem.tmp'
    if partial.is_file():partial.unlink()
    size=sum(f.stat().st_size if isinstance(f,Path) else len(f) for _,_,f in entries.values())
    space(size+max(100*MiB,size//10))
    note('Montando o ZIM e gerando índice de busca...')
    with Creator(partial).config_indexing(True,'por').config_nbworkers(2) as z:
        z.set_mainpath('index.html')
        for k,val in dict(Name='site-'+digest(start),Title=title+' • Offline',Language='por',Description='Páginas para leitura offline',Date=datetime.date.today().isoformat(),Source=start,Creator=urlsplit(start).hostname,Publisher='Edição pessoal',Tags='_category:other;_ftindex:yes;_videos:'+('yes' if movies else 'no')).items():z.add_metadata(k,val)
        z.add_illustration(ICON,48)
        for i,(name,(label,mime,data)) in enumerate(entries.items()):
            if i%15==0:progress('montagem',i,len(entries),f'Gravando item {i+1} de {len(entries)}')
            space()
            z.add_item(Entry(name,label,mime,data.resolve() if isinstance(data,Path) else data))
    def verify():
        a=Archive(partial)
        if not a.check() or a.main_entry.get_item().path!='index.html' or a.entry_count!=len(entries):raise ValueError('Erro de integridade no ZIM')
        refs=set()
        for name,(_,mime,data) in entries.items():
            obj=a.get_entry_by_path(name).get_item()
            if obj.size!=(data.stat().st_size if isinstance(data,Path) else len(data)):raise ValueError('Tamanho incorreto: '+name)
            if mime=='text/html':
                s=BeautifulSoup(bytes(obj.content).decode(),'html.parser')
                for t in s.select('[src],[href],[poster]'):
                    for k in ('href','src','poster'):
                        ref=t.get(k,'').split('#')[0]
                        if ref and not ref.startswith('data:') and ref not in entries:raise ValueError('Link sem destino: '+ref[:100])
                refs.update(t['src'] for t in s.select('video[src]'))
            if mime=='video/webm':
                if obj.mimetype!='video/webm' or hashlib.sha256(obj.content).digest()!=filehash(data):raise ValueError('Vídeo divergente: '+name)
        if refs!={v+'.webm' for v in movies}:raise ValueError('Falha ao conferir os players nas páginas.')
        note(f'Integridade confirmada. {len(refs)} vídeos nas páginas. Busca interna: '+('sim' if a.has_fulltext_index else 'não'))
    progress('verificacao',0,0,'Conferindo páginas, mídia e integridade')
    verify()
    partial.rename(target)
    return target.resolve()
def main():
    import argparse
    global tmp, DEST
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',required=True)
    parser.add_argument('--dest',required=True,type=Path)
    args=parser.parse_args()
    raw=args.url.strip()
    if not raw:raise ValueError('Informe o endereço do site.')
    start=normalize(raw if '://' in raw else 'https://'+raw)
    if not start:raise ValueError('Informe uma URL HTTP ou HTTPS válida, sem usuário ou senha.')
    DEST=args.dest.resolve(strict=True)
    if not DEST.is_dir():raise ValueError('Selecione uma pasta existente.')
    host=re.sub('[^a-zA-Z0-9.-]','-',urlsplit(start).hostname)[:55]
    root=DEST/'.SiteParaZIM'
    root.mkdir(exist_ok=True)
    if root.resolve().parent!=DEST:raise ValueError('Pasta de trabalho redirecionada.')
    work=root/('publico-'+host+'-'+digest(start)[:8])
    work.mkdir(exist_ok=True)
    if work.resolve().parent!=root:raise ValueError('Pasta de trabalho redirecionada.')
    with (work/'em_uso.lock').open('a+b') as lock:
        if os.name=='nt':
            import msvcrt
            lock.seek(0)
            try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise ValueError('Este site já está sendo processado nesta pasta.')
        else:
            import fcntl
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise ValueError('Este site já está sendo processado nesta pasta.')
        return generate(start,host,work)

def generate(start,host,work):
    global tmp
    os.chdir(work)
    Path('videos').mkdir(exist_ok=True)
    marker=Path('retomar_v3.txt')
    key=marker.read_text().strip() if marker.exists() else ''
    if not re.fullmatch('[a-f0-9]{32}',key):
        key=uuid.uuid4().hex
        marker.write_text(key)
    tmp=work/('temporarios_'+key)
    if tmp.is_symlink() or tmp.resolve().parent!=work.resolve():raise ValueError('Pasta temporária inválida.')
    tmp.mkdir(exist_ok=True)
    startlog()
    space()
    progress('site',0,0,'Lendo páginas e localizando vídeos')
    pages,alias,found,warnings=crawl(start)
    direct(pages,found)
    Path('links.txt').write_text(''.join(meta.get('url',link(v))+'\n' for v,meta in found.items()),encoding='utf8')
    Path('mapa.json').write_text(json.dumps(found,ensure_ascii=False,indent=2),encoding='utf8')
    note(f'{len(pages)} páginas e {len(found)} vídeos detectados.')
    progress('recursos',0,0,'Preparando recursos para uso offline')
    entries=assemble(pages,alias,found,warnings)
    for w in warnings:note('Aviso: '+w)
    progress('media',0,len(found),'Baixando e convertendo os vídeos disponíveis')
    movies=download(found)
    progress('montagem',0,0,'Montando o ZIM e gerando o índice')
    dest=pack(start,entries,movies,warnings)
    note('ZIM parcial. Confira os avisos no relatório.' if warnings else 'ZIM gerado e verificado.')
    try:
        shutil.copyfile(LOG,dest.with_suffix('.txt'))
        if tmp.resolve().parent==work.resolve() and not tmp.is_symlink():
            shutil.rmtree(tmp)
            marker.unlink()
    except OSError as e:print('ZIM preservado. Aviso de limpeza ou relatório:',e)
    progress('parcial' if warnings else 'concluido',1,1,str(dest))
    return dest

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:sys.exit('Interrompido. Repita com o mesmo link para retomar.')
    except Exception as e:
        msg='Falha: '+str(e)
        if 'tmp' in globals():
            try:note(msg)
            except Exception:pass
            print('Pasta de diagnóstico:',Path.cwd())
        sys.exit(msg)
