"""QA de corte que vale: cada corte do plano cai na pancada mais forte em volta, no áudio do PRÓPRIO mp4?

Uso:
    python qa_cortes_picos.py <plano.json> <video.mp4> [--janela 0.22] [--tol 0.06]

Pra cada corte (t de cada plano), acha o pico mais forte da percussão (HPSS + onset) e do GRAVE (<120 Hz) do áudio do mp4
dentro de ±janela e mede: a distância até ele e a força que o áudio tem no instante do corte (relativa a esse pico). Corte bom =
pico a menos de ±tol, ou força no corte >= 0,6 do pico. Lista os ruins com '<<' e sai com código 1 se houver algum.

Substitui o `qa_cortes.py` (grade reta), que aprovava corte em posição que não soa (BRIME v3-v8). Cortes de propósito
fora da batida (fala, entrada de motion) aparecem na lista; julgar caso a caso.
"""
import argparse
import json
import subprocess
import sys

import librosa
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plano')
    ap.add_argument('video')
    ap.add_argument('--janela', type=float, default=0.22)
    ap.add_argument('--tol', type=float, default=0.06)
    a = ap.parse_args()
    p = json.load(open(a.plano, encoding='utf-8'))
    sr, hop = 22050, 64
    y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', a.video, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                                     capture_output=True, check=True).stdout, np.float32)
    env = librosa.onset.onset_strength(y=librosa.effects.percussive(y, margin=2.0), sr=sr, hop_length=hop)
    # o "tum" do grave (808/bumbo) também é pancada (BRIME v13: ele sente o grave): energia abaixo de 120 Hz, subida
    import scipy.signal as ss
    yl = ss.sosfiltfilt(ss.butter(4, 120, 'lowpass', fs=sr, output='sos'), y.astype(np.float64))
    S = np.abs(librosa.stft(yl.astype(np.float32), n_fft=2048, hop_length=hop))
    eg = np.log1p(S[:12].sum(0) * 10)
    grave = np.maximum(0, np.diff(eg, prepend=eg[0]))
    H = hop / sr

    def teste(e, t):
        i0, i1 = max(0, int((t - a.janela) / H)), int((t + a.janela) / H)
        seg = e[i0:i1]
        j = int(np.argmax(seg))
        off = (i0 + j) * H - t
        aqui = e[max(0, int((t - 0.035) / H)):int((t + 0.035) / H)].max() / max(1e-9, seg.max())
        return off, aqui, abs(off) > a.tol and aqui < 0.6

    ruins = 0
    for pl in p['planos'][1:]:
        t = pl['t']
        off, aqui, r1 = teste(env, t)
        offg, aquig, r2 = teste(grave, t)
        ruim = r1 and r2  # vale se cair na pancada aguda OU no grave
        ruins += ruim
        qual = 'grave' if (r1 and not r2) else 'perc.'
        o, f = (offg, aquig) if qual == 'grave' else (off, aqui)
        print(f"{t:7.2f}  {pl.get('cena', '')[:26]:26s} {qual} pico a {o * 1000:+5.0f} ms  força no corte {f:.2f}{'  <<' if ruim else ''}")
    print(f'{len(p["planos"]) - 1} cortes, {ruins} fora da pancada')
    sys.exit(1 if ruins else 0)


if __name__ == '__main__':
    main()
