# Metodología

Este documento explica **qué hace el modelo, con qué datos, cómo se comprobó y dónde falla**. Está escrito para quien quiera juzgar el trabajo, no solo usarlo.

- Los valores de la tabla de parámetros (sección 3.3) **se comprueban automáticamente contra el código** (`tests/test_documentacion.py`). Si cambias una constante y no actualizas el documento, las pruebas fallan.
- Las cifras medidas con datos reales (secciones 5 a 8) **no** se comprueban solas: son el resultado de ejecutar las herramientas con los datos de diciembre de 2026.

## 1. Qué se afirma y qué no

| Se afirma | No se afirma |
|---|---|
| El modelo calcula una vuelta límite coherente con la física básica (más agarre, más rápido; más masa, más lento). | Que prediga el cronómetro de un piloto concreto. |
| Sobre la trazada ideal y con el agarre sin ajustar, el modelo cae en la **mediana** de las mejores vueltas de una tanda real (+0,9 %). | Que el agarre calibrado sea una constante del kart: sale de **una tanda, un día**. |
| Python y JavaScript dan el mismo resultado (diferencia máxima de 1e-12 s en 175 casos). | Que los **efectos de las piezas** sean correctos: son hipótesis con una confianza asignada. |
| Casi ningún efecto de pieza (1 de 18) se podría notar en pista con tiempos de vuelta sueltos. | Que esa cifra valga para otro piloto, kart o circuito. |

## 2. Pregunta y alcance

¿Cómo afecta a un kart cambiar una pieza del setup (neumático, piñón, caster...), y **cuánto se puede confiar** en esa estimación? El proyecto entrega:

1. Un visor 3D en el navegador, con el modelo físico calculado en vivo.
2. El modelo (`src/model/fisica.py`, con una copia exacta en `web/js/fisica.js`).
3. Herramientas para medir un circuito real, calcular la trazada ideal, compararse con tiempos reales y calibrar.

No es un simulador de conducción. Es un modelo de **vuelta límite cuasi-estacionaria** pensado para comparar cambios entre sí.

## 3. El modelo de vuelta

### 3.1 Ecuaciones

El circuito se discretiza cada $ds = 1$ m. En cada punto $i$ el radio de curva es $R_i$ ($\infty$ en recta).

**Agarre efectivo.** Con $\mu_f$ y $\mu_r$ el agarre delantero y trasero, $k_{eq}$ la penalización por desequilibrio y $e$ el factor de estabilidad:

$$\mu = \left[\tfrac12(\mu_f+\mu_r) - k_{eq}\,|\mu_f-\mu_r|\right]\cdot e$$

**Velocidad límite.** En curva, $v_{curva,i}=\sqrt{\mu\,g\,R_i}$, y en todo punto:

$$v_{lim,i} = \min\left(v_{max},\ \sqrt{\mu\,g\,R_i}\right)$$

**Círculo de fricción.** Fracción del agarre que queda para acelerar o frenar mientras se gira:

$$c(v,R)=\sqrt{1-\min\left(\frac{v^2/R}{\mu\,g},\,1\right)^2}$$

**Frenada (pasada hacia atrás, dos vueltas).** La velocidad en $i$ no puede exceder la que permite frenar hasta $i+1$:

$$a_{fr}=k_{fr}\,\mu\,g\,c(v_{i+1},R_{i+1})+\frac{F_{aire}(v_{i+1})+F_{rod}}{m}, \qquad v_{lim,i}\leftarrow\min\left(v_{lim,i},\ \sqrt{v_{i+1}^2+2\,a_{fr}\,ds}\right)$$

**Aceleración (pasada hacia delante, dos vueltas).**

$$F=\min\left(F_{max},\ \frac{P}{\max(v,1)},\ \mu_r\,m\,g\,r_{tras}\right)\cdot c(v_i,R_i)$$

$$a=\frac{F-F_{aire}-F_{rod}}{m}, \qquad v_{i+1}=\min\left(v_{lim,i+1},\ \sqrt{\max(v_i^2+2\,a\,ds,\ 0)}\right)$$

**Tiempo de vuelta.**

$$T=\sum_i \frac{2\,ds}{v_i+v_{i+1}}$$

Con $F_{aire}=\tfrac12\rho\,C_dA\,v^2$, $F_{rod}=C_{rr}\,m\,g$ y $P = P_{cv}\cdot 735{,}5\cdot\eta$.

