"""Captura de aparência em navegador, sem código ativo na cópia offline."""
import base64
import html
import os
import re
import shutil
import subprocess
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit, urldefrag

CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""", re.I)
CSS_IMPORT = re.compile(r"""(@import\s+)(["'])(.*?)\2""", re.I)
PASSIVE = {'image/png','image/jpeg','image/webp','image/gif','image/avif','image/svg+xml','image/x-icon',
           'image/vnd.microsoft.icon','text/css','font/woff2','font/woff','font/ttf','font/otf',
           'application/font-woff','application/vnd.ms-fontobject','application/pdf'}
IGNORE = re.compile(r'logout|signout|wp-admin|wp-login|add-to-cart|/login(?:[/?#]|$)|/cadastro(?:[/?#]|$)|/delete(?:[/?#]|$)|/unsubscribe',re.I)
FORM_WORD = re.compile(r'\bformul[aá]rios?\b|google forms|microsoft forms',re.I)
ASSET_MAX=12*1024*1024
TOTAL_MAX=96*1024*1024
VIEWPORT={'width':1366,'height':900}
MOBILE_VIEWPORT={'width':390,'height':844}
MOBILE_STYLE="""
html, body { width:auto !important; min-width:0 !important; max-width:100% !important; }
:where(main, article, section, aside, header, footer, nav, div, figure, p, ul, ol) {
  box-sizing:border-box !important; min-width:0 !important; max-width:100% !important;
  overflow-wrap:anywhere;
}
[data-zim-mobile-stack] { grid-template-columns:minmax(0,1fr) !important; }
[data-zim-mobile-wrap] { flex-wrap:wrap !important; }
:where(img,video,svg,canvas) { max-width:100% !important; height:auto !important; }
video { min-height:0 !important; object-fit:contain !important; }
table { display:block !important; max-width:100% !important; overflow-x:auto !important; }
pre { max-width:100% !important; overflow-x:auto !important; }
"""
CSP="default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; media-src 'self'; form-action 'none'; base-uri 'none'"
BLOCK_ONLINE = {"xhr","fetch","websocket","eventsource","media","manifest","object","ping","other"}

def browser_start(p, network=False):
    for channel in ('msedge','chrome','sistema',None):
        try:
            opts={'channel':channel} if channel in ('msedge','chrome') else {}
            if channel == 'sistema':
                if not shutil.which('chromium'):continue
                opts['executable_path']=shutil.which('chromium')
            if network and os.environ.get('ZIMPLAY_BROWSER_PROXY'):
                opts['proxy']={'server':os.environ['ZIMPLAY_BROWSER_PROXY']}
            return p.chromium.launch(**opts)
        except Exception:
            continue
    raise RuntimeError('O modo Fiel requer Microsoft Edge ou Google Chrome instalado e atualizado.')

def clean_ref(value,base,normalize,assets):
    value=value.strip()
    if value.startswith('#'):return value
    if re.fullmatch(r'data:(?:image/(?:png|jpeg|gif|webp|avif)|font/(?:woff|woff2));base64,[a-z0-9+/=]+',value,re.I) and len(value)<2100000:return value
    return assets.get(normalize(value,base),'')

def css_refs(value,base,normalize,assets):
    def ref(m):
        original=next((x for x in m.groups() if x is not None),'')
        key=clean_ref(original,base,normalize,assets)
        return 'url("'+(key or 'data:,')+'")'
    def imp(m):
        key=clean_ref(m[3],base,normalize,assets)
        return m[1]+'"'+(key or 'data:,')+'"'
    # Neutralize unarchived URLs; the document CSP is the second line of defense.
    # Files (including CSS) are all siblings, so relative links can share the same map.
    return CSS_IMPORT.sub(imp,CSS_URL.sub(ref,value))

def render(bs, url, names, assets, movie_ids, m, show_demo=False,mobile=False):
    from bs4 import BeautifulSoup
    base=m.normalize(bs.base.get('href',''),url) if bs.base else url
    if not base:base=url
    omitted=0
    players=set()
    def player(v, t=None):
        video=bs.new_tag('video')
        video.attrs={'controls':'','playsinline':'','preload':'metadata','src':v+'.webm','style':'width:100%;height:100%;min-height:220px;background:#152018;aspect-ratio:16/9;object-fit:contain'}
        box=bs.new_tag('div')
        if t:
            box.attrs={k:t[k] for k in ('class','id','style','width','height') if k in t.attrs}
        box.append(video)
        return box
    for t in list(bs.find_all(True)):
        if not t.name or not t.parent:continue
        name=t.name.lower()
        u=m.source_of(t,base)
        role=str(t.get('role','')).lower()
        label=' '.join(str(t.get(k,'')) for k in ('title','aria-label'))
        form=(name=='form' or role=='form' or m.form_url(u) or
              (name in ('a','iframe','object','embed') and bool(FORM_WORD.search(label))))
        if form:
            omitted+=1
            t.decompose()
            continue
        if name in ('iframe','video','audio','object','embed'):
            v,_=m.identify(t,base)
            if v in movie_ids and v not in players:
                box=player(v,t)
                if 'style' in box.attrs:box['style']=css_refs(box['style'],base,m.normalize,assets)
                t.replace_with(box)
                players.add(v)
            elif show_demo and v:
                box=bs.new_tag('div')
                box['style']='padding:1.5rem;background:#f2f5f2;color:#30473b;border:1px solid #bdcbc0'
                box.string='Prévia de layout • vídeo não incluído neste exemplo'
                t.replace_with(box)
            else:t.decompose()
            continue
        if name in ('script','noscript','base','template','input','textarea','select','track','source') or (name=='meta' and t.get('http-equiv')):
            t.decompose(); continue
        if mobile and name=='meta':
            t.decompose();continue
        if name=='link':
            if 'stylesheet' not in t.get('rel',[]) or u not in assets:
                t.decompose();continue
            media=t.get('media')
            t.attrs={'href':assets[u],'rel':'stylesheet'}
            if media:t['media']=media
            continue
        if name=='style':
            t.string=css_refs(t.get_text(),base,m.normalize,assets)
            continue
        attrs={}
        for k in ('id','class','style','lang','dir','role','title','alt','width','height','colspan','rowspan','scope','open','start','hidden','aria-label','aria-hidden','aria-current','tabindex','viewbox','d','fill','stroke','stroke-width','xmlns','x','y','x1','y1','x2','y2','cx','cy','r','rx','ry','points','transform','preserveaspectratio'):
            if k in t.attrs:attrs[k]=t[k]
        if mobile:
            for k in ('data-zim-mobile-stack','data-zim-mobile-wrap'):
                if k in t.attrs:attrs[k]=''
        if 'style' in attrs:attrs['style']=css_refs(attrs['style'],base,m.normalize,assets)
        if name=='img':
            raw=t.get('data-zim-current') or t.get('src','')
            key=clean_ref(raw,base,m.normalize,assets)
            if not key:
                # Keep original sizing and alternative text, but do not contact its origin.
                key=clean_ref(t.get('src',''),base,m.normalize,assets)
            if key:attrs['src']=key
        if name=='a':
            raw=t.get('href','')
            target,fragment=urldefrag(raw)
            ref=names.get(m.normalize(target,base)) if target else None
            if target and not ref:
                candidate=assets.get(m.normalize(target,base),'')
                ref=candidate or None
            if ref:attrs['href']=ref+('#'+fragment if fragment else '')
            elif not target and fragment:attrs['href']='#'+fragment
        t.attrs=attrs
    if not bs.head:
        head=bs.new_tag('head')
        (bs.html or bs).insert(0,head)
    if not bs.body:
        (bs.html or bs).append(bs.new_tag('body'))
    bs.head.insert(0,bs.new_tag('meta',attrs={'charset':'utf-8'}))
    bs.head.insert(1,bs.new_tag('meta',attrs={'http-equiv':'Content-Security-Policy','content':CSP}))
    if mobile:
        bs.head.insert(2,bs.new_tag('meta',attrs={'name':'viewport','content':'width=device-width, initial-scale=1'}))
        style=bs.new_tag('style');style.string=MOBILE_STYLE;bs.head.append(style)
    for v in sorted(movie_ids-players):bs.body.append(player(v))
    footer=bs.new_tag('p',attrs={'style':'clear:both;padding:12px;text-align:center'})
    link=bs.new_tag('a',attrs={'href':'sumario.html'})
    link.string='Índice das páginas salvas'
    footer.append(link)
    bs.body.append(footer)
    return ('<!doctype html>\n'+str(bs.html or bs)).encode('utf-8'),omitted

def playwright_api():
    try:
        from playwright.sync_api import sync_playwright
        return sync_playwright
    except ImportError as e:
        raise RuntimeError('Modo Fiel não instalado. Selecione Fiel e clique em Instalar dependências.') from e

def collect(start, work, m, limit, compare=False, demo=False, seeds=(),mobile=False):
    from bs4 import BeautifulSoup
    pages={}; alias={}; found={}; warnings=[]; assets={}; responses={}; clips={}
    sync_playwright=playwright_api()
    with sync_playwright() as pw:
        browser=browser_start(pw, network=True)
        ctx=browser.new_context(viewport=MOBILE_VIEWPORT if mobile else VIEWPORT,device_scale_factor=1,service_workers='block',accept_downloads=False)
        page=ctx.new_page()
        root=urlsplit(start).netloc
        def handle(route):
            req=route.request
            if req.method not in ('GET','HEAD') or m.form_url(req.url) or req.resource_type in BLOCK_ONLINE:
                return route.abort()
            if req.resource_type=='document' and (req.frame!=page.main_frame or urlsplit(req.url).netloc!=root or IGNORE.search(req.url)):
                return route.abort()
            route.continue_()
        ctx.route('**/*',handle)
        def response(r):
            if len(responses)<2500 and r.request.resource_type in ('image','stylesheet','font') and r.ok:
                responses[r.url]=r
        page.on('response',response)
        total=0
        def save_responses():
            nonlocal total
            for url,response in responses.items():
                if m.form_url(url) or not m.normalize(url) or m.normalize(url) in assets:continue
                headers=response.headers
                mime=headers.get('content-type','').split(';',1)[0].lower().strip()
                if mime not in PASSIVE:continue
                if headers.get('content-length','').isdigit() and int(headers['content-length'])>ASSET_MAX:
                    warnings.append('Recurso excedeu limite: '+url);continue
                try:
                    try:
                        data=response.body()
                    except Exception:
                        data,actual_mime,actual,_=m.fetch(url,ASSET_MAX)
                        if m.form_url(actual) or actual_mime!=mime:raise ValueError('tipo de recurso alterado')
                    if len(data)>ASSET_MAX or total+len(data)>TOTAL_MAX:
                        warnings.append('Recurso excedeu limite: '+url);continue
                    if mime=='image/svg+xml':
                        if len(data)>2*1024*1024:continue
                        from defusedxml.ElementTree import fromstring
                        from xml.etree.ElementTree import tostring
                        svg=fromstring(data)
                        for parent in svg.iter():
                            for child in list(parent):
                                if child.tag.rsplit('}',1)[-1].lower() in ('script','foreignobject','a','style','animate','set','image'):
                                    parent.remove(child)
                            for key,val in list(parent.attrib.items()):
                                simple=key.rsplit('}',1)[-1].lower()
                                if simple.startswith('on') or simple=='style' or (simple=='href' and not val.startswith('#')):
                                    del parent.attrib[key]
                                elif 'url(' in val.lower():
                                    parent.attrib[key]=css_refs(val,url,m.normalize,{})
                        data=tostring(svg,encoding='utf-8')
                    f=work/('rec_'+m.digest(url)+('.css' if mime=='text/css' else ''))
                    m.space(len(data))
                    f.write_bytes(data)
                    assets[m.normalize(url)]=(mime,f)
                    req=response.request
                    while req.redirected_from:
                        req=req.redirected_from
                        if not m.form_url(req.url):assets[m.normalize(req.url)]=(mime,f)
                    total+=len(data)
                except Exception as e:
                    warnings.append('Recurso não arquivado: '+url+' | '+str(e).splitlines()[0])
            responses.clear()
        queue=deque([start,*seeds])
        seen=set(queue)
        while queue and len(pages)<limit:
            u=queue.popleft()
            if urlsplit(u).netloc!=root or m.form_url(u) or IGNORE.search(u):continue
            m.progress('site',len(pages),limit,'Capturando o visual no navegador')
            try:
                r=page.goto(u,wait_until='domcontentloaded',timeout=25000)
                if not r or not r.ok or 'html' not in r.headers.get('content-type',''):raise RuntimeError('Página HTML não disponível')
                try:
                    page.wait_for_load_state('load',timeout=3500)
                except Exception:pass
                page.evaluate("""() => {
                  for (const img of document.images) img.loading='eager';
                }""")
                try:
                    page.wait_for_function("document.fonts.status === 'loaded' && [...document.images].slice(0,80).every(i=>i.complete)",timeout=2300)
                except Exception:pass
                actual=m.normalize(page.url)
                alias[u]=actual
                if actual in pages or urlsplit(actual).netloc!=root:continue
                page.evaluate("""() => {
                  for (const img of document.images) if(img.currentSrc) img.setAttribute('data-zim-current', img.currentSrc);
                  for (const e of document.querySelectorAll(`form,[role=form],iframe[src*='/forms/'],iframe[src*='forms.gle']`)) {
                    const box=e.closest('section');
                    if(box && !box.querySelector('img,video') && (box.innerText||'').length<200 && /formul|avalia|pesquisa/i.test(box.innerText)) box.remove();
                    else e.remove();
                  }
                }""")
                if mobile:
                    page.evaluate("""() => {
                      for (const e of document.querySelectorAll('main,article,section,aside,header,footer,nav,div,figure')) {
                        const style=getComputedStyle(e),box=e.getBoundingClientRect();
                        if(e.scrollWidth>e.clientWidth+4 || box.width>innerWidth+4) {
                          if(style.display.includes('grid')) e.setAttribute('data-zim-mobile-stack','');
                          if(style.display.includes('flex')) e.setAttribute('data-zim-mobile-wrap','');
                        }
                      }
                    }""")
                txt=page.content()
                if len(txt)>6_000_000 or len(txt)+sum(map(len,pages.values()))>35_000_000:
                    raise ValueError('Limite de conteúdo HTML atingido.')
                pages[actual]=txt
                seen.add(actual)
                refs=m.info(txt,actual,found)
                # Record direct links and passive media in rendered markup even if the
                # generic content-root heuristic fell inside a decorated header.
                dom=BeautifulSoup(txt,'html.parser')
                base=m.normalize(dom.base.get('href',''),actual) if dom.base else actual
                for t in dom.select('iframe,video,a[href]'):
                    if t.find_parent('form') or m.form_url(m.source_of(t,base)):continue
                    v,src=m.identify(t,base)
                    if v:
                        data=found.setdefault(v,{'titulo':(t.get('title') or t.get_text(strip=True) or 'Vídeo')[:220],'paginas':[]})
                        if actual not in data['paginas']:data['paginas'].append(actual)
                        if src:data['url']=src
                if compare and len(clips)<2:
                    shot=work/f'original-{len(pages):02d}.png'
                    try:
                        page.screenshot(path=shot,animations='disabled',timeout=8000)
                        clips[actual]=shot
                    except Exception as e:m.note('Não foi possível salvar o print original: '+str(e).splitlines()[0])
                save_responses()
                if not seeds:
                    for ref in refs:
                        if len(seen)>=limit*6:break
                        if not ref or ref in seen or urlsplit(ref).netloc!=root or m.form_url(ref) or IGNORE.search(ref):continue
                        if re.search(r'\.(?:zip|pdf|docx?|png|jpe?g|svg|css|js|xlsx?|mp4|webm|xml|exe|webp)$',urlsplit(ref).path,re.I):continue
                        seen.add(ref);queue.append(ref)
            except Exception as e:
                if not pages:raise RuntimeError('Captura fiel não conseguiu abrir a página inicial: '+str(e).splitlines()[0]) from e
                warnings.append('Página não capturada: '+u+' | '+str(e).splitlines()[0])
        if queue:warnings.append('Limite de páginas atingido; alguns links ficaram fora da cópia.')
        ctx.close()
        browser.close()
    names={url:'index.html' if index==0 else f'p{index}.html' for index,url in enumerate(pages)}
    names.update({u:names[v] for u,v in alias.items() if v in names})
    refs={u:f.name for u,(_,f) in assets.items()}
    entries={}
    for u,(mime,f) in assets.items():
        if f.name in entries:continue
        data=f
        if mime=='text/css':
            data=css_refs(f.read_text(encoding='utf8',errors='replace'),u,m.normalize,refs).encode()
        entries[f.name]=(f.name,mime,data)
    toc=[]
    for u,txt in pages.items():
        bs=BeautifulSoup(txt,'html.parser')
        title=bs.title.get_text(' ',strip=True) if bs.title else u
        movies={v for v,d in found.items() if u in d['paginas']} if not demo else set()
        data,omitted=render(bs,u,names,refs,movies,m,demo,mobile=mobile)
        entries[names[u]]=(title,'text/html',data)
        toc.append(f'<li><a href="{names[u]}">{html.escape(title)}</a></li>')
        if omitted:m.note(f'{omitted} formulário(s) ou link(s) de formulário excluído(s).')
    entries['sumario.html']=('Índice offline','text/html',('<!doctype html><meta charset="utf-8"><title>Índice offline</title><h1>Índice offline</h1><ol>'+''.join(toc)+'</ol>').encode())
    if mobile:
        entries['sumario.html']=('Índice offline','text/html',('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Índice offline</title><style>body{margin:16px;font:17px/1.5 system-ui;overflow-wrap:anywhere}li{margin:8px 0}</style><h1>Índice offline</h1><ol>'+''.join(toc)+'</ol>').encode())
    if demo: warnings.append('Prévia de layout: vídeos não estão incluídos.')
    return entries,found if not demo else {},warnings,{names[u]:f for u,f in clips.items()}

def verify_official(zim,m):
    tool=shutil.which('zimcheck')
    if not tool:
        m.note('zimcheck externo não encontrado; verificações internas do libzim realizadas.')
        return
    proc=subprocess.run([tool,'--integrity',str(zim)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150,creationflags=m.NO_WINDOW)
    msg=proc.stdout.decode('utf8','replace').strip()
    if proc.returncode:
        raise ValueError('zimcheck falhou: '+msg[-650:])
    m.note('zimcheck oficial: integridade aprovada.')

def compare(zim,clips,m,mobile=False):
    if not clips:return []
    archive=m.Archive(zim)
    base='https://zimplay.invalid/'
    def offline(route):
        if not route.request.url.startswith(base):return route.abort()
        name=urlsplit(route.request.url).path.lstrip('/') or 'index.html'
        try:
            item=archive.get_entry_by_path(name).get_item()
            route.fulfill(status=200,content_type=item.mimetype,body=bytes(item.content))
        except KeyError:route.fulfill(status=404,body='Recurso não está no ZIM.')
    out=[]
    with playwright_api()() as pw:
        browser=browser_start(pw)
        ctx=browser.new_context(viewport=MOBILE_VIEWPORT if mobile else VIEWPORT,device_scale_factor=1,java_script_enabled=False,service_workers='block')
        ctx.route('**/*',offline)
        page=ctx.new_page()
        for i,(name,original) in enumerate(clips.items(),1):
            preview=zim.with_name(zim.stem+f'_comparacao_{i:02d}.png')
            page.goto(base+name,wait_until='load',timeout=15000)
            saved=page.screenshot(animations='disabled',timeout=10000)
            img1=base64.b64encode(original.read_bytes()).decode()
            img2=base64.b64encode(saved).decode()
            compare_page=browser.new_page(viewport={'width':1420,'height':550},java_script_enabled=False)
            compare_page.route('**/*',lambda route:route.abort())
            compare_page.set_content(f'''<meta charset=utf-8><style>body{{margin:16px;background:#edf2eb;color:#173427;font:17px sans-serif}}h1{{font-size:20px;margin:8px 0}}main{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}figure{{margin:0}}figcaption{{font-weight:bold;margin:6px 0}}img{{width:100%;border:1px solid #acb9ad}}</style><h1>ZimPLAY • Comparação de layout</h1><main><figure><figcaption>Site aberto pela internet</figcaption><img src="data:image/png;base64,{img1}"></figure><figure><figcaption>Mesmo conteúdo lido do .zim (sem internet)</figcaption><img src="data:image/png;base64,{img2}"></figure></main>''')
            compare_page.screenshot(path=preview,full_page=True)
            compare_page.close()
            m.note('Prévia comparativa: '+str(preview))
            out.append(preview)
        browser.close()
    return out
