# Quase Nada Vídeos

Edição de vídeo com IA: você entrega o bruto, umas referências de edição que
curte e o pedido; o Claude Code devolve o mp4 pronto pra postar, cortado,
legendado, com zoom, música e mixagem no padrão de Reels/TikTok/Shorts.

- **Plano e fases:** [PLANO.md](PLANO.md)
- **Pesquisa de campo (ferramentas, padrões de mercado, licenças):** [PESQUISA.md](PESQUISA.md)

## Pastas

| Pasta | O que vai nela | Quem mexe |
|---|---|---|
| `01-brutos/<nome-do-video>/` | Gravações originais, do jeito que saíram do celular ou da câmera | você |
| `02-referencias/<estilo>/` | Vídeos de exemplo de um estilo (ou só os links), `notas.md` e a **folha de estilo aprovada** `folha.md` (modelo em `_modelo-folha.md`). A análise grava `estilo.json` aqui | você (links, vídeos, notas), Claude (`estilo.json`, `folha.md` pra você aprovar) |
| `03-pedidos/<nome-do-video>.md` | O que você quer naquele vídeo (modelo em `_modelo.md`) | você |
| `04-assets/` | Material reutilizável: `musicas/`, `sfx/`, `fontes/`, `luts/`, `logos/`, `overlays/`, `broll/` | você |
| `05-trabalho/<nome-do-video>/` | Intermediários: transcrição, análises, proxies, plano, prévias, memória do projeto | Claude (ao entregar, apaga os pesados e deixa só JSON/MD) |
| `06-saida/<nome-do-video>/` | Entrega: `final.mp4` pronto pra postar + `final-sem-musica.mp4` | Claude |
| `ferramentas/` | Scripts Python do pipeline (análise, transcrição, separação de voz, encaixe do ao vivo, render, QA) | Claude |
| `skill/` | A skill `editar-video` (SKILL.md) que vai pro `~/.claude/skills/` | Claude |

Use o **mesmo `<nome-do-video>`** em `01-brutos`, `03-pedidos`, `05-trabalho` e
`06-saida`. Ex.: `2026-11-08-drop-36`. No modo `show`, a música de fundo vai na
pasta dos brutos com nome começando por `musica` (ex.: `musica.mp3`).

## Ferramentas prontas

Venv em `ferramentas/.venv` (`pip install -r ferramentas/requirements.txt`).

| Comando | O que faz |
|---|---|
| `python ferramentas/analisar_referencia.py 02-referencias/<estilo>` | mede cortes, ataques, flashes, movimento, cor e janela de cada referência; grava `analise/` e `estilo.json` |
| `python ferramentas/analisar_musica.py <musica> <saida.json> --png mapa.png` | BPM, batidas, compassos, seções (calmo/médio/forte), ataques fortes e subidas |
| `python ferramentas/analisar_brutos.py 01-brutos/<video> 05-trabalho/<video>` | nota por segundo de cada clipe + folha de quadros; avisa HDR, câmera lenta e rotação |
| `python ferramentas/grade_batida.py <musica> <saida.json>` | grade de tempo fixa medida na bateria (colcheia, fase, semínima): onde os cortes encaixam |
| `python ferramentas/separar_voz.py <musica> <pasta>` | separa `voz.wav` e `instrumental.wav` (MDX-Net em ONNX, CPU; modelo de 64 MB baixa no 1º uso) |
| `python ferramentas/transcrever.py <arquivo> <saida.json> [--musica]` | letra ou fala com tempo de cada palavra (faster-whisper turbo, local); letra de música: rodar na `voz.wav` |
| `python ferramentas/encaixar_ao_vivo.py <musica> <letra.json> <clipe> <fala.json> <saida.json> --grade grade.json` | acha o ao vivo da mesma música (letra acha, bateria crava compasso a compasso) e lista as tomadas sincronizáveis |
| `python ferramentas/alinhar_ao_vivo.py <musica> 01-brutos/<video> <saida.json>` | versão antiga por harmonia (falhou em show filmado no celular; prefira a de cima) |
| `python ferramentas/baixar_referencias.py <estilo> <links...>` | baixa as referências por link (yt-dlp; Instagram fica listado pro Playwright) e anota de onde veio cada uma |
| `python ferramentas/achar_origem_audio.py <edit.mp4> 01-brutos/<video>` | quando ele manda um edit dele como base: de qual bruto (e de que ponto) veio cada segundo do som |
| `python ferramentas/storyboard.py 05-trabalho/<video>/plano.json` | storyboard pra aprovar antes do render: cena por cena com o quadro de verdade, o texto da tela e o que acontece |
| `python ferramentas/renderizar.py 05-trabalho/<video>/plano.json [--previa]` | monta o mp4 a partir do plano: cortes, zoom, stutter, filmadora, grade, cor de filme, textos, música + ao vivo + efeitos sonoros, -14 LUFS |
| `python ferramentas/picos_percussao.py <musica> <grade.json> <saida.json> --de K0 --ate K1` | picos da percussão na mistura (o que se ouve): onde cortar e pulsar, sem grade reta |
| `python ferramentas/atraso_ao_vivo.py <clipe> <estudio> --ini A --fim B --estudio-ini S` | atraso exato entre o som do show e o estúdio (GCC-PHAT na onda) |
| `python ferramentas/achar_tampas.py 01-brutos/<video> <saida.json>` | momentos em que algo cobre a lente, pra esconder a troca de plano ali |
| `python ferramentas/qa_cortes_picos.py <plano.json> <video.mp4>` | **QA antes de mandar**: cada corte do plano x a pancada mais forte em volta (aguda ou grave) no áudio do próprio mp4 |
| `python ferramentas/batidas_reais.py <instrumental> <grade.json> <saida.json>` | versão antiga, força por semicolcheia (erra funk balançado; prefira `picos_percussao.py`) |
| `python ferramentas/qa_cortes.py <video.mp4> [--colcheia P]` | versão antiga do QA, contra a grade reta (prefira `qa_cortes_picos.py`) |
| `ferramentas/motion/node_modules/.bin/hyperframes render --format mov` | motion (cards, ícones, títulos) em HTML/GSAP com HyperFrames; o MOV sai com transparência e entra no plano via `sobrepor` (instalar: `cd ferramentas/motion && npm i`) |

Modelos prontos pra copiar em `05-trabalho/<video>/` ficam em `skill/editar-video/exemplos/`:

- `show-roteiro.py` (show calmo) e `show-porradeiro-*.py` (grime/trap/funk com bate-cabeça);
- `brecho-pecas.py`: vídeo corrido mostrando roupas vira frente, costas e etiqueta de cada peça em corte seco, com
  índice numerado;
- `motion-*` e `logo-*`: blocos de motion e logo em 3D.

A skill `editar-video` (fluxo completo, formato do plano e armadilhas) fica em
`skill/editar-video/` e é copiada pra `~/.claude/skills/editar-video/`. Editar
sempre a do projeto e copiar de novo.

No git vai só estrutura, ferramentas, regras e padrões (inclusive as folhas de estilo aprovadas). Brutos, referências, pedidos, assets (menos as fontes),
`05-trabalho`, `06-saida` e o modelo de separação de voz ficam fora (ver `.gitignore`).
