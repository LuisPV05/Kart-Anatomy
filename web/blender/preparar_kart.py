"""
Prepara kart_1.blend para el visor web y exporta kart_2t.glb y kart_4t.glb.

Uso:
  1. Abre kart_1.blend en Blender.
  2. Pestaña Scripting -> Open -> elige este archivo.
  3. Run Script (Alt+P).
  4. Mira la consola (Window -> Toggle System Console) y copia el resumen.

Que hace:
  - Gira el kart para que mire a +X, lo pone en metros y lo apoya en el suelo.
  - Crea pivotes con los nombres que espera main.js:
    RuedaDel_L/R, RuedaTras_L/R, Volante, EjeTrasero, Motor, Radiador.
  - Crea Lastre y Pinon (provisionales, el .blend no los tiene).
  - Exporta kart_2t.glb (con radiador) y kart_4t.glb (sin radiador).
"""
import bpy
import math
import os
from mathutils import Vector, Matrix

SALIDA = os.path.expanduser('~/kart_glb')   # carpeta de salida
WHEELBASE = 1.04                             # metros entre ejes (kart real ~1.00-1.05)
CREAR_EXTRAS = True                          # Lastre y Pinon provisionales

PIEZAS = [
    'Bumpers', 'Chassis floor', 'Engine', 'Engine cap', 'Exaust', 'Faring fixing',
    'Frame', 'Front Faring', 'Front Frame', 'Front stearing', 'Main Frame',
    'petrol cap', 'petrol container', 'Radator', 'Radator cap', 'Rear axil',
    'seat', 'Stearing colum', 'stearing wheel',
    'Wheel back_L', 'Wheel back_R', 'Wheel front_L', 'Wheel front_R',
]


# ---------- utilidades ----------
def lista(x):
    return x if isinstance(x, (list, tuple)) else [x]


def caja(objs):
    p = [o.matrix_world @ Vector(c) for o in lista(objs) for c in o.bound_box]
    mn = Vector((min(v.x for v in p), min(v.y for v in p), min(v.z for v in p)))
    mx = Vector((max(v.x for v in p), max(v.y for v in p), max(v.z for v in p)))
    return mn, mx


def centro(objs):
    mn, mx = caja(objs)
    return (mn + mx) / 2


def punto_bajo(o):
    """Centro de los vertices mas bajos (base de la columna de direccion)."""
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    zmin = min(v.z for v in vs)
    zmax = max(v.z for v in vs)
    bajos = [v for v in vs if v.z <= zmin + 0.06 * (zmax - zmin)]
    return sum(bajos, Vector()) / len(bajos)


def actualizar():
    bpy.context.view_layer.update()


