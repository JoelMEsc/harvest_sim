# Resultados: costos, ganancia y recomendación de flota (RF)

> Plan: `docs/planes/plan_finanzas_flota.md` (F1–F9). Decisiones: `docs/decisiones.md`, 30 de noviembre, 1 y 2 de diciembre de 2026. Contrato: `docs/especificacion_terreno.md` §16.
>
> **Regenerado el 2 dic 2026** con el código de después de harvest_sim #64 (obstáculos, vueltas en K, descarga en marcha a tasa real). Frente a la primera versión (1 dic), cambiaron dos recomendaciones con plazo: 100 ha en 1 día pasa de 2+2 a 3+3, y 200 ha en 2 días de 4+3 a 3+2 (con 4+3 empatada). Las de sin plazo no cambian.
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
| 25 ha | sin plazo / 1 día | **1+1** | 4.2 | 504 630 ± 1 333 | 2+1: −3 249 (empate) | — | nada (±20 %) | 1 min |
| 50 ha | sin plazo | **1+1** | 8.6 | 989 533 ± 869 | 2+2: −10 802 * | — | nada | 6 min |
| 100 ha | sin plazo | **1+1** | 18.8 (2 días) | 1 913 771 ± 2 788 | 3+2: −59 974 * | — | nada | 24 min |
| 100 ha | 1 día | **3+3** | 6.8 | 1 876 753 ± 8 368 | 3+2: −22 957 (empate) | 2+2 (10.09 h: 2 días) | jornada de 12 h: 2+2 | 27 min |
| 200 ha | sin plazo | **1+1** | 45.7 (5 días) | 3 681 194 ± 35 642 | 1+2: −48 103 (empate); 2+2: −56 551 * | — | nada | 86 min |
| 200 ha | 2 días | **3+2** | 18.5 | 3 542 379 ± 86 915 | 4+3: −5 632 (empate) | 2+3 (22.9 h) y 2+2 (24.7 h): 3 días | jornada de 8 h: 4+3; de 12 h: 2+3 | 84 min |

