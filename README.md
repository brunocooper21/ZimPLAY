# ZimPLAY

**Projeto gratuito.** Aplicativo Windows para criar arquivos ZIM e ler páginas offline no Kiwix. Esta edição não distribui conteúdo de sites. Use URLs públicas cujo conteúdo você tenha autorização para arquivar.

> [!NOTE]
> **Versão 1.3.6 Prévia.** Testes de laboratório aprovaram a geração individual e dupla. O autor confirmou a geração no Windows após uma falha temporária de certificado HTTPS. Os modos Pasta local e Fiel da versão 1.3.3 também foram testados pelo autor no Windows. Em um teste anterior do modo Fiel, os 11 vídeos do site de referência foram reproduzidos no Kiwix sem internet. Outros sites e formatos ainda precisam de testes; não garantimos reprodução idêntica de qualquer página web.

## Recursos

- **Pasta local:** reúne textos, imagens, PDFs e vídeos em um único ZIM, com índice por subpasta. **Mantém a resolução original dos vídeos.** Reutiliza WebM compatível (VP8/VP9 com Opus, Vorbis ou sem áudio); para outros formatos, usa WebM com taxa de bits baseada no arquivo de origem. O arquivo original permanece intacto; a conversão pode recomprimir o vídeo e reduzir o espaço ocupado em disco, sem diminuir a resolução. O tamanho final depende do conteúdo.
- **Fiel ao original:** captura páginas renderizadas em Chrome ou Edge com Playwright, preservando conteúdo, estilos e recursos passivos acessíveis. Pode gerar imagens comparativas antes/depois. Descarta formulários externos, quadros interativos e scripts; não funciona como uma réplica de serviços online.
- **PC, Celular ou PC + Celular:** no modo Fiel, PC é o padrão com o layout anterior. Celular gera um ZIM separado para telas menores. A geração dupla é sequencial e reutiliza vídeos comuns; se a segunda etapa falhar, a primeira concluída permanece salva.
- **Leve:** gera uma apresentação simplificada das páginas e converte vídeos para leitura offline com menos espaço.
- Barra de progresso, cancelamento da geração, abertura da pasta de saída e relatório TXT de diagnóstico.
- Verificação de integridade e índice pesquisável. Se estiver instalado, o `zimcheck` também confere o ZIM nos modos Fiel e Pasta local.

## Usar

