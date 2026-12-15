"""Roteiro do edit do BRIME! (Febem, Fleezus e CESRV) no Sesc Belenzinho, 27/11/2026. v10.

Pedido dele (29/11): show porradeiro. Abre com "E aí, hoje qual vai ser?" do RADDIM (faixa 1 do EP BRIME!), o
palhaço da marca girando em 3D, apresenta os três, e vai pro "Terceiro Mundo" ("1, 2, 1, 2, 3, deixa os garoto
brincar") com bandeira e gente em cima da galera.

v4 (retorno da v3): o começo "matou" (fica); sem a data (só SESC BELENZINHO); tudo no ritmo do FUNK que toca (pulso,
foto, espelho e corte nas batidas reais da percussão, musica/hits-*.json, não no tempo reto); sem filmadora; sem o
refrão dos Nokias e sem o "agacha": do "manda vídeo" o DJ rebobina o RADDIM e cai no "1, 2, 1, 2, 3" com o som do
vídeo; no "deixa os garoto brincar" a música original vem vindo. Menos bate-cabeça, mais palco, fotos que enchem a
tela na batida, espelho, multiplicação e zoom que leva pra outro lugar.

v5 (retorno da v4): o player de áudio cobria o SESC BELENZINHO (subiu o BRIME!/Sesc); pulso do trecho da mãe preso
no padrão do funk (tamborzão: semicolcheias 2, 5, 8, 12, 14 do compasso, acento em 2, 5, 14); foto sem animação,
corte seco entre menor e cheia em cada batida, e bem menos foto (3); fora os planos que não mostram ninguém e os
closes do Fleezus no drop; no "deixa os garoto brincar" o take da contagem ROLA (com o som dele) por duas vezes do
refrão antes de voltar a cortar; a música original estava 75 ms adiantada em relação ao som do vídeo (medido:
ao vivo = estúdio + 0,095 s); o "São Paulo" estica até o fim; no fim, o vídeo do setlist (Live Photo em câmera lenta)
sem marcar música, com o palhaço do fecho como estava.

Fatos do material:
- Setlist (IMG_5683, fim do show): 01 RADDIM ... 18 TERCEIRO MUNDO ... 20 YING YANG.
- O RADDIM ao vivo NÃO foi filmado: entra de estúdio com o começo do show.
- vc_2100090 (fisheye): "deixa os garotos brincar" (34-39,5), "um, dois, um, dois, três" (39,54 a 42,82) e a
  explosão; o show toca colado no estúdio: ao vivo = estúdio + 0,533 s. Medido por GCC-PHAT (atraso entre as ondas)
  em janelas de 10 s, na mistura, no instrumental e na voz separados (+0,52 a +0,545), e pela envoltória da voz
  separada (+0,55, correlação 0,66). O drop da música cai em 43,33 no vídeo, quando a galera explode (o movimento
  dobra a partir de 43,4). A v4 (+0,02, do whisper) e a v5 (+0,095, só fluxo de percussão, que é periódico) ficaram
  uma batida fora.
- IMG_5681: o "Paulooo" estica até ~25,7 (harmônico alto 24,3-25,7) e a galera grita depois.
- IMG_5683.MOV: Live Photo do setlist (2,08 s, ~12 qps), esticado com interpolação pra caber no fecho.
- vc_210148727: gente em cima da galera (38-46 s). vc_205455: bandeira "BRIME!" (9-18 s; NÃO espelhar, tem letra).
- IMG_5681: "Muito obrigado, São Paulo!" (22,64-24,34).
- Quem é quem: Fleezus = camisa branca da seleção, boné, tatuagem (close no vc_2048204B 34-45);
  CESRV ("Cezinha") = no DJ; Febem = de preto, do lado (vc_203229 1-3 s).

Relógio: RADDIM 138 BPM (colcheia 0,43473 a partir de 0,034; o beat entra na colcheia 60 = 26,118). No trecho da
mãe o funk bate nas semicolcheias 2, 5 e 14 do compasso (fortes) e 0, 8, 12 (leves).
TERCEIRO MUNDO 135 BPM (colcheia 0,44439 a partir de 0,138; drop na colcheia 96 = 42,799). O grave (808) faz um
ciclo de 4 compassos; 112 = 144 (mesmo trecho), por isso dá pra pular de 128 pra 144 sem sentir. Breque em 156-160.
"""
import json
import math
from pathlib import Path

AQUI = Path(__file__).parent
VID = '2026-11-27-show-brime'
FPS = 30
GR = json.loads((AQUI / 'musica' / 'grade-raddim.json').read_text(encoding='utf-8'))
GT = json.loads((AQUI / 'musica' / 'grade-terceiro.json').read_text(encoding='utf-8'))
QR, FR = GR['colcheia_s'], GR['fase_colcheia_s']
QT, FT = GT['colcheia_s'], GT['fase_colcheia_s']
HR = json.loads((AQUI / 'musica' / 'hits-raddim.json').read_text(encoding='utf-8'))['semi']
HT = json.loads((AQUI / 'musica' / 'hits-terceiro.json').read_text(encoding='utf-8'))['semi']
PICOS = json.loads((AQUI / 'musica' / 'picos-mix.json').read_text(encoding='utf-8'))
PICOS_R, PICOS_T = PICOS['raddim'], PICOS['terceiro']   # [k, força]: picos de percussão da MISTURA (o que se ouve)
X = 0.06  # cruzamento de áudio


def rq(k):
    return FR + k * QR


def tq(k):
    return FT + k * QT


# ---------------------------------------------------------------- linha do tempo (saída)
PERG_FIM = 1.45                    # "E aí, hoje qual vai ser?" (0 -> 1,30)
T_B = 2.80                         # o beat do RADDIM entra (colcheia 60)
B0, B1 = 60, 80                    # trecho B: beat + áudio da mãe até o "manda vídeo, né?"
GIRO = 0.12                        # o tempo 1 da colcheia 80 bate antes do rewind
VIVO = 'vc_2100090A29DA134D0B.MP4'
V_UM, V_DROP = 39.54, 42.82        # "Um" ... fim do "três"
F0, F1, F2, F3 = 96, 128, 144, 160  # drop 96-128, pula pra 144-160 ("deixa os garoto" + breque)


