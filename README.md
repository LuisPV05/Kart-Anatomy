# Kart Anatomy

Proyecto de ciencia de datos y visor 3D sobre la **anatomía de un kart**: compara karts de 4 tiempos y de 2 tiempos, permite cambiar piezas del setup y estima **cómo afecta cada cambio** a la velocidad, el agarre, la frenada y el tiempo por vuelta.

**Demo:** https://luispv05.github.io/Kart-Anatomy/

![Captura del visor](docs/captura_web.png)

> **Estado: prototipo académico.** Los efectos de cada pieza son hipótesis documentadas y los tiempos **no están calibrados** con datos de pista. Sirven para comparar cambios entre sí, no para predecir un cronómetro.

## Qué puedes hacer en la demo

- Elegir entre **7 tipos de kart**: alquiler 4T, KC 4T, mini 2T, 2T 125 directo, KZ con cambio, superkart 250 y cross.
- Girar, hacer zoom y ver el kart en 3D, lateral, planta, frontal y trasera, con **cotas** calculadas del propio modelo (largo, ancho, alto, batalla y vías).
- Cambiar **10 componentes** (piñón, neumático, presión, eje trasero, caster, convergencia, lastre, vía trasera, barra de torsión y freno) y ver el cambio en el modelo 3D.
- Ver el efecto de cada cambio (▲ / ▼) en velocidad punta, aceleración, agarre delantero y trasero, estabilidad y frenada, junto con la **confianza** de cada dato.
- Estimar el **tiempo por vuelta** en 4 circuitos, incluido el **circuito real de Karting Campillos** (Málaga). Un mapa marca en verde dónde tu setup gana tiempo y en rojo dónde lo pierde, con el desglose rectas / curvas.

## Cómo funciona

```mermaid
flowchart LR
  A[data/raw/*.csv] --> B[efectos.py<br>exportar_fisica.py]
  C[OpenStreetMap] --> D[trazado_osm.py] --> A
  B --> E[web/assets/*.json]
  E --> F[Visor 3D + modelo físico en JS]
  G[Blender .blend] --> H[GLB] --> F
```

| Archivo | Contenido |
|---|---|
| `data/raw/tipos_kart.csv` | Tipos de kart: motor, modelo 3D y escala |
| `data/raw/efectos.csv` | Efecto cualitativo (de -3 a +3) de cada opción de cada pieza, con su **confianza** (alta, media, baja) |
| `data/raw/fisica_tipos.csv` | Masa, velocidad máxima, fuerza máxima, agarre base y CdA de cada tipo (**estimados**) |
| `data/raw/circuito_*.csv` | Circuitos: esquemáticos (por tramos) o reales (un punto por metro) |
| `data/raw/trazados/` | Respuesta de OpenStreetMap con el trazado de Campillos |

### Modelo físico

Simulación **cuasi-estacionaria** de una vuelta, a 1 m de paso (`src/model/fisica.py`):

1. Velocidad máxima en cada curva: `v = sqrt(mu · g · R)`.
2. Pasada hacia atrás: la frenada limita la velocidad antes de cada curva.
3. Pasada hacia delante: motor, tracción y resistencia del aire limitan la aceleración.
4. Tiempo de vuelta = suma de `ds / v`. En curva se aplica el círculo de fricción.

Los efectos cualitativos de `efectos.csv` se convierten en modificadores físicos con coeficientes editables (`COEF` en `fisica.py`). Para saber qué conclusiones aguantan la incertidumbre, `analisis.py` hace un **Monte Carlo** que perturba cada efecto según su confianza (alta ±15 %, media ±35 %, baja ±60 %).

El mismo modelo está portado a JavaScript (`web/js/fisica.js`) para calcular el tiempo en vivo en el navegador.

## Resultados

![4T contra 2T](docs/4t_vs_2t.png)
![Mapa de efectos por pieza](docs/mapa_efectos.png)
![Sensibilidad por pieza con Monte Carlo](docs/sensibilidad.png)
![Perfil de velocidad en la vuelta](docs/telemetria.png)

Las barras negras de la gráfica de sensibilidad son el rango del 90 % al perturbar los efectos según su confianza. Si cruzan el cero, no se puede afirmar que esa pieza ayude.

