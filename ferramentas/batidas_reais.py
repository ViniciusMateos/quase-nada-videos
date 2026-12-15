"""Batidas REAIS da percussão (o "funk que tá tocando"), não o tempo reto da grade.

Pedido dele no BRIME (v3 -> v4): "deixa no ritmo do funk... acompanha o funk que tá tocando na música". O pulso de
zoom na semínima não segue o padrão da bateria (no funk o grave bate em 0, 3, 6, 8, 10, 12 da semicolcheia).
Esta ferramenta mede, em cada semicolcheia da grade (colcheia/4), a força do ataque em três faixas da parte
percussiva do instrumental:
  grave (30-160 Hz: bumbo/808/tambor), medio (160-2500 Hz: caixa/palma/tamborzão), agudo (5-11 kHz: chimbal/perc).
O roteiro escolhe as faixas e o limiar e gera pulso/foto/espelho exatamente nesses tempos.

Uso: batidas_reais.py <instrumental.wav> <grade.json> <saida.json> [--de K0 --ate K1]   (K = colcheia da grade)
Saída: {colcheia_s, fase_s, semi: [{k (colcheia, fração .25), t, grave, medio, agudo}]}; forças 0..1 (1 = pico p99).
"""
import argparse
import json
from pathlib import Path

import librosa
import numpy as np

FAIXAS = {'grave': (30, 160), 'medio': (160, 2500), 'agudo': (5000, 11000)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('instrumental')
    ap.add_argument('grade')
    ap.add_argument('saida')
    ap.add_argument('--de', type=float, default=0)
    ap.add_argument('--ate', type=float, default=None)
    a = ap.parse_args()
    g = json.loads(Path(a.grade).read_text(encoding='utf-8'))
    q, f = g['colcheia_s'], g['fase_colcheia_s']
    y, sr = librosa.load(a.instrumental, sr=22050, mono=True)
    y = librosa.effects.percussive(y, margin=2.0)
    hop = 128
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    fr = librosa.fft_frequencies(sr=sr, n_fft=1024)
    dt = hop / sr
    k1 = a.ate if a.ate is not None else (len(y) / sr - f) / q - 1
    env = {}
    for nome, (lo, hi) in FAIXAS.items():
        e = np.log1p(S[(fr >= lo) & (fr < hi)].sum(0))
        d = np.maximum(0, np.diff(e, prepend=e[0]))
        z0, z1 = int((f + a.de * q) / dt), int((f + k1 * q) / dt)
        env[nome] = d / (np.percentile(d[z0:z1], 99) + 1e-9)
    semi = []
    k = a.de
    while k < k1:
        t = f + k * q
        i0, i1 = int((t - 0.025) / dt), int((t + 0.035) / dt) + 1
        semi.append(dict(k=round(k, 2), t=round(t, 4), **{n: round(float(min(1.5, env[n][max(0, i0):i1].max())), 3) for n in FAIXAS}))
        k += 0.25
    Path(a.saida).write_text(json.dumps(dict(colcheia_s=q, fase_s=f, semi=semi), indent=0), encoding='utf-8')
    print(f'{len(semi)} semicolcheias ({a.de}-{k1:.0f}) -> {a.saida}')


if __name__ == '__main__':
    main()
