# Plano: Quase Nada Vídeos

**Objetivo:** uma skill do Claude Code (`editar-video`) que pega o bruto, as
referências e o pedido e entrega o **vídeo pronto**: mp4 completo (cortado,
legendado, com zoom, música e mixagem), sem passar por editor nenhum. Ajuste se
pede em texto.

**Diferencial:** ninguém tem, aberto, o "edita igual essa referência" a partir de
vídeos de exemplo. Cada referência vira um `estilo.json` medido e reaproveitável.
A pesquisa completa está em [PESQUISA.md](PESQUISA.md).

---

## Modos de vídeo

O **modo** diz o que manda na edição. O **estilo** (referência) diz como fica a cara
do vídeo. Os dois se combinam: modo `show` + estilo `show-acelerado`, adaptado à
música do pedido.

| Modo | Quem manda | Etapas principais | Exemplo |
|---|---|---|---|
| `show` | **a música** | grade de batidas/seções da trilha → escolha dos melhores momentos dos brutos (Claude olha as folhas de quadros) → montagem no ritmo + assinatura do estilo | aftermovie de show, edit de artista |
| `vlog` | a música + a sequência do dia | igual ao `show`, com mais respiro, formatos misturados e texto de contexto | lifestyle (tipo os do rodrigues.mp3) |
| `falado` | **a fala** | transcrição → corte de silêncio/muleta/retake → legenda palavra por palavra | dev/humor falando pra câmera |
| `brecho` | o produto | peça em destaque, preço/drop em texto, música no ritmo | provador, drop novo |

**Primeiro a ser construído: `show`** (é o material que chegou). Ele não precisa de
transcrição, então o modelo de fala (1,6 GB) fica pra quando o modo `falado` vier.

---

## Como vai funcionar (visão do usuário)

1. Joga o bruto em `01-brutos/<nome-do-video>/`.
2. Joga referências em `02-referencias/<estilo>/` + `notas.md` (o que gosta nelas). Só uma vez por estilo.
3. Escreve o pedido em `03-pedidos/<nome-do-video>.md` (modelo em `_modelo.md`), ou fala direto no chat.
4. No Claude Code: "edita o vídeo drop-35 no estilo legenda-amarela".
5. O Claude mostra o **plano de edição** (o que corta, onde dá zoom, ganchos, música) com imagens da timeline. **Você aprova ou ajusta.**
6. Sai a prévia em meia resolução, você pede ajustes em texto ("tira o zoom do segundo 12", "legenda menor"), e depois o final.
7. Em `06-saida/<nome-do-video>/` fica o `final.mp4` pronto pra postar, mais um
   `final-sem-musica.mp4` (troca só o áudio, sai em segundos) pra quando a música
   tiver que entrar pelo app (ver licença de música na PESQUISA §7).

---

## Pipeline (o que roda por baixo)

Tudo intermediário fica em `05-trabalho/<nome-do-video>/` (dá pra retomar de qualquer etapa).

| # | Etapa | Ferramentas | Arquivo gerado |
|---|---|---|---|
| 0 | **Ingerir:** normaliza pra fps constante + proxy leve + áudio WAV 48k | ffprobe, ffmpeg + Quick Sync | `midia.json`, `proxy/`, `audio.wav` |
| 1 | **Transcrever:** palavra por palavra com tempo exato | faster-whisper (WhisperX align só se a borda da palavra sair ruim e o disco deixar) | `palavras.json` |
| 2 | **Analisar bruto:** cenas, rostos, o que tem em cada take | PySceneDetect, MediaPipe, Gemini | `brutos.json` |
| 3 | **Analisar referência** (1x por estilo, fica em cache) | extrator nosso + RapidOCR + beat_this + Gemini | `02-referencias/<estilo>/estilo.json` |
| 4 | **Planejar:** Claude cruza pedido + estilo + regras de mercado + transcrição | Claude | `edl.json` + `plano.md` + `timeline.png` |
| | **CHECKPOINT: você aprova o plano** | | |
| 5 | **Montar:** corte cru, depois acabamento e mixagem | ffmpeg (corte), Remotion (legenda/zoom/texto), DeepFilterNet + sidechain + loudnorm (áudio) | `previa.mp4` (meia resolução) |
| 6 | **Revisar (crítico):** extrator roda no resultado e compara com o `estilo.json`; checa safe zone, LUFS, legenda no rosto; Claude olha os quadros nos cortes | extrator + checagens | `revisao.md` (até 2-3 voltas sozinho) |
| | **CHECKPOINT: você vê a prévia** | | |
| 7 | **Exportar:** final em resolução cheia + versão sem música; limpa os pesados do `05-trabalho` | libx264 | `06-saida/<nome-do-video>/` |

**Memória por vídeo:** `05-trabalho/<nome-do-video>/projeto.md` guarda decisões e
pedidos de ajuste (ideia do video-use). Quando você volta dias depois e pede
"muda a legenda", o Claude sabe o que já foi feito.