def r_out(k):
    """Saída da colcheia k do RADDIM (trecho B)."""
    return T_B + rq(k) - rq(B0)


OFS_VIVO = 0.533                   # ao vivo = estúdio + 0,533 s (GCC-PHAT na onda; v5 usou 0,095 = uma batida fora)
# v8 (pedido dele): do "manda vídeo, né?" (RADDIM k80) pula pra VIRADA que vem antes do "forró boys" (k92-95,8: pancadas
# em 92, 93, 93,5, 94 e 95) e, no lugar do "for-", entra o "dei-xa os" do Terceiro Mundo (só a voz, k82,5; o "garoto" cai
# no 84, onde o Terceiro entra cheio):
# coro "deixa os garoto brincar", subida, "um, dois, um, dois, três" e o drop, com a música original o tempo todo.
VIR0, VIR1, VIR_FIM = 92, 96, 95.8   # compasso da virada no RADDIM; corta antes do "for-" (~95,85)
TER_ENTRA = 88                       # compasso do Terceiro que entra no lugar do 96 do RADDIM (v9: 88, mais curto)
VIRADA = [92, 93, 93.5, 94, 95]      # 92 = começo da virada; os 4 "tum" do GRAVE em 93, 93,5, 94 e 95 (v14, pedido dele)
T_FILL = round(r_out(B1), 3)         # saída do k80 = começo da virada (pulo de compasso, no tempo)
T_SW = round(T_FILL + (VIR1 - VIR0) * QR, 3)  # entra o Terceiro (k84)
T_F = round(T_SW + tq(F0) - tq(TER_ENTRA), 3)  # DROP do Terceiro Mundo
T_UM = round(T_F - (tq(F0) + OFS_VIVO - V_UM), 3)  # "Um" da contagem (o vídeo ao vivo casa com o estúdio: +0,533 s)


def v_out(k):
    """Saída de uma colcheia k da virada do RADDIM."""
    return T_FILL + rq(k) - rq(VIR0)


def V(k):
    return q30(v_out(k))
# v10: o bate-cabeça canta "deixa os garotos brincar" UMA vez só (pedido dele): a música pula do 104 pro 112. Os compassos
# 96 e 112 são o mesmo (chroma 0,96; ciclo de 4 compassos 96=112, 100=116, 104=120, 108=124), então o pulo só repete o par
# de compassos 1-2, no tempo.
J0, J1 = 103.65, 111.65  # pulo ENTRE pancadas (103,82 fica de fora, 111,97 entra): sem pancada dobrada
T_J = T_F + tq(J0) - tq(F0)
T_F2 = T_J + tq(F1) - tq(J1)


def t_out(k):
    if k <= J0:
        return T_F + tq(k) - tq(F0)
    if k < J1:
        return T_J  # trecho pulado (nada deve cair aqui)
    if k <= F1:
        return T_J + tq(k) - tq(J1)
    return T_F2 + tq(k) - tq(F2)


T_G = t_out(F3)                    # "Muito obrigado, São Paulo!"
G_INI = 22.30
T_SET = round(t_out(167.81), 3)    # o "São Paulooo" estica até ~25,7; o setlist entra no pico forte 167,81 do instrumental
DUR = round(T_SET + 3.6, 3)


def q30(t):
    """Quadro MAIS PRÓXIMO (v10; antes era o de baixo e o pico caía ~17 ms depois do corte)."""
    return math.floor(t * FPS + 0.5) / FPS


def R(k):
    return q30(r_out(k))


def T(k):
    return q30(t_out(k))


def vivo_out(c):
    """Saída do instante c do clipe da contagem/drop (vc_2100090)."""
    return round(T_UM + c - V_UM, 3)


def vivo_src(t):
    return round(V_UM + t - T_UM, 3)


def r_letra(m):
    """Saída de um tempo m (s) do RADDIM de estúdio (sílaba, ~1,5 quadro antes)."""
    if m < 2:
        return round(m - 0.04, 3)
    return round(T_B + m - rq(B0) - 0.05, 3)


# ---------------------------------------------------------------- batidas reais (o funk que toca)
def hits_b(k0, k1, lim=0.38):
    """RADDIM: caixa/perc do funk (médio e agudo). (k, força)"""
    return [(s['k'], max(s['medio'], s['agudo'])) for s in HR if k0 <= s['k'] < k1 and max(s['medio'], s['agudo']) > lim]


def hits_t(k0, k1, lim=0.45):
    """TERCEIRO: o grave (808)."""
    return [(s['k'], s['grave']) for s in HT if k0 <= s['k'] < k1 and s['grave'] > lim]


def rel(t0, ks, f=None):
    f = f or T
    return [round(f(k) - t0, 3) for k in ks]


# ---------------------------------------------------------------- planos
FLEEZUS, CESRV_FEBEM = 'vc_2048204B6ADCD38EE6.MP4', 'vc_203229020A21018D09.MP4'
BANDEIRA, EM_CIMA = 'vc_205455F3FC52B88148.MP4', 'vc_210148727C4B4DDB5A.MP4'
MOSH1 = 'vc_203640481D120A9D03.MP4'
# o moleque no ombro: take com foco nele (compor.py foco) feito do bruto de OMBRO_INI a +0,9 s
OMBRO, OMBRO_INI = 'vc_205632559279558B06.MP4', 7.2
OMBRO_FOCO = '05-trabalho/2026-11-27-show-brime/pecas/ombro-foco.mp4'
# palco (nomes completos achados pelo prefixo):
#   vc_204513 2,5 azul no DJ; 12,5 de amarelo com o DJ; 25 palco com as mãos | vc_210225 2 o MC de branco no vermelho
#   vc_203244 palco vermelho, MC em pé | vc_204547 palco amarelo | vc_205813 palco amarelo, geral | vc_203437 cabine azul
#   vc_201641 silhuetas dos três no azul | vc_204115 luz branca, mãos pro alto | vc_205418 azul com bandeira | vc_210401 vermelho
P = '05-trabalho/2026-11-27-show-brime/pecas/'


