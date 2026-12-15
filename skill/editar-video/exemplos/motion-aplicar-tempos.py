"""Põe os tempos do motion-tempos.json (gerado pelo roteiro.py) dentro de cada composição do HyperFrames:
window.M = {d, marcas..., listas..., q} e todo data-duration = d. Uso: python aplicar_tempos.py [bloco ...]"""
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).parent
mt = json.loads((AQUI / 'motion-tempos.json').read_text(encoding='utf-8'))
for nome, b in mt['blocos'].items():
    if sys.argv[1:] and nome not in sys.argv[1:]:
        continue
    arq = AQUI / 'motion-src' / 'compositions' / f'{nome}.html'
    s = arq.read_text(encoding='utf-8')
    q = mt['colcheia_t'] if nome == 'palhaco-drop' else mt['colcheia_r']
    M = dict(d=b['d'], **b['marcas'], **b.get('listas', {}), q=q)
    s, n = re.subn(r'window\.M = \{.*?\};', 'window.M = ' + json.dumps(M, ensure_ascii=False) + ';', s, count=1)
    assert n == 1, nome
    s = re.sub(r'data-duration="[0-9.]+"', f'data-duration="{b["d"]}"', s)
    arq.write_text(s, encoding='utf-8')
    print(nome, 'd', b['d'], 'marcas', list(b['marcas']), 'listas', {k: len(v) for k, v in b.get('listas', {}).items()})
