"""Picos de percussão da MISTURA (o que se ouve), pra cortar e pulsar em cima.

Uso:
    python picos_percussao.py <musica> <grade.json> <saida.json> --de K0 --ate K1 [--min 0.3]

Grava {colcheia_s, fase_s, picos: [[k, força], ...]}. k = posição em colcheias da grade (fracionária, NÃO arredondada) e
força relativa ao p95 dos picos. Os cortes e os pulsos usam esses k direto.

Por que assim (BRIME, 29/11/2026, v3 a v8 reprovadas por "não tá batendo"):
- A força por semicolcheia da grade (`batidas_reais.py`) quantiza: o funk do RADDIM é balançado e as pancadas caem em
  +0,62/+1,38 do compasso, não em +0,5/+1,25 (uns 50 ms fora). Pulso na grade = pulso fora do funk.
- O grave (808/bumbo) é nota longa: quase não aparece no ataque e não marca corte. O que se sente é a caixa/palma.
- O instrumental separado engana: o que vale é a mistura, com a voz por cima.
Aqui: HPSS (parte percussiva) da mistura, força de onset, picos locais.
"""
import argparse
import json

import librosa
import numpy as np
import scipy.signal as ss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('musica')
    ap.add_argument('grade')
    ap.add_argument('saida')
    ap.add_argument('--de', type=float, required=True)
    ap.add_argument('--ate', type=float, required=True)
    ap.add_argument('--min', type=float, default=0.3)
    a = ap.parse_args()
    g = json.load(open(a.grade, encoding='utf-8'))
    Q, F = g['colcheia_s'], g.get('fase_colcheia_s', g.get('fase_s', 0.0))
    t0 = F + a.de * Q
    sr, hop = 22050, 64
    y = librosa.load(a.musica, sr=sr, mono=True, offset=max(0, t0 - 0.3), duration=(a.ate - a.de) * Q + 0.6)[0]
    base = max(0, t0 - 0.3)
    env = librosa.onset.onset_strength(y=librosa.effects.percussive(y, margin=2.0), sr=sr, hop_length=hop)
    pk = ss.find_peaks(env, distance=int(0.12 * sr / hop))[0]
    mx = float(np.percentile(env[pk], 95))
    picos = []
    for i in pk:
        k = (base + i * hop / sr - F) / Q
        v = float(env[i] / mx)
        if a.de <= k < a.ate and v >= a.min:
            picos.append([round(float(k), 3), round(v, 2)])
    json.dump(dict(colcheia_s=Q, fase_s=F, picos=picos), open(a.saida, 'w', encoding='utf-8'), indent=0)
    print(f'{len(picos)} picos em k{a.de}-{a.ate}')
    for k, v in picos:
        print(f'  {k:8.2f}  {v:.2f}')


if __name__ == '__main__':
    main()
