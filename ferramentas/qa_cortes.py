"""QA de ponta a ponta: cortes achados no VÍDEO x batida medida no ÁUDIO do mesmo mp4.

Uso:
    python qa_cortes.py <video.mp4> [--colcheia 0.43478]

Não confia no plano: detecta os cortes pela imagem e ajusta a grade de tempo no
áudio do próprio arquivo, então pega atraso de áudio, arredondamento de quadro
e corte fora do pulso. Passou: todo corte na semínima (ou colcheia, se foi
rajada de propósito) com desvio entre -35 e +10 ms (até 1 quadro antes).
Flash e célula de grade também aparecem como "corte"; só conta o 1º quadro de
cada sequência.
"""
import argparse
import subprocess

import librosa
import numpy as np

W, H, SR, HOP = 54, 96, 22050, 128


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--colcheia', type=float, help='período da colcheia (grade_batida.py); sem ele, estima')
    ap.add_argument('--fps', type=float, default=30)
    a = ap.parse_args()
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.video, '-vf', f'scale={W}:{H},format=gray', '-f', 'rawvideo', '-'],
                       capture_output=True, check=True)
    fr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean((1, 2))
    med = np.array([np.median(d[max(0, i - 8):i + 8]) for i in range(len(d))])
    brutos = np.where((d > 3.0 * med + 4) & (d > 10))[0] + 1
    # flash decai em 1-2 quadros: só o 1º de cada sequência; ignora o flash de abertura
    cortes = [c for i, c in enumerate(brutos) if c > 3 and (i == 0 or c - brutos[i - 1] > 2)]

    au = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.video, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                        capture_output=True, check=True)
    y = np.frombuffer(au.stdout, np.float32)
    _, yp = librosa.effects.hpss(y, margin=2.0)
    env = librosa.onset.onset_strength(y=yp, sr=SR, hop_length=HOP)
    env /= env.max()
    q = HOP / SR
    dur = len(y) / SR
    if a.colcheia:
        P = a.colcheia
    else:
        tempo = float(np.atleast_1d(librosa.feature.tempo(onset_envelope=env, sr=SR, hop_length=HOP))[0])
        while tempo < 100:
            tempo *= 2
        P = 60 / tempo
    _, ph = max((env[np.round(np.arange(f, dur - 0.2, P) / q).astype(int)].mean(), f) for f in np.arange(0, P, 0.002))
    g = np.arange(ph, dur - 0.2, P)
    e = env[np.round(g / q).astype(int)]
    forte = 0 if e[0::2].mean() >= e[1::2].mean() else 1

    print(f'grade no áudio do mp4: colcheia {P:.5f} s, fase {ph:.3f} s')
    devs, fora = [], 0
    for c in cortes:
        t = c / a.fps
        n = round((t - ph) / P)
        off = (t - (ph + n * P)) * 1000
        sem = (n - forte) % 2 == 0
        ok = -35 <= off <= 10
        fora += not ok
        devs.append(off)
        print(f'  {t:6.3f}s  {"semínima" if sem else "colcheia"}  {off:+5.0f} ms{"" if ok else "  <-- FORA"}')
    devs = np.array(devs)
    print(f'{len(cortes)} cortes; mediana {np.median(devs):+.0f} ms; fora da janela -35..+10 ms: {fora}')


if __name__ == '__main__':
    main()
