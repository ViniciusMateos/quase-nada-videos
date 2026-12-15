"""Atraso entre o áudio de um clipe ao vivo e a música de estúdio (quanto o show está "atrás" do estúdio).

Uso:
    python atraso_ao_vivo.py <clipe> <musica_estudio> --ini A --fim B --estudio-ini S [--janela 10] [--max 1.2]

  --ini/--fim     trecho do CLIPE onde a música toca (s do clipe)
  --estudio-ini   onde, mais ou menos, esse trecho começa no estúdio (s). Não precisa acertar: a busca vai de
                  -max a +max em volta.

Saída: o atraso de cada janela (ao vivo = estúdio + atraso) e a mediana. Use no roteiro como
OFS_VIVO = atraso: o trecho t do estúdio casa com o instante t + atraso do clipe.

Por que assim (BRIME, 29/11/2026):
- Fluxo de percussão (onset) é periódico: o pico se repete a cada colcheia/batida e a correlação "acha" um deslocamento
  uma batida fora. Foi o que aconteceu na v5 (0,095 em vez de 0,533). E a busca estava presa perto do chute.
- O tempo da palavra no whisper erra até 0,5 s (v4).
- GCC-PHAT (correlação cruzada com o espectro branqueado) compara a ONDA: o pico é estreito e não se repete com o
  groove, mesmo em celular no meio do bate-cabeça. Rodar em várias janelas e olhar se o mesmo valor volta.
"""
import argparse
import subprocess

import numpy as np
import scipy.signal as ss

SR = 16000


def ler(caminho, ini, dur):
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{ini:.3f}', '-t', f'{dur:.3f}', '-i', str(caminho), '-ac', '1', '-ar', str(SR),
           '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).astype(np.float64)


def gcc_phat(a, b):
    """Correlação a(t) x b(t+k) branqueada. Devolve cc[k], k >= 0 (b começa antes de a)."""
    n = len(a) + len(b)
    A, B = np.fft.rfft(a, n), np.fft.rfft(b, n)
    R = np.conj(A) * B
    R /= np.abs(R) + 1e-12
    return np.fft.irfft(R, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('clipe')
    ap.add_argument('estudio')
    ap.add_argument('--ini', type=float, required=True)
    ap.add_argument('--fim', type=float, required=True)
    ap.add_argument('--estudio-ini', type=float, required=True)
    ap.add_argument('--janela', type=float, default=10.0)
    ap.add_argument('--max', type=float, default=1.2)
    a = ap.parse_args()
    sos = ss.butter(4, [80, 5000], 'bandpass', fs=SR, output='sos')
    chute = a.ini - a.estudio_ini
    res = []
    w0 = a.ini
    while w0 + a.janela <= a.fim + 1e-6:
        vivo = ss.sosfiltfilt(sos, ler(a.clipe, w0, a.janela))
        vivo = vivo * ss.windows.tukey(len(vivo), 0.1)
        b0 = w0 - chute - a.max
        est = ss.sosfiltfilt(sos, ler(a.estudio, b0, a.janela + 2 * a.max))
        est = est * ss.windows.tukey(len(est), 0.1)
        borda = int(0.15 * SR)  # perto da borda da busca o casamento das rampas da janela dá pico falso (+1,207 no BRIME)
        cc = gcc_phat(vivo, est)[:int(2 * a.max * SR)]
        cc[:borda] = cc[-borda:] = -1
        pk = ss.find_peaks(cc, distance=int(0.01 * SR))[0]
        ks = sorted(pk, key=lambda k: -cc[k])[:5]
        # vivo(w0 + t) ~ est(b0 + t + k)  ->  atraso = w0 - (b0 + k/SR)
        top = [(w0 - (b0 + k / SR), cc[k]) for k in ks]
        res += top
        print(f'janela {w0:7.2f}-{w0 + a.janela:7.2f}: ' + '  '.join(f'{d:+.3f} ({c:.3f})' for d, c in top[:3]))
        w0 += a.janela / 2
    if res:
        # voto: o atraso que volta em mais janelas (agrupado em +-15 ms), pesado pela força do pico
        grupos = []
        for d, c in res:
            g = next((g for g in grupos if abs(g[0] - d) < 0.015), None)
            if g:
                g[1].append(d); g[2] += c
            else:
                grupos.append([d, [d], c])
        grupos.sort(key=lambda g: -g[2])
        for d, ds, c in grupos[:3]:
            print(f'candidato {np.median(ds):+.3f} s: {len(ds)} picos, peso {c:.3f}')
        print(f'atraso: {np.median(grupos[0][1]):+.3f} s (ao vivo = estúdio + atraso)')


if __name__ == '__main__':
    main()
