# Pesquisa de campo: edição de vídeo com IA (03/11/2026)

Feita por 4 agentes em paralelo: (1) skills e MCPs de agente, (2) motion graphics,
(3) ferramentas de processamento, (4) padrões de mercado e extração de estilo.
Números de estrelas, preços e versões são do dia da pesquisa. O que está marcado
**[medir]** é estimativa e precisa ser medido na máquina antes de virar regra.

Máquina alvo: i5-1155G7 (4c/8t), 16 GB RAM, Intel Iris Xe (sem CUDA), Windows 11,
Python 3.12, Node 22, ffmpeg (gyan essentials, fev/2025) com Quick Sync, libass,
vidstab, zscale, rubberband, lut3d, loudnorm, arnndn e sidechaincompress já presentes.

---

## 1. O que já existe (pra não reinventar)

### Skills de agente pra edição

| Projeto | O que faz | Licença | Windows | Gera projeto editável? | Veredito |
|---|---|---|---|---|---|
| [browser-use/video-use](https://github.com/browser-use/video-use) (30k estrelas) | Skill de Claude Code: transcreve, empacota a transcrição em frases, o LLM escreve um `edl.json`, o ffmpeg renderiza segmento a segmento e o Claude se auto-avalia olhando PNGs da timeline nos pontos de corte (até 3 passadas). Corta silêncio e muleta, legenda, -14 LUFS, memória da sessão em `project.md` | MIT | Ruim: ~11 PRs de correção pra Windows abertos (caminhos, UTF-8, acentos) | Não, só mp4 | **Base de ideias + copiar trechos com atribuição.** É o mais perto do que queremos, mas depende do ElevenLabs Scribe (pago) e não tem referência de estilo |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) (78k) | HTML/CSS/GSAP vira MP4 via Chrome headless. 8 skills, ~450 blocos prontos (legendas, transições, lower thirds) | Apache-2.0 | Sim | Projeto próprio | **Catálogo de ideias** pra legendas e motion. O `reverse-any-video` (analisa referência) é pago e na nuvem |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | 13 skills oficiais do Remotion (create, captions, render...) | (Remotion: grátis até 3 pessoas) | Sim | Projeto Remotion | **USAR** junto com o Remotion |
| [calesthio/OpenMontage](https://github.com/calesthio/OpenMontage) (75k) | Orquestrador com pipelines YAML, checkpoints de aprovação e **análise de vídeo de referência** (ritmo, cenas, estilo) | AGPL-3.0 | Sim (PowerShell) | Não | **Só ideias** (AGPL: não copiar código) |
| [tenfoldmarc/video-edit-skill](https://github.com/tenfoldmarc/video-edit-skill) | Talking head → Reel: melhor take, punch-in, texto atrás da cabeça, checagem de safe zone, QA quadro a quadro | Sem licença | Sim | Não | **Só ideias** (checklist de Reels muito bom) |
| [barefootford/buttercut](https://github.com/barefootford/buttercut) | Claude monta corte em YAML e exporta XML pra Premiere/Resolve/FCP | Não-comercial | **Não** (só Mac) | Sim | **Só a ideia** YAML → XML |
| [FireRed-OpenStoryline](https://github.com/FireRedTeam/FireRed-OpenStoryline) | Agente de edição; salva um "estilo" como skill reutilizável | Apache | Manual | Não | **Ideia:** cada referência vira preset |

**Lacuna confirmada pelas 4 frentes:** ninguém tem, aberto, o "aprende o estilo
de edição de vídeos de referência e aplica no meu bruto". O OpenMontage chega
perto e o HyperFrames cobra por isso. **Esse é o diferencial do projeto.**

### MCPs de editores (controlar o programa ao vivo)

| MCP | Situação | Veredito |
|---|---|---|
| [davinci-resolve-mcp](https://github.com/samuelgursky/davinci-resolve-mcp) | MIT, muito completo, mas script externo exige **Resolve Studio** (pago); a ponte pra versão grátis é frágil | Pular: importar XML/OTIO no Resolve grátis resolve |
| Premiere / After Effects MCPs | Exigem Adobe pago; AE exige GPU dedicada de 4 GB (Iris Xe não passa) | Pular |
| [capcut-cli](https://github.com/renezander030/capcut-cli) / [VectCutAPI](https://github.com/sun-guannan/VectCutAPI) | Escrevem rascunho do CapCut direto. Testado no CapCut 8.5/8.6 Windows. Formato muda entre versões | **Opcional, experimental** (se você finaliza no CapCut) |
| [fcpxml-mcp-server](https://github.com/DareDev256/fcpxml-mcp-server) | Gera/valida FCPXML offline | Talvez, como validador |
| OpenChatCut | Editor multitrilha com MCP local, exporta FCPXML e CapCut | Acompanhar (AGPL, muito novo) |

Conclusão: **não precisamos de editor nenhum.** Decisão de 03/11: a entrega é o
mp4 pronto, então MCP de editor e exportação de projeto editável ficam de fora.

---

## 2. Stack escolhida (uma ferramenta por função)

| Função | Escolha | Por quê | Custo/peso |
|---|---|---|---|
| Transcrição pt-BR com tempo por palavra | **faster-whisper** large-v3-turbo int8 + VAD | MIT, roda em CPU sem torch, ~4-7 min pra 5 min de áudio **[medir]** | ~1,6 GB de modelo |
| Alinhamento fino da palavra (corte preciso) | **WhisperX align** com wav2vec2 português | borda de palavra bem mais justa que a do Whisper | ~1,3 GB + torch CPU |
| Transcrição "premium" (opcional) | **ElevenLabs Scribe v2** | mantém muletas ("ahn", "tipo"), ~US$ 0,02 por 5 min | API paga |
| Silêncio, muleta e retake | **código nosso**: lacunas entre palavras + VAD; retakes por similaridade (`rapidfuzz`), Claude escolhe o melhor take | não existe lib madura; ~200 linhas | - |
| Corte rápido de "ar morto" | [auto-editor](https://github.com/WyattBlue/auto-editor) (.exe) | também exporta XML pra Premiere/Resolve/Kdenlive | leve |
| Limites de cena | **PySceneDetect** (TransNetV2 se falhar em corte rápido) | BSD, CPU, mais rápido que tempo real | leve |
| Render dos cortes | **ffmpeg**: cada segmento recodificado com os mesmos parâmetros e depois `concat -c copy`; **Quick Sync** pra proxy/prévia, **libx264** no final | regra do video-use: `-c copy` direto só corta em keyframe | já instalado |
| Acabamento (legenda animada, zoom, texto, transição) | **Remotion** + `@remotion/captions` | ver seção 3 | Node, ~centenas de MB |
| Limpeza de voz | **DeepFilterNet3** (binário, sem torch); `arnndn` do ffmpeg de reserva | MIT/Apache | leve |
| Loudness | **ffmpeg-normalize** (loudnorm 2 passadas, -14 LUFS / -1 dBTP) | padrão de mercado | leve |
| Música abaixando sob a voz | `sidechaincompress` do ffmpeg | nativo | - |
| Batida da música (cortar no beat) | **beat_this** (CPU, `--gpu=-1`) | MIT, segundos por música | leve |
| Separar voz/música da referência | **Demucs**, só sob demanda | ~1,5x a duração no CPU | ~0,1 GB |
| Reenquadrar 16:9 → 9:16 | **MediaPipe Tasks Face Detector** + suavização nossa + `crop` do ffmpeg | Apache; API antiga `mp.solutions` morreu na 0.10.31 | leve |
| Ler legenda de vídeo de referência | **RapidOCR** (PP-OCRv5 latino) | ONNX no CPU | leve |
| Entender vídeo (referência e bruto) | **Gemini** (alias `-latest` do Flash) | ~US$ 0,01-0,07 por referência de 5 min | API (chave já existe) |
| ~~Projeto editável~~ | **Descartado em 03/11** (entrega é o mp4 pronto). Se um dia voltar: OpenTimelineIO → FCP7 XML (Premiere e Resolve) ou `.otio` pro Resolve | só carrega corte, trilhas e marcadores | - |

**Pegada total de instalação:** ~5-6 GB (venv com torch CPU + modelos) **[medir]**.
**Ponta a ponta, bruto de 5 min → reel de 60 s:** ~10 min **[medir]**.

**Becos sem saída já mapeados (não tentar):**
- Gemini como transcrição: timestamp em segundo inteiro e com deriva.
- CrisperWhisper: pesos não-comerciais e sem pt-BR.
- Parakeet v3: treinado em português de Portugal.
- MoviePy pra acabamento: lento.
- Motion Canvas / Revideo: parados.
- After Effects / nexrender: exige GPU dedicada.
- Shotstack / Creatomate: nuvem paga.
- FCPXML via OTIO: adaptador parado na 1.8 e o FCP é só Mac.
- Resolve via script: exige Studio.
- `zoompan` em vídeo: treme, melhor punch-in estático por segmento.

---

## 3. Acabamento: Remotion

**Por que Remotion e não HyperFrames:**
- Você já trabalha com React (React Native).
- Lida com vídeo gravado de forma documentada e com precisão de quadro (`<OffthreadVideo>`).
- Tem receita oficial de rampa de velocidade.
- A API de legenda é tipada.
- Tem muito mais material na internet.
- Tem skills oficiais pro Claude.

O HyperFrames fica como catálogo pra portar estilos (Apache, com atribuição).

**Licença:** grátis pra empresa de até 3 pessoas. Se um dia o vídeo for feito
**por ou para** uma empresa com 4 ou mais pessoas que seja dona do projeto Remotion
(talvez a Ridolfi), precisa da Company License (US$ 25/mês por pessoa, mínimo de
US$ 100/mês). Entregar só o mp4 a partir da Quase Nada continua grátis.

**Como fica:** o Claude gera um **JSON de timeline** (cortes, palavras, zooms,
textos, palavras de destaque) e componentes React fixos consomem esse JSON. O LLM
edita dados, não código, o que é muito mais confiável.

**Legendas:** `createTikTokStyleCaptions` transforma as palavras em "páginas" de
1-3 palavras com a palavra ativa destacada. Pontos de partida:
- `npx create-video@latest --tiktok`
- Remotion Elements (Popping Word, Word Highlight, Pill; conferir a licença)
- 81 templates MIT em reactvideoeditor/remotion-templates
- catálogo do HyperFrames (highlight, pill-karaoke, kinetic-slam, weight-shift...)

**Sem emoji (regra da casa):** os presets dessas ferramentas colocam emoji por
padrão (`caption-emoji-pop`, efeito do pycaps), então entram em lista negra. No
lugar de emoji:
- cor de destaque na palavra
- sublinhado ou marca-texto que varre a palavra
- troca de peso da fonte
- "pop" de escala
- ícone SVG desenhado com `@remotion/paths`. Bibliotecas: Lucide (ISC), Phosphor (MIT), Material Symbols (Apache).

**Fontes livres (OFL):** TikTok Sans (aberta pelo próprio TikTok), Montserrat,
Inter, Anton e Bebas Neue. Cuidado com fonte "grátis" do DaFont: muitas são só
pra uso pessoal.

**O que pesa no CPU:**
- **Leve:** punch-in com `spring`, texto cinético, lower third, barra de progresso, transições do `@remotion/transitions`.
- **Pesado:** `backdrop-filter` (vidro), blur, sombra empilhada, motion blur (multiplica o render pelo número de amostras), 3D. Usar pouco ou pré-renderizar em PNG.

**Dica de entrega:** exportar também **só a camada de gráficos em ProRes 4444
com alfa**. Aí dá pra finalizar no CapCut/Resolve por cima do corte sem
re-renderizar tudo.

---

## 4. Regras padrão de mercado (o editor aplica por padrão)

Fontes: docs oficiais do YouTube/TikTok + consenso de guias de editores. Meta e
TikTok **não publicam** safe zone nem loudness pra post orgânico, então os números
vêm de especificação de anúncio e de medição, com folga.

1. **Formato master:** 1080×1920, H.264 High, yuv420p, BT.709, fps constante igual ao da gravação, MP4 com faststart, AAC 48 kHz. 8 Mbps a 30 fps, 12 Mbps a 60 fps (o Instagram recomprime acima de ~12).
2. **Duração:** máximo de 180 s em Shorts e Reels. Alvo padrão de 20-45 s, com aviso acima de 60 s.
3. **Safe zone comum às 3 plataformas:** x 120-888, y 288-1248. Texto, logo e boca de quem fala ficam ali dentro. Por plataforma (topo/baixo/esq/dir):

   | Plataforma | Topo | Baixo | Esq | Dir |
   |---|---|---|---|---|
   | TikTok | 240 | 660 | 120 | 120 |
   | Reels | 269 | 672 | 65 | 65 |
   | Shorts | 288 | 672 | 48 | 192 |

4. **Primeiro quadro já com conteúdo:** sem fade do preto e sem vinheta de logo. A fala ou o texto do gancho começa em até 0,3 s e a promessa está dita até 3 s.
5. **Texto do gancho:** até 8 palavras, na faixa de cima (y 288-600), por 2-3 s.
6. **Silêncio e muleta:** corta silêncio acima de ~350 ms, muletas e falso começo. **Pausa cômica é marcada pra você decidir, não cortada.** Fade de áudio de 20-30 ms em todo corte, sem cortar no meio de palavra; folga de ~50 ms antes e ~80 ms depois.
7. **Cadência:** talking head sem plano parado por mais de 3,5 s; mediana de plano de 1,5-3 s, variando o intervalo (nunca zoom em "timer").
8. **Punch-in:** o jump cut alterna entre 100% e 112-125%. Zoom animado só em frase-chave, no máximo ~1 a cada 8 s, e nunca ampliando além da resolução nativa.
9. **Legenda sempre ligada:**
   - Fonte OFL bold de 60-80 px, branca com contorno ou sombra de 6-8 px.
   - 1-3 palavras por bloco (3-5 em tutorial), no máximo 2 linhas e 70% da largura.
   - Centro em y 0,55-0,65 do quadro, **nunca em cima do rosto**.
   - Sincronizada em ±50 ms, com uma única cor de destaque, só na palavra-chave.
10. **Zero emoji, figurinha e efeito piscando.** No máximo uma cor de destaque além da cor da marca.
11. **Leitura:** texto a no máximo 5-10 palavras por segundo; outros textos ficam pelo menos 1 s a cada 3 palavras.
12. **B-roll:**
    - Cobre 15-35% do vídeo, com inserts de 1-3 s puxados pelo que está sendo falado.
    - Cada insert passa por uma checagem de relevância com visão (é aí que o Submagic erra).
    - Fonte vertical primeiro.
13. **Transição:** corte seco por padrão. No máximo 2-3 transições estilizadas por vídeo, só em mudança de bloco.
14. **Mix:** -14 LUFS integrado (±1), pico ≤ -1 dBTP. Voz com passa-alta, redução de ruído e compressão.
15. **Música:** 18-24 dB abaixo da voz enquanto alguém fala, voltando nas pausas. Em montagem musical (provador do brechó), pelo menos 50% dos cortes no beat.
16. **SFX:** só em evento de edição (whoosh na transição ou entrada de b-roll, pop no texto, hit na piada, riser antes de revelação). No máximo ~1 a cada 3-4 s, nunca mais alto que a voz.
17. **Licença de música:** nunca assar música popular no master. Vídeo comercial (brechó) só com trilha royalty-free licenciada ou biblioteca do app. **Sempre exportar versão sem música.**
18. **Final em loop:** a última fala leva de volta pra primeira. Sem outro e sem cartão final em Shorts; CTA de até 2 s ou no meio do vídeo. (Desde 31/03/2025 o YouTube conta cada replay de Short como view.)
19. **Cor:** igualar balanço de branco e exposição entre planos, LUT da referência a ≤100% e pele natural.
20. **Sem marca d'água de terceiro.** As versões por plataforma saem de um master limpo.
21. **Portão de QA:**
    - Roda o extrator de estilo no resultado e compara com as tolerâncias da referência.
    - Confere safe zone, LUFS e legenda em cima do rosto.
    - Mostra prévia antes do render final.
22. ~~Sempre exportar projeto editável~~ (descartado em 03/11: a entrega é o mp4 pronto; o ajuste é por texto).

**Tendência 2026:** o estilo Hormozi "carregado" está saturado. O que segue em
alta é manter corte, legenda e zoom e tirar emoji, flash e SFX em excesso
("minimalismo dinâmico"). Isso bate com o teu gosto.

---

## 5. Referência → `estilo.json`

**Princípio:** medir com visão computacional e áudio, e usar o LLM só pro *sentido*.
- Benchmarks de 2025-26 mostram LLMs de vídeo abaixo do acaso em tarefas de edição.
- O Gemini 2.5 Pro acerta só 11% de sobreposição temporal ao localizar edições.
- O timestamp do Gemini é em segundo inteiro e deriva.
- Todo tempo vindo do Gemini é "encaixado" no corte real detectado.

**O que medir em cada referência:**

| Aspecto | Como | Vira |
|---|---|---|
| Cortes | PySceneDetect / TransNetV2 / AutoShot | cortes por minuto, distribuição do tamanho de plano (mediana, p10, p90), curva de ritmo a cada 5 s, cortes nos primeiros 3 s |
| A-roll × b-roll × jump cut | presença de rosto + similaridade CLIP entre planos vizinhos | % de b-roll, % de jump cut |
| Zoom / punch-in | ORB + afim parcial, ou variação do tamanho do rosto | zooms por minuto, escala, seco × animado, easing |
| Legendas | OCR (RapidOCR) a 5-10 fps na faixa da legenda | posição, tamanho, palavras por bloco, caixa, cores, animação, atraso em relação à fala, fonte mais próxima dentre as livres, presença de emoji (sinalizada, nunca copiada) |
| Cor | estatística CIELAB por plano | `.cube` ajustado por casamento de histograma, aplicado com `lut3d` |
| Áudio | Demucs + beat_this + ebur128 + classificação de SFX (CLAP/PANNs) | BPM, % de corte no beat, profundidade do ducking, SFX por minuto e por tipo |
| Fala | transcrição com tempo por palavra | palavras por minuto, pausas, taxa de muleta |
| Sentido | Gemini | tipo de gancho, humor, temas do b-roll, CTA, loop |

**Esquema proposto:**

```json
{
  "profile_version": "1.0",
  "source": {"refs": ["ref1.mp4"], "aggregation": "median", "platform": "reels", "aspect": "9:16", "fps": 30, "duration_s": 34.2},
  "pacing": {"cuts_per_min": 28, "shot_len_s": {"median": 1.9, "p10": 0.8, "p90": 3.6}, "first_3s_cuts": 2, "jump_cut_ratio": 0.6, "max_static_s": 3.5, "pacing_curve_5s": [3, 2, 2, 1, 3]},
  "framing": {"shot_scale_dist": {"ECU": 0.1, "CU": 0.5, "MS": 0.3, "WS": 0.1}, "subject_center_y": 0.42, "camera_motion": {"static": 0.8, "handheld": 0.2}},
  "zoom": {"per_min": 6, "scale": {"median": 1.15, "max": 1.3}, "mode": {"cut_punch_in": 0.7, "animated": 0.3}, "anim_ms": 250, "ease": "ease_out", "trigger": "emphasis_word"},
  "broll": {"ratio": 0.25, "avg_len_s": 1.6, "sources": {"stock": 0.3, "screen_rec": 0.5, "own": 0.2}, "layout": "full"},
  "transitions": {"hard_cut": 0.92, "whip": 0.04, "flash": 0.02, "zoom": 0.02, "fade": 0.0},
  "captions": {"present": true, "font": "Montserrat", "weight": 800, "case": "upper", "size_px": 72, "center_y": 0.6, "max_width": 0.7, "words_per_chunk": {"median": 2, "max": 4}, "lines_max": 2, "fill": "#FFFFFF", "highlight": {"color": "#FFD400", "mode": "keyword"}, "stroke_px": 7, "shadow": true, "box": null, "animation": "pop", "anim_ms": 120, "sync_offset_ms": 0, "emoji": false},
  "text_overlays": {"hook_title": {"present": true, "zone": "top_safe", "duration_s": 2.5, "words": 6}, "per_min": 2},
  "color": {"lab_mean": [56, 2, 9], "contrast_L_std": 22, "chroma": 0.38, "black_point": 0.03, "lut": "look_ref1.cube", "grain": 0.0, "vignette": 0.1},
  "audio": {"lufs": -14, "true_peak_dbtp": -1,
    "music": {"present_ratio": 0.9, "bpm": 118, "mood": "upbeat lofi", "duck_db": -20, "cut_on_beat_ratio": 0.45},
    "sfx": {"per_min": 8, "types": {"whoosh": 0.4, "pop": 0.3, "hit": 0.2, "riser": 0.1}, "on_event_ratio": 0.85},
    "speech": {"wpm": 185, "speech_ratio": 0.92, "pause_ms": {"median": 120, "max": 400}, "filler_rate": 0}},
  "structure": {"hook": {"type": "bold_claim", "text_on_frame0": true, "speech_start_ms": 150}, "cta": {"present": true, "at_s_from_end": 3, "type": "comment"}, "loop": {"seamless": true, "last_first_similarity": 0.8}},
  "semantic_notes": "resumo do Gemini: tom, recursos de humor, temas de b-roll",
  "tolerances": {"cuts_per_min": 0.2, "shot_len_median": 0.25, "zoom_per_min": 0.3, "lufs_abs": 1.0}
}
```

- Com várias referências do mesmo estilo, o perfil é a mediana de cada campo.
- **O mesmo extrator roda no vídeo que a gente editou e compara com as tolerâncias**, e é isso que fecha o ciclo de QA.
- O `notas.md` da referência ("o que eu gosto / não quero copiar") tem prioridade sobre o que foi medido.

---

## 6. O que os editores comerciais fazem (pra copiar a ideia)

| Ferramenta | Recurso que vale copiar | Onde erra (a gente faz melhor) |
|---|---|---|
| Opus Clip | Score de viralidade (gancho, fluxo, valor, tendência), reenquadramento seguindo quem fala, SFX automático | Corta clipe no lugar errado, perde contexto, tudo fica com cara de template |
| Submagic | 35+ estilos de legenda com destaque automático da palavra-chave, 6 estilos de auto-zoom | B-roll que não bate com a fala, template batido |
| Descript Underlord | Agente de corte cru; **exporta XML/FCPXML/EDL/AAF** | Usuários pedem "edita igual meus projetos anteriores" (memória de estilo) e não tem |
| Eddie AI / Gling | Corte cru + retakes, mandado direto pro Premiere/Resolve | - |
| Captions/Mirage | Escolhe um estilo e o AI Edit corta e põe b-roll | - |

**Copiar:** preset de estilo como dado, destaque de palavra-chave, SFX disparado
por evento de edição, aprovação antes do render, exportar timeline editável.
**Superar:** checar a relevância do b-roll com visão antes de inserir, decidir
limite de clipe com o contexto inteiro e **memória de estilo pelas referências**.

---

## 7. Assets e licenças

- **B-roll:**
  - Pexels API: `orientation=portrait`, 200 req/h, exige link pra Pexels no app.
  - Pixabay API: 100 req/min, cache de 24 h, sem música e sem SFX.
- **SFX:**
  - Pacotes Sonniss GDC: royalty-free comercial sem atribuição, mas proibido usar pra treinar IA.
  - Freesound, só filtrando CC0/CC-BY (pular NC).
- **Música (armadilha pro brechó):**
  - A biblioteca principal de música do Instagram é **só pra uso pessoal**. Promover negócio conta como uso comercial, **mesmo de conta pessoal**.
  - Conta comercial pode usar a Meta Sound Collection (só no Meta).
  - TikTok tem a Commercial Music Library (só no TikTok).
  - Algumas faixas do Pixabay estão no Content ID do YouTube: guardar o certificado de licença.
  - Conclusão: **exportar sem música e pôr a música dentro do app**, ou usar trilha royalty-free com certificado guardado.
- **Fontes:** Google Fonts sob OFL são seguras.
- **CapCut:** os direitos variam por asset e plano, e o "Commercial Sounds" só vale pra CapCut/TikTok.

---

## 8. Papers e referências técnicas

- *Automatic Non-Linear Video Editing Transfer* (Frey et al., CVPRW 2021). O mais perto de "edita igual essa referência": transfere enquadramento, velocidade e luz. [arXiv 2105.06988](https://arxiv.org/abs/2105.06988)
- *EditDuet*: agente editor + agente crítico iterando na timeline. É o modelo do nosso "revisar". [arXiv 2509.10761](https://arxiv.org/abs/2509.10761)
- *Prompt-Driven Agentic Video Editing*: storyboard e plano de edição como artefatos intermediários. [arXiv 2509.16811](https://arxiv.org/abs/2509.16811)
- *Timeline-Bench*: o melhor agente resolveu 15 de 56 tarefas reais de edição. **Justifica o checkpoint humano.** [arXiv 2609.35143](https://arxiv.org/abs/2609.35143v1)
- VEU-Bench (CVPR 2025) e VEBench (2026): LLMs de vídeo são fracos pra reconhecer edição, então medimos em vez de perguntar.
- Edit3K: embeddings de 3.094 ações de edição (transições, filtros, animações de texto). [arXiv 2403.16048](https://arxiv.org/abs/2403.16048)