\* Diferencia significativa (IC 95 % pareado, mismas seeds). «Empate» significa que la diferencia no es significativa y se recomienda la de menor costo de cosechar; en todos los casos de empate es la misma que más gana. Los tiempos de cálculo son de dos recomendaciones a la vez, con 11 procesos cada una, en una máquina de 24 hilos (antes de #64, 200 ha tardaba unos 30 min; ver §Limitaciones).

### Lo que esto dice

1. **Sin plazo, gana la flota mínima, incluso en 200 ha** (5 días con 1+1).
   - Con cobro por hora, una flota grande paga casi las mismas horas-máquina que una chica. Además paga la interferencia entre cosechadoras y el tiempo ocioso, y solo se ahorra unas toneladas de pérdida por retraso.
   - En 100 ha, 1+1 tarda 2 días y pierde 0.4 t (~2 200 MXN), pero deja 59 974 MXN más que 3+2.
   - Ningún precio ±20 % cambia esto.
2. **El plazo es lo que decide.** Cuando el dueño solo tiene la renta por cierto número de días, o tiene que terminar antes de una fecha:
   - las flotas que no terminan quedan fuera;
   - entre las que alcanzan gana la más barata: 3+3 para 100 ha en 1 día, y 3+2 o 4+3 (empatadas) para 200 ha en 2 días.
   - Un plazo justo deja fuera por poco: en 100 ha, 2+2 tarda 10.09 h y ya no cabe en una jornada de 10 h. Antes de #64 tardaba 9.5 h y era la recomendada.
3. **La jornada pesa tanto como el plazo.**
   - Con 12 h por día en lugar de 10, 100 ha en un día caben con 2+2, y 200 ha en dos días con 2+3.
   - Con 8 h, 200 ha en dos días necesitan 4+3.
   - El panel de Unity muestra las horas de cosecha que da el plazo para que el dueño lo vea.
4. **La ganancia de la cosecha casi no depende de la flota:** de 17 700 a 20 200 MXN/ha en todas las recomendadas. Entre las flotas candidatas la diferencia suele ser de menos de 1 % a 6 %; pierden más las de un solo carro para varias cosechadoras (2+1 en 200 ha, 13 %; 3+1 en 50 ha, 11 %). Lo que el dueño arriesga al elegir mal la flota es poco comparado con el precio y el rendimiento.
5. **El ciclo completo deja pérdida a estos precios.**
   - Con 4.5 t/ha la hectárea vale ~23 600 MXN, cosecharla cuesta ~4 000–5 000 MXN y producirla 55 000 MXN. La utilidad del ciclo es de unos −36 000 MXN/ha.
   - El punto de equilibrio es de **11.3–11.4 t/ha**, igual al de FIRA para Sinaloa (11.44).
   - Es lo que reporta la fuente («producir una hectárea cuesta hasta 60 mil pesos y no hay precio seguro»). La recomendación de flota no cambia, porque el costo de producción es el mismo con cualquier flota.

### Qué tan buena es la estimación rápida

Se usa para elegir qué flotas simular. Su error en horas, contra la simulación (después de #64):
- **Hasta 100 ha:** de −7 % a +19 %. En 25 ha acierta (−7 % a +1 %). En 50 y 100 ha, con una cosechadora va de −5 % a +4 %, y con varias la simulación tarda hasta 19 % más (de −4 % a +19 %). Nunca se equivoca por más de un día, pero sí cruzó uno: estimaba 2+2 en 100 ha dentro de un día, y la simulación dio 10.09 h.
- **En 200 ha:** la simulación tarda de 14 % a 34 % más (1+1: 45.7 h contra 36.1 estimadas; 2+2: 24.3 contra 18.8; 3+2: 18.5 contra 14.1; 4+3: 13.8 contra 10.2). Antes de #64 eran de 14 % a 21 %.

Con varias cosechadoras la estimación es optimista, así que no deja fuera flotas que sí alcanzan el plazo; el riesgo es el contrario: gastar candidatas en flotas que no alcanzan. Con una sola cosechadora puede ser pesimista hasta 7 %, y con un plazo muy justo podría descartar una flota que sí alcanzaba. En 200 ha con 2 días, 2 de las 4 candidatas quedaron fuera al simularlas. La calibración (eficiencia de cosecha 0.76, interferencia 0.04, eficiencia del carro 0.39) es de antes de #64; recalibrarla cambia código y se dejó como pendiente (`docs/estado_y_pendientes.md` §4.1).

### El dashboard y Unity

![Panel «Campo nuevo» en Unity: 200 ha con plazo de 2 días](figuras/finanzas/unity_campo_nuevo.jpg)

La captura es de antes de #64, cuando para este caso salía 4+3; hoy el mismo panel recomienda 3+2.

En Unity, «Recomendar flota» muestra el avance y el resultado. «Dashboard» abre la página con los indicadores, la gráfica de ganancia contra horas (con la línea del plazo) y el origen de cada precio.

## Limitaciones

- **La renta por jornada es un supuesto:** en México la maquila se cobra por hectárea, y no se encontró una tarifa publicada por día. Con cobro por hectárea (`--modo ha`), el costo de cosechar no depende de la flota y siempre conviene la más grande que se pueda pagar. El modo existe, pero no es el que se recomienda.
- **El rendimiento de 4.5 t/ha es bajo** para lo que reporta la prensa de Jalisco (7–13 t/ha). Con más rendimiento la utilidad del ciclo mejora, pero la flota recomendada casi no cambia: la renta por hora escala con el tiempo, no con las toneladas.
- **La simulación no se detiene de noche:** los días son jornadas contadas sobre horas continuas (decisión D3 del plan).
- **Pérdida por retraso pareja:** 0.2 %/día. La literatura indica que casi toda la pérdida llega después de unas semanas. Con plazos de días el efecto es chico de todos modos.
- **Un solo campo rectangular** con camino perimetral, bodega en una esquina y hileras a lo largo del lado largo; no se probaron formas irregulares.
- **3 seeds por flota** (decisión de F2): algunos IC son anchos, como ±129 000 MXN en 200 ha con 4+3 o ±211 000 con 2+1. Más seeds los cerrarían a costa de tiempo de cálculo.
- **Cálculo:** desde #64, 200 ha tarda unos 85 min y 100 ha unos 25 min (medidos con dos recomendaciones a la vez); antes eran 26–30 min y 5–7 min. Para bajarlo, los pasos siguientes son medir dónde se fue el tiempo con #64 y los del perfil de F2 (A* con rumbo, BFS repetidos) o M12 (Rust).
