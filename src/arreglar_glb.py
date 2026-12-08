"""Arregla GLB exportados de Blender.
 - quita sufijos .001 de los nombres de nodo (RuedaDel_L.001 -> RuedaDel_L)
 - pone los colores del .blend original (valores lineales)
 - dice que piezas esperadas faltan
Uso: python src/arreglar_glb.py web/assets/models/*.glb
"""
import json
import re
import struct
import sys
from pathlib import Path

ESPERADOS = ['Volante', 'Motor', 'EjeTrasero', 'RuedaDel_L', 'RuedaDel_R',
             'RuedaTras_L', 'RuedaTras_R', 'Lastre', 'Pinon']

# nombre de material: (color lineal RGB, metalico, rugosidad)
COLORES = {
    'Black':        ((0.020, 0.020, 0.018), 0.1, 0.60),
    'Blue':         ((0.050, 0.100, 0.300), 0.2, 0.40),
    'Bumpers':      ((0.800, 0.800, 0.800), 0.0, 0.50),
    'Chrome':       ((0.280, 0.270, 0.260), 0.9, 0.25),
    'container':    ((0.800, 0.800, 0.800), 0.0, 0.50),
    'Front faring': ((0.800, 0.800, 0.800), 0.0, 0.50),
    'Main Frame':   ((0.360, 0.020, 0.020), 0.3, 0.40),
    'Wheel':        ((0.010, 0.010, 0.010), 0.0, 0.90),
}


def limpiar(n):
    return re.sub(r'\.\d{3}$', '', n) if n else n


def procesar(ruta):
    d = ruta.read_bytes()
    if d[:4] != b'glTF':
        print(ruta.name, ': no es un GLB'); return
    ln, tipo = struct.unpack('<II', d[12:20])
    if tipo != 0x4E4F534A:
        print(ruta.name, ': chunk JSON no esta primero'); return
    j = json.loads(d[20:20 + ln])
    resto = d[20 + ln:]

    cambios = 0
    for n in j['nodes']:
        nuevo = limpiar(n.get('name'))
        if nuevo != n.get('name'):
            n['name'] = nuevo
            cambios += 1
    nombres = [n.get('name') for n in j['nodes']]
    dup = sorted({x for x in nombres if x and nombres.count(x) > 1})

    pintados = []
    for m in j.get('materials', []):
        c = COLORES.get(limpiar(m.get('name')))
        if c:
            pbr = m.setdefault('pbrMetallicRoughness', {})
            pbr['baseColorFactor'] = [*c[0], 1.0]
            pbr['metallicFactor'] = c[1]
            pbr['roughnessFactor'] = c[2]
            pintados.append(m.get('name'))

    nuevo = json.dumps(j, separators=(',', ':')).encode()
    nuevo += b' ' * (-len(nuevo) % 4)
    total = 12 + 8 + len(nuevo) + len(resto)
    ruta.write_bytes(b'glTF' + struct.pack('<II', 2, total)
                     + struct.pack('<II', len(nuevo), 0x4E4F534A) + nuevo + resto)

    faltan = [x for x in ESPERADOS if x not in nombres]
    if '2t' in ruta.name and 'Radiador' not in nombres:
        faltan.append('Radiador')
    print('%s: %d nodos | nombres arreglados: %d | materiales pintados: %d' %
          (ruta.name, len(nombres), cambios, len(pintados)))
    print('   faltan:', faltan or 'nada', '| repetidos:', dup or 'nada')
    if '--lista' in sys.argv:
        print('   materiales:', [m.get('name') for m in j.get('materials', [])])


if __name__ == '__main__':
    rutas = [Path(a) for a in sys.argv[1:] if not a.startswith('--')]
    if not rutas:
        print(__doc__)
    for r in rutas:
        procesar(r)
