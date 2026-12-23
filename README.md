# Site para ZIM

Aplicativo Windows para criar arquivos ZIM e ler páginas offline no Kiwix. Esta edição não distribui conteúdo de sites. Use URLs públicas cujo conteúdo você tenha autorização para arquivar.

## Usar

1. Extraia o ZIP da versão e execute o instalador x64.
2. Abra o atalho **Site para ZIM Público**. Na primeira execução, clique em **Instalar dependências**.
3. Escolha o destino, cole a URL e clique em **Gerar arquivo .zim**.
4. Abra o ZIM no Kiwix. Leia o TXT de diagnóstico se o resultado estiver parcial.

A instalação das dependências requer internet. O programa limita a captura a 100 páginas e usa um layout próprio e simples para a cópia offline: não copia scripts, folhas de estilo, fontes ou SVG do site. Páginas dinâmicas, conteúdo restrito e alguns tipos de mídia podem ficar de fora. O app não faz login nem lê cookies do navegador. Não informe links privados ou com tokens; eles podem constar no relatório. Para retomar um trabalho, use a mesma URL e o mesmo destino.

## Compilar

No Windows x64, instale o NSIS 3 Unicode e tenha o .NET Framework 4.8 disponível. Abra o PowerShell no diretório do projeto e execute:

```powershell
.\build.ps1
```

Use o parâmetro `-Makensis 'C:\caminho\makensis.exe'` se necessário. O resultado é o executável do instalador; nenhum conteúdo de sites é incluído. O motor `motor.py` recebe as opções `--url` e `--dest`. A lista de dependências fixadas do motor está em `requirements.txt`.

## Testes

`teste.py` gera uma página local fictícia e um vídeo de teste. Valida o índice do ZIM, a mídia offline, o aviso de arquivos ausentes e a rejeição de entradas inválidas. Para executar o teste, use Python 3.11+ com as dependências declaradas e FFmpeg no PATH. O teste não usa páginas de terceiros.

## Avisos

Veja `AVISOS-TERCEIROS.txt` e `NSIS-COPYRIGHT.txt`. Estes avisos não são licença do código do aplicativo.
