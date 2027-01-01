# Rostros NPC en Godot 4.5.1

Pruebas de la rama a partir de `4d25d03`. Solo plantillas del generador y muestras CC0, sin fotografías. En las láminas de cuatro ángulos las columnas muestran frente, 42°, perfil y cuerpo a 3,4 m. Todas las capturas cargan los GLB de juego con el mismo estudio en Godot Compatibility, Mesa llvmpipe. En las tres primeras columnas la cámara está a 1,1 m del eje del cuerpo con un campo vertical de 19°. La altura de la cámara se calcula a partir del máximo de la malla y puede variar milímetros con el nivel de detalle. La vista de cuerpo usa 38° y un fondo neutro. No se cargó el salón del simulador.

## Última revisión de pelo, barba y unión con el cuello

Solo se repitieron dos exportaciones completas en esta revisión. Se usó como referencia inmediata `b53e43c`. Las otras cinco plantillas y las demás láminas de abajo pertenecen a revisiones previas.

En la luz de interior aproximada, a la izquierda aparece la referencia a 1,1 y 3,4 m, a la derecha la nueva exportación con las mismas cámaras y luz. Arriba Ana con recogido, abajo Tomás con gorra y barba.

![Comparación de los GLB a dos distancias](Interior4.jpg)

En cada lámina de estudio la fila superior es la referencia. En la fila intermedia se cambió únicamente el atlas de fibras del GLB anterior, sin modificar su geometría. La última fila es una exportación nueva con todas las correcciones.

![Ana a 14k, semilla 21](Ana-3.jpg)

La textura sola apenas corrige la separación del flequillo. La curva de la sien antes descendía unos 4 cm en 0,11 radianes y la primera fila de tarjetas saltaba el arranque del pelo. La nueva distribución conserva las 24 tarjetas perimetrales, con dos filas cerca de la raíz y más muestras en la sien. En el recogido, el mechón frontal parte de la curva del cuero cabelludo y una segunda tarjeta sustituye los tubos finos que colapsaban al reducir. Se cierra la franja de piel entre el flequillo y el resto del peinado. Aún se nota la masa compacta de la coronilla y hay dientes en el contorno de la frente.

![Tomás a 8k, semilla 170](Tomas-3.jpg)

El corte binario de transparencia igualaba el borde de la barba a distancia. La nueva textura varía la altura de las raíces por grupos y mezcla parte del pigmento de piel en las fibras dispersas. El bigote sigue marcado. La oreja conserva el presupuesto de anillos con una concha más profunda. La unión con el cuello promedia normales de ambas superficies a la misma escala física antes de separar las islas UV. Se mantiene la geometría independiente para la deformación del rig y todavía se percibe el ángulo de la nuca en perfil.

| GLB | Triángulos antes → después | MiB antes → después | Materiales / superficies | Tiempo de exportación |
|---|---:|---:|---:|---:|
| Ana, atlas 1.024 | 13.819 → 13.820 | 10,65 → 10,43 | 2 / 5 | 10 min 04 s |
| Tomás, atlas 512 | 7.680 → 7.681 | 10,49 → 10,27 | 3 / 6 | 7 min 25 s |

Se ejecutaron juntos en cuatro CPU compartidas con Blender 4.3.2 sin interfaz. Los tiempos dependen de la carga y no permiten calcular una aceleración frente a las series anteriores. Se verificaron los 53 huesos, pesos, prendas y morfos en los GLB. En Tomás la gorra con visera conserva 122 triángulos y el reloj 32. Los dos niveles pasaron 3.824 muestras de contacto ocular en total. La siguiente lámina muestra mirada lateral, cierre parcial, cierre completo y mirada contraria.

![Estados oculares en las dos exportaciones nuevas](Expresion3.jpg)

Para reproducir los dos horneados desde la raíz, con las muestras instaladas, se usaron estos comandos.

```sh
python -B scripts/create.py --preset ana --makehuman --npc --rig sms2 --detail low --finish natural --triangles 14000 --skip-previews --samples 2 --npc-texture 1024 --out pasajeros
python -B scripts/create.py --preset tomas --cap --hair-gray .65 --skin-age 66 --makehuman --npc --rig sms2 --detail low --finish natural --triangles 8000 --skip-previews --samples 2 --npc-texture 512 --out pasajeros
```

Usa la [guía de Godot](../../../references/makehuman.md) y añade `--cabin` detrás de `--` para la segunda luz.

## Serie previa con luz de interior

Luz cálida cenital y lateral fría mediante `--cabin`. En las dos primeras láminas, la pareja izquierda muestra la base a 1,1 y 3,4 m y la derecha la segunda revisión a las mismas distancias. Las dos exportaciones de cada pareja usan la misma receta y semilla.

![Ana, Inés y Mateo](Interior1.jpg)
![Clara, Darío y Vera](Interior2.jpg)

