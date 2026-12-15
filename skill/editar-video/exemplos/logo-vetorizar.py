# mascara-4x.png -> logo-shapes.json (3D: corpo preto com furos + placa amarela atrás dos furos), logo.svg, PNGs 2K.
import cv2, numpy as np, json
m = cv2.imread('mascara-4x.png', 0); m = (m > 127).astype(np.uint8) * 255
ys, xs = np.where(m > 0); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; esc = 2.0 / max(x1 - x0, y1 - y0)
def suave(c, k):
    p = c[:, 0, :].astype(np.float32)
    if len(p) < 2 * k + 1: return p
    ker = np.ones(k) / k; pad = np.concatenate([p[-k:], p, p[:k]])
    return np.stack([np.convolve(pad[:, 0], ker, 'same')[k:-k], np.convolve(pad[:, 1], ker, 'same')[k:-k]], 1)
def simp(p, eps=1.2): return cv2.approxPolyDP(p.reshape(-1, 1, 2).astype(np.float32), eps, True)[:, 0, :]
norm = lambda p: [[round(float((x - cx) * esc), 5), round(float(-(y - cy) * esc), 5)] for x, y in p]
cs, h = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); h = h[0]
corpo = []; svg = []
for i, c in enumerate(cs):
    if h[i][3] != -1 or cv2.contourArea(c) < 60: continue
    o = simp(suave(c, 7)); fur = []
    j = h[i][2]
    while j != -1:
        if cv2.contourArea(cs[j]) > 40: fur.append(simp(suave(cs[j], 5)))
        j = h[j][0]
    corpo.append({'contorno': norm(o), 'furos': [norm(f) for f in fur]})
    for p in [o] + fur: svg.append('M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in p) + ' Z')
# placa amarela: os furos do corpo principal preenchidos e alargados 8 px
placa_m = np.zeros_like(m)
for i, c in enumerate(cs):
    if h[i][3] != -1 and cv2.contourArea(c) > 2000: cv2.drawContours(placa_m, [c], -1, 255, -1)
placa_m = cv2.dilate(placa_m, np.ones((17, 17), np.uint8))
placa = [norm(simp(suave(c, 9), 2.0)) for c in cv2.findContours(placa_m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0] if cv2.contourArea(c) > 2000]
json.dump({'corpo': corpo, 'placa': placa, 'aspecto': (x1 - x0) / (y1 - y0)}, open('logo-shapes.json', 'w'))
H, W = m.shape
open('logo.svg', 'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0-40} {y0-40} {x1-x0+80} {y1-y0+80}"><path fill="#000" fill-rule="evenodd" d="{" ".join(svg)}"/></svg>')
crop = cv2.GaussianBlur(m[y0 - 40:y1 + 40, x0 - 40:x1 + 40], (3, 3), 0)
hh, ww = crop.shape
for nome, cor in [('logo-preto.png', (0, 0, 0)), ('logo-amarelo.png', (0, 214, 255))]:
    out = np.zeros((hh, ww, 4), np.uint8); out[..., :3] = cor; out[..., 3] = crop; cv2.imwrite(nome, out)
# versão do perfil: preto no amarelo da marca, quadrada 2048
lado = int(max(hh, ww) * 1.3); q = np.full((lado, lado, 3), (89, 222, 245), np.uint8)
oy, ox = (lado - hh) // 2, (lado - ww) // 2
al = crop[..., None] / 255.0
q[oy:oy + hh, ox:ox + ww] = (q[oy:oy + hh, ox:ox + ww] * (1 - al)).astype(np.uint8)
cv2.imwrite('logo-hd-amarelo.png', cv2.resize(q, (2048, 2048), interpolation=cv2.INTER_AREA))
print('corpo', len(corpo), 'furos', sum(len(c['furos']) for c in corpo), 'placa', len(placa), 'pts', sum(len(c['contorno']) for c in corpo))