def _nome(prefixo):
    pasta = AQUI.parents[1] / '01-brutos' / VID
    return next(pasta.glob(prefixo + '*')).name


P_DJ, P_VERM, P_AMAR, P_GERAL = _nome('vc_204513'), _nome('vc_210225'), _nome('vc_204547'), _nome('vc_205813')
P_DJAZUL, P_SILH, P_MAOS, P_AZUL, P_RED = _nome('vc_203437'), _nome('vc_201641'), _nome('vc_204115'), _nome('vc_205418'), _nome('vc_210401')
P_VERM2, P_PERTO = _nome('vc_203244'), _nome('vc_203716')

# foto: entra um pouco menor e, a cada batida do funk, corta seco entre cheia e menor (sem animação; pedido dele)
def foto(t, cena, arq, ks, f=None, **x):
    return (t, cena, arq, 0, dict(modo='batida', alterna=True, batidas=rel(t, ks, f), zoom=1.0, foco=[0.5, 0.5], largura=0.82,
                                  fundo=0.42, **x))


FIM_VIDEO = 2.5 + (T_FILL - R(77.25))  # onde o take do "manda vídeo" está quando começa a virada
MC_MAOS = CESRV_FEBEM                  # vc_203229 26,8-28,6: o MC no palco de braço pro alto e a galera de mão pra cima

def salto(ks, cena, fonte, ini0, zooms, foco, f=None, vel=1.0, espelhar=True, primeiro=None, inis=None):
    """Corte seco em cada batida (ks) dentro do mesmo take: o tempo da fonte segue corrido (ou 'inis' dá o ponto de cada
    pedaço) e cada pedaço troca de zoom e de lado. 'primeiro' = extras só do 1º pedaço."""
    f = f or T
    out = []
    for i, k in enumerate(ks):
        x = dict(zoom=zooms[i % len(zooms)], foco=foco[i % len(foco)] if isinstance(foco[0], list) else foco, curva='soco')
        if vel != 1.0:
            x['vel'] = vel
        if espelhar and i % 2:
            x['espelho'] = 'h'
        if i == 0 and primeiro:
            x.update(primeiro)
        ini = inis[i] if inis else round(ini0 + (f(k) - f(ks[0])) * vel, 3)
        out.append((f(k), cena, fonte, ini, x))
    return out