En la tercera lámina, Ana y Tomás se comparan dentro de la rama a 14k a la izquierda y 8k a la derecha. Tomás lleva gorra y reloj, combinación que falla en la base. [Mirada y parpadeo de Ana a 7.643 triángulos](Ana-2.webp).

![Dos niveles, misma cámara y luz](Interior3.jpg)

## Coste de los GLB de juego

| Plantilla | Triángulos | Materiales | Superficies | MiB |
|---|---:|---:|---:|---:|
| Ana | 13.819 / 7.643 | 2 | 5 | 10,65 / 10,30 |
| Tomás | 13.893 / 7.680 | 3 | 6 | 10,78 / 10,49 |
| Inés | 13.828 | 2 | 5 | 9,92 |
| Mateo | 13.945 | 3 | 6 | 10,14 |
| Clara | 13.849 | 3 | 6 | 11,80 |
| Darío | 13.831 | 3 | 6 | 10,12 |
| Vera | 13.969 | 2 | 5 | 10,65 |

Cada GLB conserva 53 huesos, atributos de pesos, ropa, zapatos, pelo y morfos oculares. Las superficies separadas que busca el rig suponen cinco o seis llamadas estimadas por pasada. Sin mediciones de FPS ni de llamadas en el simulador. En Blender 4.3.2 sin interfaz, con cuatro CPU compartidas entre trabajos, la exportación conjunta de Ana llevó 72 min 39 s y la de Tomás 44 min 28 s. Los tiempos incluyen el modelo fuente, reducción y horneado. No son mediciones aisladas de rendimiento. Se usaron `--samples 2 --skip-previews`, atlas de 1.024 salvo Tomás a 512 y las opciones de la [guía](../../../references/makehuman.md).

En los nueve niveles de la segunda serie se probaron en Blender 478 puntos por estado en reposo, cierre y dos miradas. Ninguna de 17.208 muestras quedó al lado incorrecto de la piel. Esto no descarta cruces entre muestras, en transiciones, con la ropa ni en otras poses.

La segunda geometría corresponde a `9e48345`. En las comparativas de interior, Darío y Clara incluyen el ajuste de oclusión de `4970948`. Solo Tomás a 8k en la tercera lámina incluye además la última reparación de islas UV estrechas. Las imágenes documentan iteraciones sucesivas.

## Reparación del atlas

Las primeras dos columnas muestran frente y perfil antes del ajuste y las siguientes dos, después. En Clara se recupera la sombra del cuello junto a la ropa sin proyectar las normales del modelo denso. En Tomás se rellena por proximidad tridimensional toda la longitud de una isla de 7,4 por 0,53 píxeles en el atlas de 512. Desaparece la raya oscura bajo la oreja. Persiste un ángulo visible en la nuca.

![Ajustes de oclusión y de islas UV](Contacto.jpg)

## Segunda revisión de la geometría y las fibras

El reductor conserva el volumen de la oreja mediante una pieza cerrada de cinco anillos, con 192 triángulos por par a 8k y 272 a 14k. Se redistribuyen triángulos hacia el cuello y el borde mandibular. El borde del labio se aproxima a la normal de la piel sin unir las islas de textura, y la transición de pigmento empieza antes. Los mechones varían de grosor y color según la semilla.

En las dos primeras láminas, cada fila corresponde a la base, la primera revisión de la rama y la segunda, a 14k. En Clara cae el contraste de las franjas del pelo y queda demasiado claro el cuello. En Inés se suaviza la boca pero el flequillo sigue rígido.

![Clara en tres versiones](Clara-2.jpg)
![Inés en tres versiones](Ines-2.jpg)

En Tomás, se muestran la primera revisión con la barba regenerada a 14k, la segunda a 14k y la segunda a 8k. En la última se puede apreciar un triángulo oscuro justo bajo la oreja y una transición rígida en la nuca. La gorra y el reloj siguen en el GLB.

![Tomás con la segunda distribución de triángulos](Tomas-2.jpg)

Ana aparece en la base y en la segunda revisión a 14k y 8k. La resolución de la oreja se conserva mejor, aunque se ven los planos de la mandíbula y los mechones de la sien. A 8k se simplifica también el cuello de la camisa.

![Ana a dos niveles](Ana-2.jpg)

Mateo, Darío y Vera aparecen en la base, la primera revisión y la segunda a 14k. La barba de Mateo aún presenta una línea definida. Con luz frontal, el borde de los labios de Darío y Vera pierde contraste y las sienes se ven rígidas.

![Mateo en tres versiones](Mateo-2.jpg)
![Darío en tres versiones](Dario-2.jpg)
![Vera en tres versiones](Vera-2.jpg)

## Primera serie de referencia

### Ana · semilla 21 · atlas de 1.024

