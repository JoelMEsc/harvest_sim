# Resultados: costos, ganancia y recomendación de flota (RF)

> Plan: `docs/planes/plan_finanzas_flota.md` (F1–F9). Decisiones: `docs/decisiones.md`, 30 de noviembre y 1 de diciembre de 2026. Contrato: `docs/especificacion_terreno.md` §16.
>
> **Aviso (1 dic 2026):** estos números se calcularon antes de harvest_sim #64 (obstáculos, vueltas en K, descarga en marcha a tasa real), que cambió G real (de 2.84 h a 2.58 h). Las horas y las ganancias exactas ya no corresponden al código actual; las conclusiones se revisan al regenerar (`docs/estado_y_pendientes.md` §4.1).
>
> Para regenerar una fila: `python tools/recomendar_flota.py --largo L --ancho A [--plazo-dias N] --salida runs/flota.json`; para su página: `python viz/dashboard_finanzas.py --recomendacion runs/flota.json --salida runs/flota.html`.

## La pregunta

El dueño de un campo de maíz de temporal en México renta las máquinas, que son cosechadora con operador y tractor con carro de grano. Su pregunta: **¿cuántas cosechadoras y cuántos carros le conviene rentar** para su campo, pesando el dinero y el tiempo?

## Qué se hizo

