# Rostros NPC en Godot 4.5.1

Pruebas de la rama a partir de `4d25d03`. Solo plantillas del generador y muestras CC0, sin fotografías. Las columnas muestran frente, 42°, perfil y cuerpo a 3,4 m. Todas las capturas cargan los GLB de juego con el mismo estudio en Godot Compatibility, Mesa llvmpipe. En las tres primeras columnas la cámara está a 1,1 m del eje del cuerpo con un campo vertical de 19°. La altura de la cámara se calcula a partir del máximo de la malla y puede variar milímetros con el nivel de detalle. La vista de cuerpo usa 38° y un fondo neutro. No se cargó el salón del simulador.

## Segunda revisión de la geometría y las fibras

El reductor conserva el volumen de la oreja mediante una pieza cerrada de cinco anillos, con 192 triángulos por par a 8k y 272 a 14k. Se redistribuyen triángulos hacia el cuello y el borde mandibular. El borde del labio se aproxima a la normal de la piel sin unir las islas de textura, y la transición de pigmento empieza antes. Los mechones varían de grosor y color según la semilla.

En las dos primeras láminas, cada fila corresponde a la base, la primera revisión de la rama y la segunda, a 14k. En Clara cae el contraste de las franjas del pelo y queda demasiado claro el cuello. En Inés se suaviza la boca pero el flequillo sigue rígido.

![Clara en tres versiones](Clara-2.jpg)
![Inés en tres versiones](Ines-2.jpg)

En Tomás, se muestran la primera revisión con la barba regenerada a 14k, la segunda a 14k y la segunda a 8k. En la última se puede apreciar un triángulo oscuro justo bajo la oreja y una transición rígida en la nuca. La gorra y el reloj siguen en el GLB.

![Tomás con la segunda distribución de triángulos](Tomas-2.jpg)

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
| Ana | 21 | 0,22625 | 0,29007 | 0.25160 |
| Mateo | 42 | 0,23126 | 0,29515 | 0.25663 |
| Tomás | 170 | 0,26751 | 0,33295 | 0.29391 |
| Inés | 75 | 0,20949 | 0,26966 | 0.23339 |
| Darío | 183 | 0,26084 | 0,32546 | 0.28692 |
| Clara | 222 | 0,24054 | 0,30487 | 0.26609 |
| Vera, aparte, sonrisa 0,5 | 110 | 0,22312 | 0,28288 | 0.24685 |

Para las seis primeras, la desviación media absoluta bajó de 0,02434 a 0,01755. Aumentó en Tomás y Darío. Vera se contabilizó aparte, con medidas visibles durante el desarrollo. No es una prueba ciega. En las siete recetas los dos niveles compartieron las dimensiones de la abertura, boca y nariz a cinco decimales antes de reducir. El cierre de ambos labios se verificó sobre la misma curva. Después de reducir hay diferencias de silueta.

[Guía de reproducción y límites](../../../references/makehuman.md)