### 3.2 De los efectos de las piezas a los parámetros

Cada opción de `data/raw/efectos.csv` suma "puntos" (de −3 a +3) a siete métricas. La suma de la configuración se convierte en parámetros del modelo:

| Parámetro | Fórmula |
|---|---|
| masa $m$ | masa del kart + masa del piloto + efecto `masa_kg` |
| velocidad máxima $v_{max}$ | $v_{max,base}\,(1 + c_{vel}\cdot p_{vel\_max})$ |
| fuerza máxima $F_{max}$ | $F_{max,base}\,(1 + c_{acel}\cdot p_{acel})$ |
| agarre delantero $\mu_f$ | $\mu_{base}\,(1 + c_{del}\cdot p_{agarre\_del})$ |
| agarre trasero $\mu_r$ | $\mu_{base}\,(1 + c_{tras}\cdot p_{agarre\_tras})$ |
| frenada $k_{fr}$ | $k_{fr,base} + c_{fr}\cdot p_{frenada}$ |
| estabilidad $e$ | $1 + c_{est}\cdot p_{estabilidad}$ |

donde $p_x$ es la suma de puntos de la configuración y $c_x$ el coeficiente `COEF` de la tabla siguiente. **Esos coeficientes son suposiciones, no medidas.**

### 3.3 Parámetros del modelo

Esta tabla se comprueba contra el código en cada ejecución de las pruebas.

| Constante | Valor | Significado |
|---|---|---|
| `fisica.G` | 9.81 | gravedad (m/s²) |
| `fisica.RHO` | 1.2 | densidad del aire (kg/m³) |
| `fisica.CRR` | 0.02 | resistencia a la rodadura |
| `fisica.ETA` | 0.85 | rendimiento de la transmisión |
| `fisica.REPARTO_TRAS` | 0.58 | fracción del peso sobre el eje trasero (tracción) |
| `fisica.K_FRENO` | 0.75 | frenada base: fracción del agarre usada (solo freno trasero) |
| `fisica.K_EQUILIBRIO` | 0.1 | penalización por diferencia de agarre delante/detrás |
| `fisica.R_CURVA` | 100.0 | por debajo de este radio (m) un punto cuenta como curva |
| `fisica.COEF.vel_max` | 0.04 | valor de 1 punto de efecto en velocidad máxima |
| `fisica.COEF.acel` | 0.04 | ídem en fuerza máxima |
| `fisica.COEF.agarre_del` | 0.03 | ídem en agarre delantero |
| `fisica.COEF.agarre_tras` | 0.03 | ídem en agarre trasero |
| `fisica.COEF.frenada` | 0.06 | ídem en frenada (se suma a `K_FRENO`) |
| `fisica.COEF.estabilidad` | 0.02 | ídem en estabilidad (multiplica el agarre) |
| `fisica.SIGMA.alta` | 0.15 | incertidumbre relativa de un efecto de confianza alta |
| `fisica.SIGMA.media` | 0.35 | ídem, media |
| `fisica.SIGMA.baja` | 0.6 | ídem, baja |
| `trazado_osm.R_RECTA` | 150.0 | una curva de más radio (m) se trata como recta |
| `trazado_osm.R_MIN` | 5.0 | radio mínimo admitido (m) |
| `trazado_osm.SIGMA_TRAZADO` | 4.0 | suavizado de la posición del trazado (m) |
| `trazado_osm.SIGMA_CURV` | 3.0 | suavizado de la curvatura (m) |
| `trazado_osm.LONG_MIN_CURVA` | 8 | una curva dura al menos 8 m |

### 3.4 Lo que el modelo ignora

Transferencia de carga, dinámica del neumático (deriva, temperatura, desgaste), **desnivel**, ayuda aerodinámica o rebufo, cambios de marcha (el KZ se aproxima con una velocidad y una fuerza máximas fijas), pianos, tráfico, y al piloto. La tracción usa $\mu_r$ sin el factor de estabilidad ni la penalización por desequilibrio. El elipse de fricción se aproxima por un círculo.

## 4. Efectos de las piezas e incertidumbre

### 4.1 Origen de los efectos

`data/raw/efectos.csv` recoge **18 opciones en 10 componentes**. Los efectos son **hipótesis basadas en conocimiento general de karting**, escritas por el autor con ayuda de un asistente de IA. No proceden de medidas ni de una revisión bibliográfica. Cada opción lleva una **confianza** asignada de forma subjetiva: 6 altas, 11 medias y 1 baja.

