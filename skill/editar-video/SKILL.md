---
name: editar-video
description: Edita vídeo do Vinicius do bruto ao mp4 pronto pra postar (Reels/TikTok), no projeto Quase Nada Vídeos. Use quando ele pedir pra editar/montar/fazer um vídeo, edit, aftermovie, recap de show, mandar brutos + música + referências, ou mandar links de vídeos pra aprender/travar um estilo de edição (folha de estilo). Mostra storyboard pra aprovar antes do render. Modos prontos: show (música manda) e peças (vídeo dele mostrando roupa do brechó: frente, costas, etiqueta). vlog/falado seguem o mesmo esqueleto.
---

# editar-video

Projeto: `c:/estudassao/quasenada-softwarehouse/projetos/quase-nada-videos/`
(abaixo, caminhos relativos a ele). Entrega: `06-saida/<video>/final.mp4` +
`final-sem-musica.mp4`. Nada de editor/XML: ajuste é por texto e re-render.

**Antes de tudo, leia `PREFERENCIAS.md`** (vale pra todo vídeo), a **folha de
estilo aprovada** `02-referencias/<estilo>/folha.md` (show calmo: `show-acelerado/folha.md`; show
porradeiro de grime/trap/funk com bate-cabeça: `show-porradeiro/folha.md`, exemplo `exemplos/show-porradeiro-*.py`;
viagem com transição de câmera: `viagem-transicoes/`)
e, se houver, `03-pedidos/<video>.md` e `02-referencias/<estilo>/notas.md`.

O ciclo é o de um editor de verdade:
1. estilo travado numa folha que ele aprovou;
2. bruto na pasta;
3. **storyboard pra ele aprovar antes do render**;
4. mp4 pronto;
5. ajuste por texto ("deixa o título maior") e re-render.

Python: `ferramentas/.venv/Scripts/python.exe -X utf8`. ffmpeg/ffprobe ficam em
`C:\yt-dlp` (`export PATH="/c/yt-dlp:$PATH"` no bash).

## Ferramentas

| Script | Pra quê |
|---|---|
| `analisar_brutos.py <brutos> <trabalho>` | nota por segundo + folha de quadros de cada clipe; avisa HDR/câmera lenta/rotação |
| `analisar_musica.py <musica> <json> --png` | seções, energia, mapa (as batidas dele derivam: pra corte use a `grade_batida`) |
| `grade_batida.py <musica> <json>` | **grade de corte**: colcheia + fase fixas medidas na bateria, semínima (pulso sentido) |
| `picos_percussao.py <musica> <grade> <json> --de K --ate K` | **onde cortar e pulsar**: picos da percussão da MISTURA (HPSS + onset), em k fracionário, sem grade. Corte e pulso vão nesses k. Funk balançado cai fora da grade; 808/bumbo não marca corte; o que soa é a caixa (BRIME v3-v8 reprovados por "não tá batendo") |
| `batidas_reais.py <instrumental> <grade> <json> --de K --ate K` | (antigo) força por semicolcheia da grade: quantiza e erra o funk balançado; use `picos_percussao.py` |
| `separar_voz.py <musica> <pasta>` | `voz.wav` + `instrumental.wav` (MDX-Net ONNX, CPU, ~5 min pra 2:40) |
| `transcrever.py <arq> <json> [--ini --fim] [--musica]` | letra/fala com tempo por palavra (faster-whisper turbo, CPU). Letra: rodar na `voz.wav` |
| `encaixar_ao_vivo.py <musica> <letra.json> <clipe> <fala.json> <json> --grade` | **ao vivo da mesma música**: letra acha o trecho, bateria crava compasso a compasso; lista as "tomadas" |
| `alinhar_ao_vivo.py <musica> <brutos> <json>` | (antigo, por harmonia: NÃO achou o ao vivo de Tons de Marrom; use o de cima) |
| `baixar_referencias.py <estilo> <links...>` | baixa referências por link pra `02-referencias/<estilo>/` (+ `links.md`); Instagram vai pra `pendentes-ig.txt` |
| `storyboard.py <plano.json>` | `storyboard.png`: cena por cena com o quadro REAL (cor, texto, efeito), tempo, layout, o que aparece escrito e o que acontece. ~1 min |
| `renderizar.py <plano.json> [--previa] [--de --ate]` | gera o mp4 (ver formato do plano abaixo) |
| `qa_cortes_picos.py <plano.json> <mp4>` | **QA que vale**: cada corte do plano x a pancada mais forte em ±0,22 s no áudio do próprio mp4, aguda (HPSS) OU grave (<120 Hz, o "tum" do 808, que ele sente); lista os fora com `<<`. Rodar SEMPRE antes de mandar |
| `qa_cortes.py <mp4> [--colcheia P]` | (antigo) corte x grade reta: aprova corte que não soa |
| `analisar_referencia.py <pasta>` | mede estilo de referências (o `cut_on_onset_ratio` dele NÃO prova corte na batida) |
| `achar_origem_audio.py <edit.mp4> <brutos>` | **edit dele como base**: de qual bruto (e ponto) veio cada segundo do som; rode também no instrumental do edit |
| `atraso_ao_vivo.py <clipe> <estudio> --ini --fim --estudio-ini` | **ao vivo x estúdio, o atraso exato** (GCC-PHAT na onda, várias janelas, voto). Fluxo de percussão e whisper erram por uma batida (BRIME v4/v5: "não tá no mesmo tempo"). Candidatos a menos de 20 ms são o mesmo pico |