De arriba abajo, la base de 13.810 triángulos, el primer pase de 13.809 y el nivel de 7.957. La versión base solo admite 14.000. La continuidad de la mandíbula y los bordes de las orejas empeoran al bajar a 8.000. El pelo todavía muestra el límite de las tarjetas.

![Ana en las tres exportaciones](Ana.jpg)

[Parpadeo y mirada a 7.957 triángulos](Ana-mirada.webp). Se capturaron 40 cuadros con `tools/npc_faces.gd` pasando `--motion` después de `--`. Los cuadros iguales se agrupan al codificar el WebP. El GLB no incluye clips. El cierre comprime la superficie ocular y desplaza las pestañas.

### Mateo · semilla 42 · atlas de 1.024

De arriba abajo, la base, la revisión con las fibras iniciales y la misma revisión sustituyendo solo la textura de vello por la regenerada con la semilla original. Las tres filas conservan 13.944 triángulos. Los extremos del bigote y la línea de la barba siguen marcados en el primer plano.

![Comparación de Mateo](Mateo.jpg)

### Tomás · semilla 170 · atlas de 512

Se activaron `--cap --hair-gray .65 --skin-age 66` con el reloj del preset. En la base falla la combinación de gorra y reloj por falta de espacio en el atlas. La primera fila es la primera iteración de la rama a 7.657 triángulos, la segunda es la nueva exportación con reparación de las islas pequeñas y la tercera muestra 13.883 con la textura de vello regenerada. Las manchas triangulares junto al puente nasal disminuyeron. Aún se notan facetas bajo los ojos y en las orejas. La visera y la copa juntas conservan 122 triángulos en ambos niveles.

![Iteraciones del horneado de Tomás](Tomas.jpg)

### Inés · semilla 75 · atlas de 1.024

Las filas muestran la base, el primer ajuste y el segundo a 13.832 triángulos en la rama. El segundo corrige la doble expansión de los párpados en caras redondas de MakeHuman y reparte el volumen de la mejilla más abajo. La apertura central dividida por la separación de los ojos pasó de 0,16258 a 0,14644 entre las dos iteraciones. La silueta del pómulo aún es angulosa a 42°.

![Inés antes y en dos iteraciones](Ines.jpg)

### Darío · semilla 183 · atlas de 1.024

Arriba la base y abajo la rama. Desaparece la marca clara bajo el ojo en la mejilla. La mandíbula sigue siendo ancha y la nariz gana proyección, alejándose de la referencia de profundidad común.

![Darío antes y después](Dario.jpg)

### Clara · semilla 222 · atlas de 1.024

Arriba la base y abajo la primera revisión. El cabello cobrizo revela franjas periódicas. Se usa para controlar el cambio de fibras.

![Clara antes y primera revisión](Clara.jpg)

### Vera · semilla 110 · atlas de 1.024

Plantilla reservada con sonrisa 0,5 en ambos casos. Arriba la base y abajo la primera revisión. La iluminación lateral marca el pómulo y el doble contorno de la boca en esta iteración.

![Vera antes y primera revisión](Vera.jpg)

## Mediciones previas a la reducción

Se midió en el meridiano frontal la diferencia de profundidad entre la punta nasal y la altura de los ojos, dividida por la distancia entre los centros de los paneles. Como control del orden de magnitud se usó la columna central de `depth.jpg` de MakeHuman, con 0,025 cm por nivel y una separación nominal de 6,4 cm. Da 0,26172. El mapa también participa en la generación, así que esta comparación no es una validación independiente ni un criterio de atractivo o de realismo. La forma de la nariz, el tono o el sexo no determinan un objetivo individual.

| Plantilla | Semilla | Base | Primera prueba | Segunda revisión |
|---|---:|---:|---:|---:|
| Ana | 21 | 0,22625 | 0,29007 | 0,25160 |
| Mateo | 42 | 0,23126 | 0,29515 | 0,25663 |
| Tomás | 170 | 0,26751 | 0,33295 | 0,29391 |
| Inés | 75 | 0,20949 | 0,26966 | 0,23339 |
| Darío | 183 | 0,26084 | 0,32546 | 0,28692 |
| Clara | 222 | 0,24054 | 0,30487 | 0,26609 |
| Vera, aparte, sonrisa 0,5 | 110 | 0,22312 | 0,28288 | 0,24685 |

Para las seis primeras, la desviación media absoluta bajó de 0,02434 a 0,01755. Aumentó en Tomás y Darío. Vera se contabilizó aparte, con medidas visibles durante el desarrollo. No es una prueba ciega. En las siete recetas los dos niveles compartieron las dimensiones de la abertura, boca y nariz a cinco decimales antes de reducir. El cierre de ambos labios se verificó sobre la misma curva. Después de reducir hay diferencias de silueta.

[Guía de reproducción y límites](../../../references/makehuman.md)