Que el modelo dé un efecto concreto (por ejemplo, que el freno delantero empeore la vuelta) **depende de los coeficientes** de la tabla 3.3. En ese caso, la penalización por estabilidad pesa más que la ganancia de frenada. Es un resultado del modelo, no una conclusión sobre karts reales.

### 4.2 Incertidumbre por Monte Carlo

Para saber si un efecto aguanta la duda, cada efecto distinto de cero se perturba según su confianza:

$$p \;\leftarrow\; p\,\bigl(1+\sigma_{conf}\cdot\mathcal{N}(0,1)\bigr)$$

y se vuelve a simular la vuelta. Con $n=200$ (en la web, con semilla fija 42) se obtienen el cambio central, el rango del 5 al 95 % y la **probabilidad de que el cambio mejore** el tiempo. El mismo método está en Python (`analisis.py`) y en JavaScript (`web/js/incertidumbre.js`); los cuantiles coinciden dentro del error de muestreo.

**Alcance.** Este rango recoge solo la incertidumbre de los *efectos de las piezas*. No incluye el error de los parámetros físicos (masa, agarre, velocidad máxima), ni el del modelo en sí. Una probabilidad del 100 % significa que **el signo** del efecto es robusto frente a esa incertidumbre, no que el tiempo exacto sea real.

## 5. Geometría del circuito

### 5.1 Del mapa a los radios

`src/model/trazado_osm.py` convierte el trazado de OpenStreetMap en un punto por metro con su radio de curva:

1. Descarga las vías de pista dentro de 1200 m del circuito, las une por los extremos y se queda con el lazo cerrado de longitud más cercana a la oficial.
2. Lo remuestrea a **exactamente 1 m** de paso y lo escala a la **longitud oficial**.
3. Suaviza la posición con una gaussiana (`SIGMA_TRAZADO`), calcula el rumbo con diferencias centrales y deriva la curvatura con signo $\kappa$, que también suaviza (`SIGMA_CURV`).
4. Radio $R=1/|\kappa|$ si $|\kappa|>1/150$; recta en caso contrario.
5. Elige el sentido de marcha con **más curvas a derechas** (como indica la ficha del circuito) y pone la salida al principio de la recta más larga.

### 5.2 Precisión medida

Con un óvalo de geometría conocida (rectas de 168 m y semicírculos), nodos cada 4 m y 0,4 m de ruido (similar a OpenStreetMap):

| Radio real | Radio medido | Recta más larga medida (real 168 m) |
|---|---|---|
| 40 m | +3,5 a +6 % | 161 m (−4 %) |
| 25 m | +7 a +10 % | 152 m (−10 %) |
| 15 m | +11 a +19 % | 148 m (−12 %) |

**El método sobreestima los radios de las curvas cerradas**, porque el suavizado las redondea. Este sesgo hace al modelo algo más rápido de lo real en las horquillas. Con nodos cada 1 m y la misma cantidad de ruido el error es mucho mayor: la herramienta supone un trazado digitalizado con nodos espaciados, como el de OpenStreetMap.

### 5.3 Resultado en Karting Campillos (Málaga)

| Dato | Medido | Oficial / otras fuentes |
|---|---|---|
| Longitud en el mapa | 1578 m (escala ×1,008) | 1588 m |
| Curvas detectadas | 17 (11 D / 6 I) | 19 (12 D / 7 I) según una de las fichas; 17 (11 D / 6 I) según WikiKarting; 22 según KartingPass |
| Recta más larga | 185 m | 168 m (recta de meta) |
| Radio mínimo (línea central) | 9,5 m (8,1 m al reprocesarla sin segundo suavizado, sección 6) | — |
| Ancho de pista | — | 10 m |
| Pendiente máxima | **no modelada** | −3,25 % |

Que las fuentes cuenten entre 17 y 22 curvas es un problema de criterio, no de medida. La recta medida es un 10 % más larga que la oficial: el umbral de 150 m cuenta como recta tramos de curva muy abierta, y además la recta oficial es la de meta, que puede no ser la más larga.

Los datos de la geometría están bajo licencia ODbL (© colaboradores de OpenStreetMap).

## 6. Trazada ideal

