"""Renderiza o vídeo final a partir de um plano de edição (JSON).

Uso:
    python renderizar.py <plano.json> [--previa] [--de S] [--ate S]

O plano diz, em segundos da saída, qual trecho de qual bruto entra (zoom,
câmera andando, velocidade, stutter, espelho/caleidoscópio, dupla exposição,
moldura de filmadora, grade 2x2 ou faixas, foto, transição de entrada), os
efeitos (flash, brilho, vazamento de luz, tremor, P&B, aberração, pulso de
zoom, borrão radial, glitch, strobe, inversão, duotone), as camadas de motion
com transparência (HyperFrames), os textos e o áudio
(trechos da música, áudio ao vivo dos clipes e efeitos sonoros gerados aqui).
Sai o mp4 pronto (H.264 + AAC a -14 LUFS) e a versão sem a música.

`--previa` renderiza em meia resolução e rápido, pra conferir antes do final.
`--de/--ate` renderiza só um pedaço (também em prévia), pra ajustar um trecho.
"""
import argparse
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import signal

from analisar_brutos import filtro_sdr, sondar

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / '04-assets' / 'fontes'
SR = 48000
FOTO_EXT = {'.jpg', '.jpeg', '.png', '.webp'}


# ---------------------------------------------------------------- utilidades

def suave(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def interp(par, u, curva='linear'):
    """Valor fixo ou [início, fim] ao longo do plano (u de 0 a 1)."""
    if not isinstance(par, (list, tuple)):
        return par
    u = min(max(u, 0.0), 1.0)
    if curva == 'suave':
        u = suave(u)
    elif curva == 'soco':  # chega rápido e assenta (punch-in)
        u = (1 - np.exp(-7 * u)) / (1 - np.exp(-7))
    return par[0] + (par[1] - par[0]) * u


def rgb(hexa):
    h = hexa.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def bgr(hexa):
    return rgb(hexa)[::-1]


def tela(a, b):
    """Mistura 'screen' de duas imagens uint8."""
    return 255 - cv2.multiply(255 - a, 255 - b, scale=1 / 255)


def enquadrar(q, W, H, zoom=1.0, foco=(0.5, 0.5), giro=0.0, desloc=(0, 0)):
    """Preenche WxH com a fonte (cover), com zoom, ponto de foco e giro (subpixel, sem tremer)."""
    sh, sw = q.shape[:2]
    esc = max(W / sw, H / sh) * zoom
    ca, sa = abs(np.cos(np.deg2rad(giro))), abs(np.sin(np.deg2rad(giro)))
    bw, bh = (W * ca + H * sa) / esc, (W * sa + H * ca) / esc  # caixa da janela girada, no bruto
    if bw > sw or bh > sh:  # não cabe: chega mais perto (nunca preenche com espelho)
        esc *= max(bw / sw, bh / sh) * 1.002
        bw, bh = (W * ca + H * sa) / esc, (W * sa + H * ca) / esc
    cx = min(max(foco[0] * sw, bw / 2), sw - bw / 2)
    cy = min(max(foco[1] * sh, bh / 2), sh - bh / 2)
    a = np.deg2rad(giro)
    c, s = np.cos(a) * esc, np.sin(a) * esc
    M = np.float32([[c, -s, W / 2 + desloc[0] - (c * cx - s * cy)],
                    [s, c, H / 2 + desloc[1] - (s * cx + c * cy)]])
    return cv2.warpAffine(q, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)


def borrao_radial(F, esc0, esc1, n=5):
    """Média de cópias em escalas de esc0 a esc1 a partir do centro (zoom borrado)."""
    H, W = F.shape[:2]
    acum = np.zeros_like(F, np.float32)
    for s in np.linspace(esc0, esc1, n):
        M = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
        acum += cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
    return (acum / n).astype(np.uint8)


def multiplicar(F, n):
    """O mesmo quadro em n cópias (2 = faixas de cima e de baixo; 4 = 2x2; 9 = 3x3), alternando espelhado."""
    H, W = F.shape[:2]
    if n <= 1:
        return F
    if n == 2:
        h2 = H // 2
        meio = F[(H - h2) // 2:(H - h2) // 2 + h2]
        G = np.vstack([meio, cv2.flip(meio, 1)])
    else:
        m = int(round(n ** 0.5))
        peq = cv2.resize(F, (W // m, H // m), interpolation=cv2.INTER_AREA)
        esp = cv2.flip(peq, 1)
        G = np.vstack([np.hstack([peq if (r + c) % 2 == 0 else esp for c in range(m)]) for r in range(m)])
    return G if G.shape[:2] == (H, W) else cv2.resize(G, (W, H))


def batidas_passadas(bt, t):
    """Quantas batidas (tempos relativos ao plano) já passaram em t, e há quanto tempo foi a última."""
    passou = [b for b in (bt or []) if t + 1e-6 >= b]
    return len(passou), (t - passou[-1]) if passou else None


def glitch(F, forca, semente):
    """Fatias horizontais deslocadas + canais separados + um bloco com a cor trocada."""
    H, W = F.shape[:2]
    rng = np.random.default_rng(int(semente) * 7919 + 13)
    G = F.copy()
    for _ in range(int(5 + 9 * forca)):
        y = int(rng.uniform(0, H))
        h = int(rng.uniform(0.006, 0.05) * H)
        G[y:y + h] = np.roll(G[y:y + h], int(rng.uniform(-1, 1) * W * 0.12 * forca), axis=1)
    px = int(W * 0.018 * forca)
    if px:
        b, g, r = cv2.split(G)
        G = cv2.merge([np.roll(b, -px, axis=1), g, np.roll(r, px, axis=1)])
    if forca > 0.4:
        y, h = int(rng.uniform(0.1, 0.8) * H), int(rng.uniform(0.03, 0.09) * H)
        G[y:y + h] = G[y:y + h][..., ::-1]
    return G


# ---------------------------------------------------------------- fontes de imagem

class Fontes:
    def __init__(self, pasta):
        self.pasta = Path(pasta)
        self.meta = {}
        self.fotos = {}

    def caminho(self, nome):
        """Bruto pelo nome; caminho com pasta (ex.: clipe de motion em 05-trabalho/) vale a partir da raiz do projeto."""
        p = Path(nome)
        if p.is_absolute():
            return p
        if len(p.parts) > 1 and (RAIZ / p).exists():
            return RAIZ / p
        return self.pasta / p

    def info(self, nome):
        if nome not in self.meta:
            self.meta[nome] = sondar(self.caminho(nome))
        return self.meta[nome]

    def quadros(self, nome, ini, dur, fps):
        m = self.info(nome)
        w, h = m['width'], m['height']
        c = 4 if m.get('alfa') else 3  # com transparência vem BGRA
        p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, ini):.3f}', '-i', str(self.caminho(nome)),
                            '-t', f'{dur:.3f}', '-vf', f"{filtro_sdr(m)}fps={fps}", '-an',
                            '-f', 'rawvideo', '-pix_fmt', 'bgra' if c == 4 else 'bgr24', '-'], capture_output=True, check=True)
        n = len(p.stdout) // (w * h * c)
        if n == 0:
            raise RuntimeError(f'{nome} sem quadros em {ini:.2f}s')
        return np.frombuffer(p.stdout[:n * w * h * c], np.uint8).reshape(n, h, w, c)

    def foto(self, nome):
        if nome not in self.fotos:
            im = cv2.imread(str(self.caminho(nome)))
            if im is None:
                raise RuntimeError(f'não abriu a foto {nome}')
            self.fotos[nome] = im
        return self.fotos[nome]


def scratch(pos, sc, fps):
    """Scratch de DJ na imagem, casado com o scratch/reverse do som. 'scratch': [{t0, t1, amp, forma, ciclos}] em s
    relativos ao plano. forma 'volta' = a imagem anda pra TRÁS 'amp' s durante [t0, t1] (rápido no começo, freando,
    como o disco puxado) e depois segue dali; 'vaivem' = vai e volta 'ciclos' vezes com amplitude 'amp' (zigue-zague)."""
    if not sc:
        return pos
    pos = pos.astype(np.float64).copy()
    for s in (sc if isinstance(sc, list) else [sc]):
        i0, i1 = int(round(s['t0'] * fps)), int(round(s['t1'] * fps))
        i0, i1 = max(0, min(i0, len(pos) - 1)), max(1, min(i1, len(pos)))
        if i1 <= i0:
            continue
        u = (np.arange(i0, i1) - i0) / max(1, i1 - i0)
        a = s.get('amp', 0.5) * fps
        if s.get('forma', 'volta') == 'volta':
            base = pos[i0]
            if i1 < len(pos):  # depois da volta segue pra frente a partir de onde parou
                pos[i1:] -= pos[i1] - (base - a)
            pos[i0:i1] = base - a * (1 - (1 - u) ** 2)
        else:
            pos[i0:i1] -= a * np.abs(np.sin(np.pi * s.get('ciclos', 2) * u))
    return np.maximum(pos, 0)


def posicoes(n, vel, stutter, curva):
    """Índice (fracionário) do quadro da fonte para cada quadro de saída."""
    idx = np.arange(n, dtype=np.float64)
    if stutter:  # repete o 1º trecho k quadros 'vezes' vezes e segue
        k, vezes = stutter
        idx = np.where(idx < k * vezes, idx % k, idx - k * (vezes - 1))
    if isinstance(vel, (list, tuple)):  # rampa: posição acumulada quadro a quadro
        v = np.array([interp(vel, i / max(1, n - 1), curva) for i in range(n)])
        acum = np.concatenate([[0], np.cumsum(v[:-1])])
        return np.interp(idx, np.arange(n), acum)
    return idx * vel


def pegar(qs, pos):
    i0 = int(pos)
    f = pos - i0
    i0 = min(i0, len(qs) - 1)
    i1 = min(i0 + 1, len(qs) - 1)
    if f < 0.08 or i0 == i1:
        return qs[i0]
    return cv2.addWeighted(qs[i0], 1 - f, qs[i1], f, 0)


# ---------------------------------------------------------------- filmadora (tela dentro de tela)

