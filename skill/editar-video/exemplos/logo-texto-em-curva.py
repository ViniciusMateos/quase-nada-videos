# Boca do palhaço como no ORIGINAL (30/11): o sorriso é o próprio "BRIME", letras amarelas grossas que enchem a boca
# como dentes, seguindo a curva, com o preto só nas frestas entre as letras. As pontas finas do sorriso continuam amarelas.
# A boca.py (29/11) fazia o contrário (boca amarela e letrinhas pretas soltas) e foi reprovada.
# Como: linha do meio = esqueleto da boca (suavizado e esticado até as pontas); a espessura pra cima e pra baixo é medida
# na normal; cada pixel da boca vira (ao longo, altura) e puxa o pixel do texto reto. Letra em pé na normal da curva.
# Saída: mascara-4x.png (255 = preto do palhaço), mesma entrada do vetor2.py.
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from skimage.morphology import skeletonize

F = '../../../04-assets/fontes/ArchivoBlack-Regular.ttf'
ARGS = dict(a.split('=') for a in sys.argv[1:])
FOLGA = float(ARGS.get('folga', 0.055))      # fresta preta entre letras (fração da altura da letra)
PONTA = float(ARGS.get('ponta', 0.47))       # as letras começam onde a boca tem essa fração da altura máxima
MARG = float(ARGS.get('marg', -0.04))        # respiro em cima/embaixo (negativo = passa um pouco da boca do jpeg)
ENG = float(ARGS.get('eng', 0.025))           # engrossa o traço (fração da altura): no original a letra enche a boca
SIG = float(ARGS.get('sig', 30))             # suavização da linha do meio e da espessura (px, na escala 4x)

im = cv2.imread('canal-1.jpg'); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
S = 4
big = cv2.GaussianBlur(cv2.resize(g, None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC), (0, 0), 3.0)
m = (big < 125).astype(np.uint8) * 255
cs, h = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); h = h[0]
boca = None
for i, c in enumerate(cs):
    x, y, w, hh = cv2.boundingRect(c)
    if h[i][3] != -1 and cv2.contourArea(c) > 20000 and y > 1500: boca = c
orig = np.zeros_like(m); cv2.drawContours(orig, [boca], -1, 255, -1)
mb = cv2.morphologyEx(orig, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45)))
mb = (cv2.GaussianBlur(mb, (0, 0), 10) > 127).astype(np.uint8) * 255     # borda lisa (sem o serrilhado do jpeg)
m[(mb > 0) | (cv2.dilate(orig, np.ones((7, 7), np.uint8)) > 0)] = 255   # boca toda preta; letras e pontas voltam pro amarelo

# esqueleto -> caminho mais longo entre duas pontas
sk = skeletonize(mb > 0)
ys, xs = np.nonzero(sk)
ind = -np.ones(sk.shape, np.int64); ind[ys, xs] = np.arange(len(ys))
lin, col, pes = [], [], []
for dy in (-1, 0, 1):
    for dx in (-1, 0, 1):
        if dy == 0 and dx == 0: continue
        y2, x2 = ys + dy, xs + dx
        okk = (y2 >= 0) & (x2 >= 0) & (y2 < sk.shape[0]) & (x2 < sk.shape[1])
        j = np.full(len(ys), -1); j[okk] = ind[y2[okk], x2[okk]]
        v = j >= 0
        lin += list(np.nonzero(v)[0]); col += list(j[v]); pes += [np.hypot(dx, dy)] * int(v.sum())
G = csr_matrix((pes, (lin, col)), shape=(len(ys), len(ys)))
d0 = dijkstra(G, indices=0); a = int(np.argmax(np.where(np.isfinite(d0), d0, -1)))
da, pred = dijkstra(G, indices=a, return_predecessors=True); b = int(np.argmax(np.where(np.isfinite(da), da, -1)))
cam = [b]
while cam[-1] != a: cam.append(pred[cam[-1]])
P = np.stack([xs[cam], ys[cam]], 1).astype(np.float64)
if P[0, 0] > P[-1, 0]: P = P[::-1]                 # da ponta esquerda pra direita


def reamostra(p, passo=1.0):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    u = np.arange(0, s[-1], passo)
    return np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)


P = reamostra(P)
P = np.stack([gaussian_filter1d(P[:, 0], SIG, mode='nearest'), gaussian_filter1d(P[:, 1], SIG, mode='nearest')], 1)
# estica as duas pontas na direção da tangente até sair da boca
for lado in (0, 1):
    Q = P if lado == 1 else P[::-1]
    t = Q[-1] - Q[-15]; t /= np.linalg.norm(t)
    ext = []
    p = Q[-1].copy()
    while True:
        p = p + t
        xi, yi = int(round(p[0])), int(round(p[1]))
        if mb[yi, xi] == 0: break
        ext.append(p.copy())
    if ext:
        Q = np.vstack([Q, ext])
    P = Q if lado == 1 else Q[::-1]
