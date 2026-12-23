# ZimPLAY

**Projeto gratuito.** Aplicativo Windows para criar arquivos ZIM e ler páginas offline no Kiwix. Esta edição não distribui conteúdo de sites. Use URLs públicas cujo conteúdo você tenha autorização para arquivar.

> [!NOTE]
> **Versão de teste 1.2.2:** a leitura começa na página escolhida e usa um único menu. O índice segue a lista de módulos da página original quando reconhecida. Formulários e quadros externos não compatíveis são omitidos, sem deixar quadrados vazios. A aparência é própria para leitura offline, não uma cópia visual idêntica.
>
> O teste real do Windows/Kiwix na 1.2.1 confirmou a geração e reprodução offline, mas a organização do layout precisava de ajustes. A 1.2.2 deve ser conferida no Windows.

## Usar

1. Baixe o ZIP em [Releases](https://github.com/brunocooper21/ZimPLAY/releases), extraia e execute o instalador x64.
2. Abra o atalho **ZimPLAY**. Na primeira execução, clique em **Instalar dependências**.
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
`teste_layout.py` verifica a ordem dos módulos e a exclusão de formulários sem acesso à rede.

## Licença e distribuição

Código próprio sob a [GNU GPL versão 3 ou posterior](LICENSE) (`GPL-3.0-or-later`). O download oficial é gratuito. Terceiros podem cobrar por cópias desde que cumpram a GPL, incluindo preservar os avisos e disponibilizar o código-fonte correspondente na forma exigida pela licença.

A licença do programa não concede direitos sobre conteúdo arquivado de terceiros. Consulte [AVISOS-TERCEIROS.txt](AVISOS-TERCEIROS.txt) e [NSIS-COPYRIGHT.txt](NSIS-COPYRIGHT.txt) para os termos dos componentes de terceiros.