# v9: TODO corte e pulso cai num pico de percussão MEDIDO na mistura (musica/picos-mix.json), sem arredondar pra grade.
# RADDIM: o funk é balançado (+0,62 e +1,38 no compasso, não +0,5/+1,25). TERCEIRO: o que soa é a caixa nas ímpares
# (x,98) e as pares (x,97); o 808/bumbo do +0/+2,25 é grave longo e não marca corte.
CORTES = [
    # ---- A: "E aí, hoje qual vai ser?" (Nokia + player do clipe por cima) — aprovado na v3
    (0.0, 'Abertura: qual vai ser?', 'IMG_5687.MOV', 0.2, dict(zoom=[1.2, 1.4], foco=[0.5, 0.45], curva='suave', desfocar=[5, 2])),
    (PERG_FIM, 'Rádio sintonizando', 'IMG_5685.MOV', 0.0, dict(zoom=[1.1, 1.3], foco=[0.5, 0.42], entrada='glitch')),
    # ---- B: as pancadas soltas do RADDIM (60, 60,96, 61,67, 62,96), uma foto viva do palco em cada, debaixo do palhaço
    (R(60), 'Vai ser BRIME', 'IMG_5631.MOV', 0.0, dict(zoom=[1.3, 1.05], curva='soco', foco=[0.5, 0.5])),
    (R(60.96), 'Vai ser BRIME', 'IMG_5628.MOV', 0.3, dict(zoom=[1.25, 1.05], curva='soco', foco=[0.5, 0.5])),
    (R(61.96), 'Vai ser BRIME', 'IMG_5639.MOV', 0.4, dict(zoom=[1.2, 1.05], curva='soco', foco=[0.5, 0.5])),
    (R(62.96), 'Vai ser BRIME', 'IMG_5633.MOV', 0.3, dict(zoom=[1.25, 1.05], curva='soco', foco=[0.5, 0.5])),
    # o beat entra no 63,97 (a pancada mais forte); depois o funk: 65,39 66,24 66,97 67,60
    # Febem (de preto, touca): o recorte dele chega arrastado da esquerda e cai no beat (63,97), como o do Fleezus
    (R(63.97), 'Febem', P_DJ, 13.3, dict(zoom=[1.6, 1.7], foco=[0.62, 0.45], curva='soco')),
    (R(65.39), 'Febem', P_DJ, 13.92, dict(zoom=[1.9, 2.0], foco=[0.64, 0.42], curva='soco', espelho='h')),
    *salto([66.24, 66.97, 67.60], 'Febem', CESRV_FEBEM, 1.8, [[1.6, 1.7], [1.9, 2.0], [1.7, 1.8]],
           [[0.7, 0.6], [0.7, 0.55], [0.7, 0.58]], f=R, inis=[1.8, 2.8, 2.5]),
    # Fleezus (o recorte chega no 68,62): 68,62 69,24 69,97 70,95
    *salto([68.62, 69.24, 69.97, 70.95], 'Fleezus', FLEEZUS, 34.3, [[1.18, 1.25], [1.35, 1.42], [1.2, 1.3], [1.25, 1.35]],
           [[0.5, 0.4], [0.5, 0.42], [0.5, 0.45], [0.5, 0.45]], f=R, inis=[34.3, 34.6, 39.0, 43.5]),
    # CESRV nos pratos (só os trechos nítidos, câmera lenta): 71,98 72,62 73,38 74,44
    *salto([71.98, 72.62, 73.38, 74.44], 'CESRV', CESRV_FEBEM, 9.9, [[1.15, 1.2], [1.3, 1.35], [1.2, 1.3], [1.35, 1.45]],
           [[0.58, 0.55], [0.58, 0.55], [0.55, 0.58], [0.55, 0.58]], f=R, vel=0.45, inis=[9.9, 10.05, 11.95, 12.1], primeiro=dict(entrada='giro')),
    # "manda foto aí": a foto entra menor no 74,80 e corta seco cheia/menor/cheia em 75,60 75,98 76,63
    foto(R(74.80), 'Manda foto aí', 'IMG_5629.JPEG', [75.60, 75.98, 76.63], f=R),
    # "manda vídeo": palco, vira de lado em 78,97 e 79,61
    (R(77.38), 'Manda vídeo', P_AMAR, 2.5, dict(zoom=[1.1, 1.25], foco=[0.5, 0.55], espelho='batida', batidas=rel(R(77.38), [78.97, 79.61], R))),
    # ---- a virada do RADDIM (as pancadas do grave: 92, 93, 94, 95): o mesmo take, soco de zoom e um lado em cada
    *[(V(k), 'Virada', P_AMAR, round(FIM_VIDEO + v_out(k) - T_FILL, 3), dict(zoom=z, foco=[0.5, 0.55], curva='soco', **({'espelho': 'h'} if i % 2 == 0 else {})))
      for i, (k, z) in enumerate(zip(VIRADA, [[1.15, 1.1], [1.3, 1.25], [1.5, 1.45], [1.7, 1.6], [1.95, 1.8]]))],
    # ---- entra o Terceiro no 88 ("deixa os garoto brincar" + subida + contagem): o bate-cabeça ao vivo casado,
    # corte seco nos picos 88 88,97 90,30 90,98 91,47 93,99 95,04, zoom crescendo até o drop
    # v14: o vídeo normal (sem corte, sem espelho); só um flash em cada número: "um" 88, "dois" 90, "um, dois, três" 92 93 94
    (T(TER_ENTRA), 'Deixa os garoto + contagem', VIVO, vivo_src(T(TER_ENTRA)), dict(zoom=[1.08, 1.0], foco=[0.5, 0.5])),
    # ---- DROP "deixa os garoto brincar" (uma vez): o bate-cabeça ROLA com o som dele (pulso em cada pico); no 104 a música
    # pula pro 112 e entram os takes cortados
    (T(96), 'DROP: deixa os garoto brincar', VIVO, vivo_src(T(96)), dict(zoom=[1.4, 1.0], curva='soco', foco=[0.5, 0.5])),
    # ---- os takes cortados nos picos (caixa nas ímpares, pares e os contratempos fortes)
    # v12: sem a foto aqui (ele: "aumenta a foto mas não segue a batida"); cortes de take nas caixas mais fortes
    (T(111.97), 'Gente em cima da galera', EM_CIMA, 43.3, dict(zoom=[1.3, 1.15], curva='soco', foco=[0.5, 0.45])),
    *salto([112.98, 113.5, 114.0, 114.375], 'Tum tum tum tum', EM_CIMA, 43.8, [[1.3, 1.25], [1.45, 1.4], [1.6, 1.55], [1.75, 1.7]], [0.5, 0.45]),
    (T(114.98), 'Palco', P_AMAR, 4.6, dict(zoom=[1.3, 1.15], curva='soco', foco=[0.5, 0.55], saida='zoom')),
    # multiplica 1 -> 2 -> 4 -> 9 -> 4 -> 1 nos picos (ele aprovou a ideia)
    (T(115.97), 'Palco multiplica', P_VERM2, 0.0, dict(zoom=[1.15, 1.25], foco=[0.45, 0.5], entrada='zoom',
                                                      multiplicar=[[0, 1]] + [[r_, n] for r_, n in zip(rel(T(115.97), [116.49, 116.98, 117.82, 118.98, 119.33]), [2, 4, 9, 4, 1])])),
    # bandeira (nunca espelhar: tem letra); no 122 a voz faz o scratch/reverse e a imagem volta junto
    # o RECORTE da bandeira (pela cor do pano) chega arrastado da direita por cima da multiplicação e cai na batida (119,84)
    *salto([119.84, 120.98], 'Bandeira', BANDEIRA, 9.5, [[1.05, 1.12], [1.25, 1.3]], [0.45, 0.5], espelhar=False),
    (T(122.31), 'Bandeira: scratch', BANDEIRA, 10.1,
     dict(zoom=[1.35, 1.3], foco=[0.45, 0.5], scratch=[dict(t0=0.0, t1=round(T(122.95) - T(122.31), 3), amp=1.0, forma='volta')])),
    (T(122.99), 'Bandeira', BANDEIRA, 16.2, dict(zoom=[1.2, 1.05], curva='soco', foco=[0.5, 0.5], saida='zoom')),
    # 30/11: o MOLEQUE NO OMBRO (camiseta branca, boné e mochila azul, no ombro do cacheado; vc_205632 7,4-7,7) logo
    # depois da bandeira, no lugar das 2 faixas e do chicote. O recorte dele chega em CURVA de baixo pra esquerda (com
    # rastro amarelo) e cai no 123,83; o take tem FOCO nele (fundo apagado e sem cor) e soca o zoom em 124,48 e 124,98
    (T(123.83), 'Moleque no ombro', OMBRO_FOCO, round(7.50 - OMBRO_INI, 3), dict(zoom=[1.15, 1.2], foco=[0.6, 0.5], vel=0.6)),
    (T(124.48), 'Moleque no ombro: soco', OMBRO_FOCO, round(7.40 - OMBRO_INI, 3), dict(zoom=[1.5, 1.55], foco=[0.62, 0.4], vel=0.6, curva='soco')),
    (T(124.98), 'Moleque no ombro: rosto', OMBRO_FOCO, round(7.60 - OMBRO_INI, 3), dict(zoom=[1.8, 1.9], foco=[0.33, 0.4], vel=0.6, curva='soco')),
    # resto da rajada, um truque por pico: caleidoscópio, duotone do BRIME, giro
    (T(125.81), 'Rajada: caleido', P_AZUL, 8.3, dict(zoom=[1.1, 1.2], foco=[0.5, 0.5], espelho='caleido')),
    (T(126.31), 'Rajada: duotone', P_PERTO, 26.6, dict(zoom=[1.3, 1.4], foco=[0.5, 0.5])),
    (T(126.98), 'Rajada: giro', MC_MAOS, 27.3, dict(zoom=[1.2, 1.3], foco=[0.5, 0.45], espelho='h', entrada='giro')),
    # ---- (pula 128 -> 144) "deixa os garoto, deixa os garoto brincar". 144-156 é a MESMA música de 112-124 (o scratch se
    # repete idêntico 32 colcheias depois: casamento 1,00 no 154). As trocas seguem as da 1ª metade +32, com truques novos:
    # trocas da 1ª metade (+32); no 146,98 o RECORTE do MC de amarelo chega arrastado da direita e cai na caixa
    (T(144), 'Deixa os garoto', P_MAOS, 9.6, dict(zoom=[1.0, 1.1], foco=[0.5, 0.5])),
    *salto([144.98, 145.5, 146.0, 146.375], 'Tum tum tum tum', P_PERTO, 26.4, [[1.3, 1.25], [1.45, 1.4], [1.6, 1.55], [1.75, 1.7]], [0.5, 0.5]),
    (T(146.98), 'Deixa os garoto', P_DJ, 14.0, dict(zoom=[1.3, 1.15], curva='soco', foco=[0.5, 0.55])),
    (T(147.97), 'Deixa os garoto', MC_MAOS, 26.9, dict(zoom=[1.3, 1.15], curva='soco', foco=[0.5, 0.45])),
    (T(148.99), 'Deixa os garoto', EM_CIMA, 44.0, dict(zoom=[1.3, 1.2], curva='soco', foco=[0.5, 0.45], espelho='h')),
    (T(149.82), 'Deixa os garoto: inverte', P_AZUL, 8.6, dict(zoom=[1.05, 1.2], foco=[0.5, 0.5])),
    (T(150.99), 'Deixa os garoto', MOSH1, 5.0, dict(zoom=[1.25, 1.1], curva='soco', foco=[0.5, 0.5])),
    (T(151.84), 'Deixa os garoto: caleido', MOSH1, 5.4, dict(zoom=[1.2, 1.3], foco=[0.5, 0.5], espelho='caleido')),
    (T(152.98), 'Deixa os garoto', P_DJ, 15.2, dict(zoom=[1.15, 1.3], foco=[0.5, 0.55])),
    # 154,31: o scratch 2, igual ao 1 (122,31): cor louca + a imagem voltando + glitch, na varrida 154,25-155
    (T(154.31), 'Scratch', P_MAOS, 6.5,
     dict(zoom=[1.3, 1.2], foco=[0.5, 0.5], scratch=[dict(t0=0.0, t1=round(T(154.95) - T(154.31), 3), amp=1.0, forma='volta')])),
    (T(154.99), 'Deixa os garoto', P_AMAR, 3.9, dict(zoom=[1.2, 1.05], curva='soco', foco=[0.5, 0.55])),
    # breque (155,83): a música para; plano aberto da galera com a bandeira, câmera lenta, P&B; no "brincaaar" tremido, vai e volta
    (T(155.83), 'Breque: todo mundo', BANDEIRA, 11.1, dict(zoom=[1.0, 1.06], foco=[0.5, 0.5], curva='suave', vel=0.45,
                                                          scratch=[dict(t0=round(T(158.5) - T(155.83), 3), t1=round(T(160) - T(155.83), 3),
                                                                        amp=0.18, forma='vaivem', ciclos=3)])),
    # ---- G: "Muito obrigado, São Paulooo!" até o fim, e o vídeo do setlist (sem marcar música) com o palhaço do fecho
    (q30(T_G), 'Muito obrigado, São Paulo', 'IMG_5681.MP4', G_INI, dict(zoom=[1.0, 1.15], foco=[0.5, 0.45])),
    (q30(T_SET), 'Setlist', P + 'setlist.mp4', 0.0, dict(zoom=[1.0, 1.06], foco=[0.5, 0.5])),
]
CORTES.sort(key=lambda c: c[0])