**Divisão de trabalho:**
- **Python** (`ferramentas/`): medição e processamento, determinístico e testável.
- **Remotion** (`ferramentas/remotion/`): componentes fixos que só leem JSON.
- **Claude**: só decisão (o que cortar, onde dar ênfase, qual take é melhor) e escreve dados, não código.

---

## Fases de construção

### Fase 0: preparar o terreno
- [ ] **Instalação enxuta**, porque o disco fica como está (13,9 GB livres): ~2,6 GB no total.
  - Python sem torch: faster-whisper, scenedetect + opencv-headless, ffmpeg-normalize, librosa (~0,3 GB), num venv em `ferramentas/.venv`.
  - Modelo large-v3-turbo (~1,6 GB, cache do HuggingFace).
  - Remotion + Chrome headless (~0,7 GB).
  - Fica de fora até sobrar espaço: torch, WhisperX (+1,3 GB do modelo pt), Demucs, beat_this.
  - Plano B de disco zero pra transcrição: ElevenLabs Scribe (~US$ 0,02 por 5 min).
- [ ] Criar o projeto Remotion em `ferramentas/remotion/` e instalar as skills oficiais (`npx skills add remotion-dev/skills`).
- [ ] **Benchmark na máquina:**
  - velocidade da transcrição (turbo × small);
  - fps de render do Remotion (`npx remotion benchmark`);
  - se o `--gl=angle` usa a Iris Xe.
- [ ] Você coloca **1 bruto real + 2-3 referências + 1 pedido** pra servir de caso de teste fixo.

### Fase 1: corte cru (a base de tudo)
Etapas 0, 1, 4 (sem estilo), 5 só com ffmpeg, e 7.
- Corta silêncio, muleta e retake; folgas e fades de áudio corretos.
- Legenda simples (ASS via ffmpeg).
- -14 LUFS.
- A skill `editar-video` nasce aqui, com os checkpoints e o ajuste por texto.

### Fase 2: acabamento moderno
A partir daqui o mp4 sai no padrão de entrega. Como não tem editor no meio, essa
fase é obrigatória, não um extra. Remotion entra na etapa 5:
- 3-5 estilos de legenda da casa (sem emoji), punch-in em frase-chave e texto de gancho, tudo respeitando a safe zone.
- Transições só em mudança de bloco.
- SFX em evento de edição e música com ducking.
- Prévia em meia resolução e final em resolução cheia.

### Fase 3: referência → estilo (o diferencial)
- Extrator da etapa 3 gerando o `estilo.json`.
- O planejador passa a seguir o estilo.
- A etapa 6 compara o resultado com as tolerâncias.
- Cada estilo aprovado vira preset reutilizável.

### Fase 4: extras (sob demanda)
- Reenquadrar 16:9 → 9:16 seguindo o rosto.
- B-roll: banco próprio + Pexels, com checagem de relevância por visão.
- LUT tirado da referência.
- Corte no beat pra montagem musical (provador do brechó).
- Score de gancho.

---

## Decisões já tomadas (e por quê)

- **Remotion, não HyperFrames.** React (você já usa), lida com vídeo gravado com precisão de quadro, grátis até 3 pessoas. O HyperFrames vira catálogo de estilos.
- **Não fazer fork do video-use.** Copiar ideias e trechos (MIT, com atribuição): EDL, regras de corte, auto-revisão por imagem da timeline, `projeto.md`. O código dele é instável no Windows e depende de transcrição paga.
- **Entrega é o mp4 pronto, sem editor no meio** (decisão do Vinicius em 03/11). Nada de XML, OTIO ou CapCut: todo ajuste é pedido em texto e re-renderizado. Por isso a memória por vídeo (`projeto.md`) e a revisão automática pesam mais.
- **Transcrição local por padrão,** com ElevenLabs Scribe (~US$ 0,02 por 5 min) como modo premium quando a muleta importa.
- **Gemini só pra sentido,** nunca pra tempo de corte (timestamp em segundo inteiro e com deriva).
- **Zero emoji** em legenda e texto. Os presets que trazem emoji ficam em lista negra.

## Riscos

- **Disco:** 13,9 GB livres, sem liberar por enquanto. Mitigação:
  - instalação enxuta (~2,6 GB);
  - proxy só em 540p;
  - ao entregar, o `05-trabalho/<video>/` fica só com JSON/MD (apaga proxy e prévias).
  Um bruto 4K de 5 min já ocupa ~2 GB, então mais de 2-3 vídeos parados nas pastas aperta.
- **Sem editor no meio, a qualidade depende 100% do pipeline.** Mitigação: os 2 checkpoints, a revisão automática contra o `estilo.json` e o ajuste por texto.
- **Render no CPU:** o Remotion sem GPU pode ser lento em efeito pesado. Mitigação: prévia em meia resolução, sem vidro/blur/motion blur por padrão, medir na Fase 0.
- **Música no brechó:** a biblioteca do Instagram é só pra uso pessoal. Sempre sai versão sem música.
- **Licença do Remotion** se um dia for vídeo da Ridolfi (empresa com 4 ou mais pessoas): precisa de licença paga.
