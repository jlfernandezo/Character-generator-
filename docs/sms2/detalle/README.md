# SMS2 · Rostros para primeros planos

Prueba opcional del PR #45. La misma cámara ortográfica e iluminación se mantienen en cada par. El render se calcula a partir de las mallas y los mapas de color, normales y ORM. No se ha probado dentro del simulador.

## Piel · cambio desde la revisión anterior

A la izquierda se ve el rostro de `d8b3ea0` y a la derecha el nuevo horneado. El color parte del tono de la receta. Las variaciones de pigmento y el relieve fino se calculan sobre la superficie del rostro con la semilla del personaje. Las mejillas son más mates que la frente y la nariz. El efecto disminuye hacia el cuello y el cuero cabelludo. La opción de piel fotográfica queda fuera de este ajuste.

![Catalina · Comparación de piel](31-piel.jpg)

![Manuel · Comparación de piel](21-piel.jpg)

## Rostro · comparación completa con main

En las siguientes vistas se comparan los GLB NPC de `main` en `f342f25` con esta rama, sin las otras propuestas.

El relieve del párpado se forma sobre la piel. Cada ojo usa una superficie curva que sigue la cara ya reducida y dos márgenes que definen la abertura. La pupila, las fibras del iris, la sombra superior y los puntos de luz se hornean en el atlas del cuerpo. El pliegue en la piel se pinta siguiendo los márgenes de cada ojo ya deformado por la receta. También se ajustan las cejas, la transición hacia las mejillas, la profundidad del labio y el perfil del mentón.

La mirada y los reflejos son fijos. Esta versión sirve para NPC sin animación ocular. El pelo conserva un volumen compacto y la visera de Manuel aún es angulosa. Las correcciones de bufanda y vestuario están en otras ramas.

### Catalina

Triángulos del personaje completo, de 13885 a 13888.

![Catalina · Frente](31-front.jpg)

![Catalina · Tres cuartos](31-tres.jpg)

![Catalina · Perfil](31-perfil.jpg)

### Manuel

Triángulos del personaje completo, de 13833 a 13825.

![Manuel · Frente](21-front.jpg)

![Manuel · Tres cuartos](21-tres.jpg)

![Manuel · Perfil](21-perfil.jpg)

## Reproducción

Usar una copia de las recetas de SMS2 en `$RECETAS`. Con la opción desactivada se conserva la exportación habitual. La prueba está limitada al acabado natural con el rig SMS2 y un nivel de 14.000 triángulos, sin kit de avatar.

```bash
for nombre in gen_31-catalina gen_21-manuel; do
  SMS2_CLOSE_PREVIEW=1 python3 -B scripts/create.py --base "$RECETAS/$nombre.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-$nombre"
done
python3 -B -m unittest discover -s tests
```

## Otras vistas de la propuesta

Se mantienen las hebras adicionales y la protección de los dedos durante la reducción de la primera propuesta. La flexión de 42° se comprobó en Blender y no se incluye como animación.

![Catalina de frente](31-frente.jpg)

![Catalina de espalda](31-espalda.jpg)

![Catalina en detalle](31-detalle.jpg)

![Mano](31-mano.jpg)

![Flexión de prueba](31-flexion.jpg)
