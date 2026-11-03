"""Acha onde um clipe AO VIVO encaixa na música de estúdio: letra pra achar, bateria pra cravar.

Uso:
    python encaixar_ao_vivo.py <musica> <letra.json> <clipe> <fala-clipe.json> <saida.json> [--grade grade.json]

- `letra.json`: `transcrever.py --musica` na voz isolada da música.
- `fala-clipe.json`: `transcrever.py` no clipe (o modo rápido serve).

1. A letra do clipe é casada com a da música (frases parecidas) e dá o
   deslocamento aproximado de cada trecho. Só a bateria não serve pra achar:
   o groove se repete e qualquer compasso "encaixa".
2. Em volta de cada deslocamento aproximado, a bateria crava compasso a
   compasso (precisão de ~3 ms). Show que toca com base/clique cola no estúdio
   ("Tons de Marrom": correlação 0,85, deriva de ~2 ms por semínima).

Bateria < 0,6 = fraco: em geral frase repetida ("pra depois") casada no lugar
errado. Refrão que se repete casa com mais de um refrão do estúdio: todos valem.

Saída: "tomadas" = trechos do clipe com deslocamento próprio (estúdio = clipe +
deslocamento). Refrão repetido vira várias tomadas da mesma frase: cortar entre
elas é troca de ângulo com a boca batendo. Confira o tom pela voz isolada antes
de mixar o ao vivo com o estúdio.
"""
import argparse
import json
import re
import subprocess
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import librosa
import numpy as np

SR, HOP = 22050, 64


def carregar(p):
    a = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    return np.frombuffer(a.stdout, np.float32).copy()


def envelope(y):
    p = librosa.effects.percussive(y, margin=2.0)
    e = librosa.onset.onset_strength(y=p, sr=SR, hop_length=HOP, lag=2)
    return (e - e.mean()) / (e.std() + 1e-9)


def palavras(arq):
    out = []
    for s in json.loads(Path(arq).read_text(encoding='utf-8')):
        for w in s.get('palavras', []):
            n = unicodedata.normalize('NFKD', w['p'].lower()).encode('ascii', 'ignore').decode()
            n = re.sub(r'[^a-z]', '', n)
            if n:
                out.append((n, w['ini']))
    return out


def candidatos(musica, clipe, n=6):
    """Deslocamentos aproximados: janelas de n palavras do clipe casadas com a letra da música."""
    pm = [p for p, _ in musica]
    achados = []
    for i in range(0, max(1, len(clipe) - n + 1), 2):
        jan = [p for p, _ in clipe[i:i + n]]
        melhor = (0, None)
        for j in range(0, max(1, len(pm) - n + 1)):
            r = SequenceMatcher(None, jan, pm[j:j + n]).ratio()
            if r > melhor[0]:
                melhor = (r, j)
        r, j = melhor
        if r >= 0.5:
            sm = SequenceMatcher(None, jan, pm[j:j + n])
            offs = [musica[j + b.b + k][1] - clipe[i + b.a + k][1] for b in sm.get_matching_blocks() for k in range(b.size)]
            if offs:
                achados.append((clipe[i][1], float(np.median(offs)), r))
    return achados


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('musica')
    ap.add_argument('letra')
    ap.add_argument('clipe')
    ap.add_argument('fala')
    ap.add_argument('saida')
    ap.add_argument('--grade')
    a = ap.parse_args()
    Q = json.loads(Path(a.grade).read_text(encoding='utf-8'))['seminima_s'] if a.grade else 0.87
    cand = candidatos(palavras(a.letra), palavras(a.fala))
    # agrupa candidatos seguidos com deslocamento parecido (+-0,7 s) = um trecho contínuo
    grupos = []
    for c in sorted(cand):
        if grupos and abs(c[1] - np.median([x[1] for x in grupos[-1]])) <= 0.7 and c[0] - grupos[-1][-1][0] < 12:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    grupos = [g for g in grupos if len(g) >= 2]
    fr = HOP / SR
    Em, Ec = envelope(carregar(a.musica)), envelope(carregar(a.clipe))
    dur_c = len(Ec) * fr
    tomadas = []
    for g in grupos:
        off0 = float(np.median([x[1] for x in g]))
        c0, c1 = max(0.0, g[0][0] - 2 * Q), min(dur_c, g[-1][0] + 4 * Q)
        # bateria, janela de 2 semínimas, busca +-1 s em volta do deslocamento da letra
        medidas = []
        for t in np.arange(c0, c1 - 2 * Q, Q):
            ic = np.arange(int(t / fr), int((t + 2 * Q) / fr))
            best = (-9.0, 0.0)
            for d in np.arange(-1.0, 1.0001, fr):
                im = ic + int(round((off0 + d) / fr))
                if im.min() < 0 or im.max() >= len(Em):
                    continue
                s = float(np.mean(Ec[ic] * Em[im]))
                if s > best[0]:
                    best = (s, d)
            if best[0] > -9:
                medidas.append((t, off0 + best[1], best[0]))
        if not medidas:
            continue
        # fica com as janelas que concordam com a mediana (refrão bate redondo; ruído não)
        med = np.median([m[1] for m in medidas])
        boas = [m for m in medidas if abs(m[1] - med) <= 0.06]
        if len(boas) < 3:
            continue
        t, off = np.array([m[0] for m in boas]), np.array([m[1] for m in boas])
        k = np.polyfit(t, off, 1)
        tomadas.append({'clipe_ini': round(float(t[0]), 2), 'clipe_fim': round(float(t[-1] + 2 * Q), 2),
                        'deslocamento_s': round(float(np.polyval(k, t[0])), 3), 'deriva_ms_por_s': round(float(k[0]) * 1000, 2),
                        'musica_ini': round(float(t[0] + np.polyval(k, t[0])), 2),
                        'corr_bateria': round(float(np.mean([m[2] for m in boas])), 2),
                        'confiavel': bool(np.mean([m[2] for m in boas]) >= 0.6),
                        'por_janela': [[round(float(x), 2), round(float(y), 4)] for x, y in zip(t, off)]})
    Path(a.saida).write_text(json.dumps({'clipe': Path(a.clipe).name, 'tomadas': tomadas}, ensure_ascii=False, indent=1),
                             encoding='utf-8')
    if not tomadas:
        print(f'{Path(a.clipe).name}: não encaixa (letra não bate com a música, ou o show não toca com base)')
    for x in tomadas:
        print(f"{Path(a.clipe).name} {x['clipe_ini']:6.1f}-{x['clipe_fim']:6.1f}s -> música {x['musica_ini']:6.1f}s "
              f"(estúdio = clipe {x['deslocamento_s']:+.3f}s, deriva {x['deriva_ms_por_s']:+.1f} ms/s, bateria {x['corr_bateria']})"
              + ('' if x['confiavel'] else '  <- fraco (frase repetida casou no lugar errado?)'))


if __name__ == '__main__':
    main()