Un piloto no sigue la línea central: entra por fuera, roza el interior y sale por fuera, abriendo el radio y acortando la vuelta. `src/model/trazada_optima.py` calcula esa trazada con la **curvatura mínima** clásica:

$$\min_u \sum_i \left\lVert p_{i+1}-2p_i+p_{i-1}\right\rVert^2, \qquad p_i = c_i + n_i\,u_i, \qquad |u_i|\le \tfrac{w}{2}-m$$

con $c_i$ la línea central, $n_i$ su normal, $w=10$ m el ancho oficial y $m=1$ m el margen a los bordes (medio kart más holgura, **suposición**). Es un problema convexo de mínimos cuadrados con límites que se resuelve con L-BFGS-B sobre matrices dispersas (unos segundos para 1588 puntos).

**Esa línea no es la de mínimo tiempo.** En curvas largas prefiere un ápice más cerrado, y el modelo fija la velocidad de curva por el radio mínimo. Por eso se prueban mezclas $c_i+\alpha\,n_i u_i$ con $\alpha\in\{0;\,0{,}25;\,0{,}5;\,0{,}75;\,1\}$ y se elige la que da la vuelta más rápida *en el modelo*. En Campillos sale $\alpha=1$, el extremo.

| $\alpha$ | Longitud | Radio mínimo | Radio medio en curva | Vuelta KC+ (agarre sin ajustar) |
|---|---|---|---|---|
| 0,00 (línea central) | 1588 m | 8,1 m | 39,2 m | 98,09 s |
| 0,50 | 1534 m | 6,7 m | 48,2 m | 94,07 s |
| 1,00 (trazada ideal) | 1486 m | 5,5 m | 56,9 m | 90,56 s |

La trazada ideal mejora **7,7 %** frente a la línea central procesada igual. El radio mínimo *baja* con $\alpha$: es la propiedad de la curvatura mínima que se explica arriba.

**Un sesgo que se encontró y se corrigió.** Al reprocesar la línea central (caso $\alpha=0$) salía 2,3 s más rápida (95,08 s frente a 97,42 s) sin haber cambiado nada. La causa eran dos suavizados seguidos y que la longitud se medía en la geometría suavizada (1569 m) en lugar de en metros oficiales (1588 m). Se corrigió escalando a metros oficiales y sin suavizar dos veces la posición. Queda un residuo de +0,7 %, pequeño y en contra de la trazada. Hay pruebas que lo vigilan (sección 9).

## 7. Validación y calibración

### 7.1 Datos

| Dato | Valor |
|---|---|
| Tanda | 1 tanda, Karting Campillos, 1/10/2026, 18:45 (hora indicada por el piloto) |
| Kart | KC+ (4T, 390 cc), según el piloto |
| Pilotos y vueltas | 17 pilotos, 98 vueltas (hasta 6 por piloto) |
| Mejor vuelta de cada piloto | de 86,637 s a 93,283 s (rango 7,7 %); mediana 89,763 s; media de las 3 mejores 87,344 s |
| Condiciones | Sin viento y día soleado |
| Otra tanda | una sola cifra (1:26,378) de la que no se conservan datos; **no se usa para calibrar** |

Los tiempos se transcribieron a mano de una captura del correo del circuito y se anonimizaron (P01…P17). La transcripción es coherente por dentro (en las 17 filas el mínimo coincide con la casilla resaltada), pero **debe contrastarse con el original**.

*Nota sobre el clima.* El clima es del reanálisis ERA5 (Open-Meteo): una rejilla de ~25 km, no una estación del circuito. Es la temperatura del **aire**; la del asfalto, al sol, puede ser bastante mayor.

### 7.2 Comparación sin calibrar

Con el agarre inicial ($\mu_{base}=1{,}05$, una estimación) y sobre la trazada ideal, el modelo da **90,56 s**:

- frente a la **mediana** de las mejores vueltas de la tanda: +0,9 %. Es una coincidencia **sin ningún ajuste** al dato;
- frente a la mejor vuelta conocida (86,378 s): +4,8 %. Un modelo de vuelta límite debería ser más rápido que cualquier humano, así que este resultado indica que el agarre inicial es **pesimista**;
- sobre la línea central (97,42 s) el error sería +12,8 %. Con un solo parámetro, esa diferencia se explicaría con agarre ×1,47 (poco creíble) o radios ×1,49. **Sobre la trazada ideal ya basta con agarre ×1,19**, que entra en lo razonable.

### 7.3 Calibración