## Circuito de Campillos

El trazado sale de **OpenStreetMap**: `src/model/trazado_osm.py` descarga la geometría, la reescala a la longitud oficial, mide el radio de cada curva a partir de la curvatura y genera `data/raw/circuito_campillos.csv`.

| Dato | Medido | Oficial / otras fuentes |
|---|---|---|
| Longitud | 1578 m (escala ×1.008) | 1588 m |
| Curvas | 17 (11 D / 6 I) | Depende de la fuente: 17 (11 D / 6 I), 19 (12 D / 7 I) o 22 |
| Recta más larga | 185 m | 168 m (recta de meta) |
| Radio mínimo | 9.5 m | — |

La salida del mapa es el inicio de la recta más larga detectada, no necesariamente la línea de meta.

## Validación

- **Python y JavaScript dan el mismo resultado:** comparados en 188 casos (todos los tipos, 4 circuitos y configuraciones aleatorias), con diferencia máxima de 1e-12 s.
- **Extracción de radios** probada con un óvalo de geometría conocida y 0.4 m de ruido: radios sobrestimados un 3-6 % (curvas de 40 m), 7-10 % (25 m) y 11-19 % (15 m).
- **Trazado de Campillos** contrastado con las fichas públicas (tabla anterior).

## Limitaciones

- Los efectos de las piezas son **hipótesis** (especialmente barra de torsión, vía y eje trasero) y los coeficientes `COEF` no están calibrados con datos de pista.
- Los parámetros físicos de cada tipo (`fisica_tipos.csv`) son estimaciones.
- El efecto de la **estabilidad** sobre el agarre (2 % por punto) es una suposición, igual que el equilibrio delante / detrás.
- **No se modela el desnivel.** Campillos llega a -3,25 % de pendiente y tiene frenadas en descenso.
- Modelo cuasi-estacionario: sin transferencia de carga ni comportamiento dinámico del neumático.
- Los tipos de kart son **variantes de escala** de dos modelos 3D (2T y 4T), no modelos distintos.
- `fisica.py` y `fisica.js` se mantienen a mano en paralelo.

## Reproducir

```bash
git clone https://github.com/LuisPV05/Kart-Anatomy.git
cd Kart-Anatomy
python -m venv .venv
source .venv/Scripts/activate          # Git Bash en Windows; en Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python src/model/efectos.py            # data/raw/*.csv -> web/assets/efectos.json
python src/model/exportar_fisica.py    # modelo físico y circuitos -> web/assets/fisica.json
python src/model/fisica.py             # tiempo base de cada tipo
python src/model/analisis.py x30_2t 200  # sensibilidad (Monte Carlo) -> docs/
python src/model/trazado_osm.py        # trazado de Campillos desde OpenStreetMap (necesita internet)

cd web && python -m http.server 8000   # visor en http://localhost:8000
```

Para **añadir un circuito**, crea `data/raw/circuito_nombre.csv` (por tramos: `tipo,longitud_m,radio_m,angulo_deg`; o por puntos: `x_m,y_m,radio_m,sentido`) y ejecuta `exportar_fisica.py`. Aparece solo en el selector.

Los modelos 3D se preparan en Blender con `blender/preparar_kart.py` y se corrigen con `src/arreglar_glb.py`.

## Estructura

```
data/raw/        datos de entrada (CSV) y trazados
src/model/       efectos, modelo físico, análisis y trazado
notebooks/       exploración inicial
web/             visor 3D (Three.js), modelo físico en JS y GLB
blender/         script de preparación del modelo
docs/            gráficas y capturas
```

## Datos y créditos

- Mapa: © colaboradores de OpenStreetMap, licencia ODbL (https://www.openstreetmap.org/copyright).
- Datos de Campillos (longitud, recta principal, curvas, pendiente): fichas públicas de TodoCircuito y WikiKarting.
- Visor 3D: [Three.js](https://threejs.org) (MIT).
- Modelo 3D base: **[COMPLETAR: autor y licencia de kart_1.blend]**.

## Licencia

MIT. Ver [LICENSE](LICENSE).