1. Baixe o ZIP da [versão 1.3.6 Prévia](https://github.com/brunocooper21/ZimPLAY/releases/tag/v1.3.6), extraia e execute o instalador x64.
2. Abra **ZimPLAY Prévia**. Na primeira execução, clique em **Instalar dependências**. A instalação requer internet.
3. Escolha **Leve**, **Fiel ao original** ou **Pasta local**. Informe a URL ou a pasta e escolha o destino do arquivo.
4. No modo Fiel, escolha **PC (original)** (padrão, layout da 1.3.3), **Celular (adaptado)** (captura estreita de 390 × 844, regras de largura para leitura móvel) ou **PC + Celular** (dois arquivos em sequência, reutilizando vídeos comuns). Leve e Pasta local já são flexíveis.
5. Clique em **Gerar arquivo .zim**, depois abra o resultado no Kiwix. Se houver itens ausentes, consulte o TXT de diagnóstico.

Em caso de erro HTTPS de validade do certificado, confira a data e hora do computador e se o endereço abre normalmente no navegador. Não desative a validação do certificado.

Os modos de site limitam a captura a 100 páginas; conteúdos restritos e algumas mídias podem ficar de fora. O programa não faz login nem usa cookies pessoais do navegador. Não forneça links privados ou com tokens, pois podem aparecer no relatório. A pasta local aceita até 2.000 arquivos compatíveis e textos individuais de até 4 MiB. Escolha um destino fora da pasta de origem.

## Compilar

No Windows x64, instale o NSIS 3 Unicode e tenha o .NET Framework 4.8 disponível. Abra o PowerShell no diretório do projeto e execute:

```powershell
.\build.ps1
```

Use o parâmetro `-Makensis 'C:\caminho\makensis.exe'` se necessário. O resultado é o executável do instalador; nenhum conteúdo de sites é incluído. O motor `motor.py` recebe `--url` ou `--source-folder` e `--dest` (modo Fiel: `--faithful`). A lista de dependências fixadas do motor está em `requirements.txt`.

## Testes

`teste.py` gera uma página local fictícia e um vídeo de teste. Valida o índice do ZIM, a mídia offline, o aviso de arquivos ausentes e a rejeição de entradas inválidas. Para executar o teste, use Python 3.11+ com as dependências declaradas e FFmpeg no PATH. O teste não usa páginas de terceiros.
`teste_layout.py` verifica a ordem dos módulos e a exclusão de formulários sem acesso à rede. `teste_modos.py` valida a captura Fiel, a pasta local, a preservação de resolução e a redução do crescimento de arquivos. O teste de integração usa Chromium e FFmpeg já disponíveis; não requer acesso a sites de terceiros.

## Licença e distribuição

Código próprio sob a [GNU GPL versão 3 ou posterior](LICENSE) (`GPL-3.0-or-later`). O download oficial é gratuito. Terceiros podem cobrar por cópias desde que cumpram a GPL, incluindo preservar os avisos e disponibilizar o código-fonte correspondente na forma exigida pela licença.

A licença do programa não concede direitos sobre conteúdo arquivado de terceiros. Consulte [AVISOS-TERCEIROS.txt](AVISOS-TERCEIROS.txt) e [NSIS-COPYRIGHT.txt](NSIS-COPYRIGHT.txt) para os termos dos componentes de terceiros.

## Prévia 1.3.0
Além de **Leve**, há **Fiel ao original** (Playwright em navegador já instalado, sem sessão pessoal) e **Pasta local** (índice por subpasta, textos, fotos, PDFs e vídeos WebM). A prévia pode ser instalada ao lado da 1.2.2. O modo Fiel preserva os recursos passivos que conseguiu capturar e não inclui formulários externos, scripts ou quadros interativos. Não é uma integração da distribuição Zimit; usa a mesma ideia de separar as etapas, mantendo o empacotamento libzim existente. Quando disponível no PATH, o `zimcheck` também verifica o arquivo nos novos modos.

### Prévia 1.3.1
Corrige o corte do botão de escolher a pasta de origem e abre a pasta de saída com o Explorador, inclusive quando é a raiz de uma unidade. O motor da 1.3.0 permanece igual.

### Prévia 1.3.2
Pasta local preserva a resolução do vídeo, inclusive ao converter para WebM. A conversão pode recomprimir; não é uma cópia idêntica dos bytes para formatos incompatíveis. Os modos Leve e Fiel conservam o processamento anterior.

### Prévia 1.3.3
Em Pasta local, WebM VP8/VP9 com áudio Opus, Vorbis ou sem áudio é reaproveitado. Se o vídeo exigir conversão, a resolução fica intacta e o orçamento de taxa de bits parte do tamanho e da duração do arquivo original. O tamanho final pode variar. Fiel e Leve inalterados.

### Prévia 1.3.5
O seletor de destino visual do modo Fiel gera arquivos distintos. PC preserva a captura e renderização da 1.3.3 sem CSS móvel. Celular captura diretamente em largura móvel e inclui adaptações para leitura; pode haver diferenças conforme o site. Arquivos para celular têm _Celular no nome. Não é necessário instalar outro leitor.

`teste_dispositivos.py` verifica os dois arquivos em navegador offline; informe `ZIMPLAY_BASELINE=/caminho/para/1.3.3/motor.py` para comparar também o HTML do PC byte a byte com a versão anterior.

### Prévia 1.3.6
Selecione PC + Celular no modo Fiel para gerar dois arquivos em sequência com um clique, economizando recursos do notebook. Vídeos com a mesma origem já obtidos são reutilizados durante a mesma execução; conteúdos exclusivos de cada layout podem exigir downloads diferentes. Se a segunda etapa falhar ou for cancelada, o primeiro ZIM verificado permanece salvo.