# recorte entrando arrastado: (corte em que a pessoa chega, peça, duração do arraste)
# recorte do elemento em destaque chegando arrastado (sem o fundo) e caindo na batida, quando o fundo aparece:
# (corte, peça, duração, de onde vem, modo da máscara, qual silhueta)
RECORTES = [(R(68.62), 'recorte-fleezus-1.mov', QR, 'direita', 'rembg', 'maior'),
            (R(63.97), 'recorte-febem.mov', QR, 'esquerda', 'gente', 'direita'),
            (T(119.84), 'recorte-bandeira.mov', QT, 'direita', 'ciano', 'maior'),
            (T(123.83), 'recorte-ombro.mov', QT, 'curva', 'humano', 'maior'),
            ]

LOOK = dict(contraste=1.12, pretos=8, teto=248, quente=0.35, sombras_frias=0.25, saturacao=1.06, halation=0.35,
            grao=0.03, grao_tam=1.6, vinheta=0.35)


def _prox(t):
    return next(c for c in CORTES if abs(c[0] - t) < 1e-6)


PECAS = {
    'estatica.wav': ('estatica', dict(d=round(T_B - PERG_FIM + 0.05, 3))),
    'setlist.mp4': ('lenta', dict(fonte='IMG_5683.MOV', d=round(DUR - q30(T_SET) + 0.1, 3))),
    'ombro-foco.mp4': ('foco', dict(fonte=OMBRO, ini=OMBRO_INI, dur=0.9)),   # antes do recorte (que sai dele)
}
for t_chega, nome, d, de, modo, manter in RECORTES:
    c = _prox(t_chega)
    PECAS[nome] = ('recorte', dict(fonte=c[2], ini=c[3], zoom=c[4]['zoom'][0], foco=c[4]['foco'], dur=round(d, 4), de=de,
                                   modo=modo, manter=manter, espelho=c[4].get('espelho') == 'h'))

