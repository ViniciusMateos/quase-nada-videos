---
name: editar-video
description: Edita vídeo do Vinicius do bruto ao mp4 pronto pra postar (Reels/TikTok), no projeto Quase Nada Vídeos. Use quando ele pedir pra editar/montar/fazer um vídeo, edit, aftermovie, recap de show, ou mandar brutos + música + referências. Modo show (música manda) está pronto; vlog/falado/brecho seguem o mesmo esqueleto.
---

# editar-video

Projeto: `c:/estudassao/quasenada-softwarehouse/projetos/quase-nada-videos/`
(abaixo, caminhos relativos a ele). Entrega: `06-saida/<video>/final.mp4` +
`final-sem-musica.mp4`. Nada de editor/XML: ajuste é por texto e re-render.

**Antes de tudo, leia `PREFERENCIAS.md`** (vale pra todo vídeo) e, se houver,
`03-pedidos/<video>.md` e `02-referencias/<estilo>/notas.md`.

Python: `ferramentas/.venv/Scripts/python.exe -X utf8`. ffmpeg/ffprobe ficam em
`C:\yt-dlp` (`export PATH="/c/yt-dlp:$PATH"` no bash).

## Ferramentas

| Script | Pra quê |
|---|---|
| `analisar_brutos.py <brutos> <trabalho>` | nota por segundo + folha de quadros de cada clipe; avisa HDR/câmera lenta/rotação |
| `analisar_musica.py <musica> <json> --png` | seções, energia, mapa (as batidas dele derivam: pra corte use a `grade_batida`) |
| `grade_batida.py <musica> <json>` | **grade de corte**: colcheia + fase fixas medidas na bateria, semínima (pulso sentido) |
| `separar_voz.py <musica> <pasta>` | `voz.wav` + `instrumental.wav` (MDX-Net ONNX, CPU, ~5 min pra 2:40) |
| `transcrever.py <arq> <json> [--ini --fim] [--musica]` | letra/fala com tempo por palavra (faster-whisper turbo, CPU). Letra: rodar na `voz.wav` |
| `encaixar_ao_vivo.py <musica> <letra.json> <clipe> <fala.json> <json> --grade` | **ao vivo da mesma música**: letra acha o trecho, bateria crava compasso a compasso; lista as "tomadas" |
| `alinhar_ao_vivo.py <musica> <brutos> <json>` | (antigo, por harmonia: NÃO achou o ao vivo de Tons de Marrom; use o de cima) |
| `renderizar.py <plano.json> [--previa] [--de --ate]` | gera o mp4 (ver formato do plano abaixo) |
| `qa_cortes.py <mp4> [--colcheia P]` | **QA que vale**: corte detectado na imagem x batida medida no áudio do próprio mp4 |
| `analisar_referencia.py <pasta>` | mede estilo de referências (o `cut_on_onset_ratio` dele NÃO prova corte na batida) |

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
6. **Prévia:** `renderizar.py --previa` (~2 min pra 50 s), depois folha:
   `ffmpeg -i final-previa.mp4 -vf "fps=2,scale=150:-1,tile=12x9" -frames:v 1 qa.jpg`
   e OLHAR. Pra ajustar um pedaço: `--de 26 --ate 36`.
7. **QA:**
   - `qa_cortes.py final-previa.mp4 --colcheia <da grade>`: todo corte com
     desvio entre -35 e +10 ms, na semínima, ou na colcheia se for rajada.
     Flash e célula de grade aparecem como corte extra.
   - O `cut_on_onset_ratio` do `analisar_referencia` deu 94% na v1 reprovada:
     não serve de prova.
   - Volume a cada 1 s com `ffmpeg -i x.mp4 -af ebur128 -f null -`. Trecho ao
     vivo costuma vir 6-9 dB abaixo da música: subir o `ganho`.
   - Final: -14 LUFS integrado, pico <= -1.
8. **Final** sem `--previa` (~8-10 min). Apagar prévias/trechos de `06-saida`.
   Avisar por push no fim (ver memória `feedback_notificar_push_fim`).

## Formato do plano (resumo)

Tempos em segundos da SAÍDA. `planos`: `{t, d, fonte, ini, zoom:[a,b], curva:'linear|suave|soco',
foco:[x,y] (ou [[x0,y0],[x1,y1]] = câmera andando), giro, vel (ou [a,b] rampa), reverso, stutter:{trecho,vezes}, pb,
espelho:'h|caleido', sobrepor:{fonte, ini, opacidade, modo:'tela|mistura', zoom, espelho},
entrada:'desfoque|chicote|chicote_v|zoom|giro|glitch', moldura:'filmadora', osd:{hora,data,contador_ini,cheia,janela_y}}`;
foto: `modo:'cheio|polaroide', largura, marca:{caixa:[x0,y0,x1,y1], t0, d}` (marca-texto);
grade: `tipo:'grade', layout:'2x2|3h|2h', celulas:[{fonte, ini, entra, zoom, foco, pb, espelho}]`.
`efeitos`: flash, brilho, vazamento, tremor, aberracao, pb, escurecer, pulso (zoom de batida), borrao (radial),
glitch, strobe (`periodo`), inverter, duotone (`sombra`, `luz`) — `t, d, forca, ataque, forma:'cai|sino|cheio'`.
`textos`: `{t, d, texto, fonte, tam (px em 1080), cor, pos, anim:'pop|escala|subir|deslizar(de)|digitar|letra|piscar|corte',
sombra, brilho, caixa, contorno, vazado, giro, tremer (px), peso/largura (fonte variável), saida:'sumir'}`.
`audio`: `faixas` (trechos da música, `parada_fita`), `ao_vivo` (áudio dos clipes, `ganho`), `sfx`
(obturador, riser, impacto, whoosh, reverso, glitch; `termina_em` faz o som acabar no `t`), `lufs`.
Ducking: corte a faixa em trechos com `ganho` diferente e sobreponha `X` s com entrada/saída iguais
(seno² + cosseno² = volume constante); ver `estudio()`/`ao_vivo()` no roteiro de exemplo.
`look`: contraste, pretos, teto, quente, sombras_frias, saturacao, halation, grao, grao_tam, vinheta.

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
