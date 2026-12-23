"""Teste offline da ordem e da omissão de formulários, sem acessar serviços externos."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from libzim.reader import Archive
import motor
home='https://example.invalid/como-funciona'
mod=urljoin(home,'/modulos')
a=urljoin(home,'/tanque')
b=urljoin(home,'/galinheiro')
c=urljoin(home,'/codornas')
pages={
 home: '<title>Exemplo</title><div role=banner>Search this site</div><header id=atIdViewHeader>Embedded Files<a href="/modulos">Módulos</a></header><main><h1>Como funciona</h1><p>Texto preservado.</p><form action="https://forms.gle/teste"><p>FORM_CONTENT_PRIVATE</p></form><iframe src="https://docs.google.com/forms/d/e/fake/viewform"></iframe><iframe title="Formulário externo" src="https://example.invalid/alias-desconhecido"></iframe><a href="https://forms.gle/teste">Preencha este teste</a><iframe src="https://example.invalid/quadro-generico"></iframe></main>',
 mod: '<title>Módulos</title><main><h1>Módulos</h1><a href="/tanque">Tanque de peixes</a><a href="/galinheiro">Galinheiro</a><a href="/codornas">Criação de codornas</a></main>',
 c:'<title>Codornas</title><main><h1>Criação de codornas</h1></main>',
 a:'<title>Tanque</title><main><h1>Tanque de peixes</h1></main>',
 b:'<title>Galinheiro</title><main><h1>Galinheiro</h1></main>'}
notes = []
motor.note=notes.append
def no_network(*a,**k):raise AssertionError('O gerador não deve solicitar formulários nem iframes descartados.')
motor.fetch=no_network
with TemporaryDirectory() as d:
    motor.DEST=motor.tmp=Path(d)
    warnings=[]
    entries=motor.assemble(pages,{}, {}, warnings)
    assert not warnings,warnings
    path=motor.pack(home,entries,{},warnings)
    archive=Archive(path)
    assert archive.check() and archive.has_fulltext_index
    assert '_parcial' not in path.name
    assert archive.main_entry.get_item().path=='index.html'
    index=bytes(archive.main_entry.get_item().content).decode()
    toc=bytes(archive.get_entry_by_path('sumario.html').get_item().content).decode()
    assert index.count('aria-label="Módulos"')==1
    assert 'Como funciona' in index and 'Texto preservado.' in index
    for forbidden in ('<form','<iframe','forms.gle','google.com/forms','FORM_CONTENT_PRIVATE','Preencha este teste','Search this site','Embedded Files','alias-desconhecido','quadro-generico'):
        assert all(forbidden not in data.decode() for _,mime,data in entries.values() if mime=='text/html'),forbidden
    expected=['Tanque de peixes','Galinheiro','Criação de codornas']
    cards=BeautifulSoup(index,'html.parser').select('.cards a')
    assert [card.get_text(' ',strip=True).split(' ',1)[1] for card in cards]==expected
    assert all(toc.index(x)<toc.index(y) for x,y in zip(expected,expected[1:]))
    assert any('formulário' in n for n in notes)
print('OK: formulário e quadro externo omitidos sem acesso à rede, sem placeholder e sem marcar parcial; menu e módulos preservam a ordem.')