| Paso | Qué | Dónde |
|---|---|---|
| F1 | Campo rectangular generado al momento y reparto balanceado entre cosechadoras | `mapa/rectangulo.py`, sección `campo` (#53) |
| F2 | Tiempo de cálculo: rutas más rápidas con resultados idénticos y tres atascos de carros corregidos | `rutas.py`, `carro.py` (#54) |
| F3 | Ficha de precios con el origen de cada dato | `config/precios/mexico_2026.json` (#55) |
| F4 | Costos, ingreso y ganancia a partir del trace | `datos/finanzas.py` (#56) |
| F5 | Recomendación: estimación rápida, simulación de candidatas, IC 95 % y sensibilidad | `datos/flota.py`, `tools/recomendar_flota.py` (#57) |
| — | Plazo de cosecha como restricción (decidido con Joel) | `--plazo-dias` (#58) |
| F6 | Servidor: campo, economía y recomendación en segundo plano | `servidor.py` (#59) |
| F7 | Dashboard económico y de flota | `viz/dashboard_finanzas.py`, `/dashboard/{id}` (#60) |
| F8 | Panel «Campo nuevo» en Unity | harvest-simu-visualization #15 |

## Supuestos (ficha `mexico_2026`)

| Dato | Valor | Origen |
|---|---|---|
| Tamaño máximo del campo | 200 ha | Ley Agraria art. 117: 100 ha de riego, y una de riego equivale a dos de temporal |
| Precio del maíz | 5 242.85 MXN/t | Jalisco, facturas del 28 oct 2026 |
| Tarifa de cosecha | 4 175 MXN/ha | FIRA Agrocostos, nov 2026 |
| Renta de cosechadora / carro | 188 000 / 37 800 MXN por jornada | Supuesto: tarifa por ha × 4.5 ha/h × 10 h; el carro vale 0.20 de la cosechadora, como en la encuesta de tarifas de Iowa 2026 |
| Cobro | Por hora de corrida (renta por jornada ÷ 10 h) | Decisión de F4: con días completos, un campo chico pagaba un día entero por máquina |
| Diésel | Incluido en la renta (26.97 MXN/L si no) | Supuesto; precio de Profeco, 13 nov 2026 |
| Pérdida por retraso | 0.2 % del grano por cada día de espera | Supuesto basado en Ohio State (~13 % entre octubre y diciembre) |
| Jornada | 10 h/día | Supuesto |
| Costo de producción | 55 000 MXN/ha | Jalisco, de 50 000 a 60 000 (nov 2026) |
| Rendimiento | 4.5 t/ha | Ficha del cultivo de El Pueblito (supuesto) |

Todas las corridas usan `anticipada_plus`, máquinas reales (G realista) y 3 seeds por flota, de 1+1 a 4+4.

## Resultados

### La flota recomendada por tamaño de campo y plazo

| Campo | Plazo | Recomendada | Horas | Ganancia de la cosecha (MXN) | Siguiente (diferencia) | Descartadas por el plazo | La recomendación cambia con… | Tiempo de cálculo |
|---|---|---|---|---|---|---|---|---|
| 25 ha | sin plazo / 1 día | **1+1** | 4.2 | 503 350 ± 255 | 2+1: −4 899 * | — | nada (±20 %) | < 1 min |
| 50 ha | sin plazo | **1+1** | 8.5 | 990 264 ± 1 584 | 2+2: −12 299 * | — | nada | 1 min 54 s |
| 100 ha | sin plazo | **1+1** | 17.8 (2 días) | 1 936 584 ± 2 037 | 3+2: −52 650 * | — | nada | 5 min 32 s |
| 100 ha | 1 día | **2+2** | 9.5 | 1 911 506 ± 2 952 | 3+3: −21 945 (empate) | 1+1 (estimada en 18 h) | jornada de 8 h: 3+3 | 6 min 40 s |
| 200 ha | sin plazo | **1+1** | 41.8 (5 días) | 3 770 046 ± 33 140 | 2+2: −53 807 * | — | nada | 30 min |
| 200 ha | 2 días | **4+3** | 12.4 | 3 659 196 ± 172 165 | 3+2: −48 385 (empate) | 2+2 (23 h) y 2+3 (21 h) | jornada de 12 h: 2+2 | 26 min† |

\* Diferencia significativa (IC 95 % pareado, mismas seeds). «Empate» significa que la diferencia no es significativa y se recomienda la de menor costo de cosechar; en los dos casos de empate es la misma que más gana. † En paralelo con otra recomendación.

### Lo que esto dice

1. **Sin plazo, gana la flota mínima, incluso en 200 ha** (5 días con 1+1).
   - Con cobro por hora, una flota grande paga casi las mismas horas-máquina que una chica. Además paga la interferencia entre cosechadoras y el tiempo ocioso, y solo se ahorra unas toneladas de pérdida por retraso.
   - En 100 ha, 1+1 tarda 2 días y pierde 0.4 t (~2 000 MXN), pero cuesta 52 650 MXN menos que 3+2.
   - Ningún precio ±20 % cambia esto.
2. **El plazo es lo que decide.** Cuando el dueño solo tiene la renta por cierto número de días, o tiene que terminar antes de una fecha:
   - las flotas que no terminan quedan fuera;
   - entre las que alcanzan gana la más chica: 2+2 para 100 ha en 1 día, y 4+3 o 3+2 (empatadas) para 200 ha en 2 días.
3. **La jornada pesa tanto como el plazo.**
   - Con 8 h por día en lugar de 10, 100 ha en un día ya no caben con 2+2 y se necesita 3+3.
   - Con 12 h, 200 ha en dos días caben con 2+2.
   - El panel de Unity muestra las horas de cosecha que da el plazo para que el dueño lo vea.
4. **La ganancia de la cosecha casi no depende de la flota:** de 18 300 a 20 100 MXN/ha en todas las recomendadas. Las diferencias entre flotas son de 1 % a 5 %. Lo que el dueño arriesga al elegir mal la flota es poco comparado con el precio y el rendimiento.
5. **El ciclo completo deja pérdida a estos precios.**
   - Con 4.5 t/ha la hectárea vale ~23 600 MXN, cosecharla cuesta ~4 000–5 000 MXN y producirla 55 000 MXN. La utilidad del ciclo es de unos −36 000 MXN/ha.
   - El punto de equilibrio es de **11.3–11.4 t/ha**, igual al de FIRA para Sinaloa (11.44).
   - Es lo que reporta la fuente («producir una hectárea cuesta hasta 60 mil pesos y no hay precio seguro»). La recomendación de flota no cambia, porque el costo de producción es el mismo con cualquier flota.

### Qué tan buena es la estimación rápida

Se usa para elegir qué flotas simular. Su error, contra la simulación:
- **Hasta 100 ha:** ±11 % en 12 corridas, y nunca se equivoca por más de un día.
- **En 200 ha:** tarda de 14 % a 21 % más de lo estimado (1+1: 41.8 h simuladas contra 36.1 estimadas; 2+2: 22.3 contra 18.8; 4+3: 12.4 contra 10.2; 3+2: 17.4 contra 14.1).

Las candidatas siguen siendo las correctas, porque se incluyen las vecinas de la mejor. Pero con un plazo justo, una flota que la estimación da por buena puede quedar fuera al simularla. En ese caso se descarta en la simulación, no por la estimación.

### El dashboard y Unity

![Panel «Campo nuevo» en Unity: 200 ha con plazo de 2 días](figuras/finanzas/unity_campo_nuevo.jpg)

En Unity, «Recomendar flota» muestra el avance y el resultado. «Dashboard» abre la página con los indicadores, la gráfica de ganancia contra horas (con la línea del plazo) y el origen de cada precio.

## Limitaciones

- **La renta por jornada es un supuesto:** en México la maquila se cobra por hectárea, y no se encontró una tarifa publicada por día. Con cobro por hectárea (`--modo ha`), el costo de cosechar no depende de la flota y siempre conviene la más grande que se pueda pagar. El modo existe, pero no es el que se recomienda.
- **El rendimiento de 4.5 t/ha es bajo** para lo que reporta la prensa de Jalisco (7–13 t/ha). Con más rendimiento la utilidad del ciclo mejora, pero la flota recomendada casi no cambia: la renta por hora escala con el tiempo, no con las toneladas.
- **La simulación no se detiene de noche:** los días son jornadas contadas sobre horas continuas (decisión D3 del plan).
- **Pérdida por retraso pareja:** 0.2 %/día. La literatura indica que casi toda la pérdida llega después de unas semanas. Con plazos de días el efecto es chico de todos modos.
- **Un solo campo rectangular** con camino perimetral, bodega en una esquina y hileras a lo largo del lado largo; no se probaron formas irregulares.
- **3 seeds por flota** (decisión de F2): algunos IC son anchos, como ±172 000 MXN en 200 ha con 4+3. Más seeds los cerrarían a costa de tiempo de cálculo.
- **Cálculo:** 200 ha tarda de 26 a 30 min. Para bajarlo, los pasos siguientes son los del perfil de F2 (A* con rumbo, BFS repetidos) o M12 (Rust).
