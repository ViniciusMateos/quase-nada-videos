"""Peças pré-montadas do edit do BRIME (Sesc Belenzinho, 27/11/2026).

- pip-*.mp4: take DEITADO (horizontal) na frente do bate-cabeça no fisheye (pedido dele).
- recorte-*.mov: a pessoa do PRÓXIMO take, sem fundo, entra arrastada pelo lado por cima do take
  anterior e, quando chega, o fundo troca na batida (camada com transparência, já com o look do plano).
- estatica.wav (rádio sintonizando), bip.wav (câmbio do radinho), ponte-raddim.wav (Raddim abafando
  até sumir, pra entrar o "pode agachar").

Uso: python compor.py [nome ...]   (sem nome = tudo). Lê os tempos do roteiro.py (PECAS).
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf
from scipy import signal

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / 'ferramentas'))
import renderizar as R  # noqa: E402

BRUTOS = RAIZ / '01-brutos' / '2026-11-27-show-brime'
W, H, FPS = 1080, 1920, 30
fontes = R.Fontes(BRUTOS)


def quadros(nome, ini, dur):
    return fontes.quadros(nome, ini, dur, FPS)


def gravar_mp4(caminho, frames):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'fast', '-crf', '15', '-pix_fmt', 'yuv420p', str(caminho)],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def gravar_mov(caminho, frames_bgra):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', str(caminho)],
                         stdin=subprocess.PIPE)
    for f in frames_bgra:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def suave(u):
    return 1 - (1 - np.clip(u, 0, 1)) ** 3


# ------------------------------------------------------------------ take deitado na frente do fisheye
def pip(saida, fundo, fundo_ini, frente, frente_ini, dur, fundo_zoom=1.15, fundo_foco=(0.5, 0.5), y=0.45, giro=-4.0,
        de='esquerda', largura=0.92):
    """Take deitado na frente do fisheye: sem borda (pedido dele na v2), já no quadro do corte (cai na batida),
    com um soco de escala de 4 quadros e o fundo andando."""
    n = int(round(dur * FPS))
    qf = quadros(fundo, fundo_ini, dur + 0.2)
    qv = quadros(frente, frente_ini, dur + 0.2)
    lw = int(W * largura)
    out = []
    for j in range(n):
        F = R.enquadrar(qf[min(j, len(qf) - 1)], W, H, fundo_zoom + 0.08 * j / n, fundo_foco)
        F = (F * 0.72).astype(np.uint8)
        v = qv[min(j, len(qv) - 1)]
        soco = 1 + 0.12 * max(0.0, 1 - j / 4) ** 2
        vw = int(lw * soco)
        vh = int(v.shape[0] * vw / v.shape[1])
        v = cv2.resize(v, (vw, vh), interpolation=cv2.INTER_AREA)
        ang = giro * (1 + 0.6 * max(0.0, 1 - j / 4))
        cx, cy = W / 2, H * y
        M = cv2.getRotationMatrix2D((vw / 2, vh / 2), ang, 1.0)
        M[0, 2] += cx - vw / 2
        M[1, 2] += cy - vh / 2
        masc = cv2.warpAffine(np.full((vh, vw), 255, np.uint8), M, (W, H))
        cola = cv2.warpAffine(v, M, (W, H), flags=cv2.INTER_CUBIC)
        m3 = masc[..., None].astype(np.float32) / 255
        out.append((F * (1 - m3) + cola * m3).astype(np.uint8))
    gravar_mp4(saida, out)


# ------------------------------------------------------------------ recorte entrando arrastado
_sessao = None


def mascara(F):
    global _sessao
    from PIL import Image
    from rembg import new_session, remove
    if _sessao is None:
        _sessao = new_session('isnet-general-use')
    peq = cv2.resize(F, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    m = np.array(remove(Image.fromarray(peq[..., ::-1]), session=_sessao, only_mask=True))
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)
    m = cv2.GaussianBlur(m, (0, 0), 1.6)
    return m


_sessoes = {}


def mascara_gente(F):
    """Recorte de gente (BiRefNet-portrait): pega pessoas em palco escuro, onde o isnet falha."""
    from PIL import Image
    from rembg import new_session, remove
    if 'gente' not in _sessoes:
        _sessoes['gente'] = new_session('birefnet-portrait')
    peq = cv2.resize(F, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    m = np.array(remove(Image.fromarray(peq[..., ::-1]), session=_sessoes['gente'], only_mask=True))
    return cv2.GaussianBlur(cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.2)


def mascara_humano(F):
    """u2net_human_seg: leve (cabe com 2 GB livres) e pega bem gente de camiseta clara no escuro (o moleque no ombro)."""
    from PIL import Image
    from rembg import new_session, remove
    if 'humano' not in _sessoes:
        _sessoes['humano'] = new_session('u2net_human_seg')
    peq = cv2.resize(F, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    m = np.array(remove(Image.fromarray(peq[..., ::-1]), session=_sessoes['humano'], only_mask=True))
    return cv2.GaussianBlur(cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.2)


def maior_silhueta(m):
    nlab, lab, st, _ = cv2.connectedComponentsWithStats((m > 127).astype(np.uint8))
    if nlab <= 1:
        return m
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    return np.minimum(m, cv2.dilate((lab == k).astype(np.uint8) * 255, np.ones((25, 25), np.uint8)))


def foco(saida, fonte, ini, dur, escuro=0.3, cor=0.25, borrao=7):
    """Take com FOCO na pessoa (pedido dele: "dá um foque nele"): a pessoa fica como está e o fundo apaga, perde a cor
    e desfoca, com a máscara de gente quadro a quadro. Sai na moldura cheia (zoom 1), crua (o look vem do plano)."""
    qs = [R.enquadrar(q, W, H, 1.0, [0.5, 0.5]) for q in quadros(fonte, ini, dur)]
    ms = [maior_silhueta(mascara_humano(F)) for F in qs]
    out = []
    for j, F in enumerate(qs):
        # a máscara falha em quadro solto (a cabeça some e ele fica cinza): máximo de ±2 quadros (ele quase não anda)
        m = np.max(ms[max(0, j - 2):j + 3], axis=0)
        m = cv2.GaussianBlur(m, (0, 0), 5).astype(np.float32)[..., None] / 255
        cinza = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        fundo = cv2.GaussianBlur(F, (0, 0), borrao).astype(np.float32)
        fundo = (fundo * cor + cv2.GaussianBlur(cinza, (0, 0), borrao).astype(np.float32) * (1 - cor)) * escuro
        out.append(np.clip(F * m + fundo * (1 - m), 0, 255).astype(np.uint8))
    gravar_mp4(saida, out)


def _over(cd, ad, cs, as_):
    """'por cima' com alfa reto (0-1)."""
    ao = as_ + ad * (1 - as_)
    co = (cs * as_ + cd * ad * (1 - as_)) / np.maximum(ao, 1e-6)
    return co, ao


def mascara_ciano(F):
    """A bandeira do BRIME (pano azul-claro) pela cor: mais limpo que modelo nenhum nesse take escuro."""
    m = cv2.inRange(cv2.cvtColor(F, cv2.COLOR_BGR2HSV), (75, 60, 80), (105, 255, 255))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))


def recorte(saida, fonte, ini, zoom, foco, dur, de='direita', look=None, modo='rembg', manter='maior', espelho=False):
    """dur = tempo do arraste (termina no corte). O elemento em destaque (pessoa, bandeira) é o quadro do próprio corte
    (nítido), vindo arrastado pelo lado com borrão de movimento, SEM o fundo; no corte (batida) o fundo aparece.
    modo: 'rembg' (isnet), 'gente' (BiRefNet-portrait), 'ciano' (cor da bandeira). manter: 'maior', 'todos',
    'direita'/'esquerda' (a silhueta mais à direita/esquerda). Já sai com o look do plano."""
    n = int(round(dur * FPS))
    q = quadros(fonte, ini, 0.2)[0]
    F = R.enquadrar(q, W, H, zoom, foco)
    if espelho:
        F = cv2.flip(F, 1)
    if look:
        F = R.Look(look, W, H).cor(F)
    if modo == 'ciano':
        m = mascara_ciano(F)
    elif modo == 'humano':
        m = mascara_humano(F)
    elif modo == 'gente':
        m = mascara_gente(F)
    else:
        m = mascara(F).astype(np.float32)
        m = np.clip((m - 70) * 2.4, 0, 255).astype(np.uint8)          # máscara sólida
    nlab, lab, st, cen = cv2.connectedComponentsWithStats((m > 127).astype(np.uint8))
    if nlab > 1 and manter != 'todos':                             # uma silhueta só (tira bolhas de luz)
        areas = st[1:, cv2.CC_STAT_AREA]
        validos = [i + 1 for i in range(len(areas)) if areas[i] >= 0.15 * areas.max()]
        if manter == 'direita':
            k = max(validos, key=lambda i: cen[i][0])
        elif manter == 'esquerda':
            k = min(validos, key=lambda i: cen[i][0])
        else:
            k = 1 + int(np.argmax(areas))
        keep = cv2.dilate((lab == k).astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
        m = np.minimum(m, keep)
    elif nlab > 1:                                                 # 'todos': tira só as bolhas pequenas
        areas = st[1:, cv2.CC_STAT_AREA]
        keep = np.isin(lab, [i + 1 for i in range(len(areas)) if areas[i] >= 0.1 * areas.max()]).astype(np.uint8) * 255
        m = np.minimum(m, cv2.dilate(keep, np.ones((25, 25), np.uint8)))
    m = cv2.GaussianBlur(m, (0, 0), 1.2)
    if de == 'curva':
        gravar_mov(saida, curva(F, m, n))
        return
    out = []
    for j in range(n):
        u = ((j + 1) / n) ** 1.6  # acelera e PARA no último quadro: o corte (batida) é quando ele chega
        sinal = 1 if de == 'direita' else -1
        dx = sinal * (1 - u) * W * 1.05
        esc = 0.9 + 0.1 * u
        M = np.float32([[esc, 0, (1 - esc) * W / 2 + dx], [0, esc, (1 - esc) * H * 0.95]])
        Fm = cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_CUBIC)
        mm = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR)
        vel = int(0.5 * W * 1.05 * 1.6 * ((j + 1) / n) ** 0.6 / n) if j < n - 1 else 0  # borrão = velocidade; o último quadro é nítido
        if vel > 1:  # borrão de movimento enquanto vem rápido
            Fm = cv2.blur(Fm, (vel, 1))
            mm = cv2.blur(mm, (vel, 1))
        out.append(np.dstack([Fm, mm]))  # recorte limpo, sem borda (pedido dele na v1)
    gravar_mov(saida, out)


def curva(F, m, n, p0=(0.16, 0.78), p1=(0.36, 0.02), giro=32.0, esc0=0.5, rastro=4, amarelo=(31, 210, 255)):
    """Entrada em CURVA (pedido dele: "vem de baixo pra esquerda numa curva, um in diferente"): o recorte sobe de baixo
    pela direita e faz a curva pra esquerda até o lugar dele (Bézier quadrática; p0/p1 em fração da tela, relativos ao
    lugar final), inclinado na curva e crescendo, com rastro de ecos no amarelo do BRIME. Acelera e PARA no último quadro."""
    ys, xs = np.nonzero(m > 127)
    cx, cy = float(xs.mean()), float(ys.mean())
    P0, P1 = np.array([p0[0] * W, p0[1] * H]), np.array([p1[0] * W, p1[1] * H])

    def pose(u):
        d = (1 - u) ** 2 * P0 + 2 * (1 - u) * u * P1          # P2 = (0, 0): o lugar do corte
        A = cv2.getRotationMatrix2D((cx, cy), giro * (1 - u) ** 1.3, esc0 + (1 - esc0) * u)
        A[:, 2] += d
        return A

    Ff, mf = F.astype(np.float32), m.astype(np.float32) / 255
    eco = (0.45 * Ff + 0.55 * np.array(amarelo, np.float32)).astype(np.float32)
    out = []
    for j in range(n):
        u = ((j + 1) / n) ** 1.6
        cor = np.zeros((H, W, 3), np.float32)
        al = np.zeros((H, W, 1), np.float32)
        if j < n - 1:                                            # o quadro da chegada é limpo, sem eco
            for k in range(rastro, 0, -1):
                uk = max(0.0, u - 0.13 * k)
                A = pose(uk)
                cs = cv2.warpAffine(eco, A, (W, H), flags=cv2.INTER_LINEAR)
                as_ = cv2.warpAffine(mf, A, (W, H), flags=cv2.INTER_LINEAR)[..., None] * (0.5 / k ** 0.7)
                cor, al = _over(cor, al, cs, as_)
        A = pose(u)
        cs = cv2.warpAffine(Ff, A, (W, H), flags=cv2.INTER_CUBIC)
        as_ = cv2.warpAffine(mf, A, (W, H), flags=cv2.INTER_LINEAR)[..., None]
        cor, al = _over(cor, al, cs, as_)
        out.append(np.dstack([np.clip(cor, 0, 255).astype(np.uint8), np.clip(al[..., 0] * 255, 0, 255).astype(np.uint8)]))
    return out


def desliza(saida, fonte, ini, zoom, foco, dur, de='direita', espelho=False, look=None):
    """O PRÓXIMO take inteiro entra arrastado pelo lado (pedido dele: "arrasto vindo de lado e, quando aparece, na batida,
    troca pro vídeo"): quadros vivos do take de (ini - dur) até ini, acelerando e PARANDO cheio no último quadro, que é o
    corte (batida). Camada com transparência fora do quadro; já sai com o look do plano."""
    n = int(round(dur * FPS))
    qs = quadros(fonte, max(0.0, ini - dur), dur + 0.1)
    lk = R.Look(look, W, H) if look else None
    out = []
    for j in range(n):
        F = R.enquadrar(qs[min(j, len(qs) - 1)], W, H, zoom, foco)
        if espelho:
            F = cv2.flip(F, 1)
        if lk:
            F = lk.cor(F)
        u = ((j + 1) / n) ** 1.6
        dx, dy = {'direita': ((1 - u) * W, 0), 'esquerda': (-(1 - u) * W, 0), 'baixo': (0, (1 - u) * H), 'cima': (0, -(1 - u) * H)}[de]
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        Fm = cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR)
        mm = cv2.warpAffine(np.full((H, W), 255, np.uint8), M, (W, H), flags=cv2.INTER_NEAREST)
        vel = int(1.6 * (W if de in ('direita', 'esquerda') else H) * ((j + 1) / n) ** 0.6 / n) if j < n - 1 else 0
        if vel > 1:  # borrão de movimento enquanto vem rápido; o último quadro é nítido
            k = (vel, 1) if de in ('direita', 'esquerda') else (1, vel)
            Fm, mm = cv2.blur(Fm, k), cv2.blur(mm, k)
        out.append(np.dstack([Fm, mm]))
    gravar_mov(saida, out)


# ------------------------------------------------------------------ sons
SR = 48000


def estatica(saida, d=1.4):
    rng = np.random.default_rng(7)
    n = int(d * SR)
    t = np.arange(n) / SR
    ruido = rng.standard_normal(n)
    ruido = signal.sosfilt(signal.butter(2, [400, 5200], 'bandpass', fs=SR, output='sos'), ruido)
    estalo = (rng.random(n) > 0.9993) * rng.standard_normal(n) * 1.8
    # sintonizando: assobios que deslizam e pedacinhos de "estação"
    f = 900 + 1400 * np.sin(2 * np.pi * 0.9 * t) ** 2 + 300 * np.sin(2 * np.pi * 7 * t)
    assobio = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.18 * (np.sin(2 * np.pi * 2.2 * t) > 0.2)
    am = 0.6 + 0.4 * np.sin(2 * np.pi * 13 * t) ** 2
    x = (ruido * 0.55 * am + estalo + assobio)
    env = np.minimum(1, t / 0.03) * np.minimum(1, (d - t) / 0.02)
    x = x * env
    x /= np.abs(x).max()
    sf.write(saida, np.stack([x, np.roll(x, 30)], 1).astype(np.float32) * 0.9, SR)


def bip(saida):
    rng = np.random.default_rng(11)
    partes = []
    for f, dd in ((1250, 0.07), (1850, 0.09)):
        tt = np.arange(int(dd * SR)) / SR
        partes.append(np.sign(np.sin(2 * np.pi * f * tt)) * 0.35 * np.minimum(1, tt / 0.003))
    cauda = signal.sosfilt(signal.butter(2, [600, 4500], 'bandpass', fs=SR, output='sos'), rng.standard_normal(int(0.18 * SR)))
    tt = np.arange(len(cauda)) / SR
    cauda = cauda * np.exp(-tt * 18) * 0.6
    x = np.concatenate(partes + [cauda])
    x = signal.sosfilt(signal.butter(2, [500, 5000], 'bandpass', fs=SR, output='sos'), x)
    x /= np.abs(x).max()
    sf.write(saida, np.stack([x, x], 1).astype(np.float32), SR)


def ponte(saida, musica, ini, d=2.2):
    """Raddim de 'ini' por 'd' s com o passa-baixa fechando de 14 kHz até 250 Hz e o volume caindo."""
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{ini:.4f}', '-i', str(musica), '-t', f'{d:.4f}', '-ac', '2', '-ar',
                        str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.float32).reshape(-1, 2).copy()
    n = len(x)
    bloco = 512
    y = np.zeros_like(x)
    zi = None
    for i in range(0, n, bloco):
        u = i / n
        fc = 14000 * (250 / 14000) ** (u ** 0.7)
        sos = signal.butter(2, fc, 'lowpass', fs=SR, output='sos')
        if zi is None:
            zi = np.zeros((sos.shape[0], 2, 2))
        seg, zi = signal.sosfilt(sos, x[i:i + bloco], axis=0, zi=zi)
        y[i:i + bloco] = seg
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.01) * (1 - (t / d)) ** 1.6
    sf.write(saida, (y * env[:, None]).astype(np.float32), SR)


def _ler(musica, ini, d):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, ini):.4f}', '-i', str(musica), '-t', f'{d:.4f}', '-ac', '2', '-ar',
                        str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).reshape(-1, 2).copy()


def rebobina(saida, musica, fim, d=0.75, v0=4.2):
    """Rewind de DJ (o "pull up" do grime): a partir de 'fim' a música volta pra trás, rápida e freando.
    Velocidade pra trás v(t) = v0 * (1 - t/d)^1.4; tom sobe e cai junto."""
    janela = v0 * d + 0.5
    x = _ler(musica, fim - janela, janela)
    n = int(d * SR)
    t = np.arange(n) / SR
    v = v0 * (1 - t / d) ** 1.4
    v[: int(0.025 * SR)] *= np.linspace(0, 1, int(0.025 * SR))  # a mão segura o disco antes de puxar
    pos = len(x) - 1 - np.cumsum(v)  # em amostras da fonte (anda pra trás)
    pos = np.clip(pos, 0, len(x) - 1)
    y = np.stack([np.interp(pos, np.arange(len(x)), x[:, c]) for c in range(2)], 1)
    fc = np.clip(16000 * (1 - t / d) ** 0.8, 900, None)  # abafa quando freia
    out = np.zeros_like(y)
    zi = None
    for i in range(0, n, 512):
        sos = signal.butter(2, fc[i], 'lowpass', fs=SR, output='sos')
        if zi is None:
            zi = np.zeros((sos.shape[0], 2, 2))
        out[i:i + 512], zi = signal.sosfilt(sos, y[i:i + 512], axis=0, zi=zi)
    env = np.minimum(1, t / 0.004) * (1 - t / d) ** 0.6
    sf.write(saida, (out * env[:, None] * 1.1).astype(np.float32), SR)


def abre(saida, musica, ini, d, abrir=1.78):
    """A música original 'vem vindo' (pedido dele no drop): passa-baixa abrindo de 250 Hz a 18 kHz e o volume
    subindo de -6 dB a 0 em 'abrir' s; depois segue limpa até 'd'."""
    x = _ler(musica, ini, d)
    n = len(x)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    zi = None
    for i in range(0, n, 512):
        u = min(1.0, t[i] / abrir)
        fc = 250 * (18000 / 250) ** (u ** 0.8)
        sos = signal.butter(2, min(fc, SR / 2 - 100), 'lowpass', fs=SR, output='sos')
        if zi is None:
            zi = np.zeros((sos.shape[0], 2, 2))
        seg, zi = signal.sosfilt(sos, x[i:i + 512], axis=0, zi=zi)
        out[i:i + 512] = seg if u < 1 else x[i:i + 512]
    g = 10 ** ((-6 + 6 * np.minimum(1, t / abrir)) / 20)
    sf.write(saida, (out * g[:, None]).astype(np.float32), SR)


def lenta(saida, fonte, d):
    """Clipe curto (Live Photo, ~12 qps) esticado pra 'd' s com quadros interpolados (câmera lenta sem travar)."""
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(BRUTOS / fonte)],
                               capture_output=True, text=True).stdout.strip())
    v = dur / d
    vf = (f'fps=30,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,setpts=PTS/{v:.5f},fps=30,'
          f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(BRUTOS / fonte), '-vf', vf, '-an', '-c:v', 'libx264', '-crf', '14',
                    '-pix_fmt', 'yuv420p', str(saida)], check=True)


if __name__ == '__main__':
    sys.path.insert(0, str(AQUI))
    import roteiro as RT  # tempos e escolhas ficam no roteiro
    pedido = set(sys.argv[1:])
    (AQUI / 'pecas').mkdir(exist_ok=True)
    for nome, (tipo, kw) in RT.PECAS.items():
        if pedido and nome not in pedido:
            continue
        print('peça', nome, flush=True)
        alvo = AQUI / 'pecas' / nome
        if tipo == 'pip':
            pip(alvo, **kw)
        elif tipo == 'recorte':
            recorte(alvo, look=RT.LOOK, **kw)
        elif tipo == 'estatica':
            estatica(alvo, **kw)
        elif tipo == 'bip':
            bip(alvo)
        elif tipo == 'ponte':
            ponte(alvo, BRUTOS / 'musica-raddim.wav', **kw)
        elif tipo == 'rebobina':
            rebobina(alvo, BRUTOS / 'musica-raddim.wav', **kw)
        elif tipo == 'abre':
            abre(alvo, BRUTOS / 'musica-terceiro-mundo.wav', **kw)
        elif tipo == 'lenta':
            lenta(alvo, **kw)
        elif tipo == 'foco':
            foco(alvo, **kw)
        elif tipo == 'desliza':
            desliza(alvo, look=RT.LOOK, **kw)
    print('ok')
