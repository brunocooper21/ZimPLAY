import math

import os,sys,re,json,shutil,subprocess,datetime,html,io,base64,hashlib,time,uuid
from html import escape as esc
from pathlib import Path
from collections import deque
from urllib.parse import urlsplit,urldefrag,urljoin,quote,unquote
from urllib.request import Request,HTTPRedirectHandler,build_opener
from urllib.error import URLError
from bs4 import BeautifulSoup,SoupStrainer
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
def form_url(url):
    if not url:return False
    p=urlsplit(url);host=(p.hostname or '').lower();path=unquote(p.path).lower()
    if host in {'forms.gle','forms.office.com','forms.office365.com','forms.cloud.microsoft','form.jotform.com','submit.jotform.com','tally.so','form.typeform.com','www.surveymonkey.com'} or host.endswith('.typeform.com'):
        return True
    if host=='docs.google.com' and path.startswith('/forms/'):return True
    if host=='www.google.com' and path=='/url':
        from urllib.parse import parse_qs
        embedded=parse_qs(p.query).get('q',[''])[0]
        return (urlsplit(embedded).hostname or '').lower() in {'docs.google.com','forms.gle'} and ('/forms/' in embedded or 'forms.gle/' in embedded)
    return False

def page_content(text,page):
    s=BeautifulSoup(text,'html.parser')
    base=normalize(s.base.get('href',''),page) if s.base else page
    title=s.title.get_text(' ',strip=True) if s.title else page
    chrome='nav,[role=navigation],[role=banner],[role=search],header#atIdViewHeader'
    nav=s.select(chrome)
    nav_urls=[a['href'] for n in nav for a in n.select('a[href]') if not form_url(normalize(a['href'],base))]
    root=s.select_one('main')
    if root is None:
        anchor=s.select_one('[role=main]')
        # Google Sites marks the title inside the first section, not the whole article.
        if s.select_one('header#atIdViewHeader') and anchor and anchor.find_parent('section'):
            root=anchor.find_parent('section').parent
        if root is None:root=anchor or s.body or s
    omitted=0
    for t in list(root.select(chrome+', [hidden], [aria-hidden=true], form, [role=form], iframe, a[href]')):
        if not t.name or not t.parent:continue
        url=source_of(t,base)
        form=t.name=='form' or t.get('role')=='form' or ((t.name in {'iframe','a'}) and form_url(url))
        if t.name=='iframe' and not form:
            label=' '.join([t.get('aria-label',''),t.get('title','')])
            form=bool(re.search(r'formul[aá]rio|google forms|microsoft forms',label,re.I))
        if form:
            omitted+=1
            t.decompose()
        elif t.name not in {'iframe','a'}:
            t.decompose()
    return root,base,title,omitted,nav_urls

def info(txt,page,found):
    root,base,title,_,nav_urls=page_content(txt,page)
    for t in root.select('[src],[href],[data-src],[data-url],[data-video-id]'):
        if not t.name:continue
        # Only preserve supported passive media, never a URL found in a script or form.
        v,src=identify(t,base)
        if not v:continue
        label=t.get('aria-label') or t.get('title') or t.get_text(' ',strip=True) or title
        meta=found.setdefault(v,{'titulo':label[:220],'paginas':[]})
        if src:meta['url']=src
        if page not in meta['paginas']:meta['paginas'].append(page)
    return [normalize(t['href'],base) for t in root.select('a[href]')]+[normalize(u,base) for u in nav_urls]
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
PROGRESS_PREFIX = ''
def progress(stage, done=0, total=0, detail=''):
    if PROGRESS_TOKEN:
        if stage not in ('concluido','parcial'):detail=PROGRESS_PREFIX+detail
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
def local_geometry(path):
    proc=subprocess.run([FF,'-nostdin','-hide_banner','-protocol_whitelist','file,pipe','-i',str(path.resolve())],
                        capture_output=True,timeout=45,creationflags=NO_WINDOW)
    lines=proc.stderr.decode('utf8','replace').splitlines()
    for i,line in enumerate(lines):
        if 'Video:' not in line or 'attached pic' in line.lower():continue
        match=re.search(r', ([1-9]\d*)x([1-9]\d*)(?=[ ,\[])',line)
        if not match:continue
        w,h=map(int,match.groups())
        rotated=False
        for detail in lines[i+1:]:
            if 'Stream #' in detail:break
            deg=re.search(r'rotation of (-?[0-9.]+) degrees',detail)
            if deg and abs(float(deg[1])%180-90)<0.5:rotated=True
        return (h,w) if rotated else (w,h)
    raise ValueError('Não foi possível identificar a resolução do vídeo local.')