`src/model/calibrar.py` ajusta **un solo parámetro**, $\mu_{base}$ del KC+, para que la vuelta del modelo sobre la trazada ideal iguale la **media de las 3 mejores vueltas** de la tanda (87,344 s). Se eligió ese criterio porque es más estable que una vuelta aislada y más cercano a una vuelta límite que la mediana.

| | Antes | Después |
|---|---|---|
| $\mu_{base}$ del KC+ | 1,050 | **1,195** (×1,138) |
| Vuelta del modelo (trazada ideal) | 90,56 s | 87,35 s |

La mediana de la tanda queda un +2,8 % por encima del modelo calibrado. Esa diferencia **no es del kart: es el piloto**. El cambio queda registrado en `data/raw/calibracion.csv` con fecha, criterio y objetivo, y el visor lo indica en pantalla.

### 7.4 Qué fija la calibración y qué no

- **Fija el nivel de agarre del KC+ para esa tanda.** No es una constante del kart: depende del día, de la temperatura y del grupo de pilotos.
- **No valida ningún efecto de pieza.** Los efectos siguen siendo hipótesis.
- **No hay validación fuera de muestra.** No existe una segunda tanda con la que comprobar que el modelo calibrado predice bien. Reproduce los mejores tiempos *por construcción*, no por mérito.
- Los otros seis tipos de kart no están calibrados y tienen parámetros estimados por el autor; la web lo indica.
- La velocidad máxima del KC+ (95 km/h) es **lo que anuncia el circuito**, no una medida.

## 8. Ruido y detectabilidad

La propia tanda dice cuánto ruido hay de vuelta a vuelta. Para cada piloto se toma la desviación típica de sus vueltas, sin la vuelta de salida y sin incidentes (se descarta lo que se aleje más de 3 MAD de su mediana). Resultado con 17 pilotos: **σ = 1,69 s** (mediana; cuartiles 1,00 a 1,86 s). Con 4 a 5 vueltas por piloto, es un orden de magnitud.

Para comparar dos setups con $n$ vueltas cada uno (potencia 80 %, nivel 5 %):

$$n=\frac{2\,(1{,}96+0{,}84)^2\,\sigma^2}{\delta^2}\approx\frac{15{,}7\,\sigma^2}{\delta^2}$$

Es una **cota optimista**: supone vueltas independientes y condiciones estables, y no lo son. Efecto de cada pieza en el modelo (KC+, Campillos, trazada ideal, agarre sin calibrar) y vueltas necesarias:

| Cambio | Efecto | Confianza | Vueltas por setup |
|---|---|---|---|
| neumático duro | +1,34 s | alta | 26 |
| neumático blando | −1,15 s | alta | 34 |
| presión alta | +1,03 s | media | 43 |
| presión baja | −0,94 s | media | 52 |
| vía trasera estrecha | +0,68 s | media | 97 |
| eje trasero rígido | +0,65 s | media | 107 |
| vía trasera ancha | −0,35 s | media | 359 |
| eje trasero flexible | −0,31 s | media | 463 |
| barra de torsión | −0,29 s | baja | 530 |
| freno delantero | +0,29 s | media | 542 |
| piñón grande | +0,10 s | alta | 4260 |
| caster alto | −0,09 s | media | 5479 |
| convergencia abierta | −0,09 s | media | 5479 |
| lastre más | +0,06 s | alta | 13056 |
| piñón pequeño | −0,05 s | alta | 18133 |
| caster bajo, convergencia cerrada | −0,04 s | media | 25157 |
| lastre menos | −0,02 s | alta | 81166 |

**Solo 1 de 18 efectos (el neumático duro) se notaría en 30 vueltas por setup.** Los demás solo se podrían comprobar con experimentos controlados (mismo piloto, setups alternados, muchas vueltas) o con telemetría por curva, no con tiempos sueltos. En un circuito dominado por curvas como Campillos, la velocidad punta importa poco, por eso el piñón apenas pesa.

## 9. Software y pruebas