# v5: sem o encaixe automático de movimento (ele escolhia o tranco da câmera e o plano saía "mostrando nada");
# os pontos de entrada foram escolhidos olhando quadro a quadro
AJUSTES = {}
LIVRES = set()


def _livre(t, fonte, extra):
    """Plano cujo 'ini' o encaixe de movimento pode mexer: galera e palco, fora dos sincronizados com o próprio som,
    das chegadas de recorte e dos planos com velocidade mexida."""
    if fonte not in LIVRES or extra.get('vel') or extra.get('reverso'):
        return False
    return all(abs(t - tc) > 1e-3 for tc, _, _ in RECORTES)


def planos():
    out = []
    for i, (t, cena, fonte, ini, extra) in enumerate(CORTES):
        t1 = CORTES[i + 1][0] if i + 1 < len(CORTES) else DUR
        ini = AJUSTES.get(f"{round(t, 4):.4f}|{fonte}", ini)
        p = dict(t=round(t, 4), d=round(t1 - t, 4), cena=cena, fonte=fonte, ini=round(ini, 3), **extra)
        if _livre(t, fonte, extra):
            p['livre'] = True
        if fonte.lower().endswith('.jpeg'):
            p.pop('ini')
            p.setdefault('modo', 'cheio')
        out.append(p)
    return out


# ---------------------------------------------------------------- textos
TEXTOS = [
    # sem legenda nas músicas (pedido dele); só a pergunta do RADDIM, fora do rádio
    dict(t=0.0, d=PERG_FIM, texto='e hoje qual vai ser?', fonte='TikTokSans-Bold.ttf', tam=84, cor='#FFD21F', pos=[0.5, 0.74],
         anim='pop', sombra=True, contorno=0),
]

