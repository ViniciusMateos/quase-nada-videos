"""Descobre de qual bruto (e de que ponto) veio cada pedaço do som de um edit.

Uso:
    python achar_origem_audio.py <edit.mp4> <pasta_brutos> [--janela 2] [--passo 1]

Pra quando ele manda um edit que ELE fez como base ("faz igual, mas melhor"):
mostra, segundo a segundo, o clipe e o ponto exato de onde saiu o áudio. Corr
acima de ~0,9 = o mesmo som, sem mexer; entre 0,3 e 0,6 com deslocamento
constante = o mesmo trecho com coisa por cima (fala, efeito). Baixa e pulando =
música de fora dos brutos (estúdio).

Rode também no `instrumental.wav` do edit (separar_voz.py) pra achar a música
de fundo sem a fala por cima. No Tyler, The Creator do Lolla, foi assim que
apareceu a "Ring Ring Ring" ao vivo no meio de 136 clipes.
"""
import argparse
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

SR = 8000


def ler(p):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('edit')
    ap.add_argument('brutos')
    ap.add_argument('--janela', type=float, default=2.0)
    ap.add_argument('--passo', type=float, default=1.0)
    a = ap.parse_args()
    edit = ler(a.edit)
    partes, mapa, pos = [], [], 0
    for f in sorted([*Path(a.brutos).glob('*.MP4'), *Path(a.brutos).glob('*.MOV'), *Path(a.brutos).glob('*.mp4'), *Path(a.brutos).glob('*.mov')]):
        x = ler(f)
        if len(x) < SR:
            continue
        partes += [x, np.zeros(SR, np.float32)]
        mapa.append((pos, pos + len(x), f.name))
        pos += len(x) + SR
    B = np.concatenate(partes)
    J = int(a.janela * SR)
    en = np.sqrt(np.maximum(fftconvolve(B ** 2, np.ones(J), 'valid'), 1e-9))
    print(f'brutos com áudio: {len(mapa)} ({pos / SR:.0f} s)')
    for t0 in np.arange(0, len(edit) / SR - a.janela, a.passo):
        w = edit[int(t0 * SR):int(t0 * SR) + J]
        if np.sqrt((w ** 2).mean()) < 1e-3:
            print(f'{t0:6.1f}s  (silêncio)')
            continue
        c = fftconvolve(B, w[::-1], 'valid') / (en * np.linalg.norm(w) + 1e-9)
        j = int(np.argmax(c))
        nome, ini = next(((n, (j - i0) / SR) for i0, i1, n in mapa if i0 <= j < i1), ('?', 0.0))
        print(f'{t0:6.1f}s  corr {c[j]:.2f}  {nome}  @{ini:.2f}s')


if __name__ == '__main__':
    main()