- **33 pruebas de Python** (`python -m unittest discover -s tests`) y **17 de JavaScript** (`cd web && node --test`). Se ejecutan solas en GitHub Actions en cada `git push`.
- **Paridad Python/JavaScript.** El modelo está escrito dos veces. Una prueba lo ejecuta en las dos versiones para 175 casos (todos los circuitos y tipos, con configuraciones aleatorias) y exige que el tiempo coincida a 1e-6 s. La diferencia real es del orden de 1e-12 s.
- **Sincronización.** Los JSON de la web salen de los CSV; una prueba falla si alguien cambia un CSV y no vuelve a exportar.
- **Entrada externa.** El enlace de la web (`#tipo=...&neumatico=...`) se valida contra las tablas conocidas. Hay pruebas con valores hostiles (por ejemplo `constructor` o `__proto__` como nombre de opción).
- **Pruebas de mutación.** Para saber si las pruebas valen, se rompió el código a propósito de seis formas (un 1 % de error en JavaScript, un coeficiente cambiado sin exportar, el sesgo de la trazada, un registro duplicado, la validación ingenua del enlace, el redondeo). **Cinco se detectaron a la primera.** El sesgo de la trazada se escapó porque la prueba usaba un óvalo demasiado suave; se rehízo con un segundo óvalo de curvas cerradas y ahora se detecta.
- **Lo que las pruebas no demuestran:** que la física sea correcta, ni que el 3D se vea bien. Vigilan regresiones y la coherencia entre las dos copias del modelo.

## 10. Limitaciones

1. **Una sola tanda, un solo día, un circuito**, con un grupo de pilotos y unas condiciones sin documentar del todo. Los pilotos de la misma tanda **no son muestras independientes**.
2. **Los efectos de las piezas no están validados** y los coeficientes `COEF` son suposiciones. Ejemplo: el modelo da peor tiempo al freno delantero; en un kart real suele mejorar la frenada.
3. **El desnivel no está modelado.** Campillos llega al −3,25 % de pendiente.
4. **La trazada ideal no es la de mínimo tiempo**, y se asume pista de 10 m de ancho uniforme y 1 m de margen a los bordes. Se supone también que la línea de OpenStreetMap está bien centrada, lo que no se ha comprobado.
5. **Los radios medidos tienen sesgo** (sección 5.2) y las fuentes no coinciden en cuántas curvas tiene Campillos.
6. **Modelo cuasi-estacionario:** sin transferencia de carga, neumático ni tráfico.
7. **Los parámetros de seis de los siete tipos de kart** (masa, velocidad máxima, fuerza, agarre) son estimaciones del autor.
8. **Los tipos de kart son variantes de escala de dos modelos 3D** (2T y 4T), no modelos distintos.
9. **El rango de incertidumbre** solo recoge la de los efectos; no la de los parámetros ni la del modelo.
10. **La tanda está transcrita a mano de una captura** y pendiente de contrastar con el original.
11. **El modelo 3D base (`kart_1.blend`)** no tiene autor ni licencia documentados.
12. `fisica.py` y `fisica.js` se mantienen **a mano en paralelo**; las pruebas vigilan que no se separen.

## 11. Cómo reproducir

```bash
git clone https://github.com/LuisPV05/Kart-Anatomy.git && cd Kart-Anatomy
python -m venv .venv && source .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-test.txt

python -m unittest discover -s tests                       # pruebas de Python
(cd web && node --test)                                    # pruebas de JavaScript

python src/model/efectos.py && python src/model/exportar_fisica.py   # CSV -> JSON de la web
python src/model/trazado_osm.py                            # trazado de Campillos (necesita internet)
python src/model/trazada_optima.py --nombre campillos --ancho 10 --tipo kc_4t
python src/model/validar.py                                # modelo frente a un tiempo real
python src/model/tandas.py --circuito campillos --tipo kc_4t --yo P07
python src/model/calibrar.py --circuito campillos --tipo kc_4t          # sin --aplicar solo muestra
python src/model/detectabilidad.py --circuito campillos --tipo kc_4t
python src/model/clima.py --fecha 2026-10-01 --hora 18:45 --tanda t1 --guardar
```

## 12. Fuentes y créditos

- Trazado: © colaboradores de OpenStreetMap, licencia ODbL (<https://www.openstreetmap.org/copyright>).
- Clima: Open-Meteo, reanálisis ERA5 (<https://open-meteo.com>).
- Datos del circuito (longitud, recta principal, curvas, pendiente, ancho): fichas públicas de TodoCircuito, Autofácil, WikiKarting y KartingPass. 
- Velocidad anunciada del KC+ (95 km/h): información del propio circuito.
- Visor 3D: Three.js (MIT).
- Modelo 3D base: [Luis Pérez Velasco](https://github.com/LuisPV05).