def esqueleto(k0, k1):
    """As batidas que se sentem no Terceiro Mundo, por compasso (contado do drop, k96): bumbo +0, caixa +1, 808 +2,25,
    caixa +3 (média da percussão por posição: grave 0,92 em +0 e 0,98 em +2,25; médio/agudo ~0,75 em +1 e +3)."""
    out = []
    for barra in range(int(F0 + ((k0 - F0) // 4) * 4), int(k1) + 4, 4):
        for d in (0, 1, 2.25, 3):
            if k0 <= barra + d < k1:
                out.append(barra + d)
    return out


def _bat_depois(t):
    """1º pico forte (>=0,6) do Terceiro, no instrumental do fim, a partir de t."""
    return next(T(k) for k, v in PICOS_T if k >= F3 and v >= 0.6 and T(k) >= t)


# ---------------------------------------------------------------- motion (HyperFrames): tempos relativos ao bloco
H_DROP = [k for k, g in hits_t(F0, 100, 0.5)]
MOTION = {
    'abertura': dict(t=0.0, fim=R(63.97), marcas={'e': 0.0, 'hoje': 0.18, 'qual': 0.56, 'vai': 0.76, 'ser': 0.98,
                                                 'estatica': PERG_FIM, 'brime': T_B, 'sesc': R(61), 'sai': R(63)}),
    'audio-mae': dict(t=round(r_letra(27.54) - 0.2, 3), fim=T_SW, marcas={'volta': T_FILL, 'reb': T_FILL + 0.15}),
    'palhaco-drop': dict(t=T(96), fim=T(100), marcas={}, listas={'h': [T(k) for k in H_DROP]}),
    'fecho': dict(t=q30(T_SET), fim=DUR, marcas={'entra': q30(T_SET), 'nomes': _bat_depois(q30(T_SET) + 0.8), 'local': _bat_depois(q30(T_SET) + 1.4)}),
}
for b in MOTION.values():
    b['d'] = round(b['fim'] - b['t'], 3)
    b['marcas'] = {k: round(v - b['t'], 3) for k, v in b['marcas'].items()}
    b['listas'] = {k: [round(v - b['t'], 3) for v in vs] for k, vs in b.get('listas', {}).items()}
(AQUI / 'motion-tempos.json').write_text(json.dumps(dict(fps=FPS, colcheia_r=QR, colcheia_t=QT, blocos=MOTION),
                                                    ensure_ascii=False, indent=1), encoding='utf-8')
# recortes primeiro: ficam ATRÁS do motion (o player de áudio da mãe na frente do recorte o tempo todo)
CAMADAS = [dict(fonte=P + nome, t=round(t - d, 4), d=round(d, 4), ini=0) for t, nome, d, *_ in RECORTES]
CAMADAS += [dict(fonte=f'05-trabalho/{VID}/motion/{n}.mov', t=b['t'], d=b['d'], ini=0) for n, b in MOTION.items()]


# ---------------------------------------------------------------- efeitos
def pulso(t, forca, d=0.18):
    return dict(tipo='pulso', t=round(t, 4), d=d, forca=round(forca, 4))


FOTOS_BATIDA = [(c[0], next(c2[0] for c2 in CORTES if c2[0] > c[0])) for c in CORTES if c[4].get('modo') == 'batida']


def _em_foto(t):
    return any(a - 1e-3 <= t < b - 1e-3 for a, b in FOTOS_BATIDA)


# pulso em cada pico de percussão medido na mistura, com a força dele (o funk do RADDIM é balançado: nada de grade reta)
FUNK_B = [(k, v >= 0.75) for k, v in PICOS_R if B0 - 0.1 <= k < B1 and v >= 0.45]
PULSOS_B = [pulso(R(k), 0.018 + 0.03 * min(1.2, v), d=0.16) for k, v in PICOS_R if B0 - 0.1 <= k < B1 and v >= 0.45 and not _em_foto(R(k))]
PULSOS_T = [pulso(T(k), 0.015 + 0.035 * min(1.1, v)) for k, v in PICOS_T
            if (F0 <= k <= J0 or J1 <= k < F1 or F2 <= k < 155.9) and v >= 0.55 and not _em_foto(T(k))]
# o "tum" do 808 (ataques do grave, musica/graves-808.json): soco de zoom em cada um que não tenha pulso perto
_TUM = json.loads((AQUI / 'musica' / 'graves-808.json').read_text(encoding='utf-8'))
PULSOS_T += [pulso(T(k), 0.05) for k in _TUM if (F0 <= k <= J0 or J1 <= k < F1 or F2 <= k < 155.9)
             and all(abs(T(k) - p['t']) > 0.06 for p in PULSOS_T)]
# fim: o instrumental segue baixinho por baixo do "obrigado" e do setlist; soco leve nos picos dele
PULSOS_FIM = [pulso(T(k), 0.01 + 0.015 * min(1.2, v), d=0.16) for k, v in PICOS_T if k >= F3 and v >= 0.6 and T_G + 0.05 < T(k) < DUR - 0.4]
CONTAGEM = [88, 90, 92, 93, 94]   # ataques da voz ao vivo casam com a grade (+-30 ms)

EFEITOS = [
    dict(tipo='glitch', t=PERG_FIM, d=round(T_B - PERG_FIM, 3), forca=0.55),
    dict(tipo='flash', t=R(60), d=0.3, forca=0.9),
    dict(tipo='tremor', t=R(60), d=0.45, forca=16),
    dict(tipo='aberracao', t=R(60), d=0.4, forca=14),
    *PULSOS_B,
    *[dict(tipo='flash', t=R(k), d=0.15, forca=f) for k, f in ((60.96, 0.3), (61.96, 0.3), (62.96, 0.35), (63.97, 0.6), (68.62, 0.4), (71.98, 0.4))],
    dict(tipo='tremor', t=R(63.97), d=0.3, forca=10),
    # rewind: imagem voltando com glitch e cor separada
    # virada: flash e tremor crescendo em cada pancada; na entrada do Terceiro, flash
    *[dict(tipo='flash', t=v_out(k), d=0.12, forca=0.35 + 0.08 * i) for i, k in enumerate(VIRADA[1:])],
    *[dict(tipo='tremor', t=v_out(k), d=0.18, forca=6 + 3 * i) for i, k in enumerate(VIRADA[1:])],
    dict(tipo='flash', t=T_SW, d=0.25, forca=0.6),

    # contagem: flash e tremor crescendo em cada número
    *[dict(tipo='flash', t=T(k), d=0.14, forca=0.35 + 0.08 * i) for i, k in enumerate(CONTAGEM)],
    # drop
    dict(tipo='flash', t=T(96), d=0.35, forca=1.0),
    dict(tipo='tremor', t=T(96), d=1.2, forca=22),
    dict(tipo='aberracao', t=T(96), d=0.8, forca=20),
    dict(tipo='borrao', t=T(96), d=0.3, forca=0.2),
    *PULSOS_T,
    *[dict(tipo='tremor', t=T(k), d=0.15, forca=8) for k, g in hits_t(100, F1, 1.0) + hits_t(F2, 156, 1.0)],
    *[dict(tipo='flash', t=T(k), d=0.18, forca=f) for k, f in ((111.97, 0.4), (114.98, 0.35), (115.97, 0.4), (119.84, 0.5), (144, 0.6))],
    *[dict(tipo='aberracao', t=T(k), d=0.2, forca=12) for k in (116.49, 116.98, 117.82, 118.98)],
    # o moleque no ombro: flash quando o recorte cai (123,83) e cor separada + tremor em cada soco de zoom
    dict(tipo='flash', t=T(123.83), d=0.2, forca=0.55),
    *[dict(tipo='aberracao', t=T(k), d=0.22, forca=f) for k, f in ((123.83, 18), (124.48, 14), (124.98, 18))],
    *[dict(tipo='tremor', t=T(k), d=0.18, forca=10) for k in (124.48, 124.98)],
    # scratch/reverse da voz (122 e 153) e o "brincaaar" tremido do breque: glitch e cor separada junto
    *[dict(tipo='glitch', t=T(a), d=round(T(b) - T(a), 3), forca=0.45) for a, b in ((122.25, 123.0), (154.25, 155.0))],
    # o scratch nas DUAS vezes: degradê louco trocando de cor várias vezes durante a varrida da voz (pedido dele)
    *[dict(tipo='psicodelico', t=T(a), d=round(T(b) - T(a), 3), forca=0.85, ciclos=8, forma='cheio') for a, b in ((122.25, 123.0), (154.25, 155.0))],
    *[dict(tipo='aberracao', t=T(a), d=round(T(b) - T(a), 3), forca=16, forma='cheio') for a, b in ((122.25, 123.0), (154.25, 155.0), (158.5, 160))],
    *PULSOS_FIM,
    dict(tipo='strobe', t=T(126.98), d=round(T(128) - T(126.98), 3), periodo=QT / 2, forca=0.35, forma='cheio'),
    # truques entre os scratches: duotone na paleta do BRIME e um quadro invertido no corte
    dict(tipo='duotone', t=T(126.31), d=round(T(126.98) - T(126.31), 3), sombra='#0A0A0A', luz='#FFD21F', forca=1.0, forma='cheio'),
    dict(tipo='inverter', t=T(149.82), d=0.07),
    # breque
    dict(tipo='pb', t=T(155.83), d=round(T_G - T(155.83), 3), forca=1.0, ataque=0.3, forma='cheio'),
    dict(tipo='flash', t=T(155.83), d=0.2, forca=0.5),
    # fim
    dict(tipo='flash', t=q30(T_G), d=0.25, forca=0.6),
    dict(tipo='vazamento', t=q30(T_G), d=round(T_SET - T_G, 3), forca=0.25, ataque=0.4, forma='cheio', vel=0.4),
    dict(tipo='flash', t=q30(T_SET), d=0.2, forca=0.7),
    # o Live Photo do setlist troca de luz no quadro da foto (0,7 e 1,9 s da peça): flash curto pra virar intenção
    *[dict(tipo='flash', t=round(q30(T_SET) + s, 3), d=0.14, forca=0.4) for s in (0.7, 1.9)],
    dict(tipo='escurecer', t=round(DUR - 0.5, 3), d=0.5, ataque=0.5, forma='cheio'),
]

# ---------------------------------------------------------------- áudio
BR = '../../05-trabalho/2026-11-27-show-brime/'  # faixas e ao_vivo leem a partir da pasta dos brutos


def faixa(arq, ini, fim, t, ganho=0.0, entrada=X, saida=X, **x):
    return dict(arquivo=arq, ini=round(ini, 4), fim=round(fim, 4), t=round(t, 4), entrada=entrada, saida=saida, ganho=ganho, **x)


AUDIO = dict(
    lufs=-14,
    faixas=[
        faixa('musica-raddim.wav', 0.0, PERG_FIM, 0.0, entrada=0.0, saida=0.12),
        faixa('musica-raddim.wav', rq(B0) - X / 2, rq(B1) + X / 2, T_B - X / 2),
        # pulo de compasso: k80 -> virada (k92), corta antes do "for-"
        faixa('musica-raddim.wav', rq(VIR0) - X / 2, rq(VIR_FIM), T_FILL - X / 2, saida=0.03),
        # o "dei-xa" (pickup do Terceiro, só a voz) por cima do fim da virada, e o Terceiro cheio no compasso seguinte
        faixa(BR + 'musica/terceiro/voz.wav', tq(TER_ENTRA - 1.5), tq(TER_ENTRA) + X / 2, T_SW - 1.5 * QT, entrada=0.02, saida=X / 2, ganho=1),
        faixa('musica-terceiro-mundo.wav', tq(TER_ENTRA) - 0.005, tq(J0) + 0.01, T_SW - 0.005, entrada=0.005, saida=0.02),
        faixa('musica-terceiro-mundo.wav', tq(J1) - 0.01, tq(F1) + X / 2, T_J - 0.01, entrada=0.02),
        faixa('musica-terceiro-mundo.wav', tq(F2) - X / 2, tq(F3) + X / 2, T_F2 - X / 2),
        faixa(BR + 'musica/terceiro/instrumental.wav', tq(F3) - X / 2, tq(F3) + (DUR - T_G), T_G - X / 2, ganho=-10, saida=4.0),
    ],
    ao_vivo=[
        # o som do vídeo junto do estúdio desde a entrada do Terceiro (coro, contagem e as 2 vezes do drop), casado
        dict(clipe=VIVO, ini=vivo_src(T_SW), d=round(T_J - T_SW + 0.2, 3), t=T_SW, ganho=3.5, entrada=0.02, saida=0.35),
        # "Muito obrigado, São Paulooo!" e a galera gritando por baixo do setlist
        dict(clipe='IMG_5681.MP4', ini=G_INI, d=round(DUR - q30(T_G), 3), t=q30(T_G), ganho=5, entrada=0.06, saida=2.5),
    ],
    sfx=[
        dict(arquivo=f'05-trabalho/{VID}/pecas/estatica.wav', t=round(PERG_FIM - 0.05, 3), d=round(T_B - PERG_FIM + 0.05, 3), ganho=-1),
        dict(tipo='riser', t=T_B, d=1.2, ganho=-14, termina_em=True),
        dict(tipo='impacto', t=T_B, d=1.8, ganho=-6),
        # arrasto dos recortes: sopro bem baixo, um diferente em cada (não pode aparecer mais que a música)
        *[dict(tipo=v, t=round(t - d, 3), d=d, ganho=-25) for (t, _, d, *_), v in zip(RECORTES, ('sopro_a', 'sopro_b', 'sopro_c', 'sopro_a'))],
        dict(tipo='obturador', t=R(74.80), d=0.15, ganho=-13),
        # acabou o áudio da mãe ("manda vídeo, né?"): o blip de próximo áudio
        dict(tipo='proximo_audio', t=T_FILL, d=0.25, ganho=-8),
        dict(tipo='impacto', t=T_SW, d=0.9, ganho=-12),
        dict(tipo='impacto', t=T_F, d=2.0, ganho=-4),
    ],
)

BATIDAS = sorted({round(R(k), 4) for k, _ in FUNK_B} | {round(T(k), 4) for k, v in PICOS_T if (k <= J0 or J1 <= k < F1 or F2 <= k < 156) and v >= 0.55})
FORTES = sorted({round(R(k), 3) for k, forte in FUNK_B if forte} | {round(T(k), 3) for k, v in PICOS_T if (k <= J0 or J1 <= k < F1 or F2 <= k < 156) and v >= 0.8})

plano = dict(nome=VID, brutos=f'01-brutos/{VID}', saida=f'06-saida/{VID}/final.mp4', w=1080, h=1920, fps=FPS, dur=DUR, look=LOOK,
             planos=planos(), textos=TEXTOS, camadas=CAMADAS, efeitos=EFEITOS, audio=AUDIO, batidas=BATIDAS, seminimas=FORTES)

if __name__ == '__main__':
    (AQUI / 'plano.json').write_text(json.dumps(plano, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'dur {DUR}s, {len(plano["planos"])} planos, {len(EFEITOS)} efeitos, {len(PULSOS_B) + len(PULSOS_T)} pulsos')
    print(f'T_B {T_B} T_FILL {T_FILL} T_SW {T_SW} T_UM {T_UM} T_F {T_F} T_F2 {T_F2:.3f} T_G {T_G:.3f} T_SET {T_SET}')
    for p in plano['planos']:
        print(f"  {p['t']:6.3f} +{p['d']:5.3f}  {p['cena'][:28]:28s} {p['fonte'][:30]} @{p.get('ini', '')}{' L' if p.get('livre') else ''}")