## Estilo por link (folha de estilo)

Quando ele mandar links de vídeos ("edita igual a esse cara", "aprende o meu
estilo", 3 a 5 links):
1. `baixar_referencias.py <estilo> <links>`. Instagram: yt-dlp pede login. Pra
   cada link de `pendentes-ig.txt`:
   - abra o reel no Playwright MCP deslogado (`/reel/<id>/`);
   - pegue no `<script>` da página o `video_versions` de maior resolução;
   - baixe com `curl -A Mozilla/5.0` pra pasta do estilo e anote no `links.md`.
   Detalhes na memória `reference_ig_baixar_reel_sem_login`.
2. `analisar_referencia.py 02-referencias/<estilo>` e OLHAR as folhas de
   planos. Estudar o que os vídeos têm em comum:
   - fonte, cor e legenda;
   - corte, zoom e ritmo;
   - motion, música e som.
3. Escrever `02-referencias/<estilo>/folha.md` a partir do
   `02-referencias/_modelo-folha.md`, com uma **frase-regra por seção**
   ("Três planos. Troca em corte seco.", "Nada parado por mais de três
   segundos."). A folha é **dele, não uma cópia**: o ritmo vem das
   referências, a marca e as preferências dele (`PREFERENCIAS.md`) mandam.
4. Mandar a folha pra ele aprovar. Aprovada, ela vale em **toda** edição desse
   estilo. Toda reprovação ou elogio vira linha na folha.

A folha aprovada vai pro git (é regra); vídeos e análises da referência não.

## Quando ele manda um edit DELE como base ("faz igual, mas melhor")

Caso real: Tyler, The Creator no Lolla 2026 (`05-trabalho/2026-03-22-show-ring-ring/`).
1. Assistir o edit dele de verdade:
   - folha de quadros a 2 fps;
   - `transcrever` no áudio (em inglês se o artista for gringo);
   - `separar_voz` e transcrever a voz isolada.
   Anotar a estrutura (o storytelling): abertura, apresentação, momentos de
   fala, ênfases, fecho.
2. `achar_origem_audio.py` no edit e no instrumental dele. Isso diz:
   - quais falas e trechos ao vivo ele usou (corr > 0,9);
   - qual é a música de fundo, que pode ser ao vivo e estar nos brutos (no
     Tyler era a "Ring Ring Ring" ao vivo, achada pela batida igual e pela
     letra "ring, ring, ring").
3. Mapear os brutos:
   - `analisar_brutos`;
   - tiras de 1 quadro a cada 5 s por clipe;
   - fotos;
   - transcrição rápida de todos os clipes com voz. Pular Live Photo sem
     áudio; o lote quebrava nele.
   Fala do artista pro público é ouro ("Oi, Brasil!", "obrigado, puto!").
4. **Manter a essência e a ordem dele, partindo dos CORTES DELE** (mesmos takes
   e tempos; achar cada plano dele nos brutos) e melhorar em cima, com uma
   ideia que amarre tudo na música. No Tyler eu remontei os cortes do zero:
   pulei entre clipes de músicas diferentes a cada 1-2 batidas e enfiei fotos
   paradas com zoom. Ele reprovou ("vários cortes nada a ver", "as fotos
   ruim"); o motion ele elogiou. No Tyler:
   - "Ring Ring Ring" virou "o show é uma ligação": toca, você atende e o
     "Hello" dele ao vivo responde;
   - a fala traduzida chega como mensagem;
   - "Chamada encerrada" com a duração real do show.
   Propor a ideia em 1 parágrafo antes de montar; ele aprovou "a ideia chave".
5. Som feito só de trechos ao vivo (`audio.ao_vivo` em sequência, sem
   `faixas`):
   - cada trecho com ganho próprio, medido em LUFS e igualado;
   - cruzamento de 60 ms;
   - riser + impacto entrando no refrão.
   Em trecho de música, corta na grade daquele clipe (`grade_batida` no
   instrumental dele).

## Fluxo do modo `show`

1. **Brutos:** extrair pra `01-brutos/<video>/` (música junto, nome `musica.*`).
   Rodar `analisar_brutos` e **olhar todas as folhas** (`05-trabalho/<video>/brutos/*-folha.jpg`)
   e as fotos. Foto de setlist/ingresso/cartaz dá nome do artista, local e data
   (texto factual pra usar na tela). Metadado `com.apple.quicktime.creationdate`
   dá a hora real (vai no OSD da filmadora).
2. **Música:**
   - `grade_batida`: a grade de corte. A semínima é o pulso que se sente; em
     R&B a 69 BPM o librosa mostra 138.
   - `separar_voz` e depois `transcrever --musica` na **`voz.wav`**, nunca na
     música: na música o whisper erra até 0,5 s e inventa verso. Na v1 de Tons
     de Marrom ele pôs "nada, nada, mais nada" em cima do refrão 3.
   - Na dúvida sobre uma palavra, transcreva uma janela curta (`--ini --fim`)
     da voz e compare.
   - Refrão = parte que se repete. O deslocamento exato entre refrões, em
     semínimas, sai da similaridade de chroma por semínima (em Tons de Marrom,
     72 e 96 semínimas).
   - Tempo 1 do compasso: frase que cai nele e fronteira de seção (a ferramenta
     não crava).
3. **Ao vivo: SEMPRE procurar o clipe dele cantando a música** (ele pediu
   explicitamente: é o que dá vida ao edit).
   - Setlist + horário dos clipes (`com.apple.quicktime.creationdate`) + troca
     de figurino entre blocos dizem onde a música caiu. Em Tons de Marrom: 15ª,
     última do bloco 2; o clipe seguinte era o interlúdio, já com outro
     figurino, então era o IMG_2773.
   - Transcrever os candidatos no modo rápido (temperature=0, beam 1). Com
     retentativa, 1:43 de show levou 16 min. Procurar pedaços da letra.
   - `encaixar_ao_vivo` dá as **tomadas**: cada vez que a frase aparece no
     clipe (refrão 1, 2 e 3) é um ângulo novo da MESMA frase, sincronizado com
     o estúdio. Show que toca com base fica colado no estúdio, a ~2 ms de
     deriva por semínima.
   - Tom: comparar as notas da voz isolada (pyin) ao vivo x estúdio. O baixo
     de celular engana.
   - Whisper "alucina" em barulho: "Transcrição e Legendas por..." = só
     música; "Aplausos" = aplauso.
   - Público cantando OUTRA música = reprovado. Aplauso no fim pode.
4. **Recorte da música (até 60 s):**
   - **Padrão: trecho corrido** escolhido pela letra (ex.: fim do verso +
     pré-refrão + refrão + o "tag" do fim do refrão), terminando com fade no
     instrumental. Mais curto e redondo vale mais que longo.
   - Pulo só entre partes que se repetem, no mesmo ponto (ex.: refrão 1 +
     96 semínimas = refrão 3), na barra de compasso. Ninguém percebe.
   - Comece numa colcheia antes da 1ª sílaba, com a voz anterior já acabada
     (conferir no RMS da `voz.wav`).
5. **Roteiro:** copiar `exemplos/show-roteiro.py` pra `05-trabalho/<video>/roteiro.py`
   e reescrever.
   - Cortes em **número de semínima** (`q(k)`), e `corte(k)` põe o plano novo no
     quadro em que a batida cai (0-33 ms antes).
   - **Nunca cortar na sílaba do canto.** A voz é sincopada; cortar na palavra
     foi o "desconexo" que ele reprovou.
   - Texto entra na sílaba (tempo da voz isolada, ~1,5 quadro antes).
   - Ritmo: 2 semínimas no verso, 1 no refrão, rajada de colcheia num momento
     só, segurar 2-4 semínimas no momento emocional.
   - **Corte tem que pertencer ao som:** o plano mostra o momento que se ouve
     (a mesma música, a mesma frase, a mesma energia). Bonito mas de outra
     música = "nada a ver". Foto parada no meio da montagem = slideshow; só
     se ele pedir.
   - **Muita edição, não pouca.** A v2 "simples" foi reprovada ("tá muito
     simples"). Show parado e take fraco pedem o máximo de recurso, sempre
     na grade:
     - pulso de zoom em toda semínima do refrão (mais forte no tempo 1);
     - transição de entrada (zoom, giro, chicote, glitch);
     - câmera andando (`foco` de A pra B);
     - dupla exposição e duotone;
     - faixas `3h` com 3 tomadas da mesma frase;
     - espelho ou caleidoscópio;
     - strobe na subida, glitch com inversão numa palavra;
     - texto em fonte diferente quase toda frase (serifa itálica pra frase
       suave, condensada grande na palavra-chave, neon no "nada", glitch no
       "B.O.", VT323 na filmadora, marker pra rabisco).
   - **Refrão no ao vivo sincronizado:** som do show por cima com o estúdio
     abaixado (-9 dB; -15 no trecho que o público canta), realinhado a cada
     compasso. O público cantando a mesma música é a transição que ele pediu.
   - **Amarrar letra e imagem** é o que faz o edit ter cara de feito à mão. Exemplos:
     - "o dia fica cinza" em P&B, e a cor volta no "flores" dentro do mesmo plano;
     - "teu olho" em close;
     - "não me liga mais" digitado como mensagem;
     - "voltar atrás" de trás pra frente;
     - "nada, mais nada" palavra por palavra até o fecho.
6. **Storyboard (aprovar antes do render):**
   - Dê nome às cenas com o campo `cena` nos planos; `nota` vira observação.
   - `storyboard.py 05-trabalho/<video>/plano.json` e mande o
     `storyboard.png`, ou `storyboard-1.png`, `-2`... quando passa de 7600 px
     (o envio recusa imagem acima de 8000 px), pelo SendUserFile. Espere o ok ou o ajuste. Ajuste é por
     texto ("deixa o título do gancho maior", "troca o take da cena 4"):
     muda o roteiro, gera o storyboard de novo.
   - Se ele pediu pra "meter marcha" sem revisar, segue direto e manda o
     storyboard junto com o vídeo.
7. **Prévia:** `renderizar.py --previa` (~2 min pra 50 s), depois folha:
   `ffmpeg -i final-previa.mp4 -vf "fps=2,scale=150:-1,tile=12x9" -frames:v 1 qa.jpg`
   e OLHAR. Pra ajustar um pedaço: `--de 26 --ate 36`.
8. **QA:**
   - `qa_cortes.py final-previa.mp4 --colcheia <da grade>`: todo corte com
     desvio entre -35 e +10 ms, na semínima, ou na colcheia se for rajada.
     Flash e célula de grade aparecem como corte extra.
   - O `cut_on_onset_ratio` do `analisar_referencia` deu 94% na v1 reprovada:
     não serve de prova.
   - Volume a cada 1 s com `ffmpeg -i x.mp4 -af ebur128 -f null -`. Trecho ao
     vivo costuma vir 6-9 dB abaixo da música: subir o `ganho`.
   - Final: -14 LUFS integrado, pico <= -1.
9. **Final** sem `--previa` (~8-10 min). Apagar prévias/trechos de `06-saida`.
   Avisar por push no fim (ver memória `feedback_notificar_push_fim`).

## Modo `peças` (brechó: ele mostrando roupa na câmera)

Pronto em `exemplos/brecho-pecas.py`: copiar pra `05-trabalho/<video>/`. Sem música e sem storyboard: ele monta em
cima, então o que importa é a tomada certa de cada peça.
1. Folha de 1 fps de cada bruto pra achar as peças. Se ele mandou lista, **ela é a fonte da verdade**: cruzar uma por
   uma, e avisar o que sobrou ou faltou.
2. **Cada peça UMA vez**, mesmo aparecendo em dois brutos (fica a melhor aparição). Sacola, roupa no fundo e objeto
   na porta não são peça.
3. `brecho-pecas.py tiras`: 4 fps com o tempo do bruto. Escolher só tomada PARADA: frente ~1 s, costas ~1 s,
   etiqueta/detalhe ~1,2 s. Não parou de costas = só a frente.
4. Render e **olhar o `indice.jpg`** (todas em pé, nenhuma repetida). Mandar a versão leve + o índice: ele responde
   pelo número ("tira a 12").
5. Aprovou: `--max` (1080x1920, crf 14). O envio aceita até 30 MB por arquivo; acima disso, dividir entre peças.

Armadilhas: câmera frontal grava espelhado (hflip no vídeo TODO, não só na etiqueta); peça separada pode sair com a
flag de rotação do bruto e abrir deitada no celular (o script já zera).

## Modo `falado` / tutorial (ainda não feito; o que já está decidido)

Referência: o reel do @fernandods "Tudo que você precisa pra editar vídeo com
IA" (75 s, 07/11/2026). O pedido de edição dele vira o padrão:
1. Cortar toda pausa maior que **0,15 s** (tempo das palavras do `transcrever`),
   e também muleta e retake.
2. Seguir a folha de estilo.
3. Legenda de 1 ou 2 palavras no meio da tela, efeito sonoro em toda entrada de
   card, e motion.
4. Usar o que estiver na pasta de referências.
5. Storyboard antes, depois exporta pra `06-saida`.

Estrutura de tutorial: **Gancho** (promessa + prova) → **Tese** ("vou te mostrar
tudo") → **Passos** numerados → **Fecho** com chamada ("comenta X que eu te
mando").

Layout: tela dividida, com motion em cima (ícones, janelas de app, card de
prompt, "Passo 1. Monta o ambiente") e o rosto embaixo. Rosto limpo no gancho e
na tese.

Regras da folha dele:
- "Três planos. Troca em corte seco."
- "Sans no passo. Serifa no número."
- "Objeto externo leva a identidade dele."
- "O que é meu, na marca. O resto, na cor dele."
- "Nada parado por mais de três segundos."

## Motion com HyperFrames (instalado 07/11/2026)

HyperFrames 0.9.20 (github.com/heygen-com/hyperframes, Apache 2.0) vira
HTML/CSS/GSAP em vídeo quadro a quadro. Serve pros cards, ícones, títulos e
lower thirds que o motor em Python não desenha bem. Já testado: card de 3 s
renderizado em 17 s e encaixado por cima de um take do show com transparência.

- CLI: `ferramentas/motion/node_modules/.bin/hyperframes` (rodar com
  `HYPERFRAMES_SKIP_SKILLS=1` e o ffmpeg no PATH). `doctor` confere Chrome e
  ffmpeg; usa o Chrome do sistema.
- Um bloco por pasta: `05-trabalho/<video>/motion-src/<bloco>/`, criada com
  `hyperframes init <bloco> --example=blank --resolution=portrait --non-interactive --skip-skills`.
  Modelos prontos:
  - `exemplos/motion-card-passo.html`: "*Passo 1.* Monta o ambiente", pasta
    pulando e 3 subpastas;
  - `exemplos/show-motion-ligacao.py`: tela de chamada do iPhone (toca,
    atende, pílula com cronômetro), "DON'T TAP THE GLASS" com vidro trincando,
    título, mensagem chegando com "digitando…" e "Chamada encerrada".
- Contrato:
  - todo elemento com tempo tem `class="clip"`, `data-start` e `data-duration`;
  - uma timeline GSAP pausada em `window.__timelines["main"]`;
  - nada de `Math.random()` solto nem timer;
  - fundo `transparent`;
  - fontes do `04-assets/fontes` copiadas pro `assets/` do bloco com
    `@font-face`.
- `hyperframes lint`, depois
  `hyperframes render --format mov --workers 1 -o ../../motion/<bloco>.mov`.
  O MOV ProRes 4444 tem transparência. `--workers 1` porque a RAM vive
  apertada; cada worker é um Chrome de ~256 MB.
- **Camada de motion do vídeo:** blocos curtos, um por momento, no tempo exato
  da voz. Exemplo pronto: `exemplos/show-motion.py`, que gerou a v4 de Tons de
  Marrom. Os blocos:
  - "tons de MARROM" letra a letra em degradê âmbar;
  - conversa digitada e enviada no tempo do canto;
  - "nada, mais nada" em neon;
  - assinatura escrita à mão.

  O fluxo:
  1. O roteiro escreve `motion-tempos.json`: início, fim e marcas de cada
     bloco, relativas ao início dele. Também põe no plano
     `camadas: [{fonte: '05-trabalho/<video>/motion/<bloco>.mov', t, d}]`.
  2. O `motion.py` gera `motion-src/compositions/<bloco>.html` com esses tempos
     e roda `render -c compositions/<bloco>.html --format mov`. Os 4 blocos
     levaram 1min30.
  3. O motor põe as camadas por cima da imagem e embaixo do grão, da vinheta e
     do pulso de batida. Elas são lidas aos poucos, sem carregar na RAM.
  4. O texto que virou motion sai do `TEXTOS` do roteiro.
- Pra um plano só: `sobrepor: {fonte: '...mov', ini: 0, opacidade: 1, zoom: 1.0}`.
  Como `fonte` de plano, o motion fica sobre preto.
- Antes de desenhar um card à mão, olhar o catálogo (`hyperframes catalog`,
  `hyperframes add <bloco>`).
- O MOV é pesado (~11 MB por segundo): apagar `motion/` ao entregar.
- `style-sampling` e `reverse-any-video` são pagas (HyperFrames Pro); a nossa
  análise de referência já cobre.

## Formato do plano (resumo)

Tempos em segundos da SAÍDA. `planos`: `{t, d, cena, nota, fonte (nome do bruto ou caminho a partir da raiz), ini, zoom:[a,b], curva:'linear|suave|soco',
foco:[x,y] (ou [[x0,y0],[x1,y1]] = câmera andando), giro, vel (ou [a,b] rampa), reverso, stutter:{trecho,vezes}, pb,
espelho:'h|caleido', sobrepor:{fonte, ini, opacidade, modo:'tela|mistura', zoom, espelho} (fonte com alfa = motion transparente),
entrada:'desfoque|chicote|chicote_v|zoom|giro|glitch', saida:'zoom|chicote' (saída mergulhando + entrada:'zoom' no próximo = zoom que leva pra outro lugar),
espelho:'batida' + batidas:[s relativos] (vira de lado em cada batida), multiplicar:[[t_rel, n]...] (1→2→4→9 cópias na batida),
scratch:[{t0, t1, amp, forma:'volta'|'vaivem', ciclos}] (a imagem volta/vai e volta junto com o scratch ou reverse do som),
cartao:{posicoes:[[x,y,escala]...], batidas:[s rel], fundo} (o vídeo vira cartão sem borda sobre ele mesmo desfocado e PULA de posição em cada batida, corte seco; escala>=1 = cheio),
moldura:'filmadora' (ele REPROVOU no BRIME: não usar), osd:{...}}`;
foto: `modo:'cheio|polaroide|batida', largura, marca:{caixa:[x0,y0,x1,y1], t0, d}` (marca-texto); `batida` = foto menor (largura, sem borda) que enche a tela em cada `batidas` e volta em `volta` s; com `alterna:true` é corte seco, sem animação, entre menor e cheia a cada batida (o que ele aprovou, "sem fru-fru"; `batidas` = as viradas, a foto entra menor);
grade: `tipo:'grade', layout:'2x2|3h|2h', celulas:[{fonte, ini, entra, zoom, foco, pb, espelho}]`.
`efeitos`: flash, brilho, vazamento, tremor, aberracao, pb, escurecer, pulso (zoom de batida), borrao (radial),
glitch, strobe (`periodo`), inverter, duotone (`sombra`, `luz`), psicodelico (`ciclos`/s, `cores`: degradê louco trocando de cor várias vezes; ele pediu no scratch) — `t, d, forca, ataque, forma:'cai|sino|cheio'`.
`camadas`: `[{fonte (MOV com transparência), t, d, ini, opacidade}]` = motion por cima do vídeo todo.
`textos`: `{t, d, texto, fonte, tam (px em 1080), cor, pos, anim:'pop|escala|subir|deslizar(de)|digitar|letra|piscar|corte',
sombra, brilho, caixa, contorno, vazado, giro, tremer (px), peso/largura (fonte variável), saida:'sumir'}`.
`audio`: `faixas` (trechos da música, `parada_fita`), `ao_vivo` (áudio dos clipes, `ganho`), `sfx`
(obturador, riser, impacto, whoosh, reverso, glitch, telefone, proximo_audio = blip de "acabou o áudio, vai pro próximo" de mensageiro; `termina_em` faz o som acabar no `t`), `lufs`.
Plano: `desfocar` (sigma, ou [a,b]) embaça o fundo (ex.: atrás de tela de celular).
Texto: `janela: 0.88` = letra vazada (o vídeo só aparece dentro das letras, fora escurece 88%); `
` no texto = várias linhas.
Ducking: corte a faixa em trechos com `ganho` diferente e sobreponha `X` s com entrada/saída iguais
(seno² + cosseno² = volume constante); ver `estudio()`/`ao_vivo()` no roteiro de exemplo.
`look`: contraste, pretos, teto, quente, sombras_frias, saturacao, halation, grao, grao_tam, vinheta.

**Peças prontas do BRIME** (`05-trabalho/2026-11-27-show-brime/compor.py`), pra copiar num edit novo:
- `recorte`: o elemento em destaque chega SEM fundo e para na batida, quando o fundo aparece (vira camada por baixo do motion).
  - `de`: 'direita' | 'esquerda' | 'curva'. A 'curva' sobe de baixo e vira pra esquerda, com rastro de ecos na cor da marca.
  - `modo` (máscara): 'gente' (BiRefNet, palco escuro, ~4 GB de RAM), 'humano' (u2net_human_seg, leve, camiseta clara), 'ciano' (por cor), 'rembg' (isnet).
- `foco`: o take com a pessoa acesa e o fundo apagado, sem cor e desfocado ("dá um foque nele"). A máscara é por quadro, com o máximo de ±2 quadros.
- `lenta`: Live Photo esticada com interpolação.
- `pip`: take deitado por cima.
- Marca/logo do artista: comparar com a arte original lado a lado (`logo/boca3.py` = texto em curva dentro de uma forma).

**Transição de câmera (viagem, 30/11/2026)**: `trans: {tipo, dir, d}` no plano que ENTRA. O corte fica no meio,
escondido no movimento. O motor pega os quadros REAIS do bruto antes do `ini` de B e depois do fim de A.
- `chicote`: `dir` = esq/dir/cima/baixo. A sai e B vem colado atrás, com borrão de movimento. Manter a mesma
  direção numa sequência.
- `mergulho`: zoom pra dentro de A, e B continua aproximando, com borda espelhada.
- `giro`: rola e continua o giro.
- `luz` / `escuro`: casar luz, estourando no branco ou no preto.
- `luma`: B aparece pelas sombras de A.

`d` ~0,33 (chicote) a 0,5 (luz). Modelo: `05-trabalho/viagem-rio/roteiro.py`: corte na batida medida da mistura
(`batidas-snap.json`), whoosh baixo terminando em cada troca e breque da bateria em câmera lenta.

Viagem com centenas de brutos:
- `inventario.py` põe tudo em ordem pela hora real (Live Photo pelo EXIF);
- `folhas.py` faz miniaturas em ordem;
- `tira.py` faz a linha do tempo dos clipes longos.

MP4 salvo depois (WhatsApp) traz a data de quando foi salvo, não de quando foi filmado: ordenar pelo conteúdo.

## Armadilhas já vistas

- Foto pequena (360x480 do iCloud) não aguenta tela cheia: usar `modo:'polaroide'`.
- Vazamento de luz/brilho acima de ~0,4 estoura a imagem; texto por cima some.
- Filmadora em janela recorta o MEIO do quadro: em selfie de público os rostos
  ficam embaixo, usar `osd.cheia` + `foco` nos rostos.
- Texto menor que ~60 px (em 1080) some no celular; cursiva fina precisa contorno.
- faster-whisper quebra com PyAV novo no `decode_audio`: o `transcrever.py` já passa o áudio carregado.
- Whisper com contexto da frase anterior inventa letra em música (`transcrever.py` já roda sem contexto).
- A grade de batidas do librosa (`analisar_musica`) atrasa ~65 ms e deriva. Encaixar corte em "ataque mais
  próximo da palavra" deu corte sincopado e irregular: usar só a `grade_batida`.
- `librosa.beat.tempo` não existe no librosa 1.0: é `librosa.feature.tempo`.
- Achar música ao vivo só pela bateria (ou por harmonia) não funciona: groove repete e celular estraga o
  chroma. Letra primeiro, bateria depois (`encaixar_ao_vivo`).
- Folha de quadros com `select` + `fps`: o `fps` preenche o buraco com cópias. Use `fps=1,select=...` e `-fps_mode vfr`.
- `grep` em pipe pra arquivo segura a saída até o fim (sem progresso no log): use `python -u` direto pro arquivo.
- Strobe, glitch e inversão aparecem como "corte fora" no `qa_cortes`: confira se é efeito de propósito.
- Disco é curto: não gerar proxy; apagar prévias ao entregar.
