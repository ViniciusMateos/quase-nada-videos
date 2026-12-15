"""Acha as "tampas" naturais dos brutos: momentos em que algo passa colado na lente e cobre a tela (gente, braço,
camisa, poste, mão, tela escura ou estourada). É ali que o corte se esconde, como no "GTA 6 Trailer IRL".

Uso:
    python achar_tampas.py <pasta-brutos> <saida.json> [--fps 10]

Por quadro (10 qps, 72x128): desvio da luz, quanto de borda tem, luz média e cor média. Tampa = quadro quase
uniforme (pouca borda, pouco desvio). Grava, por clipe, os trechos [ini, fim] com o tipo (escuro, claro, cor), a
cor média (BGR), o quadro mais "fechado" (pico) e o movimento em volta (pra casar a direção).
Retorno do Vinicius na v1 do Rio (30/11/2026): chicote/zoom sintético sem objeto = "horrível"; a troca tem que ser
uma coisa passando na frente e levando pro próximo plano.
"""
import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

W, H = 72, 128


def quadros(p, fps):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-vf', f'fps={fps},scale={W}:{H}', '-an',
                        '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True)
    n = len(r.stdout) // (W * H * 3)
    return np.frombuffer(r.stdout[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)


def analisar(p, fps):
    Q = quadros(p, fps)
    if len(Q) < 3:
        return None
    lin = []
    ant = None
    for q in Q:
        g = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
        borda = (cv2.Canny(g, 40, 110) > 0).mean()
        mov = 0.0 if ant is None else float(np.abs(g.astype(np.int16) - ant).mean())
        # direção do movimento (fase entre quadros): pra onde a imagem anda
        dx = dy = 0.0
        if ant is not None:
            (dx, dy), _ = cv2.phaseCorrelate(ant.astype(np.float32), g.astype(np.float32))
        ant = g.astype(np.int16)
        lin.append((float(g.std()), float(borda), float(g.mean()), q.reshape(-1, 3).mean(0).tolist(), mov, dx, dy))
    std = np.array([l[0] for l in lin])
    borda = np.array([l[1] for l in lin])
    tampa = (std < 24) & (borda < 0.035)
    trechos = []
    i = 0
    while i < len(tampa):
        if tampa[i]:
            j = i
            while j + 1 < len(tampa) and tampa[j + 1]:
                j += 1
            k = i + int(np.argmin(std[i:j + 1] + 300 * borda[i:j + 1]))
            lum = lin[k][2]
            tipo = 'escuro' if lum < 45 else ('claro' if lum > 195 else 'cor')
            a, b = max(0, i - 3), min(len(lin) - 1, j + 3)
            trechos.append(dict(ini=round(i / fps, 2), fim=round((j + 1) / fps, 2), pico=round(k / fps, 2), tipo=tipo,
                                luz=round(lum), cor=[round(c) for c in lin[k][3]],
                                mov_antes=round(float(np.mean([l[4] for l in lin[a:i + 1]])), 1),
                                dx_antes=round(float(np.mean([l[5] for l in lin[a:i + 1]])), 2),
                                dx_depois=round(float(np.mean([l[5] for l in lin[j:b + 1]])), 2)))
            i = j + 1
        else:
            i += 1
    return dict(dur=round(len(Q) / fps, 2), tampas=trechos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pasta')
    ap.add_argument('saida')
    ap.add_argument('--fps', type=int, default=10)
    a = ap.parse_args()
    vids = sorted(p for p in Path(a.pasta).iterdir() if p.suffix.lower() in ('.mp4', '.mov'))
    with ThreadPoolExecutor(3) as ex:
        res = dict(zip((v.name for v in vids), ex.map(lambda v: analisar(v, a.fps), vids)))
    res = {k: v for k, v in res.items() if v}
    Path(a.saida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    n = sum(len(v['tampas']) for v in res.values())
    print(f'{len(res)} clipes, {n} tampas')
    for k, v in res.items():
        for t in v['tampas']:
            print(f"{k:44s} {t['ini']:6.2f}-{t['fim']:6.2f} pico {t['pico']:6.2f} {t['tipo']:6s} luz {t['luz']:3d} "
                  f"mov {t['mov_antes']:5.1f} dx {t['dx_antes']:+.1f}/{t['dx_depois']:+.1f}")


if __name__ == '__main__':
    main()