def convert_local(key,original):
    dimensions=local_geometry(original)
    w,h=dimensions
    vc,ac,d=probe(original)
    if not vc or not math.isfinite(d) or d<=0:raise ValueError('Vídeo local indisponível ou incompleto.')
    original_size=original.stat().st_size
    if original.suffix.lower()=='.webm' and vc in ('vp8','vp9') and ac in ('','opus','vorbis'):
        note(f'Pasta local: {w}×{h}, WebM original reaproveitado ({original_size/MiB:.2f} MiB).')
        return original
    ready=tmp/(key+'.taxa-original-v1.webm')
    if ready.exists() and valid_local_conversion(ready,dimensions,d,bool(ac)):
        return ready
    # Base the budget on the entire source (including audio). Reserve 5% for
    # container overhead and rate-control variation; do not pad quiet segments.
    source_rate=round(original_size*8/d)
    budget=int(source_rate*.95)
    audio=max(6000,min(96000,budget//8)) if ac else 0
    rate=max(4000,min(32000000,budget-audio))
    space(int(d*(rate+audio)/8))
    part=tmp/(key+'.convertendo-taxa-original-v1.webm')
    cmd=[FF,'-nostdin','-loglevel','error','-xerror','-y','-threads','2','-protocol_whitelist','file,pipe','-i',str(original.resolve()),
         '-map','0:V:0','-map','0:a:0?','-c:v','libvpx','-threads','2','-deadline','realtime','-cpu-used','8',
         '-b:v',str(rate),'-maxrate',str(rate),'-bufsize',str(rate*2),'-crf','16','-pix_fmt','yuv420p']
    if ac:cmd+=['-c:a','libopus','-b:a',str(audio)]
    cmd+=['-cluster_time_limit','2000',str(part)]
    note(f'Pasta local: {w}×{h}; origem {source_rate/1000:.0f} kb/s; meta de vídeo e áudio {(rate+audio)/1000:.0f} kb/s.')
    run(cmd)
    if not valid_local_conversion(part,dimensions,d,bool(ac)):
        raise ValueError('Vídeo local: resolução, duração ou formato final não conferem.')
    note(f'Pasta local: {original_size/MiB:.2f} MiB → {part.stat().st_size/MiB:.2f} MiB em WebM.')
    part.replace(ready)
    return ready

def valid_local_conversion(path,dimensions,duration,has_audio):
    vc,ac,actual=probe(path)
    return vc=='vp8' and ac==('opus' if has_audio else '') and abs(duration-actual)<=max(1,duration*.001) and local_geometry(path)==dimensions

def download(found,reuse=None):
    avail={}
    local=locate(found)
    missing=[]
    for n,(v,meta) in enumerate(found.items(),1):
        progress('media',n-1,len(found),f'Vídeo {n} de {len(found)}')
        note(f'Vídeo {n} de {len(found)} | '+meta['titulo'][:96])
        source=meta.get('url',link(v))
        try:
            space()
            cached=reuse.get((v,source)) if reuse is not None else None
            if cached is not None and cached.is_file():
                avail[v]=cached
                note('Reaproveitando vídeo já verificado para a outra versão.')
            else:
                avail[v]=convert(v,source,local)
                if reuse is not None:reuse[(v,source)]=avail[v]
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
    for u,text in pages.items():info(text,u,found)

def navigation_order(pages,alias):
    home=next(iter(pages))
    menu_path=next((u for u in pages if urlsplit(u).path.rstrip('/').lower() in {'/modulos','/m%C3%B3dulos'.lower(),'/modules'}),None)
    leading=menu_path or home
    root,base,_,_,_=page_content(pages[leading],leading)
    selected={}
    for a in root.select('a[href]'):
        link=normalize(a['href'],base);dest=alias.get(link,link)
        if dest not in pages or dest in {home,menu_path}:continue
        label=a.get_text(' ',strip=True) or a.get('aria-label','')
        if label:selected.setdefault(dest,label)
    # The entry URL stays the home; the visible module listing, not the crawl order, comes next.
    ordered=list(dict.fromkeys([home]+([menu_path] if menu_path and menu_path!=home else [])+list(selected)+list(pages)))
    media_pages={u:i for i,u in enumerate(ordered)}
    return ordered,selected,media_pages

def assemble(pages,alias,found,warnings):
    entries={}
    ordered,labels,media_pages=navigation_order(pages,alias)
    titles={}
    for u,txt in pages.items():
        # Keep only the title strings between pages; do not retain parsed DOMs in memory.
        header=BeautifulSoup(txt,'html.parser',parse_only=SoupStrainer('title'))
        titles[u]=header.title.get_text(' ',strip=True) if header.title else u
    names={u:('index.html' if not i else f'p{i}.html') for i,u in enumerate(pages)}
    names.update({u:names[real] for u,real in alias.items() if real in names})
    saved={}
    def asset(u):
        if not u or form_url(u):return ''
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
        root,base,title,omitted,_=page_content(txt,u)
        if omitted:note(f'{omitted} formulário(s) ou link(s) de formulário omitido(s) por opção de exportação.')
        for t in root.select('script,style,object,embed,template,link,meta,base,head,input,button,textarea,select,track,svg,math'):t.decompose()
        for t in root.select('noscript'):t.unwrap()
        seen=set()
        for t in list(root.find_all(True)):
            if not t.name or not t.parent:continue
            url=source_of(t,base)
            v,_=identify(t,base)
            if v in found and t.name in ('iframe','video','a','div','img'):
                if v in seen:t.decompose();continue
                seen.add(v)
                if t.name=='a' and t.get_text(strip=True):t.insert_before(t.get_text(' ',strip=True))
                t.replace_with(insert_video(v));continue
            if t.name=='iframe':
                if sheeturl(url):
                    try:
                        table=sheet(fetch(sheeturl(url))[0])
                        t.replace_with(BeautifulSoup(table,'html.parser'));continue
                    except Exception as e:warnings.append(f'Planilha | {url} | {e}')
                note('Quadro externo não compatível omitido por opção de exportação.')
                t.decompose();continue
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
        link_items=''.join(f'<li><a href="{names[p]}"'+(' aria-current="page"' if p==u else '')+'>'+esc(labels.get(p,titles[p]))+'</a></li>' for p in ordered[1:])
        sidebar='<nav class="side" aria-label="Módulos"><strong>Navegação</strong><ul>'+link_items+'</ul></nav>'
        top='<div class="top"><strong>'+esc(titles[ordered[0]])+'</strong><a href="index.html">Início</a><a href="sumario.html">Índice offline</a><span>Offline</span></div>'
        cards=''
        if u==ordered[0] and labels:
            cards='<section class="modules"><h2>Módulos</h2><div class="cards">'+''.join(f'<a href="{names[p]}"><span>{n:02d}</span>{esc(label)}</a>' for n,(p,label) in enumerate(labels.items(),1))+'</div></section>'
        body=top+'<div class="layout">'+sidebar+'<main class="content">'+root.decode_contents()+cards+'</main></div>'
        entries[names[u]]=(title,'text/html',(head+OFFLINE_STYLE+'</head><body>'+body+'</body></html>').encode())
    toc='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Índice offline</title>'+OFFLINE_STYLE+'<main class="content"><p><a href="index.html">Início</a></p><h1>Índice offline</h1><ol>'
    for u in ordered:toc+=f'<li><a href="{names[u]}">{esc(labels.get(u,entries[names[u]][0]))}</a></li>'
    toc+='</ol><h2>Vídeos</h2>'
    for v,d in sorted(found.items(),key=lambda item:min((media_pages.get(p,len(pages)) for p in item[1]['paginas']),default=len(pages))):
        p=next((p for p in ordered if p in d['paginas']),None)
        if p:toc+=f'<p><a href="{names[p]}">{esc(d["titulo"])}</a></p>'
    entries['sumario.html']=('Índice offline','text/html',(toc+'</main></html>').encode())
    return entries

OFFLINE_STYLE='<style>\n*{box-sizing:border-box}body{margin:0;color:#203b31;background:#f6f8f5;font:17px/1.65 system-ui,sans-serif}\na{color:#216444}a:focus-visible{outline:3px solid #da9600;outline-offset:3px}\n.top{display:flex;flex-wrap:wrap;align-items:center;gap:16px;padding:14px 28px;background:#183e32;color:#fff}\n.top strong{margin-right:auto;font-size:21px}.top a{color:#fff}.top span{color:#c9e7d4;font-size:15px}\n.layout{display:grid;grid-template-columns:minmax(175px,240px) minmax(0,1fr);min-height:90vh}\n.side{padding:20px 16px;background:#eaf2eb}.side ul{list-style:none;padding:0;margin:14px 0}.side li{margin:5px 0}.side a{display:block;padding:5px 9px;text-decoration:none}.side a:hover,.side [aria-current]{background:#dceadd;border-radius:5px}\n.content{width:100%;max-width:1120px;margin:0 auto;padding:26px clamp(16px,3vw,45px);overflow-wrap:anywhere;background:#fff}\n.content h1,.content h2{line-height:1.25;color:#1b4833}.content img{max-width:100%;height:auto}\n.zim-video{width:100%;display:block;max-height:78vh;background:#10251b;margin:12px 0 24px}.scroll{overflow:auto}td,th{padding:7px;border:1px solid #ceddd0}\n.modules{margin-top:26px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:12px}\n.cards a{display:flex;gap:14px;align-items:center;border:1px solid #ccddcf;padding:13px;border-radius:9px;text-decoration:none;font-weight:650}.cards span{padding:5px 10px;border-radius:6px;background:#e5f0e7}\n@media(max-width:680px){.layout{grid-template-columns:1fr}.side ul{display:flex;flex-wrap:wrap;gap:4px 9px}.top{padding:12px 16px}}\n</style>'

def sibling_module(name):
    # Windows launches Python in isolated mode (-I). Load only the sibling
    # shipped with this installation, not a module from the site/payload.
    import importlib.util
    spec=importlib.util.spec_from_file_location('zimplay_'+name, Path(__file__).resolve().with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def pack(start,entries,movies,warnings,faithful=False,folder=False,mobile=False):
    for v,f in movies.items():entries[v+'.webm']=(v,'video/webm',f)
    host='Pasta local' if folder else urlsplit(start).hostname
    title=entries['index.html'][0][:85] or host
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:5]
    target=DEST/((re.sub(r'[^\w.-]','_',title if folder else host)[:55] or 'Pasta')+('_Pasta' if folder else '_Celular_WebM' if mobile else '_WebM')+('_parcial' if warnings else '')+'_'+stamp+'.zim')
    partial=tmp/'montagem.tmp'
    if partial.is_file():partial.unlink()
    size=sum(f.stat().st_size if isinstance(f,Path) else len(f) for _,_,f in entries.values())
    space(size+max(100*MiB,size//10))
    note('Montando o ZIM e gerando índice de busca...')
    with Creator(partial).config_indexing(True,'por').config_nbworkers(2) as z:
        z.set_mainpath('index.html')
        for k,val in dict(Name='site-'+digest(start),Title=title+' • Offline',Language='por',Description='Páginas para leitura offline',Date=datetime.date.today().isoformat(),Source='Pasta local' if folder else start,Creator=host,Publisher='Edição pessoal',Tags='_category:other;_ftindex:yes;_videos:'+('yes' if movies else 'no')).items():z.add_metadata(k,val)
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
    if faithful:
        fiel=sibling_module('fiel')
        fiel.verify_official(partial,sys.modules[__name__])
    partial.rename(target)
    return target.resolve()
def main():
    import argparse
    global tmp, DEST
    parser=argparse.ArgumentParser()
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--url')
    source.add_argument('--source-folder',type=Path)
    parser.add_argument('--dest',required=True,type=Path)
    parser.add_argument('--faithful',action='store_true')
    device=parser.add_mutually_exclusive_group()
    device.add_argument('--mobile',action='store_true',help='Captura Fiel para celular')
    device.add_argument('--both',action='store_true',help='Gera PC e celular em sequência')
    parser.add_argument('--compare-preview',action='store_true')
    parser.add_argument('--pages',type=int,default=50,choices=range(1,101),metavar='1-100')
    parser.add_argument('--exemplo-sem-video',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--exemplo-pagina',action='append',default=[],help=argparse.SUPPRESS)
    args=parser.parse_args()
    if (args.mobile or args.both) and (not args.faithful or args.source_folder):parser.error("--mobile e --both requerem --faithful com URL")
    if args.source_folder:
        args.source_folder=args.source_folder.resolve(strict=True)
        if not args.source_folder.is_dir():raise ValueError('Selecione uma pasta de origem existente.')
        start=str(args.source_folder)
        host='pasta'
    else:
        raw=args.url.strip()
        if not raw:raise ValueError('Informe o endereço do site.')
        start=normalize(raw if '://' in raw else 'https://'+raw)
        if not start:raise ValueError('Informe uma URL HTTP ou HTTPS válida, sem usuário ou senha.')
        host=re.sub('[^a-zA-Z0-9.-]','-',urlsplit(start).hostname)[:55]
    DEST=args.dest.resolve(strict=True)
    if not DEST.is_dir():raise ValueError('Selecione uma pasta existente.')
    if args.source_folder and DEST.is_relative_to(args.source_folder):
        raise ValueError('Escolha uma pasta de destino fora da pasta de origem, para não importar os próprios relatórios e temporários.')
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
        return generate(start,host,work,args)

def generate(start,host,work,args):
    global tmp, PROGRESS_PREFIX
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
    clips={}
    if args.source_folder:
        entries,movies,warnings=sibling_module('pasta').collect(args.source_folder,sys.modules[__name__])
        for w in warnings:note('Aviso: '+w)
        dest=pack(start,entries,movies,warnings,faithful=True,folder=True)
        return finish(dest,warnings,marker,work)
    if args.both:
        reuse={}
        paths=[]
        try:
            for i,mobile in enumerate((False,True),1):
                args.mobile=mobile
                PROGRESS_PREFIX=f'{i}/2 {"Celular" if mobile else "PC"} | '
                if i==2:startlog()
                note(PROGRESS_PREFIX+'Gerando arquivo')
                progress('site',0,0,'Lendo páginas e localizando vídeos')
                paths.append(generate_site(start,work,marker,args,cleanup=mobile,reuse=reuse))
            return tuple(paths)
        finally:PROGRESS_PREFIX=''
    return generate_site(start,work,marker,args)

def generate_site(start,work,marker,args,cleanup=True,reuse=None):
    clips={}
    if args.faithful:
        fiel=sibling_module('fiel')
        seeds=tuple(normalize(u,start) for u in args.exemplo_pagina)
        entries,found,warnings,clips=fiel.collect(start,tmp,sys.modules[__name__],args.pages,
             compare=args.compare_preview,demo=args.exemplo_sem_video,seeds=seeds,mobile=args.mobile)
        note(f'{sum(k.endswith(".html") for k in entries)-1} páginas em modo Fiel e {len(found)} vídeos para empacotar.')
    else:
        pages,alias,found,warnings=crawl(start)
        direct(pages,found)
        order,_,page_order=navigation_order(pages,alias)
        found=dict(sorted(found.items(),key=lambda item:min((page_order.get(p,len(order)) for p in item[1]['paginas']),default=len(order))))
        note(f'{len(pages)} páginas e {len(found)} vídeos detectados.')
        progress('recursos',0,0,'Preparando recursos para uso offline')
        entries=assemble(pages,alias,found,warnings)
    Path('links.txt').write_text(''.join(meta.get('url',link(v))+'\n' for v,meta in found.items()),encoding='utf8')
    Path('mapa.json').write_text(json.dumps(found,ensure_ascii=False,indent=2),encoding='utf8')
    for w in warnings:note('Aviso: '+w)
    progress('media',0,len(found),'Baixando e convertendo os vídeos disponíveis')
    movies=download(found,reuse=reuse)
    progress('montagem',0,0,'Montando o ZIM e gerando o índice')
    dest=pack(start,entries,movies,warnings,faithful=args.faithful,mobile=args.mobile)
    if clips:
        progress('verificacao',0,0,'Preparando imagens de comparação do ZIM')
        try:fiel.compare(dest,clips,sys.modules[__name__],mobile=args.mobile)
        except Exception as e:note('ZIM preservado. Não foi possível salvar toda a prévia: '+str(e).splitlines()[0])
    return finish(dest,warnings,marker,work,cleanup=cleanup)

def finish(dest,warnings,marker,work,cleanup=True):
    note('ZIM parcial. Confira os avisos no relatório.' if warnings else 'ZIM gerado e verificado.')
    try:
        shutil.copyfile(LOG,dest.with_suffix('.txt'))
        if cleanup and tmp.resolve().parent==work.resolve() and not tmp.is_symlink():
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