class Filmadora:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.fonte = ImageFont.truetype(str(FONTES / 'VT323-Regular.ttf'), int(W * 0.062))
        self.fonte_p = ImageFont.truetype(str(FONTES / 'VT323-Regular.ttf'), int(W * 0.05))
        self.ww = int(W * 0.9)
        self.wh = int(self.ww * 3 / 4)
        self.linhas = {}

    def osd(self, jan, segundos, cfg):
        img = Image.fromarray(cv2.cvtColor(jan, cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(img)
        ww, wh = img.size
        m = int(ww * 0.05)
        if cfg.get('cheia'):  # tela cheia: margem de área segura do Reels (topo e base livres)
            m = int(self.W * 0.07)
        branco, sombra = (240, 240, 235), (20, 20, 20)

        def txt(xy, s, f, anchor='la'):
            d.text((xy[0] + 3, xy[1] + 3), s, font=f, fill=sombra, anchor=anchor)
            d.text(xy, s, font=f, fill=branco, anchor=anchor)

        topo, base = m, wh - m
        if cfg.get('cheia'):
            topo, base = int(wh * 0.13), int(wh * 0.76)
        txt((m, topo), cfg.get('modo', 'PLAY'), self.fonte)
        tw = d.textlength(cfg.get('modo', 'PLAY'), font=self.fonte)
        x0, y0, s = m + tw + int(ww * 0.025), topo + int(self.fonte.size * 0.22), int(self.fonte.size * 0.6)
        d.polygon([(x0 + 3, y0 + 3), (x0 + 3, y0 + s + 3), (x0 + s * 0.9 + 3, y0 + s / 2 + 3)], fill=sombra)
        d.polygon([(x0, y0), (x0, y0 + s), (x0 + s * 0.9, y0 + s / 2)], fill=branco)
        seg = int(cfg.get('contador_ini', 0) + segundos)
        txt((m, base), f"SP   {seg // 3600}:{seg // 60 % 60:02d}:{seg % 60:02d}", self.fonte_p, 'ld')
        if cfg.get('hora'):
            txt((ww - m, base - int(self.fonte_p.size * 1.05)), cfg['hora'], self.fonte_p, 'rd')
        if cfg.get('data'):
            txt((ww - m, base), cfg['data'], self.fonte_p, 'rd')
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

    def vhs(self, jan):
        jan = cv2.GaussianBlur(jan, (0, 0), 0.9)
        ycc = cv2.cvtColor(jan, cv2.COLOR_BGR2YCrCb)
        for c in (1, 2):  # cor vaza pro lado, como fita
            ycc[..., c] = np.roll(cv2.blur(ycc[..., c], (11, 1)), 4, axis=1)
        jan = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)
        h = jan.shape[0]
        if h not in self.linhas:  # linhas de varredura
            lin = np.ones((h, 1, 1), np.float32)
            lin[::max(2, int(self.W / 270))] = 0.84
            self.linhas[h] = lin
        return (jan.astype(np.float32) * self.linhas[h]).astype(np.uint8)

    def __call__(self, F, segundos, cfg):
        W, H = self.W, self.H
        if cfg.get('cheia'):  # a tela toda vira a fita
            return self.osd(self.vhs(F), segundos, cfg)
        fundo = cv2.resize(cv2.GaussianBlur(cv2.resize(F, (W // 10, H // 10)), (0, 0), 2.5), (W, H))
        fundo = (fundo * 0.32).astype(np.uint8)
        ch = int(W * 3 / 4)
        y0 = int((H - ch) * cfg.get('janela_y', 0.5))
        jan = cv2.resize(F[y0:y0 + ch], (self.ww, self.wh), interpolation=cv2.INTER_AREA)
        jan = self.osd(self.vhs(jan), segundos, cfg)
        x, y = (W - self.ww) // 2, int((H - self.wh) * cfg.get('posicao_y', 0.46))
        b = max(2, W // 360)
        cv2.rectangle(fundo, (x - b, y - b), (x + self.ww + b - 1, y + self.wh + b - 1), (200, 200, 195), -1)
        fundo[y:y + self.wh, x:x + self.ww] = jan
        return fundo


# ---------------------------------------------------------------- planos

class Plano:
    def __init__(self, p, ctx):
        self.p = p
        self.ctx = ctx
        self.n = max(1, int(round((p['t'] + p['d']) * ctx.fps)) - int(round(p['t'] * ctx.fps)))
        self.tipo = p.get('tipo') or ('foto' if Path(p.get('fonte', '')).suffix.lower() in FOTO_EXT else 'video')
        self.qs = None
        self.celulas = None
        self.qs2 = None

    def preparar(self):
        p, ctx = self.p, self.ctx
        if self.tipo == 'video':
            st = p.get('stutter')
            stq = (max(1, int(round(st['trecho'] * ctx.fps))), st['vezes']) if st else None
            self.pos = posicoes(self.n, p.get('vel', 1.0), stq, p.get('curva_vel', 'suave'))
            self.pos = scratch(self.pos, p.get('scratch'), ctx.fps)
            dur = (self.pos.max() + 2) / ctx.fps
            self.qs = ctx.fontes.quadros(p['fonte'], p.get('ini', 0), dur, ctx.fps)
            if p.get('reverso'):  # toca o trecho de trás pra frente (termina em 'ini')
                self.qs = self.qs[::-1]
        elif self.tipo == 'grade':
            self.celulas = []
            for c in p['celulas']:
                qs = ctx.fontes.quadros(c['fonte'], c.get('ini', 0), self.p['d'] + 0.2, ctx.fps)
                self.celulas.append((c, qs))
        if p.get('sobrepor'):  # dupla exposição: outro clipe por cima
            s = p['sobrepor']
            self.qs2 = ctx.fontes.quadros(s['fonte'], s.get('ini', 0), self.p['d'] * s.get('vel', 1.0) + 0.2, ctx.fps)

    def liberar(self):
        self.qs = None
        self.celulas = None
        self.qs2 = None
        self._fb = None

    def quadro(self, j):
        p, ctx = self.p, self.ctx
        W, H = ctx.W, ctx.H
        u = j / max(1, self.n - 1)
        curva = p.get('curva', 'linear')
        zoom = interp(p.get('zoom', 1.0), u, curva)
        foco = p.get('foco', [0.5, 0.5])
        if isinstance(foco[0], (list, tuple)):  # câmera andando dentro do quadro: [[x0,y0],[x1,y1]]
            foco = [interp([foco[0][0], foco[1][0]], u, curva), interp([foco[0][1], foco[1][1]], u, curva)]
        giro = interp(p.get('giro', 0.0), u, curva)
        if p.get('caminho'):  # câmera seguindo a ação: [[t_rel, x, y, zoom, giro], ...] (curva suave entre os pontos)
            if not hasattr(self, '_cam'):
                from scipy.interpolate import PchipInterpolator
                k = np.array(p['caminho'], np.float64)
                self._cam = PchipInterpolator(k[:, 0], k[:, 1:], axis=0, extrapolate=False), k[0, 0], k[-1, 0]
            f, ta, tb = self._cam
            x, y, zoom, giro = f(min(max(j / ctx.fps, ta), tb))
            foco = [x, y]
        vel_cam = None
        if p.get('camera'):
            cam = p['camera']
            zoom = cam.get('z', 1.3)
            (dx, dy), vel_cam = camera_janela(cam, j / ctx.fps, self.n / ctx.fps, W, H)
            if self.tipo == 'video':
                sh0, sw0 = self.qs.shape[1:3]
                esc0 = max(W / sw0, H / sh0) * zoom
                foco = [0.5 + dx / esc0 / sw0, 0.5 + dy / esc0 / sh0]
        if self.tipo == 'video':
            F = enquadrar(pegar(self.qs, self.pos[j]), W, H, zoom, foco, giro)
            if vel_cam is not None:
                Lx, Ly = int(abs(vel_cam[0]) / ctx.fps * 0.5), int(abs(vel_cam[1]) / ctx.fps * 0.5)
                if Lx > 2 or Ly > 2:
                    F = cv2.blur(F, (max(1, Lx), max(1, Ly)))
            if F.shape[2] == 4:  # motion com transparência como plano: sobre preto
                F = (F[..., :3].astype(np.float32) * (F[..., 3:] / 255.0)).astype(np.uint8)
        elif self.tipo == 'foto':
            F = self.foto(j, u, zoom, foco, giro)
        else:
            F = self.grade(j)
        if p.get('desfocar'):  # fundo embaçado (ex.: atrás da tela de chamada); [a, b] anda ao longo do plano
            sig = interp(p['desfocar'], u, curva) * W / 1080
            if sig > 0.3:
                F = cv2.GaussianBlur(F, (0, 0), sig)
        tj = j / ctx.fps
        if p.get('multiplicar'):  # [[t_rel, n], ...]: 1 -> 2 -> 4 -> 9 cópias, cada troca numa batida
            n_cop = 1
            for t_rel, nn in p['multiplicar']:
                if tj + 1e-6 >= t_rel:
                    n_cop = nn
            F = multiplicar(F, n_cop)
        if p.get('espelho') == 'h':  # vira "outro ângulo"
            F = cv2.flip(F, 1)
        elif p.get('espelho') == 'batida':  # vira de lado a cada batida do plano ('batidas', s relativos)
            if batidas_passadas(p.get('batidas'), tj)[0] % 2:
                F = cv2.flip(F, 1)
        elif p.get('espelho') == 'caleido':  # metade esquerda espelhada na direita
            F = F.copy()
            F[:, W // 2:] = cv2.flip(F[:, :W - W // 2], 1)
        if p.get('cartao'):
            F = self.cartao(F, tj)
        if p.get('sobrepor'):
            F = self.sobrepor(F, j, u)
        if p.get('entrada') and j < 8:
            F = self.entrada(F, j, p['entrada'])
        if p.get('saida') and j >= self.n - 5:  # sai mergulhando: casa com 'entrada: zoom' do próximo (zoom que leva pra outro lugar)
            k = ((j - (self.n - 5) + 1) / 5) ** 2
            if p['saida'] == 'zoom':
                F = borrao_radial(F, 1 + 0.7 * k, 1 + 0.7 * k + 0.18 * k)
            elif p['saida'] == 'chicote':
                F = cv2.warpAffine(F, np.float32([[1, 0, int(W * 0.35 * k)], [0, 1, 0]]), (W, H), borderMode=cv2.BORDER_REFLECT101)
                F = cv2.blur(F, (max(1, int(W * 0.12 * k)), 1))
        if p.get('moldura') == 'filmadora':
            F = ctx.filmadora(F, j / ctx.fps, p.get('osd', {}))
        return F

    def cartao(self, F, tj):
        """'cartao': {largura, posicoes: [[x, y, escala], ...], batidas: [s rel], fundo}. O vídeo vira um cartão menor (sem
        borda) sobre ele mesmo desfocado e escuro e, a cada batida, PULA pra próxima posição em corte seco (sem animação).
        escala >= 1 = tela cheia. x, y = centro do cartão (0..1)."""
        c, W, H = self.p['cartao'], self.ctx.W, self.ctx.H
        pos = c.get('posicoes', [[0.5, 0.5, 0.7]])
        n, _ = batidas_passadas(c.get('batidas', []), tj)
        x, y, esc = pos[n % len(pos)]
        if esc >= 1:
            return F
        fundo = cv2.GaussianBlur(cv2.resize(F, (W // 4, H // 4)), (0, 0), 4)
        fundo = (cv2.resize(fundo, (W, H)) * c.get('fundo', 0.35)).astype(np.uint8)
        cw, ch = max(2, int(W * esc)), max(2, int(H * esc))
        card = cv2.resize(F, (cw, ch), interpolation=cv2.INTER_AREA)
        x0, y0 = int(W * x - cw / 2), int(H * y - ch / 2)
        x0, y0 = min(max(0, x0), W - cw), min(max(0, y0), H - ch)
        m = np.zeros((H, W), np.uint8)
        cv2.rectangle(m, (x0, y0 + int(W * 0.02)), (x0 + cw, y0 + ch + int(W * 0.02)), 255, -1)
        m = cv2.GaussianBlur(m, (0, 0), W * 0.03).astype(np.float32) / 255 * 0.75
        out = (fundo * (1 - m[..., None])).astype(np.uint8)
        out[y0:y0 + ch, x0:x0 + cw] = card
        return out

    def sobrepor(self, F, j, u):
        s, W, H = self.p['sobrepor'], self.ctx.W, self.ctx.H
        q = self.qs2[min(int(j * s.get('vel', 1.0)), len(self.qs2) - 1)]
        G = enquadrar(q, W, H, interp(s.get('zoom', 1.15), u), s.get('foco', [0.5, 0.45]), interp(s.get('giro', 0.0), u))
        if s.get('espelho'):
            G = cv2.flip(G, 1)
        a = interp(s.get('opacidade', 0.45), u)
        if G.shape[2] == 4:  # motion com transparência (HyperFrames): entra só o desenho
            al = G[..., 3:].astype(np.float32) / 255.0 * a
            return (F.astype(np.float32) * (1 - al) + G[..., :3].astype(np.float32) * al).astype(np.uint8)
        if s.get('modo', 'tela') == 'tela':  # luz soma luz: palco por cima do rosto
            return cv2.addWeighted(F, 1 - a, tela(F, G), a, 0)
        return cv2.addWeighted(F, 1 - a, G, a, 0)

    def entrada(self, F, j, tipo):
        W, H = self.ctx.W, self.ctx.H
        if tipo == 'desfoque' and j < 7:
            return cv2.GaussianBlur(F, (0, 0), (7 - j) * W / 360)
        if tipo in ('chicote', 'chicote_v') and j < 5:
            k = (5 - j) / 5
            if tipo == 'chicote':
                M = np.float32([[1, 0, -int(W * 0.35 * k * k)], [0, 1, 0]])
                borr = (max(1, int(W * 0.12 * k)), 1)
            else:
                M = np.float32([[1, 0, 0], [0, 1, -int(H * 0.3 * k * k)]])
                borr = (1, max(1, int(H * 0.1 * k)))
            F = cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
            return cv2.blur(F, borr)
        if tipo == 'zoom' and j < 6:  # entra de longe com borrão radial
            k = ((6 - j) / 6) ** 2
            return borrao_radial(F, 1 + 0.5 * k, 1 + 0.5 * k + 0.12 * k)
        if tipo == 'giro' and j < 6:  # gira entrando
            k = ((6 - j) / 6) ** 2
            acum = np.zeros_like(F, np.float32)
            for a in np.linspace(28 * k, 20 * k, 4):
                M = cv2.getRotationMatrix2D((W / 2, H / 2), a, 1 + 0.25 * k)
                acum += cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
            return (acum / 4).astype(np.uint8)
        if tipo == 'glitch' and j < 4:
            return glitch(F, 0.9 - j * 0.2, j)
        return F

    def foto(self, j, u, zoom, foco, giro):
        p, ctx = self.p, self.ctx
        W, H = ctx.W, ctx.H
        img = ctx.fontes.foto(p['fonte']).copy()
        marca = p.get('marca')
        if marca:  # marca-texto (multiplica a cor sobre o papel)
            t = j / ctx.fps
            prog = suave((t - marca.get('t0', 0)) / max(0.01, marca.get('d', 0.4)))
            if prog > 0:
                x0, y0, x1, y1 = marca['caixa']
                xe = int(x0 + (x1 - x0) * prog)
                roi = img[y0:y1, x0:xe].astype(np.float32)
                cor = np.array(bgr(marca.get('cor', '#FFE14D')), np.float32) / 255
                img[y0:y1, x0:xe] = (roi * (0.15 + 0.85 * cor)).astype(np.uint8)
        if p.get('modo', 'cheio') == 'cheio':
            return enquadrar(img, W, H, zoom, foco, giro)
        if p['modo'] == 'batida':  # foto menor; na batida enche a tela inteira e volta a ficar menor
            return self.foto_batida(img, j, zoom, foco)
        # polaroide sobre fundo desfocado
        fundo = enquadrar(cv2.resize(img, (img.shape[1] // 3 or 1, img.shape[0] // 3 or 1)), W // 6, H // 6)
        fundo = cv2.resize(cv2.GaussianBlur(fundo, (0, 0), 3), (W, H))
        fundo = (fundo * 0.38).astype(np.uint8)
        lw = int(W * p.get('largura', 0.8))
        lh = int(img.shape[0] * lw / img.shape[1])
        if lh > H * 0.78:
            lh = int(H * 0.78)
            lw = int(img.shape[1] * lh / img.shape[0])
        ft = cv2.resize(img, (lw, lh), interpolation=cv2.INTER_CUBIC)
        b = int(W * 0.022)
        ft = cv2.copyMakeBorder(ft, b, int(b * 3.2), b, b, cv2.BORDER_CONSTANT, value=(236, 240, 242))
        fh, fw = ft.shape[:2]
        a = np.deg2rad(giro)
        c, s = np.cos(a), np.sin(a)
        cx, cy = W * foco[0], H * foco[1]
        M = np.float32([[c, -s, cx - (c * fw / 2 - s * fh / 2)], [s, c, cy - (s * fw / 2 + c * fh / 2)]])
        masc = cv2.warpAffine(np.full((fh, fw), 255, np.uint8), M, (W, H))
        somb = cv2.GaussianBlur(masc, (0, 0), W * 0.02)
        somb = np.roll(somb, int(W * 0.015), axis=0)
        fundo = (fundo * (1 - somb[..., None] / 255 * 0.7)).astype(np.uint8)
        cola = cv2.warpAffine(ft, M, (W, H), flags=cv2.INTER_CUBIC)
        m3 = masc[..., None].astype(np.float32) / 255
        comp = (fundo * (1 - m3) + cola * m3).astype(np.uint8)
        return enquadrar(comp, W, H, zoom, (0.5, 0.5)) if zoom != 1 else comp

    def foto_batida(self, img, j, zoom, foco):
        """'batidas' (s relativos ao plano): em cada uma a foto pula pra tela cheia (cover) e em 'volta' s
        encolhe de novo pra 'largura' da tela, sem borda, sobre ela mesma desfocada e escura."""
        p, ctx = self.p, self.ctx
        W, H = ctx.W, ctx.H
        if getattr(self, '_fb', None) is None:
            ih, iw = img.shape[:2]
            esc = min(1.0, 1.35 * max(W / iw, H / ih))  # guarda numa resolução que dá pra cheia com folga
            base = cv2.resize(img, (int(iw * esc), int(ih * esc)), interpolation=cv2.INTER_AREA)
            fundo = cv2.GaussianBlur(enquadrar(cv2.resize(base, (base.shape[1] // 4, base.shape[0] // 4)), W // 4, H // 4), (0, 0), 4)
            self._fb = (base, (cv2.resize(fundo, (W, H)) * p.get('fundo', 0.32)).astype(np.uint8))
        base, fundo = self._fb
        n, dt = batidas_passadas(p.get('batidas', [0]), j / ctx.fps)
        if p.get('alterna'):  # sem animação: entra menor e, a cada batida, corta seco entre cheia e menor
            e = 1.0 if n % 2 else 0.0
        else:
            e = 0.0 if dt is None else max(0.0, 1 - dt / p.get('volta', 0.24)) ** 2
        bh, bw = base.shape[:2]
        s = W * p.get('largura', 0.62) / bw + (max(W / bw, H / bh) * zoom - W * p.get('largura', 0.62) / bw) * e
        fw, fh = max(2, int(bw * s)), max(2, int(bh * s))
        ft = cv2.resize(base, (fw, fh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        x0, y0 = int(W * foco[0] - fw / 2), int(H * foco[1] - fh / 2)
        F = fundo.copy()
        if e < 0.98:  # sombra suave enquanto está menor
            m = np.zeros((H, W), np.uint8)
            cv2.rectangle(m, (max(0, x0), max(0, y0 + int(W * 0.02))), (min(W, x0 + fw), min(H, y0 + fh + int(W * 0.02))), 255, -1)
            m = cv2.GaussianBlur(m, (0, 0), W * 0.03).astype(np.float32) / 255 * 0.75 * (1 - e)
            F = (F * (1 - m[..., None])).astype(np.uint8)
        ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + fw), min(H, y0 + fh)
        F[ay0:ay1, ax0:ax1] = ft[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
        return F

    def grade(self, j):
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        gap = max(4, W // 135)
        lay = self.p.get('layout', '2x2')  # '2x2' | '3h' (3 faixas) | '2h' (2 faixas)
        if lay == '2x2':
            cw, chh = (W - gap) // 2, (H - gap) // 2
            caixas = [((k % 2) * (cw + gap), (k // 2) * (chh + gap), cw, chh) for k in range(4)]
        else:
            nf = int(lay[0])
            chh = (H - gap * (nf - 1)) // nf
            caixas = [(0, k * (chh + gap), W, chh) for k in range(nf)]
        F = np.zeros((H, W, 3), np.uint8)
        t = j / ctx.fps
        for k, (c, qs) in enumerate(self.celulas):
            if t < c.get('entra', 0):
                continue
            dj = int((t - c.get('entra', 0)) * ctx.fps)
            q = qs[min(dj + int(c.get('entra', 0) * ctx.fps), len(qs) - 1)]
            x, y, cw, chh = caixas[k]
            cel = enquadrar(q, cw, chh, c.get('zoom', 1.0), c.get('foco', [0.5, 0.45]))
            if c.get('pb'):
                cel = cv2.cvtColor(cv2.cvtColor(cel, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            if c.get('espelho'):
                cel = cv2.flip(cel, 1)
            if dj < 2:  # cada célula entra com um flash
                cel = cv2.convertScaleAbs(cel, alpha=0.5, beta=127)
            F[y:y + chh, x:x + cw] = cel
        return F


# ---------------------------------------------------------------- look (cor de filme)

class Look:
    def __init__(self, cfg, W, H):
        self.cfg = cfg
        self.W, self.H = W, H
        x = np.arange(256) / 255
        k = cfg.get('contraste', 1.0)
        s_curva = 0.5 + 0.5 * np.tanh((x - 0.5) * 3) / np.tanh(1.5)
        base = x + (k - 1) * (s_curva - x)
        pretos, teto = cfg.get('pretos', 0) / 255, cfg.get('teto', 255) / 255
        base = pretos + (teto - pretos) * np.clip(base, 0, 1)
        q, fria = cfg.get('quente', 0.0), cfg.get('sombras_frias', 0.0)
        meio = base * (1 - base) * 4
        r = base + q * (0.06 * meio + 0.02 * base)
        g = base + q * 0.015 * meio
        b = base - q * (0.07 * meio + 0.02 * base) + fria * 0.06 * (1 - base) ** 2
        self.lut = np.clip(np.stack([b, g, r], -1) * 255, 0, 255).astype(np.uint8).reshape(1, 256, 3)
        rng = np.random.default_rng(7)
        gs = cfg.get('grao', 0.0) * 255
        tam = cfg.get('grao_tam', 1.6)
        self.grao = []
        if gs > 0:
            for _ in range(6):
                n = rng.standard_normal((int(H / tam), int(W / tam))).astype(np.float32)
                self.grao.append(cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * gs)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
        self.vinheta = (1 - cfg.get('vinheta', 0.0) * np.clip(d - 0.25, 0, 1) ** 1.6 / 0.75 ** 1.6)[..., None]
        self.i = 0

    def cor(self, F):
        F = cv2.LUT(F, self.lut)
        sat = self.cfg.get('saturacao', 1.0)
        if abs(sat - 1) > 1e-3:
            cinza = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            F = cv2.addWeighted(F, sat, cinza, 1 - sat, 0)
        hal = self.cfg.get('halation', 0.0)
        if hal > 0:
            W, H = self.W, self.H
            pq = cv2.resize(F, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            lum = cv2.cvtColor(pq, cv2.COLOR_BGR2GRAY).astype(np.float32)
            m = np.clip((lum - 170) / 85, 0, 1)[..., None]
            brilho = cv2.GaussianBlur(pq.astype(np.float32) * m, (0, 0), W / 4 * 0.025)
            brilho = brilho * np.array([0.3, 0.5, 1.0], np.float32) * hal
            F = cv2.add(F, cv2.resize(np.clip(brilho, 0, 255).astype(np.uint8), (W, H)))
        return F

    def acabamento(self, F):
        Ff = F.astype(np.float32) * self.vinheta
        if self.grao:
            self.i += 1
            Ff += self.grao[self.i % len(self.grao)]
        return np.clip(Ff, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- textos

class Texto:
    def __init__(self, e, esc):
        self.e = e
        self.esc = esc
        self.cache = {}

    def imagem(self, s):
        if s in self.cache:
            return self.cache[s]
        e, esc = self.e, self.esc
        fonte = ImageFont.truetype(str(FONTES / e['fonte']), max(8, int(e['tam'] * esc)))
        if e.get('peso'):
            try:
                fonte.set_variation_by_axes([e['peso']] + ([e['largura']] if e.get('largura') else []))
            except Exception:
                pass
        esp = int(fonte.size * e.get('entrelinha', 0.0))
        cont = int(e.get('contorno', 0) * esc)
        tmp = ImageDraw.Draw(Image.new('L', (1, 1)))
        x0, y0, x1, y1 = tmp.multiline_textbbox((0, 0), s or ' ', font=fonte, stroke_width=cont, align='center', spacing=esp)
        pad = int(fonte.size * e.get('margem', 0.3))
        w, h = int(np.ceil(x1 - x0)) + 2 * pad, int(np.ceil(y1 - y0)) + 2 * pad  # texto em várias linhas vem com medida quebrada
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        if e.get('caixa'):
            ImageDraw.Draw(img).rectangle([0, 0, w, h], fill=rgb(e['caixa']) + (255,))
        if e.get('sombra'):
            som = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(som).multiline_text((pad - x0, pad - y0 + int(fonte.size * 0.04)), s, font=fonte,
                                               fill=(0, 0, 0, 170), align='center', spacing=esp, stroke_width=cont)
            img = Image.alpha_composite(img, som.filter(ImageFilter.GaussianBlur(fonte.size * 0.08)))
        if e.get('brilho'):
            gl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(gl).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=rgb(e['brilho']) + (200,),
                                              align='center', spacing=esp, stroke_width=cont)
            img = Image.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(fonte.size * 0.12)))
        if e.get('vazado'):  # só o contorno (letra oca)
            ImageDraw.Draw(img).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=(0, 0, 0, 0), align='center',
                                               spacing=esp, stroke_width=max(2, cont or int(fonte.size * 0.035)),
                                               stroke_fill=rgb(e.get('cor', '#FFFFFF')) + (255,))
        else:
            ImageDraw.Draw(img).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=rgb(e.get('cor', '#FFFFFF')) + (255,),
                                               align='center', spacing=esp, stroke_width=cont,
                                               stroke_fill=rgb(e.get('cor_contorno', '#000000')) + (255,))
        if e.get('giro'):
            img = img.rotate(e['giro'], resample=Image.BICUBIC, expand=True)
        arr = np.array(img)
        arr = np.dstack([arr[..., 2], arr[..., 1], arr[..., 0], arr[..., 3]])
        self.cache[s] = arr
        return arr

    def aplicar(self, F, t, fps):
        e = self.e
        dt = t - e['t']
        if dt < 0 or dt >= e['d']:
            return F
        anim = e.get('anim', 'pop')
        s, alfa, esc, dx, dy = e['texto'], 1.0, 1.0, 0.0, 0.0
        q = dt * fps
        if anim == 'pop':
            esc = 1 + 0.22 * np.exp(-q / 1.6)
            alfa = min(1.0, (q + 1) / 2)
        elif anim == 'escala':  # chega de perto da câmera e assenta
            esc = 1 + 1.4 * np.exp(-q / 2.2)
            alfa = min(1.0, (q + 1) / 3)
        elif anim == 'subir':
            u = suave(q / 7)
            alfa, dy = u, (1 - u) * 60 * self.esc
        elif anim == 'deslizar':  # entra de lado (de: 'esquerda' | 'direita')
            u = 1 - (1 - min(1.0, q / 6)) ** 3
            dx = (1 - u) * F.shape[1] * 0.7 * (-1 if e.get('de', 'esquerda') == 'esquerda' else 1)
        elif anim in ('digitar', 'letra'):
            n = len(s)
            frac = e.get('digitar_frac', 0.5 if anim == 'digitar' else 0.3)
            s = s[:max(1, int(np.ceil(n * min(1.0, dt / max(0.05, e['d'] * frac)))))]
        elif anim == 'piscar':
            alfa = 1.0 if q > 4 or int(q) % 2 == 0 else 0.15
        if e.get('tremer'):  # treme o tempo todo (px em 1080)
            rng = np.random.default_rng(int(t * fps) * 31 + len(s))
            dx += rng.uniform(-1, 1) * e['tremer'] * self.esc
            dy += rng.uniform(-1, 1) * e['tremer'] * self.esc
        fim = e['d'] - dt
        if e.get('saida', 'corte') == 'sumir' and fim < 0.2:
            alfa *= fim / 0.2
        img = self.imagem(s)
        if abs(esc - 1) > 0.01:
            img = cv2.resize(img, (max(1, int(img.shape[1] * esc)), max(1, int(img.shape[0] * esc))), interpolation=cv2.INTER_LINEAR)
        H, W = F.shape[:2]
        cx, cy = e.get('pos', [0.5, 0.5])
        h, w = img.shape[:2]
        if anim in ('digitar', 'letra') and e.get('alinhar', 'centro') == 'esquerda':
            x = int(W * cx + dx)
        else:
            x = int(W * cx - w / 2 + dx)
        y = int(H * cy - h / 2 + dy)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return F
        sub = img[y0 - y:y1 - y, x0 - x:x1 - x]
        a = sub[..., 3:4].astype(np.float32) / 255 * alfa
        if e.get('janela') is not None:  # letra vazada: o vídeo só aparece por dentro das letras
            m = np.zeros((H, W, 1), np.float32)
            m[y0:y1, x0:x1] = a
            esc = float(e['janela']) * alfa  # quanto escurece fora das letras
            return (F.astype(np.float32) * (m + (1 - m) * (1 - esc))).astype(np.uint8)
        roi = F[y0:y1, x0:x1].astype(np.float32)
        F[y0:y1, x0:x1] = (roi * (1 - a) + sub[..., :3] * a).astype(np.uint8)
        return F


# ---------------------------------------------------------------- efeitos de tela

def envelope(e, t):
    """0..1 dentro do efeito: sobe em 'ataque' e cai até o fim."""
    dt = t - e['t']
    if dt < 0 or dt >= e['d']:
        return 0.0
    at = e.get('ataque', 0.0)
    if at and dt < at:
        return dt / at
    u = (dt - at) / max(1e-3, e['d'] - at)
    forma = e.get('forma', 'cai')
    if forma == 'cai':
        return (1 - u) ** 2
    if forma == 'sino':
        return np.sin(np.pi * u) ** 2
    return 1.0  # 'cheio'


class Efeitos:
    def __init__(self, lista, W, H):
        self.lista = lista
        self.W, self.H = W, H
        rng = np.random.default_rng(11)
        self.manchas = [(rng.uniform(0, 1), rng.uniform(0.1, 0.9), rng.uniform(0.25, 0.5), c)
                        for c in [(40, 110, 255), (60, 60, 235), (70, 170, 255)]]

    def ativos(self, t, tipos):
        for e in self.lista:
            if e['tipo'] in tipos:
                k = envelope(e, t)
                if k > 0:
                    yield e, k

    def pb(self, F, t):
        for e, _ in self.ativos(t, {'pb'}):
            return cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        return F

    def luz(self, F, t):
        W, H = self.W, self.H
        for e, k in self.ativos(t, {'vazamento'}):
            pw, ph = W // 8, H // 8
            camada = np.zeros((ph, pw, 3), np.float32)
            yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
            dt = t - e['t']
            for (x0, y0, r, cor) in self.manchas:
                cx = ((x0 + dt * 0.35 * e.get('vel', 1)) % 1.6 - 0.3) * pw
                g = np.exp(-(((xx - cx) / (r * pw)) ** 2 + ((yy - y0 * ph) / (r * ph * 1.6)) ** 2))
                camada += g[..., None] * np.array(cor, np.float32)
            camada = np.clip(camada * k * e.get('forca', 0.8), 0, 255).astype(np.uint8)
            F = tela(F, cv2.resize(camada, (W, H), interpolation=cv2.INTER_CUBIC))
        for e, k in self.ativos(t, {'brilho'}):
            pq = cv2.resize(F, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            bl = cv2.resize(cv2.GaussianBlur(pq, (0, 0), W / 4 * 0.03), (W, H))
            f = k * e.get('forca', 0.6)
            F = tela(F, cv2.convertScaleAbs(bl, alpha=f))
            F = cv2.convertScaleAbs(F, alpha=1 + 0.15 * f, beta=12 * f)
        return F

    def cor(self, F, t):
        """Duotone: luminância vira um degradê entre duas cores (sombra -> luz)."""
        for e, k in self.ativos(t, {'duotone'}):
            a, b = np.array(bgr(e.get('sombra', '#2A0A3A')), np.float32), np.array(bgr(e.get('luz', '#FFB347')), np.float32)
            lum = cv2.cvtColor(F, cv2.COLOR_BGR2GRAY).astype(np.float32)[..., None] / 255
            D = a + (b - a) * lum
            f = k * e.get('forca', 1.0)
            F = (F.astype(np.float32) * (1 - f) + D * f).astype(np.uint8)
        for e, k in self.ativos(t, {'psicodelico'}):
            # degradê louco que troca de cor várias vezes (pedido dele pro scratch): a luminância vira um mapa de cores
            # cíclico e a fase gira 'ciclos' vezes por segundo
            cores = np.array([bgr(c) for c in e.get('cores', ['#FF2BD6', '#22E5FF', '#FFE11A', '#7CFF2B', '#FF7A1A'])], np.float32)
            n = len(cores)
            fase = (t - e['t']) * e.get('ciclos', 8.0)
            x = (np.arange(256, dtype=np.float32) / 255 * e.get('voltas', 1.5) + fase) % 1.0 * n
            i0 = np.floor(x).astype(int) % n
            fr = (x - np.floor(x))[:, None]
            lut = cores[i0] * (1 - fr) + cores[(i0 + 1) % n] * fr
            lum = cv2.cvtColor(F, cv2.COLOR_BGR2GRAY)
            D = lut[lum]
            D = D * (0.35 + 0.65 * (lum[..., None].astype(np.float32) / 255))  # o escuro continua escuro
            f = k * e.get('forca', 0.85)
            F = np.clip(F.astype(np.float32) * (1 - f) + D * f, 0, 255).astype(np.uint8)
        return F

    def finais(self, F, t):
        W, H = self.W, self.H
        for e, k in self.ativos(t, {'pulso'}):  # zoom de batida (a tela inteira, com texto)
            s = 1 + e.get('forca', 0.06) * k
            M = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
            F = cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
        for e, k in self.ativos(t, {'borrao'}):  # zoom borrado radial
            F = borrao_radial(F, 1.0, 1 + e.get('forca', 0.12) * k)
        for e, k in self.ativos(t, {'glitch'}):
            F = glitch(F, e.get('forca', 0.8) * k, int(t * 30))
        for e, k in self.ativos(t, {'aberracao'}):
            px = int(e.get('forca', 10) * k * W / 1080)
            if px:
                b, g, r = cv2.split(F)
                F = cv2.merge([np.roll(b, -px, axis=1), g, np.roll(r, px, axis=1)])
        for e, k in self.ativos(t, {'tremor'}):
            a = e.get('forca', 14) * k * W / 1080
            fase = (t - e['t']) * 37
            M = np.float32([[1, 0, a * np.sin(fase * 1.7)], [0, 1, a * np.cos(fase * 2.3)]])
            F = cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
        for e, _ in self.ativos(t, {'strobe'}):  # pisca no período (ex.: semicolcheia)
            if int((t - e['t']) / e.get('periodo', 0.217)) % 2:
                F = cv2.convertScaleAbs(F, alpha=1 - e.get('forca', 0.7))
        for e, _ in self.ativos(t, {'inverter'}):
            F = 255 - F
        for e, k in self.ativos(t, {'flash'}):
            f = k * e.get('forca', 1.0)
            cor = np.array(bgr(e.get('cor', '#FFFFFF')), np.float32)
            F = (F.astype(np.float32) * (1 - f) + cor * f).astype(np.uint8)
        for e, k in self.ativos(t, {'escurecer'}):
            F = cv2.convertScaleAbs(F, alpha=1 - k * e.get('forca', 1.0))  # forca < 1 = só escurece
        return F


# ---------------------------------------------------------------- áudio

def ler_audio(path, ini, dur):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, ini):.4f}', '-i', str(path), '-t', f'{dur:.4f}',
                        '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).reshape(-1, 2).copy()


def rampa(n, entrada, saida):
    e = np.ones(n, np.float32)
    a, b = min(n, int(entrada * SR)), min(n, int(saida * SR))
    if a:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b:
        e[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return e[:, None]


def parada_fita(x, dur):
    """Fita parando: o fim desacelera (cai o tom e o volume)."""
    n = int(dur * SR)
    if n <= 0 or n >= len(x):
        return x
    cauda = x[-n:]
    u = np.linspace(0, 1, n)
    pos = np.clip(np.cumsum((1 - u) ** 1.5), 0, n - 1)
    idx = np.arange(n)
    lida = np.stack([np.interp(pos, idx, cauda[:, c]) for c in range(2)], 1) * (1 - u[:, None] ** 2.5)
    return np.concatenate([x[:-n], lida.astype(np.float32)])


def filtro(x, tipo, corte, ordem=2):
    sos = signal.butter(ordem, corte, tipo, fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0).astype(np.float32)


def gerar_sfx(tipo, d, rng):
    n = max(1, int(d * SR))
    t = np.arange(n) / SR
    u = t / max(t[-1], 1e-6)
    if tipo == 'obturador':
        x = np.zeros(n, np.float32)
        for t0, g in ((0.0, 1.0), (0.055, 0.7)):
            i = int(t0 * SR)
            m = min(n - i, int(0.03 * SR))
            if m <= 0:
                continue
            tt = np.arange(m) / SR
            clique = rng.standard_normal(m) * np.exp(-tt * 260) * g
            x[i:i + m] += filtro(clique, 'highpass', 1800) + 0.5 * np.sin(2 * np.pi * 140 * tt) * np.exp(-tt * 120) * g
        x = x * 0.6
    elif tipo == 'riser':
        ruido = rng.standard_normal(n).astype(np.float32)
        baixo, alto = filtro(ruido, 'lowpass', 1500), filtro(ruido, 'highpass', 4500)
        mist = baixo * (1 - u) + alto * u * 1.4
        f = 180 * (8 ** u)
        tom = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
        x = (mist * 0.5 + tom) * u ** 2.4
        x[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    elif tipo == 'impacto':
        boom = np.sin(2 * np.pi * (52 * t + 30 * (1 - np.exp(-t * 18)) / 18)) * np.exp(-t * 3.2)
        ataque = filtro(rng.standard_normal(n), 'lowpass', 4000) * np.exp(-t * 60)
        cauda = filtro(rng.standard_normal(n), 'lowpass', 600) * np.exp(-t * 2.5) * 0.35
        x = boom * 0.9 + ataque * 0.5 + cauda
    elif tipo == 'whoosh':
        ruido = filtro(filtro(rng.standard_normal(n), 'highpass', 400), 'lowpass', 5000)
        x = ruido * np.sin(np.pi * u ** 0.8) ** 2 * 0.8
    elif tipo in ('sopro_a', 'sopro_b', 'sopro_c'):  # arrasto sutil (3 variações pra não repetir o mesmo som)
        r = rng.standard_normal(n)
        if tipo == 'sopro_a':    # ar fino, sobe e some
            x = filtro(filtro(r, 'highpass', 1500), 'lowpass', 7000) * np.sin(np.pi * u ** 0.6) ** 2 * 0.5
        elif tipo == 'sopro_b':  # mais grave, cresce e corta na chegada
            x = filtro(filtro(r, 'highpass', 300), 'lowpass', 2500) * u ** 2 * np.minimum(1, (1 - u) * 12) * 0.6
        else:                    # varrida de baixo pra cima
            lo = filtro(filtro(r, 'highpass', 400), 'lowpass', 1600)
            hi = filtro(filtro(r, 'highpass', 2500), 'lowpass', 8000)
            x = (lo * (1 - u) + hi * u) * np.sin(np.pi * u ** 0.7) ** 2 * 0.55
    elif tipo == 'reverso':
        ruido = filtro(rng.standard_normal(n), 'highpass', 3000)
        x = ruido * u ** 3 * 0.7
        x[-int(0.008 * SR):] *= np.linspace(1, 0, int(0.008 * SR))
    elif tipo == 'telefone':  # "ring ring" de telefone antigo: dois tons batendo num trinado de ~22 Hz
        tom = np.sin(2 * np.pi * 1300 * t) + 0.8 * np.sin(2 * np.pi * 1650 * t)
        trinado = filtro((np.sin(2 * np.pi * 22 * t) > 0).astype(np.float32), 'lowpass', 180)
        env = np.minimum(1, t / 0.015) * np.minimum(1, (t[-1] - t) / 0.06)
        x = filtro(tom * trinado * env, 'bandpass', [700, 4200])
    elif tipo == 'glitch':  # rajadas digitais curtas (onda quadrada picotada + ruído)
        x = np.zeros(n, np.float32)
        for i0 in range(0, n, int(0.045 * SR)):
            m = min(n - i0, int(rng.uniform(0.012, 0.03) * SR))
            tt = np.arange(m) / SR
            f = rng.uniform(300, 2400)
            x[i0:i0 + m] = np.sign(np.sin(2 * np.pi * f * tt)) * 0.4 + filtro(rng.standard_normal(m), 'highpass', 2000) * 0.5
    elif tipo == 'pop':  # bolha estourando: tom que cai rápido (elemento aparecendo)
        f = 900 * np.exp(-t * 18) + 260
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28) * np.minimum(1, t / 0.002)
    elif tipo == 'ding':  # sininho de notificação
        x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, a, k in ((1568, 1, 4), (3136, 0.35, 7), (4704, 0.12, 11)))
        x = x * np.minimum(1, t / 0.003)
    elif tipo == 'proximo_audio':  # "acabou o áudio, vai pro próximo" de mensageiro: dois blips curtos e macios subindo
        x = np.zeros(n)
        for t0, f, a in ((0.0, 988, 0.8), (0.085, 1319, 1.0)):
            i = int(t0 * SR)
            tt = t[:n - i]
            x[i:] += a * (np.sin(2 * np.pi * f * tt) + 0.15 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 26) * np.minimum(1, tt / 0.004)
    elif tipo == 'moeda':  # duas notas metálicas subindo (B6 → E7)
        x = np.zeros(n)
        for t0, f in ((0.0, 1976), (0.075, 2637)):
            i = int(t0 * SR)
            tt = t[:n - i]
            x[i:] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt)) * np.exp(-tt * 9) * np.minimum(1, tt / 0.002)
    elif tipo == 'tecla':  # clique de teclado
        x = filtro(rng.standard_normal(n), 'bandpass', [1500, 6000]) * np.exp(-t * 400) + 0.3 * np.sin(2 * np.pi * 180 * t) * np.exp(-t * 200)
    elif tipo == 'carimbo':  # batida seca de carimbo
        x = np.sin(2 * np.pi * (70 * t + 60 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 22)
        x = x + filtro(rng.standard_normal(n), 'lowpass', 2500) * np.exp(-t * 70) * 0.7
    elif tipo == 'erro':  # buzz duplo de "não"
        env = np.zeros(n)
        for a, b in ((0.0, 0.11), (0.16, 0.27)):
            env[(t >= a) & (t < b)] = 1
        env = np.convolve(env, np.ones(int(0.004 * SR)) / int(0.004 * SR), 'same')
        x = filtro((np.sign(np.sin(2 * np.pi * 150 * t)) * 0.6 + np.sin(2 * np.pi * 300 * t) * 0.3) * env, 'lowpass', 2200)
    elif tipo == 'sucesso':  # arpejo subindo (C6 E6 G6 C7)
        x = np.zeros(n)
        for k, f in enumerate((1047, 1319, 1568, 2093)):
            i = int(k * 0.07 * SR)
            tt = t[:n - i]
            x[i:] += (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 5) * np.minimum(1, tt / 0.003)
    elif tipo == 'bipe':  # censura de TV: 1 kHz liso
        x = np.sin(2 * np.pi * 1000 * t) * np.minimum(1, t / 0.004) * np.minimum(1, (t[-1] - t) / 0.004)
    elif tipo == 'queda':  # tombo de desenho: tom despencando
        f = 1100 * (0.2 ** u)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - u) ** 0.5
    else:
        raise ValueError(f'sfx desconhecido: {tipo}')
    x = np.asarray(x, np.float32)
    x /= max(1e-6, np.abs(x).max())
    atraso = int(0.0007 * SR)  # leve abertura estéreo
    return np.stack([x, np.concatenate([np.zeros(atraso, np.float32), x[:-atraso]])], 1)


def mixar(plano, pasta, dur, de=0.0):
    a = plano.get('audio', {})
    n = int(dur * SR) + 1
    musica, resto = np.zeros((n, 2), np.float32), np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(3)

    def por(buf, x, t):
        i = int(round((t - de) * SR))
        j0, j1 = max(0, i), min(n, i + len(x))
        if j1 > j0:
            buf[j0:j1] += x[j0 - i:j1 - i]

    for f in a.get('faixas', []):
        x = ler_audio(pasta / f['arquivo'], f['ini'], f['fim'] - f['ini'])
        if f.get('parada_fita'):
            x = parada_fita(x, f['parada_fita'])
        if f.get('passa_baixa'):
            x = filtro(x, 'lowpass', f['passa_baixa'])
        x = x * rampa(len(x), f.get('entrada', 0.0), f.get('saida', 0.0)) * 10 ** (f.get('ganho', 0) / 20)
        por(musica, x, f['t'])
    for v in a.get('ao_vivo', []):
        x = ler_audio(pasta / v['clipe'], v['ini'], v['d'])
        if v.get('passa_alta'):
            x = filtro(x, 'highpass', v['passa_alta'])
        x = x * rampa(len(x), v.get('entrada', 0.05), v.get('saida', 0.1)) * 10 ** (v.get('ganho', 0) / 20)
        por(resto, x, v['t'])
    for s in a.get('sfx', []):
        if s.get('arquivo'):  # efeito de arquivo (meme): trecho [ini, ini+d] do mp3, com rampa curta
            x = ler_audio(RAIZ / s['arquivo'], s.get('ini', 0.0), s.get('d', 30.0))
            x = x * rampa(len(x), s.get('entrada', 0.005), s.get('saida', 0.03)) * 10 ** (s.get('ganho', -6) / 20)
            por(resto, x, s['t'])
            continue
        x = gerar_sfx(s['tipo'], s.get('d', 1.0), rng) * 10 ** (s.get('ganho', -6) / 20)
        t = s['t'] - (s.get('d', 1.0) if s.get('termina_em') else 0)  # riser/reverso terminam no tempo dado
        por(resto, x, t)
    return musica, resto


def medir_lufs(wav):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(wav), '-af', 'loudnorm=I=-14:TP=-1:LRA=11:print_format=json',
                        '-f', 'null', '-'], capture_output=True, text=True)
    return json.loads(re.findall(r'\{[^{}]+\}', p.stderr)[-1])


def normalizar(wav, saida, alvo, med=None):
    """Loudnorm em 2 passadas (linear = ganho fixo + limitador de pico)."""
    med = med or medir_lufs(wav)
    af = (f"loudnorm=I={alvo}:TP=-1:LRA=11:measured_I={med['input_i']}:measured_TP={med['input_tp']}:"
          f"measured_LRA={med['input_lra']}:measured_thresh={med['input_thresh']}:offset={med['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-af', af, '-ar', str(SR), str(saida)], check=True)
    return med


# ---------------------------------------------------------------- camadas de motion (HyperFrames)

class Camada:
    """Vídeo com transparência por cima do quadro todo (motion do HyperFrames, MOV ProRes 4444).

    Lê quadro a quadro de um ffmpeg aberto (sem carregar o clipe na RAM); se o
    pedido pula (storyboard), reabre no ponto certo.
    """

    def __init__(self, e, ctx):
        self.e, self.ctx = e, ctx
        self.n0 = int(round(e['t'] * ctx.fps))
        self.n1 = int(round((e['t'] + e['d']) * ctx.fps))
        self.proc, self.prox = None, None

    def abrir(self, j):
        self.fechar()
        ctx = self.ctx
        self.proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f"{self.e.get('ini', 0) + j / ctx.fps:.4f}",
                                      '-i', str(ctx.fontes.caminho(self.e['fonte'])), '-an',
                                      '-vf', f'scale={ctx.W}:{ctx.H},fps={ctx.fps}', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-'],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # fechar no meio = "broken pipe"
        self.prox = j

    def fechar(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
        self.proc = None

    def aplicar(self, F, n):
        if not self.n0 <= n < self.n1:
            if n >= self.n1:
                self.fechar()
            return F
        j = n - self.n0
        if self.proc is None or j != self.prox:
            self.abrir(j)
        tam = self.ctx.W * self.ctx.H * 4
        buf = self.proc.stdout.read(tam)
        self.prox = j + 1
        if len(buf) < tam:
            return F
        G = np.frombuffer(buf, np.uint8).reshape(self.ctx.H, self.ctx.W, 4)
        a = G[..., 3:].astype(np.float32) / 255.0 * self.e.get('opacidade', 1.0)
        return (F.astype(np.float32) * (1 - a) + G[..., :3].astype(np.float32) * a).astype(np.uint8)



# ---------------------------------------------------------------- câmera virtual (v8 do Rio)

SENTIDO = {'cima': (0.0, -1.0), 'baixo': (0.0, 1.0), 'esq': (-1.0, 0.0), 'dir': (1.0, 0.0)}  # pra onde a IMAGEM anda


def camera_janela(cam, t, T, W, H):
    """Centro da janela (desvio em px de saída) da câmera virtual no tempo t do plano, e a velocidade (px/s).
    A câmera NUNCA para: entra na velocidade da troca de entrada (a imagem andando pro 'ent'), desacelera até um
    passeio lento no meio e acelera até a velocidade da troca de saída (a imagem andando pro 'sai'). Durante a metade
    da troca que cai dentro do plano a janela fica parada: quem anda é o empurrão, na mesma velocidade."""
    z = cam.get('z', 1.3)
    R = np.array([(z - 1) / 2 * W, (z - 1) / 2 * H]) * 0.96
    ue = np.array(SENTIDO[cam['ent']]) if cam.get('ent') else None
    us = np.array(SENTIDO[cam['sai']]) if cam.get('sai') else None
    hi, ho = cam.get('h_ent', 0.0), cam.get('h_sai', 0.0)
    ve, vs = cam.get('v_ent', 0.0), cam.get('v_sai', 0.0)
    der = np.array(SENTIDO[cam.get('deriva', 'esq')])
    p0 = ue * R if ue is not None else der * R * 0.5
    p1 = -us * R if us is not None else -der * R * 0.5
    a, b = hi, max(hi + 0.2, T - ho)
    Ta = b - a

    def rampa(v, eixo_r):
        if v <= 0:
            return 0.0, 0.0
        tr = min(0.45, 1.5 * eixo_r / v, Ta * 0.4)
        return tr, v * tr / 2
    tre, le = rampa(ve, float(np.abs(ue) @ R) if ue is not None else 1.0)
    trs, ls = rampa(vs, float(np.abs(us) @ R) if us is not None else 1.0)
    q0 = p0 - (ue * le if ue is not None else 0)
    q1 = p1 + (us * ls if us is not None else 0)
    Tm = max(0.05, Ta - tre - trs)
    # meio do plano em curva: Bézier quadrática com o ponto de controle onde as duas direções se cruzam (a câmera
    # faz a volta em vez de andar em L reto - v8: "tá muito duro, tem que ser com curva")
    de = -ue if ue is not None else (q1 - q0) / max(1e-6, float(np.linalg.norm(q1 - q0)))
    ds = -us if us is not None else (q1 - q0) / max(1e-6, float(np.linalg.norm(q1 - q0)))
    M2 = np.array([[de[0], -ds[0]], [de[1], -ds[1]]])
    if abs(np.linalg.det(M2)) > 1e-3:
        tt0 = np.linalg.solve(M2, q1 - q0)
        ctl = q0 + de * max(0.0, tt0[0])
    else:
        ctl = (q0 + q1) / 2
    ce = 2 * float(np.linalg.norm(ctl - q0)) / Tm  # velocidade da curva na entrada e na saída
    cs = 2 * float(np.linalg.norm(q1 - ctl)) / Tm
    if ce < 1e-3 and cs < 1e-3:
        ce = cs = float(np.linalg.norm(q1 - q0)) / Tm
    t = min(max(t, 0.0), T)
    if t <= a:
        return p0, np.zeros(2)
    if t >= b:
        return p1, np.zeros(2)
    tt = t - a
    if ue is not None and tt < tre:  # desacelera da velocidade da troca até a curva
        vv = ve + (ce - ve) * tt / tre
        d = (ve + vv) / 2 * tt
        return p0 - ue * d, -ue * vv
    if us is not None and tt > Ta - trs:  # acelera até a velocidade da troca
        r = Ta - tt
        vv = vs + (cs - vs) * r / trs
        d = (vs + vv) / 2 * r
        return p1 + us * d, -us * vv
    k = (tt - tre) / Tm
    pos = (1 - k) ** 2 * q0 + 2 * (1 - k) * k * ctl + k ** 2 * q1
    vel = (2 * (1 - k) * (ctl - q0) + 2 * k * (q1 - ctl)) / Tm
    return pos, vel


def segue(tr, FA, FB, dt):
    """Troca na MESMA VELOCIDADE do movimento: o take que sai continua andando pro 'dir' e o próximo vem colado,
    andando igual, até ficar inteiro (velocidade constante = a da câmera na ponta dos dois planos)."""
    H, W = FA.shape[:2]
    dp = tr.get('dp', 1.2)
    ux, uy = SENTIDO[tr.get('dir', 'cima')]
    comp = W if ux else H
    if tr.get('ease') == 'saida':  # empurra a partir do corte já andando e vai freando até o próximo assentar
        uu = min(1.0, max(0.0, dt / dp))
        s = 1 - (1 - uu) ** tr.get('k', 1.4)
    else:
        s = min(1.0, max(0.0, (dt + dp / 2) / dp))
    da = s * comp
    db = -(1 - s) * comp
    A = cv2.warpAffine(FA, np.float32([[1, 0, ux * da], [0, 1, uy * da]]), (W, H), borderMode=cv2.BORDER_CONSTANT)
    B = cv2.warpAffine(FB, np.float32([[1, 0, ux * db], [0, 1, uy * db]]), (W, H), borderMode=cv2.BORDER_CONSTANT)
    if ux:
        x = np.arange(W, dtype=np.float32)[None, :]
        lim = (W + db) if ux > 0 else (-db)  # onde B termina na tela
        alfa = np.clip(((x - lim) if ux > 0 else (lim - x)) / 2 + 0.5, 0, 1)
    else:
        y = np.arange(H, dtype=np.float32)[:, None]
        lim = (H + db) if uy > 0 else (-db)
        alfa = np.clip(((y - lim) if uy > 0 else (lim - y)) / 2 + 0.5, 0, 1)
    alfa = np.broadcast_to(alfa, (H, W))[..., None]
    C = (A.astype(np.float32) * alfa + B.astype(np.float32) * (1 - alfa)).astype(np.uint8)
    L = int(comp / (dp * 30) * 0.5)  # borrão de movimento (obturador de 180 graus)
    if L > 2:
        C = cv2.blur(C, (L, 1) if ux else (1, L))
    return C

# ---------------------------------------------------------------- transições de câmera (viagem)

def _s(p):
    """Posição com velocidade máxima no meio (p=0,5 = o corte)."""
    return 0.5 - 0.5 * np.cos(np.pi * min(max(p, 0.0), 1.0))


def _vel(p):
    return 0.5 * np.pi * np.sin(np.pi * min(max(p, 0.0), 1.0))


def _escala(F, esc, ang=0.0, cx=0.5, cy=0.5):
    H, W = F.shape[:2]
    M = cv2.getRotationMatrix2D((W * cx, H * cy), ang, esc)
    return cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)


def transicao(tr, FA, FB, p, h):
    """Mistura A (saindo) e B (entrando) em p de 0 a 1; o corte é em p=0,5. h = quadros de cada metade.

    'trans': {tipo, dir, d} no plano que ENTRA. Tipos (a troca se esconde no movimento, como no Kolder):
      chicote  câmera varre pro lado (dir = pra onde a imagem anda: esq, dir, cima, baixo) com borrão de movimento,
               A sai e B vem colado atrás, na mesma direção e velocidade;
      mergulho zoom acelerando pra dentro de A e B continua aproximando (bordas espelhadas), borrão radial;
      giro     a câmera rola: A gira e B continua o giro no mesmo sentido (dir 'anti' = anti-horário);
      luz      estoura no branco e B nasce do branco (casar luz);
      escuro   mergulha no preto e B sai do preto;
      luma     B aparece primeiro pelas sombras de A (ou pelo claro, dir 'claro')."""
    tipo = tr.get('tipo', 'chicote')
    H, W = FA.shape[:2]
    dp = 1.0 / (2 * h)
    v = _vel(p) * dp  # quanto anda neste quadro (fração do percurso total)
    if tipo == 'chicote':
        d = tr.get('dir', 'esq')
        horiz = d in ('esq', 'dir')
        D = W if horiz else H
        s = _s(p)
        sinal = -1 if d in ('esq', 'cima') else 1
        off = int(round(sinal * s * D))  # A anda 'off'; B fica colado do outro lado
        C = np.empty_like(FA)
        if horiz:
            if sinal < 0:  # A vai pra esquerda, B entra pela direita
                a = -off
                C[:, :W - a] = FA[:, a:]
                C[:, W - a:] = FB[:, :a]
            else:
                a = off
                C[:, a:] = FA[:, :W - a]
                C[:, :a] = FB[:, W - a:]
            L = max(1, int(v * D * 1.6))
            C = cv2.blur(C, (L, 1)) if L > 1 else C
        else:
            if sinal < 0:
                a = -off
                C[:H - a] = FA[a:]
                C[H - a:] = FB[:a]
            else:
                a = off
                C[a:] = FA[:H - a]
                C[:a] = FB[H - a:]
            L = max(1, int(v * D * 1.6))
            C = cv2.blur(C, (1, L)) if L > 1 else C
        z = 1 + 0.07 * np.sin(np.pi * p)  # leve soco de zoom no meio da varrida
        return _escala(C, z) if z > 1.005 else C
    if tipo == 'mergulho':
        k = np.log(tr.get('forca', 2.0))
        Lg = 2 * k * _s(p) - (0 if p < 0.5 else 2 * k)
        F = FA if p < 0.5 else FB
        esc = float(np.exp(Lg))
        G = _escala(F, esc, cx=tr.get('cx', 0.5), cy=tr.get('cy', 0.5))
        passo = 2 * k * v
        if passo > 0.004:
            G = borrao_radial(G, 1.0, 1.0 + 1.3 * passo, 6)
        return G
    if tipo == 'giro':
        th = tr.get('angulo', 70.0) * (1 if tr.get('dir', 'hor') == 'anti' else -1)
        ang = 2 * th * _s(p) - (0 if p < 0.5 else 2 * th)
        F = FA if p < 0.5 else FB
        esc = 1 + 0.55 * np.sin(np.pi * p)
        passo = 2 * th * v
        n = 5 if abs(passo) > 1.0 else 1
        acum = np.zeros(F.shape, np.float32)
        for a in np.linspace(ang - passo / 2, ang + passo / 2, n):
            acum += _escala(F, esc, a)
        return (acum / n).astype(np.uint8)
    if tipo in ('luz', 'escuro'):
        F = FA if p < 0.5 else FB
        a = (1 - abs(p - 0.5) * 2) ** 2.2
        alvo = 255.0 if tipo == 'luz' else 0.0
        G = _escala(F, 1 + 0.12 * np.sin(np.pi * p))
        if tipo == 'luz':  # brilho que vaza antes de estourar
            gl = cv2.GaussianBlur(G, (0, 0), W * 0.03)
            G = cv2.addWeighted(G, 1.0, gl, 0.8 * a, 0)
        return np.clip(G.astype(np.float32) * (1 - a) + alvo * a, 0, 255).astype(np.uint8)
    if tipo == 'tampa':
        return _tampa(tr, FA, FB, p)
    if tipo == 'arrasto':
        return _arrasto(tr, FA, FB, p)
    if tipo == 'luma':
        lum = cv2.cvtColor(FA, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if tr.get('dir') == 'claro':
            lum = 255 - lum
        T = -40 + 335 * _s(p)
        al = np.clip((T - lum) / 40.0, 0, 1)[..., None]
        al = cv2.GaussianBlur(al, (0, 0), 2)[..., None] if al.ndim == 3 and al.shape[2] == 1 else al
        return (FA.astype(np.float32) * (1 - al) + FB.astype(np.float32) * al).astype(np.uint8)
    return FA if p < 0.5 else FB


def _regiao_tampa(F, escuro=True):
    """Onde está a 'tampa' do quadro: a janela mais lisa (e, no empate, a mais escura) - o braço, a camisa, o capacete,
    a sombra. Devolve (cx, cy, zoom) pra encher a tela com ela."""
    H, W = F.shape[:2]
    g = cv2.resize(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), (36, 64), interpolation=cv2.INTER_AREA).astype(np.float32)
    melhor, alvo = None, (0.5, 0.5, 2.5)
    for fr in (0.28, 0.36, 0.45):
        w, h = max(4, int(36 * fr)), max(4, int(64 * fr))
        for y in range(0, 64 - h + 1, 2):
            for x in range(0, 36 - w + 1, 2):
                jan = g[y:y + h, x:x + w]
                nota = jan.std() + (0.08 * jan.mean() if escuro else 0) - 3.0 * fr
                if melhor is None or nota < melhor:
                    melhor, alvo = nota, ((x + w / 2) / 36, (y + h / 2) / 64, min(3.6, 1 / fr))
    return alvo


def _tampa_quadro(F, c, z, u, ang):
    """Zoom pra dentro do ponto c (fração da tela) até z (u de 0 a 1). A janela vai da tela inteira até a janela da
    tampa sempre DENTRO do quadro: nada de borda espelhada (v6 do Rio: "tá duplicando invertendo pra preencher")."""
    H, W = F.shape[:2]
    fr = 1 - u * (1 - 1 / float(z))
    ww, hh = W * fr, H * fr
    cx = W / 2 + (c[0] * W - W / 2) * u
    cy = H / 2 + (c[1] * H - H / 2) * u
    cx = min(max(cx, ww / 2), W - ww / 2)
    cy = min(max(cy, hh / 2), H - hh / 2)
    esc = 1 / fr
    M = np.float32([[esc, 0, W / 2 - esc * cx], [0, esc, H / 2 - esc * cy]])
    return cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _tampa(tr, FA, FB, p):
    """O que está na frente (camisa, braço, capacete, espuma, o escuro) cresce até tampar a tela; o corte fica ali e o
    próximo take sai de dentro da tampa dele. 'a'/'b' = [cx, cy, zoom] ou 'auto' (acha a parte lisa do quadro);
    'giro' = graus somando as duas metades (a câmera continua rolando); 'clarear' = estoura no branco no meio."""
    if '_a' not in tr:
        tr['_a'] = tr['a'] if isinstance(tr.get('a'), (list, tuple)) else _regiao_tampa(FA, tr.get('escuro', True))
    if '_b' not in tr:
        tr['_b'] = tr['b'] if isinstance(tr.get('b'), (list, tuple)) else _regiao_tampa(FB, tr.get('escuro', True))
    (ax, ay, az), (bx, by, bz) = tr['_a'], tr['_b']
    g = tr.get('giro', 0.0) / 2
    s = _s(p)
    ua = min(1.0, s / 0.5)
    ub = min(1.0, (1 - s) / 0.5)
    funde = tr.get('funde', 0.07)

    def lado_a():
        G = _tampa_quadro(FA, (ax, ay), az, ua ** 1.4, g * ua)
        return G

    def lado_b():
        return _tampa_quadro(FB, (bx, by), bz, ub ** 1.4, -g * ub)
    if p < 0.5 - funde:
        G = lado_a()
    elif p > 0.5 + funde:
        G = lado_b()
    else:
        w = (p - (0.5 - funde)) / (2 * funde)
        G = cv2.addWeighted(lado_a(), 1 - w, lado_b(), w, 0)
    vz = abs(np.log(max(az, bz))) * _vel(p) * 0.06
    if vz > 0.004:
        G = borrao_radial(G, 1.0, 1.0 + vz, 5)
    cl = tr.get('clarear', 0.0)
    if cl:
        a = cl * (1 - abs(p - 0.5) * 2) ** 3
        G = np.clip(G.astype(np.float32) * (1 - a) + 255 * a, 0, 255).astype(np.uint8)
    return G


def _mascara(F, modelo):
    from rembg import new_session, remove
    global _SESSOES
    try:
        _SESSOES
    except NameError:
        _SESSOES = {}
    if modelo not in _SESSOES:
        _SESSOES[modelo] = new_session(modelo)
    H, W = F.shape[:2]
    peq = cv2.resize(F, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    m = np.array(remove(Image.fromarray(peq[..., ::-1]), session=_SESSOES[modelo], only_mask=True))
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)
    # só a maior silhueta, sem ilhas
    _, bw = cv2.threshold(m, 127, 255, cv2.THRESH_BINARY)
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw)
    if n > 1:
        k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        m = np.where(lab == k, m, 0).astype(np.uint8)
    return cv2.GaussianBlur(m, (0, 0), 1.4).astype(np.float32) / 255


def _arrasto(tr, FA, FB, p):
    """O elemento em destaque do PRÓXIMO take (recortado, sem fundo) chega deslizando por cima do atual, suave e
    contínuo, e encaixa no lugar dele exatamente no corte; aí o fundo dele aparece. Só a metade de antes do corte.
    'de' = baixo | esq | dir | curva; 'modelo' = u2net_human_seg (gente) | isnet-general-use (objeto)."""
    if p >= 0.5:
        return FB
    H, W = FA.shape[:2]
    if '_m' not in tr:
        tr['_m'] = _mascara(FB, tr.get('modelo', 'u2net_human_seg'))
        tr['_el'] = FB.copy()
    m, el = tr['_m'], tr['_el']
    u = min(1.0, p / 0.5)
    e = 0.5 - 0.5 * np.cos(np.pi * u ** 0.8)  # suave, mas sem parar antes do corte
    de = tr.get('de', 'baixo')
    resto = 1 - e
    if de == 'baixo':
        off, ang = (0.0, 1.05 * H * resto), 0.0
    elif de == 'esq':
        off, ang = (-1.05 * W * resto, 0.0), 0.0
    elif de == 'dir':
        off, ang = (1.05 * W * resto, 0.0), 0.0
    else:  # curva: sobe de baixo pela direita e vira pro lugar
        off, ang = (0.55 * W * resto ** 1.5, 1.0 * H * resto), 10.0 * resto
    esc = 0.88 + 0.12 * e
    M = cv2.getRotationMatrix2D((W / 2, H / 2), ang, esc)
    M[0, 2] += off[0]
    M[1, 2] += off[1]
    el_t = cv2.warpAffine(el, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    m_t = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    v = 0.5 * np.pi * np.sin(np.pi * u ** 0.8) * 0.8 / max(1, tr.get('_h', 10))  # rastro curto de movimento
    L = int(v * H * 0.6)
    if L > 2:
        if de in ('esq', 'dir'):
            el_t, m_t = cv2.blur(el_t, (L, 1)), cv2.blur(m_t, (L, 1))
        else:
            el_t, m_t = cv2.blur(el_t, (1, L)), cv2.blur(m_t, (1, L))
    sombra = cv2.GaussianBlur(m_t, (0, 0), W * 0.02) * 0.45
    base = FA.astype(np.float32) * (1 - sombra[..., None])
    a = m_t[..., None]
    return (base * (1 - a) + el_t.astype(np.float32) * a).astype(np.uint8)


def _desloca(F, dx, dy, esc=1.0, borda=cv2.BORDER_REFLECT101):
    H, W = F.shape[:2]
    M = np.float32([[esc, 0, W / 2 * (1 - esc) + dx], [0, esc, H / 2 * (1 - esc) + dy]])
    return cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=borda)


def _empurra(tr, FA, FB, dt):
    """Como no "GTA 6 Trailer IRL" (carro verde, camisa ANDREW, poste rosa): a câmera mergulha na TAMPA do take
    (zoom até só ela aparecer: o mar, a camisa, o capacete) e aí a tampa é EMPURRADA pra um lado enquanto o próximo
    take entra colado nela pelo lado OPOSTO (borda reta, que fica diagonal com 'dir' diagonal).
    'dir' = graus pra onde A vai (tela: 0 direita, 90 baixo, -90 cima, -135 diagonal cima-esquerda...);
    'a' = [cx, cy, zoom] | 'auto' | None (sem zoom antes); 'dz' = s do zoom antes; 'dp' = s do empurrão (centrado no
    corte); 'bz' = zoom em que B chega e assenta."""
    H, W = FA.shape[:2]
    dz, dp = tr.get('dz', 0.35), tr.get('dp', 0.4)
    ang = np.deg2rad(tr.get('dir', -90))
    m = np.array([np.cos(ang), np.sin(ang)])
    cant = np.array([[0, 0], [W, 0], [0, H], [W, H]], np.float64) @ m
    tmin, L = cant.min(), cant.max() - cant.min()
    if tr.get('a') is not None:
        ax, ay, az = tr['_a']
    else:
        ax, ay, az = 0.5, 0.5, 1.0
    bz = tr.get('bz', 1.12)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    proj = xx * m[0] + yy * m[1]
    acum = np.zeros((H, W, 3), np.float32)
    amostras = (-0.33, 0.0, 0.33)  # borrão de movimento: média de instantes dentro do quadro
    for da in amostras:
        t = dt + da / 30.0
        uz = min(1.0, max(0.0, (t + dp / 2 + dz) / max(1e-3, dz)))
        uz = 0.5 - 0.5 * np.cos(np.pi * uz)
        A = _tampa_quadro(FA, (ax, ay), az, uz, 0.0) if az > 1.001 else FA
        s = min(1.0, max(0.0, (t + dp / 2) / dp))
        s = 0.5 - 0.5 * np.cos(np.pi * s)
        if s <= 0:
            acum += A
            continue
        ub = min(1.0, max(0.0, (t + dp / 2) / (dp + 0.25)))
        eb = bz + (1 - bz) * (1 - (1 - ub) ** 2)
        Ad = _desloca(A, s * L * m[0], s * L * m[1])
        Bd = _desloca(FB, -(1 - s) * L * m[0], -(1 - s) * L * m[1], eb)
        lim = tmin + s * L
        alfa = np.clip((proj - lim) / 2.0 + 0.5, 0, 1)[..., None]  # lado de A (já foi andando pro 'm')
        acum += Ad.astype(np.float32) * alfa + Bd.astype(np.float32) * (1 - alfa)
    return (acum / len(amostras)).astype(np.uint8)


def _mascara_cor(F, c, tol=2.6):
    """A tampa lisa (o mar, o céu, a pele, o escuro): pixels da cor da região em volta de c, ligados a ela."""
    H, W = F.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(F, (0, 0), 3), cv2.COLOR_BGR2LAB).astype(np.float32)
    x, y = int(c[0] * W), int(c[1] * H)
    r = max(8, int(0.06 * W))
    jan = lab[max(0, y - r):y + r, max(0, x - r):x + r].reshape(-1, 3)
    med, dp = np.median(jan, 0), jan.std(0).mean()
    dist = np.linalg.norm(lab - med, axis=2)
    bw = (dist < max(14.0, tol * dp + 8)).astype(np.uint8) * 255
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    n, lab_, st, _ = cv2.connectedComponentsWithStats(bw)
    k = lab_[min(H - 1, y), min(W - 1, x)]
    if k == 0 and n > 1:
        k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    m = (lab_ == k).astype(np.uint8) * 255
    return cv2.GaussianBlur(m, (0, 0), 2.0).astype(np.float32) / 255


def _prep_recorte(tr, F_fim):
    """Analisa o quadro do corte: qual é a tampa (gente, objeto ou a parte lisa), quanto ela cobre e se precisa de
    zoom pra ela tampar (só quando é pequena)."""
    H, W = F_fim.shape[:2]
    modo = tr.get('modo', 'auto')
    m = None
    if modo in ('auto', 'gente'):
        m = _mascara(F_fim, 'u2net_human_seg')
        if modo == 'auto' and m.mean() < 0.12:
            m = None
    if m is None and modo in ('auto', 'objeto'):
        m = _mascara(F_fim, 'isnet-general-use')
        if modo == 'auto' and m.mean() < 0.12:
            m = None
    if m is None:
        c = tr.get('c') or _regiao_tampa(F_fim, tr.get('escuro', True))[:2]
        m = _mascara_cor(F_fim, c)
    area = float(m.mean())
    ys, xs = np.nonzero(m > 0.5)
    cx, cy = (xs.mean() / W, ys.mean() / H) if len(xs) else (0.5, 0.5)
    alvo = tr.get('cobre', 0.55)
    z = 1.0 if area >= alvo else float(min(tr.get('zmax', 2.2), np.sqrt(alvo / max(area, 0.02))))
    tr['_c'], tr['_z'], tr['_area'] = (cx, cy), z, area
    camada = _tampa_quadro(F_fim, (cx, cy), z, 1.0, 0.0) if z > 1.001 else F_fim.copy()
    mz = _tampa_quadro(m, (cx, cy), z, 1.0, 0.0) if z > 1.001 else m
    tr['_camada'], tr['_m'] = camada, np.clip(mz, 0, 1)
    if tr.get('dir') is None:  # sai pelo lado mais perto de onde ela já está
        dx, dy = cx - 0.5, cy - 0.5
        tr['dir'] = float(np.degrees(np.arctan2(dy, dx))) if abs(dx) + abs(dy) > 0.08 else -90.0
    print(f"    recorte: tampa {modo}->{area:.0%} da tela, zoom {z:.2f}, sai pra {tr['dir']:.0f} graus", flush=True)


def _recorte(tr, FA, FB, dt):
    """RECORTE DA TAMPA (retorno da v3 do Rio): o que tampa o take (a pessoa, o braço, o guarda-sol, o mar, o
    capacete) é recortado pelo contorno; se for pequeno, a câmera chega perto até ele tampar (só nesse caso); no corte
    o fundo já é o próximo take e a tampa recortada sai ARRASTADA pela tela (devagar no começo, acelerando, crescendo
    um pouco), enquanto o próximo take entra junto, do mesmo lado pra onde ela vai."""
    dz, dp = tr.get('dz', 0.3), tr.get('dp', 0.5)
    z, c = tr['_z'], tr['_c']
    if dt < 0:
        if z <= 1.001:
            return FA
        u = min(1.0, max(0.0, (dt + dz) / dz))
        return _tampa_quadro(FA, c, z, 0.5 - 0.5 * np.cos(np.pi * u), 0.0)
    H, W = FB.shape[:2]
    ang = np.deg2rad(tr['dir'])
    mv = np.array([np.cos(ang), np.sin(ang)])
    m, cam = tr['_m'], tr['_camada']
    if '_saida' not in tr:  # quanto ela precisa andar pra sair inteira da tela
        ys, xs = np.nonzero(m > 0.05)
        if len(xs):
            proj = xs * mv[0] + ys * mv[1]
            borda = np.array([[0, 0], [W, 0], [0, H], [W, H]]) @ mv
            tr['_saida'] = float(borda.max() - proj.min()) * 1.25 + 0.05 * W
        else:
            tr['_saida'] = float(W + H)
    acum = np.zeros((H, W, 3), np.float32)
    amostras = (-0.33, 0.0, 0.33)
    for da in amostras:
        t = max(0.0, dt + da / 30.0)
        u = min(1.0, t / dp)
        e = u ** 1.8  # arrasta: começa devagar e vai embora
        eb = 1 - (1 - min(1.0, t / (dp + 0.15))) ** 2
        k = tr.get('junto', 0.16) * W
        B = _desloca(FB, -(1 - eb) * k * mv[0], -(1 - eb) * k * mv[1], 1.06 - 0.06 * eb)
        d = e * tr['_saida']
        esc = 1 + 0.18 * e
        M = np.float32([[esc, 0, W / 2 * (1 - esc) + d * mv[0]], [0, esc, H / 2 * (1 - esc) + d * mv[1]]])
        lay = cv2.warpAffine(cam, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        ml = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)[..., None]
        acum += B.astype(np.float32) * (1 - ml) + lay.astype(np.float32) * ml
    return (acum / len(amostras)).astype(np.uint8)


DIRS = {'dir': (0, 1), 'esq': (0, -1), 'baixo': (1, 1), 'cima': (1, -1)}  # (eixo 0=x 1=y, sinal)


def _janela_cobre(m, H, W, zmax, aceita_parcial=False):
    """Menor zoom (e onde) em que a tampa cobre a tela inteira (>= 97%). Busca em baixa resolução com imagem integral."""
    pw, ph = 108, 192
    ultimo = None
    pm = cv2.resize(m, (pw, ph), interpolation=cv2.INTER_AREA).astype(np.float64)
    ii = cv2.integral(pm)
    for z in np.arange(1.0, zmax + 1e-6, 0.1):
        ww, hh = int(round(pw / z)), int(round(ph / z))
        if ww < 3 or hh < 3:
            break
        soma = ii[hh:, ww:] - ii[:-hh, ww:] - ii[hh:, :-ww] + ii[:-hh, :-ww]
        cob = soma / (ww * hh)
        k = np.unravel_index(np.argmax(cob), cob.shape)
        if cob[k] >= 0.97:
            return float(z), ((k[1] + ww / 2) / pw, (k[0] + hh / 2) / ph), float(cob[k])
        ultimo = (float(z), ((k[1] + ww / 2) / pw, (k[0] + hh / 2) / ph), float(cob[k]))
    return ultimo if aceita_parcial else None


def _prep_cobre(tr, F_fim):
    """A TAMPA COBRE O PLANO INTEIRO (retorno da v4 do Rio): acha o que tampa o fim do take (gente/objeto/parte lisa)
    e o zoom mínimo pra ele cobrir 100% da tela (zoom só se precisar). Monta a tampa numa tela MAIOR (com o que fica
    fora do quadro depois do zoom), pra que, ao sair, apareça o contorno de verdade dela e o próximo plano por trás."""
    H, W = F_fim.shape[:2]
    modo = tr.get('modo', 'auto')
    zmax = tr.get('zmax', 2.0)  # v10: até 2x pra tampa cobrir (3x virava borrão)
    cand = []
    if modo in ('auto', 'gente'):
        cand.append(('gente', _mascara(F_fim, 'u2net_human_seg')))
    if modo in ('auto', 'objeto'):
        cand.append(('objeto', _mascara(F_fim, 'isnet-general-use')))
    if modo in ('auto', 'cor'):
        c0 = tr.get('c') or _regiao_tampa(F_fim, tr.get('escuro', True))[:2]
        cand.append(('cor', _mascara_cor(F_fim, c0)))
    melhor = None
    for nome, m in cand:  # na ordem: gente, objeto, parte lisa (v10: "não tá tendo o recorte das tampas")
        if m.mean() < 0.04:
            continue
        r = _janela_cobre(m, H, W, zmax, aceita_parcial=True)
        if r and r[2] >= tr.get('cobre_min', 0.88):
            melhor = (nome, r, m)
            break
    if melhor is None:  # nada cobre tudo no zoom máximo: a que mais cobre (o empurrão traz o próximo junto mesmo assim)
        for nome, m in cand:
            if m.mean() < 0.04:
                continue
            r = _janela_cobre(m, H, W, zmax, aceita_parcial=True)
            if r and (melhor is None or r[2] > melhor[1][2]):
                melhor = (nome, r, m)
    if melhor is None:
        c0 = _regiao_tampa(F_fim, tr.get('escuro', True))
        m = _mascara_cor(F_fim, c0[:2])
        melhor = ('cor', (min(zmax, c0[2]), c0[:2], 0.0), m)
    nome, (z, c, cob), m = melhor
    # buracos da tampa fechados (a camiseta inteira, o capacete inteiro)
    mb = (m > 0.5).astype(np.uint8) * 255
    mb = cv2.morphologyEx(mb, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    m = np.maximum(m, cv2.GaussianBlur(mb, (0, 0), 2).astype(np.float32) / 255)
    tr['_z'], tr['_c'] = z, c
    eixo, sinal = DIRS[tr.get('dir', 'cima')]
    comp = W if eixo == 0 else H
    P = comp  # uma tela de sobra de cada lado no eixo do movimento
    Wc, Hc = (W + 2 * P, H) if eixo == 0 else (W, H + 2 * P)
    ox, oy = (P, 0) if eixo == 0 else (0, P)
    sx, sy = c[0] * W, c[1] * H
    M = np.float32([[z, 0, W / 2 - z * sx + ox], [0, z, H / 2 - z * sy + oy]])
    big = cv2.warpAffine(F_fim, M, (Wc, Hc), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    valido = cv2.warpAffine(np.ones((H, W), np.float32), M, (Wc, Hc), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    mbig = cv2.warpAffine(m, M, (Wc, Hc), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * valido
    tr['_big'], tr['_mbig'], tr['_P'], tr['_vbig'] = big, np.clip(mbig, 0, 1), P, valido
    # contorno de trás: por linha, o ponto mais atrás da tampa (em coordenada de tela)
    pm = mbig > 0.5
    if eixo == 0:
        lin = pm[:, :]
        idx = np.where(lin.any(1), (np.argmax(lin, 1) if sinal > 0 else Wc - 1 - np.argmax(lin[:, ::-1], 1)), -1)
        tras = np.where(idx >= 0, (idx - P) if sinal > 0 else (W - (idx - P)), np.nan)
    else:
        lin = pm[:, :].T
        idx = np.where(lin.any(1), (np.argmax(lin, 1) if sinal > 0 else Hc - 1 - np.argmax(lin[:, ::-1], 1)), -1)
        tras = np.where(idx >= 0, (idx - P) if sinal > 0 else (H - (idx - P)), np.nan)
    # borda = contorno de trás da tampa, por linha (as linhas sem tampa herdam das vizinhas), raso o bastante pra o
    # próximo take vir colado nela sem buraco (no máximo 18% da tela de fundura), e todo fora da tela no corte
    v = ~np.isnan(tras)
    if not v.any():
        tras[:] = 0.0
        v[:] = True
    tras = np.interp(np.arange(len(tras)), np.nonzero(v)[0], tras[v]).astype(np.float32)
    tras = cv2.GaussianBlur(tras.reshape(-1, 1), (0, 0), 1.5).ravel()
    fundo = float(tras.max() - tras.min())
    k = min(1.0, tr.get('fundura', 1.0) * comp / max(fundo, 1.0))
    forma = tras.min() + (tras - tras.min()) * k
    tr['_forma'] = forma.astype(np.float32)
    tr['_curso'] = float(comp - forma.min() + 0.02 * comp)
    print(f"    cobre: tampa {nome} ({m.mean():.0%} do quadro), zoom {z:.2f}, sai pra {tr.get('dir', 'cima')}, "
          f"contorno {fundo / comp:.2f}->{(forma.max() - forma.min()) / comp:.2f} tela", flush=True)


def _cobre(tr, FA, FB, dt):
    """Antes do corte a câmera chega na tampa até ela cobrir o plano todo (só o zoom que precisar). Depois do corte é
    um EMPURRÃO (retorno da v5 do Rio): o take que sai vai embora pelo lado 'dir' e o próximo ENTRA JUNTO, colado no
    contorno de trás da tampa, na mesma velocidade, até ficar inteiro na tela. Lento, no ritmo do ref-01."""
    dz, dp = tr.get('dz', 0.8), tr.get('dp', 1.4)
    z, c = tr['_z'], tr['_c']
    if dt < 0:
        if z <= 1.001:
            return FA
        u = min(1.0, max(0.0, (dt + dz) / dz))
        return _tampa_quadro(FA, c, z, 0.5 - 0.5 * np.cos(np.pi * u), 0.0)
    H, W = FB.shape[:2]
    eixo, sinal = DIRS[tr.get('dir', 'cima')]
    big, P, curso, forma = tr['_big'], tr['_P'], tr['_curso'], tr['_forma']
    comp = W if eixo == 0 else H
    if eixo == 0:
        coord = np.arange(W, dtype=np.float32)[None, :] * sinal + (W if sinal < 0 else 0)
        borda = forma[:, None]
    else:
        coord = np.arange(H, dtype=np.float32)[:, None] * sinal + (H if sinal < 0 else 0)
        borda = forma[None, :]
    acum = np.zeros((H, W, 3), np.float32)
    amostras = (-0.33, 0.0, 0.33)
    for da in amostras:
        t = max(0.0, dt + da / 30.0)
        u = min(1.0, t / dp)
        D = u * curso  # velocidade constante = a da câmera dos planos
        tx, ty = ((sinal * D - P), 0.0) if eixo == 0 else (0.0, (sinal * D - P))
        A = cv2.warpAffine(big, np.float32([[1, 0, tx], [0, 1, ty]]), (W, H), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_CONSTANT)
        sb = min(0.0, float(forma.max()) + D - comp)  # colado na ponta da frente da borda; para quando está inteiro
        bx, by = ((sinal * sb, 0.0) if eixo == 0 else (0.0, sinal * sb))
        B = _desloca(FB, bx, by, 1.0, cv2.BORDER_CONSTANT)
        alfa = np.clip((coord - (borda + D)) / 5.0 + 0.5, 0, 1)
        alfa = alfa * cv2.warpAffine(tr['_vbig'], np.float32([[1, 0, tx], [0, 1, ty]]), (W, H),
                                     flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        a = alfa[..., None]
        acum += A.astype(np.float32) * a + B.astype(np.float32) * (1 - a)
    C = (acum / len(amostras)).astype(np.uint8)
    # a câmera faz a troca numa CURVA: desvia pro lado e volta, com um giro leve, chegando perto pra não mostrar borda
    u = min(1.0, max(0.0, dt / dp))
    sn = np.sin(np.pi * u)
    g = tr.get('giro', 0.0) * sn
    lat = tr.get('curva', 0.0) * sn * (H if eixo == 0 else W)
    if abs(g) > 0.05 or abs(lat) > 0.5:
        esc = 1.0 + 0.14 * sn
        M = cv2.getRotationMatrix2D((W / 2, H / 2), g, esc)
        if eixo == 0:
            M[1, 2] += lat
        else:
            M[0, 2] += lat
        C = cv2.warpAffine(C, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return C


def meia_trans(tr, fps):
    return max(2, int(round(tr.get('d', 0.3) * fps / 2)))


def lados_trans(tr, fps):
    """Quadros antes e depois do corte. O arrasto acontece todo ANTES (chega no corte)."""
    if tr.get('tipo') == 'segue':
        if tr.get('ease') == 'saida':
            return 1, max(2, int(round(tr.get('dp', 1.2) * fps)))
        h = max(2, int(round(tr.get('dp', 1.2) * fps / 2)))
        return h, h
    if tr.get('tipo') == 'viva':
        return max(2, int(round(tr.get('dz', 0.6) * fps))), max(2, int(round(tr.get('dp', 1.0) * fps)))
    if tr.get('tipo') == 'arrasto':
        return max(3, int(round(tr.get('d', 0.7) * fps))), 0
    if tr.get('tipo') == 'recorte':
        return max(2, int(round(tr.get('dz', 0.3) * fps))), max(2, int(round(tr.get('dp', 0.5) * fps)))
    if tr.get('tipo') == 'cobre':
        return max(2, int(round(tr.get('dz', 0.8) * fps))), max(2, int(round(tr.get('dp', 1.4) * fps)))
    if tr.get('tipo') == 'empurra':
        dz = tr.get('dz', 0.35) if tr.get('a') is not None else 0.0
        dp = tr.get('dp', 0.4)
        return max(2, int(round((dz + dp / 2) * fps))), max(2, int(round((dp / 2 + 0.25) * fps)))
    h = meia_trans(tr, fps)
    return h, h


# ---------------------------------------------------------------- principal

class Contexto:
    pass


class Montagem:
    """Monta qualquer quadro do plano (o render e o storyboard usam a mesma conta)."""

    def __init__(self, plano, esc=1.0):
        ctx = self.ctx = Contexto()
        ctx.W, ctx.H = int(plano.get('w', 1080) * esc) // 2 * 2, int(plano.get('h', 1920) * esc) // 2 * 2
        ctx.fps = plano.get('fps', 30)
        ctx.fontes = Fontes(RAIZ / plano['brutos'])
        ctx.filmadora = Filmadora(ctx.W, ctx.H)
        self.look = Look(plano.get('look', {}), ctx.W, ctx.H)
        self.efeitos = Efeitos(plano.get('efeitos', []), ctx.W, ctx.H)
        self.textos = [Texto(e, ctx.W / 1080) for e in plano.get('textos', [])]
        self.camadas = [Camada(e, ctx) for e in plano.get('camadas', [])]
        self.planos = sorted((Plano(p, ctx) for p in plano['planos']), key=lambda x: x.p['t'])
        self.indice = {id(p): i for i, p in enumerate(self.planos)}
        self.extras = {}
        self.atual = None
        self.preto = np.zeros((ctx.H, ctx.W, 3), np.uint8)

    def inicio(self, pl):
        return int(round(pl.p['t'] * self.ctx.fps))

    def extra(self, pl, lado, h):
        """Quadros de um plano FORA do tempo dele, pra transição: 'pre' = os h antes de começar (o bruto antes do 'ini'),
        'pos' = os h depois de acabar (o bruto continuando). Zoom/foco/giro ficam no valor da ponta."""
        chave = (id(pl), lado, h)
        if chave in self.extras:
            return self.extras[chave]
        fps, p = self.ctx.fps, pl.p
        q = {k: v for k, v in p.items() if k not in ('trans', 'entrada', 'saida', 'scratch', 'stutter', 'multiplicar',
                                                      'cartao', 'reverso')}
        ponta = 0 if lado == 'pre' else -1

        def fixo(v):
            return v[ponta] if isinstance(v, (list, tuple)) and v and not isinstance(v[0], (list, tuple)) else v
        for k in ('zoom', 'giro', 'vel', 'desfocar'):
            if k in q:
                q[k] = fixo(q[k])
        if 'camera' in q:  # câmera virtual: congela na janela da ponta
            cam = q.pop('camera')
            (dx, dy), _ = camera_janela(cam, 0.0 if lado == 'pre' else pl.n / fps, pl.n / fps, self.ctx.W, self.ctx.H)
            info = self.ctx.fontes.info(p['fonte'])
            sw0, sh0 = info['width'], info['height']
            esc0 = max(self.ctx.W / sw0, self.ctx.H / sh0) * cam.get('z', 1.3)
            q.update(zoom=cam.get('z', 1.3), foco=[0.5 + dx / esc0 / sw0, 0.5 + dy / esc0 / sh0])
        if 'caminho' in q:  # câmera seguindo a ação: congela no ponto da ponta
            from scipy.interpolate import PchipInterpolator
            k = np.array(q.pop('caminho'), np.float64)
            tt = 0.0 if lado == 'pre' else pl.n / fps
            x, y, z, g = PchipInterpolator(k[:, 0], k[:, 1:], axis=0)(min(max(tt, k[0, 0]), k[-1, 0]))
            q.update(foco=[float(x), float(y)], zoom=float(z), giro=float(g))
        if isinstance(q.get('foco', [0.5])[0], (list, tuple)):
            q['foco'] = q['foco'][ponta]
        vel = q.get('vel', 1.0)
        if pl.tipo == 'video':
            if lado == 'pre':
                q['ini'] = max(0.0, p.get('ini', 0) - h * vel / fps)
            else:
                pos = posicoes(pl.n, p.get('vel', 1.0), None, p.get('curva_vel', 'suave'))
                q['ini'] = p.get('ini', 0) + (pos[-1] + 1) / fps
            dur_fonte = self.ctx.fontes.info(p['fonte'])['duration_s']
            q['ini'] = min(q['ini'], max(0.0, dur_fonte - (h * abs(vel) + 3) / fps))  # bruto acabou: segura o fim
        q['d'] = h / fps
        q['t'] = 0
        ex = Plano(q, self.ctx)
        ex.n = h
        try:
            ex.preparar()
            fr = []
            for j in range(h):
                F = ex.quadro(j)
                if q.get('pb'):
                    F = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
                fr.append(F)
        except Exception:
            fr = None
        ex.liberar()
        if len(self.extras) > 6:
            self.extras.pop(next(iter(self.extras)))
        self.extras[chave] = fr
        return fr

    def com_transicao(self, n, pl, F):
        i = self.indice[id(pl)]
        fps = self.ctx.fps
        tr = pl.p.get('trans')
        if tr and i > 0 and tr.get('tipo') == 'viva':
            antes, depois = lados_trans(tr, fps)
            k = n - self.inicio(pl)
            if 0 <= k < depois:
                if '_vv' not in tr:
                    self._prep_viva(tr, self.planos[i - 1], pl)
                return self._viva(tr, k, F)
        if i + 1 < len(self.planos) and (self.planos[i + 1].p.get('trans') or {}).get('tipo') == 'viva':
            trb = self.planos[i + 1].p['trans']
            antes, depois = lados_trans(trb, fps)
            k = self.inicio(self.planos[i + 1]) - n
            if 1 <= k <= antes:
                if '_vv' not in trb:
                    self._prep_viva(trb, pl, self.planos[i + 1])
                return self._viva(trb, -k, None)
        if tr and i > 0 and tr.get('tipo') == 'curva':
            h = max(2, int(round(tr.get('dp', 1.2) * fps / 2)))
            k = n - self.inicio(pl)
            if 0 <= k < h:
                if '_st' not in tr:
                    self._prep_curva(tr, self.planos[i - 1], pl)
                return self._curva(tr, k)
        if i + 1 < len(self.planos) and (self.planos[i + 1].p.get('trans') or {}).get('tipo') == 'curva':
            trb = self.planos[i + 1].p['trans']
            h = max(2, int(round(trb.get('dp', 1.2) * fps / 2)))
            k = self.inicio(self.planos[i + 1]) - n
            if 1 <= k <= h:
                if '_st' not in trb:
                    self._prep_curva(trb, pl, self.planos[i + 1])
                return self._curva(trb, -k)
        if tr and i > 0:  # metade de entrada: B já é o plano, A continua saindo
            antes, depois = lados_trans(tr, fps)
            k = n - self.inicio(pl)
            if 0 <= k < depois and tr.get('tipo') in ('recorte', 'cobre'):
                if '_z' not in tr:  # render começando no meio da troca
                    fa = self.extra(self.planos[i - 1], 'pos', 2)
                    if not fa:
                        return F
                    (_prep_cobre if tr['tipo'] == 'cobre' else _prep_recorte)(tr, fa[0])
                return (_cobre if tr['tipo'] == 'cobre' else _recorte)(tr, None, F, k / fps)
            if 0 <= k < depois:
                fa = self.extra(self.planos[i - 1], 'pos', depois)
                if fa:
                    self._regioes(tr, fa[0], None)
                    if tr.get('tipo') == 'empurra':
                        return _empurra(tr, fa[k], F, k / fps)
                    if tr.get('tipo') == 'segue':
                        return segue(tr, fa[k], F, k / fps)
                    return transicao(tr, fa[k], F, 0.5 + (k + 0.5) / (2 * depois), depois)
        if i + 1 < len(self.planos):
            B = self.planos[i + 1]
            tr = B.p.get('trans')
            if tr:
                antes, depois = lados_trans(tr, fps)
                k = self.inicio(B) - n  # quadros até o corte
                if 1 <= k <= antes and tr.get('tipo') in ('recorte', 'cobre'):
                    if '_z' not in tr:
                        fa = self.extra(pl, 'pos', 2)
                        if not fa:
                            return F
                        (_prep_cobre if tr['tipo'] == 'cobre' else _prep_recorte)(tr, fa[0])
                    return (_cobre if tr['tipo'] == 'cobre' else _recorte)(tr, F, None, -k / fps)
                if 1 <= k <= antes:
                    fb = self.extra(B, 'pre', antes)
                    if fb:
                        fa = self.extra(pl, 'pos', max(2, depois)) if tr.get('tipo') in ('tampa', 'empurra') else None
                        self._regioes(tr, fa[0] if fa else None, fb[-1])
                        tr['_h'] = antes
                        FB = fb[-1] if tr.get('tipo') == 'arrasto' else fb[antes - k]
                        if tr.get('tipo') == 'empurra':
                            return _empurra(tr, F, FB, -k / fps)
                        if tr.get('tipo') == 'segue':
                            return segue(tr, F, FB, -k / fps)
                        return transicao(tr, F, FB, 0.5 - (k - 0.5) / (2 * antes), antes)
        return F


    def _prep_viva(self, tr, A, B):
        """Troca 'viva' (v11 do Rio): o take de cima continua RODANDO (nada de foto). Antes do corte a câmera chega na
        tampa (zoom com ease de entrada, acelerando); no corte a tampa, recortada pelo contorno a cada quadro, é
        empurrada pra fora já andando e freia (ease de saída), e o take de baixo vem colado atrás, assentando."""
        ctx, fps = self.ctx, self.ctx.fps
        W, H = ctx.W, ctx.H
        antes, depois = lados_trans(tr, fps)
        q = {k: v for k, v in A.p.items() if k not in ('trans', 'entrada', 'saida', 'scratch', 'stutter',
                                                      'multiplicar', 'cartao', 'reverso', 'camera', 'caminho')}
        vel = q.get('vel', 1.0)
        v = vel[-1] if isinstance(vel, (list, tuple)) else vel
        pos = posicoes(A.n, A.p.get('vel', 1.0), None, A.p.get('curva_vel', 'suave'))
        ini = A.p.get('ini', 0) + pos[max(0, A.n - antes)] / fps
        durf = ctx.fontes.info(A.p['fonte'])['duration_s']
        ini = min(ini, max(0.0, durf - ((antes + depois) * v + 3) / fps))
        q.update(ini=ini, vel=v, t=0, d=(antes + depois) / fps)
        ex = Plano(q, ctx)
        ex.n = antes + depois
        ex.preparar()
        sh, sw = ex.qs.shape[1:3]
        cam = A.p.get('camera') or {}
        z0 = cam.get('z', 1.3)
        esc = max(W / sw, H / sh) * z0

        def janela(jj):  # transformação bruto -> tela da câmera de A no quadro jj do clone
            t = (A.n - antes + jj) / fps
            if A.p.get('camera'):
                (dx, dy), _ = camera_janela(cam, min(t, A.n / fps), A.n / fps, W, H)
            else:
                dx = dy = 0.0
            cx = min(max(sw * esc / 2 + dx, W / 2), sw * esc - W / 2)
            cy = min(max(sh * esc / 2 + dy, H / 2), sh * esc - H / 2)
            return np.float32([[esc, 0, W / 2 - cx], [0, esc, H / 2 - cy]])
        Mc = janela(antes)
        q0 = pegar(ex.qs, ex.pos[min(antes, ex.n - 1)])
        jan = cv2.warpAffine(q0, Mc, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        escolha = None
        for nome, modelo in (('gente', 'u2net_human_seg'), ('objeto', 'isnet-general-use')):
            if tr.get('modo', 'auto') not in ('auto', nome):
                continue
            m = _mascara(jan, modelo)
            if m.mean() < 0.05:
                continue
            r = _janela_cobre(m, H, W, tr.get('zmax', 2.0), aceita_parcial=True)
            if r and r[2] >= 0.85:
                escolha = (nome, modelo, r)
                break
        if escolha is None:
            c0 = _regiao_tampa(jan, tr.get('escuro', True))
            m = _mascara_cor(jan, c0[:2])
            r = _janela_cobre(m, H, W, tr.get('zmax', 2.0), aceita_parcial=True) or (min(2.0, c0[2]), c0[:2], 0.0)
            escolha = ('cor', None, r)
        nome, modelo, (z, c, cob) = escolha
        # zoom final (como _tampa_quadro em u=1): janela 1/z dentro do quadro
        fr = 1 / z
        cx = min(max(c[0] * W, W * fr / 2), W - W * fr / 2)
        cy = min(max(c[1] * H, H * fr / 2), H - H * fr / 2)
        Z = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])
        eixo, sinal = DIRS[tr.get('dir', 'cima')]
        comp = W if eixo == 0 else H
        P = comp
        Wc, Hc = (W + 2 * P, H) if eixo == 0 else (W, H + 2 * P)
        off = np.float32([P, 0]) if eixo == 0 else np.float32([0, P])
        tr['_vv'] = dict(ex=ex, janela=janela, Z=Z, z=z, c=(cx / W, cy / H), modelo=modelo, nome=nome, P=P, Wc=Wc,
                         Hc=Hc, off=off, eixo=eixo, sinal=sinal, comp=comp, antes=antes, depois=depois,
                         sw=sw, sh=sh, mprev=None, curso=None)
        print(f"    viva: tampa {nome} (cobre {cob:.0%} com zoom {z:.2f}), sai pra {tr.get('dir', 'cima')}", flush=True)

    def _viva(self, tr, k_rel, FB):
        st = tr['_vv']
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        ex, antes, depois = st['ex'], st['antes'], st['depois']
        jj = min(ex.n - 1, max(0, k_rel + antes))
        qA = pegar(ex.qs, ex.pos[jj])
        Mw = st['janela'](jj)
        if k_rel < 0:  # a câmera chegando na tampa, acelerando (vídeo rolando)
            u = (k_rel + antes + 0.5) / antes
            jan = cv2.warpAffine(qA, Mw, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            return _tampa_quadro(jan, st['c'], st['z'], u * u, 0.0)
        # bruto -> tela com zoom -> tela grande (com sobra no eixo do movimento)
        M3 = np.vstack([Mw, [0, 0, 1]])
        Z3 = np.vstack([st['Z'], [0, 0, 1]])
        Mc = (Z3 @ M3)[:2].astype(np.float32)
        Mc[:, 2] += st['off']
        big = cv2.warpAffine(qA, Mc, (st['Wc'], st['Hc']), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        valido = cv2.warpAffine(np.ones(qA.shape[:2], np.float32), Mc, (st['Wc'], st['Hc']),
                                flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        # a tampa recortada NESTE quadro (o vídeo segue andando)
        if st['modelo']:
            ms = _mascara(qA, st['modelo'])
        else:
            inv = cv2.invertAffineTransform(Mc)
            cc = inv @ np.array([st['Wc'] / 2, st['Hc'] / 2, 1.0])
            ms = _mascara_cor(qA, (cc[0] / qA.shape[1], cc[1] / qA.shape[0]))
        mb = (ms > 0.5).astype(np.uint8) * 255
        mb = cv2.morphologyEx(mb, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
        ms = np.maximum(ms, mb.astype(np.float32) / 255)
        if st['mprev'] is not None and st['mprev'].shape == ms.shape:
            ms = 0.5 * ms + 0.5 * st['mprev']
        st['mprev'] = ms
        mbig = cv2.warpAffine(ms, Mc, (st['Wc'], st['Hc']), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT) * valido
        eixo, sinal, P, comp = st['eixo'], st['sinal'], st['P'], st['comp']
        pm = mbig > 0.5
        if eixo == 0:
            lin = pm
            Lc = st['Wc']
        else:
            lin = pm.T
            Lc = st['Hc']
        tem = lin.any(1)
        idx = np.argmax(lin, 1) if sinal > 0 else Lc - 1 - np.argmax(lin[:, ::-1], 1)
        tras = np.where(tem, (idx - P) if sinal > 0 else (comp - (idx - P)), np.nan).astype(np.float32)
        vv = ~np.isnan(tras)
        if vv.sum() < 2:
            tras = np.zeros(len(tras), np.float32)
        else:
            tras = np.interp(np.arange(len(tras)), np.nonzero(vv)[0], tras[vv]).astype(np.float32)
        tras = cv2.GaussianBlur(tras.reshape(-1, 1), (0, 0), 1.5).ravel()
        if st['curso'] is None:
            st['curso'] = float(comp - tras.min() + 0.03 * comp)
        curso = st['curso']
        u = (k_rel + 0.5) / depois
        D = (1 - (1 - min(1.0, u)) ** 1.8) * curso  # sai já andando e freia
        tx, ty = ((sinal * D - P), 0.0) if eixo == 0 else (0.0, (sinal * D - P))
        Msh = np.float32([[1, 0, tx], [0, 1, ty]])
        Ad = cv2.warpAffine(big, Msh, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        val = cv2.warpAffine(valido, Msh, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        if eixo == 0:
            coord = np.arange(W, dtype=np.float32)[None, :] * sinal + (W if sinal < 0 else 0)
            borda = tras[:, None]
        else:
            coord = np.arange(H, dtype=np.float32)[:, None] * sinal + (H if sinal < 0 else 0)
            borda = tras[None, :]
        sb = min(0.0, float(tras.max()) + D - comp)
        bx, by = ((sinal * sb, 0.0) if eixo == 0 else (0.0, sinal * sb))
        Bd = _desloca(FB, bx, by, 1.0, cv2.BORDER_REPLICATE)
        alfa = (np.clip((coord - (borda + D)) / 5.0 + 0.5, 0, 1) * val)[..., None]
        C = (Ad.astype(np.float32) * alfa + Bd.astype(np.float32) * (1 - alfa)).astype(np.uint8)
        # borrão de movimento pela velocidade do empurrão neste quadro
        vel = 1.8 * (1 - min(1.0, u)) ** 0.8 * curso / (depois / ctx.fps) / ctx.fps
        L = int(vel * 0.5)
        if L > 2:
            C = cv2.blur(C, (L, 1) if eixo == 0 else (1, L))
        g = tr.get('giro', 0.0) * np.sin(np.pi * min(1.0, u)) * (1 - min(1.0, u))
        if abs(g) > 0.05:
            M = cv2.getRotationMatrix2D((W / 2, H / 2), g, 1.0 + abs(g) * 0.035)
            C = cv2.warpAffine(C, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if k_rel == depois - 1:
            st['ex'].liberar()
        return C

    def _prep_curva(self, tr, A, B):
        """Prepara a troca 'curva' entre A e B: os brutos dos dois em volta do corte (com a folga do zoom da câmera,
        pra borda e a curva nunca precisarem de espelho) e o contorno da tampa de A, que vira a borda."""
        ctx, fps = self.ctx, self.ctx.fps
        h = max(2, int(round(tr.get('dp', 1.2) * fps / 2)))

        def clone(pl, lado):
            q = {k: v for k, v in pl.p.items() if k not in ('trans', 'entrada', 'saida', 'scratch', 'stutter',
                                                           'multiplicar', 'cartao', 'reverso', 'camera', 'caminho')}
            vel = q.get('vel', 1.0)
            v = vel[-1 if lado == 'pos' else 0] if isinstance(vel, (list, tuple)) else vel
            if lado == 'pos':
                pos = posicoes(pl.n, pl.p.get('vel', 1.0), None, pl.p.get('curva_vel', 'suave'))
                ini = pl.p.get('ini', 0) + pos[max(0, pl.n - h)] / fps
            else:
                ini = max(0.0, pl.p.get('ini', 0) - h * v / fps)
            durf = ctx.fontes.info(pl.p['fonte'])['duration_s']
            ini = min(ini, max(0.0, durf - (2 * h * v + 3) / fps))
            q.update(ini=ini, vel=v, t=0, d=2 * h / fps)
            ex = Plano(q, ctx)
            ex.n = 2 * h
            ex.preparar()
            sh, sw = ex.qs.shape[1:3]
            if pl.p.get('camera'):
                cam = pl.p['camera']
                z = cam.get('z', 1.3)
                (dx, dy), _ = camera_janela(cam, pl.n / fps if lado == 'pos' else 0.0, pl.n / fps, ctx.W, ctx.H)
                esc = max(ctx.W / sw, ctx.H / sh) * z
                Wb, Hb = sw * esc, sh * esc
                cx, cy = Wb / 2 + dx, Hb / 2 + dy
            else:  # plano com 'caminho' (o salto): a janela da ponta, sem giro nela
                from scipy.interpolate import PchipInterpolator
                kk = np.array(pl.p['caminho'], np.float64)
                tt = 0.0 if lado == 'pre' else pl.n / fps
                x, y, z, g = PchipInterpolator(kk[:, 0], kk[:, 1:], axis=0)(min(max(tt, kk[0, 0]), kk[-1, 0]))
                esc = max(ctx.W / sw, ctx.H / sh) * float(z)
                Wb, Hb = sw * esc, sh * esc
                cx, cy = x * Wb, y * Hb
            cx = min(max(cx, ctx.W / 2), Wb - ctx.W / 2)
            cy = min(max(cy, ctx.H / 2), Hb - ctx.H / 2)
            return ex, esc, np.array([cx, cy])
        exA, escA, cA = clone(A, 'pos')
        exB, escB, cB = clone(B, 'pre')
        u = np.array(SENTIDO[tr.get('dir', 'cima')])
        nrm = np.array([-u[1], u[0]])
        W, H = ctx.W, ctx.H
        comp_u = W if u[0] else H
        comp_n = H if u[0] else W
        offB = cA - u * comp_u - cB  # onde o bruto de B fica no "mundo" (colado atrás de A, do lado de onde vem)
        # contorno da tampa de A no quadro do corte (janela de A): vira a borda, raso (cabe na folga do zoom)
        qA = pegar(exA.qs, exA.pos[h])
        MA = np.float32([[escA, 0, W / 2 - cA[0]], [0, escA, H / 2 - cA[1]]])
        janA = cv2.warpAffine(qA, MA, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        m = None
        for modelo in ('u2net_human_seg', 'isnet-general-use'):
            mm = _mascara(janA, modelo)
            if mm.mean() > 0.08:
                m = mm
                break
        if m is None:
            m = _mascara_cor(janA, _regiao_tampa(janA, tr.get('escuro', True))[:2])
        # coordenada de cada linha (ao longo da normal) e o ponto "de trás" (lado de onde B vem: -u)
        ys, xs = np.nonzero(cv2.resize(m, (W // 4, H // 4)) > 0.5)
        P = np.stack([xs * 4.0, ys * 4.0], 1)
        lin = (P - np.array([W / 2, H / 2])) @ nrm + comp_n / 2
        prof = (P - np.array([W / 2, H / 2])) @ u  # ao longo do movimento (A anda pra +u)
        bins = np.arange(0, comp_n + 16, 16)
        tras = np.full(len(bins), np.nan)
        idx = np.clip((lin / 16).astype(int), 0, len(bins) - 1)
        for i in np.unique(idx):
            tras[i] = prof[idx == i].min()
        v = ~np.isnan(tras)
        if v.sum() < 2:
            tras = np.zeros(len(bins))
        else:
            tras = np.interp(np.arange(len(bins)), np.nonzero(v)[0], tras[v])
        tras = cv2.GaussianBlur(tras.astype(np.float32).reshape(-1, 1), (0, 0), 2).ravel()
        folga = min((escA * (exA.qs.shape[2 if u[0] else 1]) - comp_u) / 2,
                    (escB * (exB.qs.shape[2 if u[0] else 1]) - comp_u) / 2)
        fundo = max(1.0, float(tras.max() - tras.min()))
        prof_max = max(0.0, min(tr.get('fundura', 0.14) * comp_u, folga * 0.9))
        forma = -(tras.max() - tras) / fundo * prof_max  # onde a tampa vai mais pra trás, a borda entra mais em B
        forma = forma - forma.max()
        tr['_st'] = dict(h=h, exA=exA, exB=exB, escA=escA, escB=escB, cA=cA, offB=offB, u=u, nrm=nrm,
                         comp_u=comp_u, comp_n=comp_n, bins=bins.astype(np.float32), forma=forma.astype(np.float32))
        print(f"    curva: borda pelo contorno da tampa ({m.mean():.0%} do quadro), fundura {prof_max / comp_u:.2f} tela",
              flush=True)

    def _curva(self, tr, k_rel):
        """Troca em CURVA com o RECORTE DA TAMPA (v9 do Rio): a câmera segue na mesma velocidade da câmera dos planos,
        só que fazendo um arco (desvia pro lado e volta) com um leve giro; o take que sai e o próximo andam colados e
        a borda entre eles tem o contorno da tampa de A (não uma barra reta). Tudo com o bruto de verdade (folga do
        zoom): nada espelhado."""
        st = tr['_st']
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        h = st['h']
        j = min(2 * h - 1, max(0, k_rel + h))
        qA = pegar(st['exA'].qs, st['exA'].pos[j])
        qB = pegar(st['exB'].qs, st['exB'].pos[j])
        u, nrm, comp_u, comp_n = st['u'], st['nrm'], st['comp_u'], st['comp_n']
        sc = np.array([W / 2, H / 2])
        if not hasattr(self, '_grade'):
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            self._grade = (xx - W / 2, yy - H / 2)
        gx, gy = self._grade
        curva = tr.get('curva', 0.08) * comp_n
        giro = tr.get('giro', 4.0)
        acum = np.zeros((H, W, 3), np.float32)
        amostras = (-0.33, 0.0, 0.33)
        for da in amostras:
            sfr = min(1.0, max(0.0, (k_rel + h + 0.5 + da) / (2 * h)))
            c = st['cA'] - u * comp_u * sfr + nrm * curva * np.sin(np.pi * sfr)
            th = np.deg2rad(giro * np.sin(np.pi * sfr))
            co, si = np.cos(th), np.sin(th)
            # tela -> mundo: w = c + R (x - sc)
            Rm = np.array([[co, -si], [si, co]])
            base = c - Rm @ sc
            MAi = np.float32([[co / st['escA'], -si / st['escA'], base[0] / st['escA']],
                              [si / st['escA'], co / st['escA'], base[1] / st['escA']]])
            bB = base - st['offB']
            MBi = np.float32([[co / st['escB'], -si / st['escB'], bB[0] / st['escB']],
                              [si / st['escB'], co / st['escB'], bB[1] / st['escB']]])
            A = cv2.warpAffine(qA, MAi, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_REPLICATE)
            Bq = cv2.warpAffine(qB, MBi, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                borderMode=cv2.BORDER_REPLICATE)
            wx = c[0] + co * gx - si * gy
            wy = c[1] + si * gx + co * gy
            rel_x, rel_y = wx - st['cA'][0], wy - st['cA'][1]
            pu = rel_x * u[0] + rel_y * u[1]  # ao longo do movimento, a partir do centro da janela de A
            pn = rel_x * nrm[0] + rel_y * nrm[1] + comp_n / 2
            borda = -comp_u / 2 + np.interp(pn, st['bins'], st['forma'])
            alfa = np.clip((pu - borda) / 3.0 + 0.5, 0, 1)[..., None]  # 1 = A (na frente da borda)
            acum += A.astype(np.float32) * alfa + Bq.astype(np.float32) * (1 - alfa)
        return (acum / len(amostras)).astype(np.uint8)

    @staticmethod
    def _regioes(tr, fa_fim, fb_ini):
        """Tampa 'auto': a região é achada no quadro do CORTE (o último de A e o primeiro de B), não no começo da troca."""
        if tr.get('tipo') not in ('tampa', 'empurra'):
            return
        if tr.get('tipo') == 'empurra':
            if tr.get('a') is None:
                return
            if '_a' not in tr:
                tr['_a'] = tr['a'] if isinstance(tr['a'], (list, tuple)) else (
                    _regiao_tampa(fa_fim, tr.get('escuro', True)) if fa_fim is not None else (0.5, 0.5, 1.0))
                tr['_a'] = (tr['_a'][0], tr['_a'][1], min(tr['_a'][2], tr.get('zmax', 2.4)))
            return
        if '_a' not in tr and fa_fim is not None and not isinstance(tr.get('a'), (list, tuple)):
            tr['_a'] = _regiao_tampa(fa_fim, tr.get('escuro', True))
        if '_b' not in tr and fb_ini is not None and not isinstance(tr.get('b'), (list, tuple)):
            tr['_b'] = _regiao_tampa(fb_ini, tr.get('escuro', True))

    def plano_em(self, n):
        fps = self.ctx.fps
        return next((p for p in self.planos if int(round(p.p['t'] * fps)) <= n < int(round(p.p['t'] * fps)) + p.n), None)

    def quadro(self, n):
        ctx, t = self.ctx, n / self.ctx.fps
        pl = self.plano_em(n)
        if pl is not self.atual:
            if self.atual:
                self.atual.liberar()
            self.atual = pl
            if pl:
                pl.preparar()
        if pl:
            F = pl.quadro(n - int(round(pl.p['t'] * ctx.fps)))
            if pl.p.get('pb'):
                F = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            F = self.com_transicao(n, pl, F)
        else:
            F = self.preto.copy()
        F = self.efeitos.pb(F, t)
        F = self.look.cor(F)
        F = self.efeitos.cor(F, t)
        F = self.efeitos.luz(F, t)
        for cm in self.camadas:  # motion por cima da imagem; grão, vinheta e pulso pegam nele também
            F = cm.aplicar(F, n)
        for tx in self.textos:
            F = tx.aplicar(F, t, ctx.fps)
        F = self.look.acabamento(F)
        return self.efeitos.finais(F, t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plano')
    ap.add_argument('--previa', action='store_true')
    ap.add_argument('--de', type=float, default=0.0)
    ap.add_argument('--ate', type=float)
    a = ap.parse_args()
    plano = json.loads(Path(a.plano).read_text(encoding='utf-8'))
    pasta = RAIZ / plano['brutos']
    previa = a.previa or a.de > 0 or a.ate is not None
    m = Montagem(plano, 0.5 if previa else 1.0)
    fps = m.ctx.fps
    dur_total = plano['dur']
    de, ate = a.de, min(a.ate or dur_total, dur_total)
    dur = ate - de

    saida = RAIZ / plano['saida']
    if previa:
        saida = saida.with_name(saida.stem + ('-previa' if not a.de and a.ate is None else f'-trecho-{de:g}-{ate:g}') + '.mp4')
    saida.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        musica, resto = mixar(plano, pasta, dur, de)
        sf.write(tmp / 'mix.wav', musica + resto, SR, subtype='FLOAT')
        sf.write(tmp / 'sem_musica.wav', resto, SR, subtype='FLOAT')
        alvo = plano.get('audio', {}).get('lufs', -14)
        med = normalizar(tmp / 'mix.wav', tmp / 'mix_n.wav', alvo)
        ganho = alvo - float(med['input_i'])
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp / 'sem_musica.wav'), '-af',
                        f'volume={ganho:.2f}dB,alimiter=limit=0.89:level=false', '-ar', str(SR), str(tmp / 'sem_n.wav')], check=True)

        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{m.ctx.W}x{m.ctx.H}',
                                '-r', str(fps), '-i', '-', '-i', str(tmp / 'mix_n.wav'), '-map', '0:v', '-map', '1:a',
                                '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                                '-c:v', 'libx264', '-preset', 'veryfast' if previa else 'slow', '-crf', '23' if previa else '18',
                                # teto de bitrate: o grão de filme sem teto vira ~70 Mbps (486 MB em 53 s)
                                '-maxrate', '16M', '-bufsize', '32M', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                                '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', '-shortest', str(saida)],
                               stdin=subprocess.PIPE)
        n0, n1 = int(round(de * fps)), int(round(ate * fps))
        inicio = time.time()
        for n in range(n0, n1):
            enc.stdin.write(np.ascontiguousarray(m.quadro(n)).tobytes())
            if (n - n0) % (fps * 5) == 0:
                print(f'  {n / fps:5.1f}s / {ate:.1f}s  ({time.time() - inicio:.0f}s)', flush=True)
        enc.stdin.close()
        enc.wait()
        if enc.returncode:
            raise SystemExit('ffmpeg falhou no encode')
        if not previa:
            sem = saida.with_name(saida.stem + '-sem-musica.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(saida), '-i', str(tmp / 'sem_n.wav'), '-map', '0:v',
                            '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart',
                            '-shortest', str(sem)], check=True)
    print(f'[ok] {saida}  ({time.time() - inicio:.0f}s, {med["input_i"]} LUFS antes -> {alvo})')


if __name__ == '__main__':
    main()