P = reamostra(P)
tg = np.gradient(P, axis=0); tg = tg / np.linalg.norm(tg, axis=1, keepdims=True)
nrm = np.stack([tg[:, 1], -tg[:, 0]], 1)
if nrm[len(nrm) // 2, 1] > 0: nrm = -nrm         # normal pra dentro do sorriso (pro nariz), orientação única
arco = np.arange(len(P), dtype=np.float64)


def extensao(sinal):
    out = np.zeros(len(P))
    for i in range(len(P)):
        d = 0.0
        while True:
            q = P[i] + sinal * (d + 1) * nrm[i]
            xi, yi = int(round(q[0])), int(round(q[1]))
            if not (0 <= yi < mb.shape[0] and 0 <= xi < mb.shape[1]) or mb[yi, xi] == 0: break
            d += 1
        out[i] = d
    return out


cima, baixo = extensao(+1), extensao(-1)
cima, baixo = gaussian_filter1d(cima, 2 * SIG, mode="nearest"), gaussian_filter1d(baixo, 2 * SIG, mode="nearest")
alt = cima + baixo
grossa = np.where(alt >= PONTA * alt.max())[0]
ia, ib = grossa[0], grossa[-1]
Lnorm = np.cumsum(1.0 / np.maximum(alt, 1))         # comprimento em "alturas": a letra mantém a proporção
Ltot = Lnorm[ib] - Lnorm[ia]

# texto BRIME reto
TAM = 800
f = ImageFont.truetype(F, TAM)
caps = []
for L in 'BRIME':
    bb = f.getbbox(L); t = Image.new('L', (bb[2] - bb[0], bb[3] - bb[1]), 0)
    ImageDraw.Draw(t).text((-bb[0], -bb[1]), L, font=f, fill=255)
    e = int(ENG * TAM * 0.73)
    a_ = np.pad(np.array(t), e)
    if e > 0: a_ = cv2.dilate(a_, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * e + 1, 2 * e + 1)))
    caps.append(a_)
Ht = max(c.shape[0] for c in caps)
gap = int(FOLGA * Ht)
Wt = sum(c.shape[1] for c in caps) + gap * (len(caps) - 1)
T = np.zeros((Ht, Wt), np.uint8); x = 0
for c in caps:
    T[Ht - c.shape[0]:, x:x + c.shape[1]] = c; x += c.shape[1] + gap
print(f'condensação {Ltot / (Wt / Ht):.2f} (1 = proporção da fonte)  linha do meio {len(P)} px')

# mapa inverso
perto = cv2.dilate(mb, np.ones((31, 31), np.uint8))
yy, xx = np.nonzero(perto)
_, idx = cKDTree(P).query(np.stack([xx, yy], 1))
rel = np.stack([xx, yy], 1) - P[idx]
d = (rel * nrm[idx]).sum(1)
lat = (rel * tg[idx]).sum(1)
Lp = Lnorm[idx] + lat / np.maximum(alt[idx], 1)
Vp = (cima[idx] - d) / np.maximum(alt[idx], 1)
tx = np.full(m.shape, -1, np.float32); ty = np.full(m.shape, -1, np.float32)
tx[yy, xx] = (Lp - Lnorm[ia]) / Ltot * Wt
ty[yy, xx] = (Vp - MARG) / (1 - 2 * MARG) * Ht
letra = cv2.remap(T, tx, ty, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
vmap = np.full(m.shape, -9.0, np.float32); vmap[yy, xx] = Vp
letra[(vmap < 0) | (vmap > 1)] = 0              # o contorno (liso) da boca é o contorno das letras, como no original
m[letra > 127] = 0
gL = gap / Wt * Ltot
ponta = (mb[yy, xx] > 0) & (Vp >= 0) & (Vp <= 1) & ((Lp < Lnorm[ia] - 1.3 * gL) | (Lp > Lnorm[ib] + 1.3 * gL))
m[yy[ponta], xx[ponta]] = 0
cv2.imwrite('mascara-4x.png', m)
v = np.full(m.shape + (3,), (89, 222, 245), np.uint8); v[m > 127] = 0
cv2.imwrite('teste-boca3.jpg', cv2.resize(v[1150:2050, 850:1700], None, fx=0.7, fy=0.7))
print('ok')