def pivote(nombre, hijos, punto):
    """Empty en 'punto' con los hijos dentro. Mantiene la posicion mundial."""
    e = bpy.data.objects.new(nombre, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(e)
    e.location = punto
    actualizar()
    inv = e.matrix_world.inverted()
    for h in hijos:
        h.parent = e
        h.matrix_parent_inverse = inv
    return e


def material(nombre, color, metal=0.0, rough=0.5):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    if b:
        b.inputs['Base Color'].default_value = (*color, 1.0)
        b.inputs['Metallic'].default_value = metal
        b.inputs['Roughness'].default_value = rough
    return m


# ---------- 1. localizar piezas ----------
O = {o.name: o for o in bpy.data.objects}
if any(n in O for n in ('Volante', 'Motor', 'Radiador', 'EjeTrasero', 'RuedaDel_L', 'Lastre', 'Pinon')):
    raise RuntimeError('El script ya se ejecuto en esta sesion. Abre kart_1.blend otra vez '
                       '(sin guardar) y ejecutalo UNA sola vez.')
faltan = [n for n in PIEZAS if n not in O]
if faltan:
    raise RuntimeError('Faltan objetos en el .blend: %s\nNombres que hay: %s'
                       % (faltan, sorted(O)))
piezas = [O[n] for n in PIEZAS]

for o in piezas:
    try:
        o.hide_set(False)
    except RuntimeError:
        print('AVISO: %s no esta en el View Layer (coleccion excluida?)' % o.name)
    o.hide_viewport = False

# ---------- 2. materiales antiguos -> Principled (para que el GLB lleve color) ----------
for m in bpy.data.materials:
    if not m.use_nodes:
        c = tuple(m.diffuse_color)
        m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        if b:
            b.inputs['Base Color'].default_value = (c[0], c[1], c[2], 1.0)
            b.inputs['Roughness'].default_value = 0.3 if 'chrome' in m.name.lower() else 0.55
            b.inputs['Metallic'].default_value = 0.9 if 'chrome' in m.name.lower() else 0.1

# ---------- 3. quitar jerarquias (mantiene posicion) ----------
actualizar()
mw = {o: o.matrix_world.copy() for o in piezas}
for o in piezas:
    o.parent = None
for o in piezas:
    o.matrix_world = mw[o]
actualizar()

# ---------- 4. normalizar: mira a +X, metros, apoyado en z=0 ----------
fd = (centro(O['Wheel front_L']) + centro(O['Wheel front_R'])) / 2
tr = (centro(O['Wheel back_L']) + centro(O['Wheel back_R'])) / 2
d = fd - tr
ang = math.atan2(d.y, d.x)
base_orig = math.hypot(d.x, d.y)
esc = WHEELBASE / base_orig
M = Matrix.Scale(esc, 4) @ Matrix.Rotation(-ang, 4, 'Z')
for o in piezas:
    o.matrix_world = M @ o.matrix_world
actualizar()

ruedas = [O[n] for n in ('Wheel front_L', 'Wheel front_R', 'Wheel back_L', 'Wheel back_R')]
medio = (centro([O['Wheel front_L'], O['Wheel front_R']]) +
         centro([O['Wheel back_L'], O['Wheel back_R']])) / 2
suelo_z = min(caja(r)[0].z for r in ruedas)
T = Matrix.Translation((-medio.x, -medio.y, -suelo_z))
for o in piezas:
    o.matrix_world = T @ o.matrix_world
actualizar()

# ---------- 5. nombres de rueda por POSICION ----------
# En glTF z = -y de Blender. "_L" = el de y menor (z positiva), como espera main.js
def par(a, b):
    a_, b_ = sorted([O[a], O[b]], key=lambda o: centro(o).y)
    return a_, b_

del_L, del_R = par('Wheel front_L', 'Wheel front_R')
tra_L, tra_R = par('Wheel back_L', 'Wheel back_R')

# ---------- 6. pivotes ----------
raiz = []   # todo lo que se exporta
pivs = {}
for nombre, rueda in (('RuedaDel_L', del_L), ('RuedaDel_R', del_R),
                      ('RuedaTras_L', tra_L), ('RuedaTras_R', tra_R)):
    pivs[nombre] = pivote(nombre, [rueda], centro(rueda))

col = O['Stearing colum']
pivs['Volante'] = pivote('Volante', [col, O['stearing wheel']], punto_bajo(col))
pivs['EjeTrasero'] = pivote('EjeTrasero', [O['Rear axil']], centro(O['Rear axil']))

mn_m, mx_m = caja(O['Engine'])
pivs['Motor'] = pivote('Motor', [O['Engine'], O['Engine cap'], O['Exaust']],
                       Vector(((mn_m.x + mx_m.x) / 2, (mn_m.y + mx_m.y) / 2, mn_m.z)))
pivs['Radiador'] = pivote('Radiador', [O['Radator'], O['Radator cap']],
                          centro([O['Radator'], O['Radator cap']]))

# ---------- 7. extras provisionales ----------
extras = []
if CREAR_EXTRAS:
    naranja = material('Extra naranja', (0.9, 0.45, 0.1), 0.6, 0.4)

    # Lastre: placa bajo el asiento (main.js la muestra o la oculta)
    cs = centro(O['seat'])
    z_l = caja(O['Chassis floor'])[1].z + 0.0175
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cs.x, cs.y, z_l))
    lastre = bpy.context.active_object
    lastre.name = 'Lastre'
    lastre.scale = (0.26, 0.30, 0.035)
    lastre.data.materials.append(naranja)
    extras.append(lastre)

    # Pinon: disco en el lado interior del motor (eje a lo largo de Y de Blender)
    p = Vector(((mn_m.x + mx_m.x) / 2, mx_m.y + 0.012, mn_m.z + 0.35 * (mx_m.z - mn_m.z)))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.033, depth=0.02, location=p,
                                        rotation=(math.pi / 2, 0, 0))
    cil = bpy.context.active_object
    cil.name = 'Pinon_malla'
    cil.data.materials.append(naranja)
    pivs['Pinon'] = pivote('Pinon', [cil], p)
    extras.append(cil)

# ---------- 8. exportar ----------
os.makedirs(SALIDA, exist_ok=True)


def exportar(archivo, objetos):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objetos:
        try:
            o.select_set(True)
        except RuntimeError:
            print('AVISO: no se pudo seleccionar', o.name)
    bpy.context.view_layer.objects.active = objetos[0]
    kw = dict(filepath=os.path.join(SALIDA, archivo), export_format='GLB',
              use_selection=True, export_yup=True,
              export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(export_apply=True, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)


todo = piezas + list(pivs.values()) + extras
solo_2t = {O['Radator'], O['Radator cap'], pivs['Radiador']}
exportar('kart_2t.glb', todo)
exportar('kart_4t.glb', [o for o in todo if o not in solo_2t])

# ---------- 9. resumen ----------
mn, mx = caja(piezas)
fl, fr_ = centro(del_L), centro(del_R)
rl, rr = centro(tra_L), centro(tra_R)
print('\n===== RESUMEN kart =====')
print('Giro aplicado: %.1f grados | escala x%.4f (batalla %.2f -> %.3f m)'
      % (math.degrees(-ang), esc, base_orig, WHEELBASE))
print('Largo %d mm | Ancho %d mm | Alto %d mm'
      % ((mx.x - mn.x) * 1000, (mx.y - mn.y) * 1000, (mx.z - mn.z) * 1000))
print('Via delantera %d mm | Via trasera %d mm'
      % (abs(fl.y - fr_.y) * 1000, abs(rl.y - rr.y) * 1000))
print('Diametro rueda %d mm' % ((caja(del_L)[1].z - caja(del_L)[0].z) * 1000))
if centro(O['seat']).z < centro(O['Chassis floor']).z:
    print('AVISO: el asiento esta por debajo del suelo. El modelo puede estar al reves.')
print('Guardado en:', SALIDA)
for f in ('kart_2t.glb', 'kart_4t.glb'):
    r = os.path.join(SALIDA, f)
    print('  %s  %s bytes' % (f, os.path.getsize(r) if os.path.exists(r) else 'NO EXISTE'))
print('========================\n')
