"""Pacote offline de uma pasta local. Não executa nem modifica os arquivos de origem."""
import datetime
import os
import re
from html import escape
from pathlib import Path

TEXT={'.txt','.md','.csv','.tsv','.log','.ini','.json','.yaml','.yml','.rst'}
IMAGES={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp',
        '.gif':'image/gif','.bmp':'image/bmp','.avif':'image/avif'}
VIDEOS={'.mp4','.webm','.mov','.mkv','.m4v','.avi','.wmv','.mpeg','.mpg','.3gp'}
MAX_FILES=2000

def read_text(f):
    with f.open('rb') as stream:
        raw=stream.read(4*1024*1024+1)
    if len(raw)>4*1024*1024:raise ValueError('texto maior que 4 MiB')
    if raw[:2] in (b'\xff\xfe',b'\xfe\xff'):return raw.decode('utf-16')
    try:return raw.decode('utf-8-sig')
    except UnicodeError:return raw.decode('cp1252',errors='replace')

def safe(path):
    try:return not path.is_symlink() and not bool(getattr(path.lstat(),'st_file_attributes',0)&0x400)
    except OSError:return False

def collect(source,m):
    files=[]
    skipped=0
    warnings=[]
    limited=False
    for directory,dirs,names in os.walk(source,followlinks=False,onerror=lambda e:warnings.append('Pasta não lida: '+str(e))):
        base=Path(directory)
        dirs[:]=sorted(d for d in dirs if d not in {'.SiteParaZIM','.git'} and safe(base/d))
        for name in sorted(names):
            f=base/name
            if not safe(f) or not f.is_file() or f.suffix.lower() not in (TEXT|IMAGES.keys()|VIDEOS|{'.pdf'}):
                skipped+=1;continue
            if len(files)>=MAX_FILES:
                limited=True;break
            files.append(f)
        if limited:break
    if limited:warnings.append(f'Limite de {MAX_FILES} arquivos atingido.')
    if not files:raise ValueError('Nenhum texto, foto ou vídeo compatível encontrado na pasta.')
    entries={}; movies={}; groups={}
    CSP="default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; form-action 'none'"
    style='<style>body{margin:30px auto;max-width:950px;background:#f6f9f6;color:#183d30;font:17px/1.55 system-ui;padding:0 22px}section{background:#fff;padding:8px 22px;margin:12px 0;border:1px solid #d5e0d6;border-radius:8px}a{color:#176244}li{margin:6px 0}img,video{max-width:100%;max-height:76vh}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:18px;border:1px solid #d5e0d6}</style>'
    def document(title,body):
        return ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="'+CSP+'"><title>'+escape(title)+'</title>'+style+'<main>'+body+'</main></html>').encode('utf-8')
    for i,f in enumerate(files,1):
        ext=f.suffix.lower()
        rel=f.relative_to(source)
        label=f.name
        folder=rel.parent.as_posix()
        key='arquivo_'+m.digest(rel.as_posix())
        page=key+'.html'
        head='<p><a href="index.html">← Índice da pasta</a></p><h1>'+escape(label)+'</h1><p>'+escape(rel.as_posix())+'</p>'
        m.progress('media' if ext in VIDEOS else 'recursos',i-1,len(files),f'Arquivo {i} de {len(files)}: {label[:85]}')
        try:
            if ext in TEXT:
                body='<pre>'+escape(read_text(f))+'</pre>'
            elif ext in IMAGES:
                entries[key+ext]=(label,IMAGES[ext],f)
                body='<img src="'+key+ext+'" alt="'+escape(label,quote=True)+'">'
            elif ext in VIDEOS:
                # New content/size produces a different resume key, so an older conversion is not reused.
                st=f.stat();vk=key+'_'+m.digest(f'{st.st_size}:{st.st_mtime_ns}')
                movies[vk]=m.convert_local(vk,f)
                body='<video controls playsinline preload="metadata" src="'+vk+'.webm"></video>'
            else:
                entries[key+'.pdf']=(label,'application/pdf',f)
                body='<p><a href="'+key+'.pdf">Abrir PDF</a></p>'
            entries[page]=(label,'text/html',document(label,head+body))
            groups.setdefault(folder,[]).append((page,label))
        except OSError as e:
            if not e.errno or e.errno in (28,):raise
            warnings.append(f'Arquivo não incluído: {rel.as_posix()} | {e}')
        except (ValueError,RuntimeError,TimeoutError) as e:
            warnings.append(f'Arquivo não incluído: {rel.as_posix()} | {e}')
    if not groups:raise ValueError('Nenhum arquivo pôde ser incluído. '+warnings[0])
    title=source.name or 'Pasta local'
    index='<h1>'+escape(title)+'</h1><p>Índice offline · '+str(sum(map(len,groups.values())))+' arquivos</p>'
    for folder,items in groups.items():
        index+='<section><h2>'+escape('Pasta principal' if folder=='.' else folder)+'</h2><ul>'
        index+=''.join(f'<li><a href="{page}">{escape(label)}</a></li>' for page,label in items)+'</ul></section>'
    entries['index.html']=(title,'text/html',document(title,index))
    m.note(f'{skipped} item(ns) fora dos formatos suportados ou ignorados por segurança.')
    return entries,movies,warnings
