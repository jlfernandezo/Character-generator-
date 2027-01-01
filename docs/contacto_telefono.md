# Contacto de manos y teléfonos en NPC

El GLB de `--rig sms2` sale en reposo. El horneado de las capturas puede volver a cerrar los dedos de un agarre ya cerrado. Para conservar la postura usa una copia de cada nivel y ejecuta el ajuste **después** de agregar las capturas y sus límites articulares.

## Elegir una ruta

**Teléfono desmontable de SMS2**. Genera el NPC sin accesorio. Sirve para pasajeros que alternan entre tener las manos libres y usar un celular. El modelo de referencia usa una caja de 72 × 150 × 9 mm con la pantalla en −Z a 4,8 mm del centro. El ajuste conserva las dimensiones y la mano izquierda del juego.

```sh
python -B scripts/create.py --preset tomas --npc --rig sms2 --triangles 8000 14000 --out niveles
# Tras aplicar el mocap a una copia, en una carpeta de trabajo externa
OPENBLAS_NUM_THREADS=1 python -B scripts/sms2_phone.py captura.glb ajustado.glb
```

Se producen `ajustado.glb` y `ajustado.phone.json`. Conserva ambos por NPC y nivel. En una copia local del juego, después de crear la malla del teléfono bajo el BoneAttachment3D y antes de mostrarla, aplica el perfil una vez. Sustituye la transformación inicial de la caja. La pantalla sigue siendo hija de la caja. Copia [phone_attachment.gd](../examples/Smartphones/phone_attachment.gd) al proyecto de prueba.

```gdscript
var profile = JSON.parse_string(FileAccess.get_file_as_string("res://ajustado.phone.json"))
var attachment = preload("res://phone_attachment.gd")
attachment.apply(ph, profile)
attachment.update_visibility(ph, 0.0)
# Al evaluar la pose usa el peso de agarre de la mezcla.
# Para salir, pasa 0 antes de iniciar la transición a mano libre.
attachment.update_visibility(ph, peso_de_agarre)
```

**Teléfono integrado en el atlas**. Para un personaje que siempre lo lleva, elige `compact`, `standard` o `pro`, la mano y la acción. El perfil marca `embedded=true`. Omite la creación de la caja adicional en el juego. El ajuste mantiene el agarre en todos los clips del personaje. Reserva la derecha para la bolsa o para disparar la cámara.

```sh
python -B scripts/create.py --preset ana --phone-hand right --smartphone compact --phone-action browse --npc --rig sms2 --triangles 8000 14000 --out niveles
# Tras el mocap en una copia del NPC con el accesorio
python -B scripts/sms2_phone.py captura.glb ajustado.glb --recipe niveles/Ana-receta.json
```

El perfil describe la transformación local al hueso `bone` en metros, con `origin`, las tres columnas de la base `axes` y los semiejes de colisión `half`. Los ejes de la caja siguen ancho, alto y normal del dorso. El perfil integrado también sirve para comprobar el volumen del atlas.

La caja se ve solo con el peso de agarre en 1. Al pasar entre dos clips de teléfono el peso sigue en 1. En el ejemplo de prueba la entrada dura 0,25 s. Al usar un árbol de animación hay que proporcionar el peso real de la mezcla. No ocultes la malla de accesorios de un personaje con teléfono integrado porque también puede incluir la bolsa.

## Cómo se resuelve

- Durante la reducción, la piel de la mano tiene prioridad sobre detalles secundarios. El asiento de la funda del atlas usa los 13 ejes separadores de cada triángulo contra la caja. La corrección se limita a 6,5 mm y busca 0,3 mm de espacio en la escala de diseño.
- Para la caja desmontable se resuelven juntos el asiento, la orientación y las rotaciones de las falanges sobre los pesos reales del GLB. El segundo ajuste curva los dedos sobre el borde. Un recorrido de cinco objetivos de la yema y un punto de reposo generan el deslizamiento y el toque. El ajuste se calcula fuera del juego.
- El horneado cubre también las islas UV de menos de un texel. El color toma como referencia el pigmento de la propia piel del antebrazo y se atenúan las normales proyectadas entre dedos contiguos. Para evitar que la compresión mezcle colores vecinos, el adaptador final corrige la huella del filtro bilineal de esa mano y guarda el albedo en PNG. El archivo ocupa más espacio en disco. La resolución y el número de materiales se mantienen. En la mano del teléfono integrado se relajan los pliegues que se cruzan tras la reducción.
- El adaptador ajusta la muñeca y, en la caja desmontable, las membranas entre los dedos de apoyo, con un desplazamiento local máximo de 2 mm en reposo. Conserva la conectividad, los UV y el recuento de triángulos. En la caja suaviza los pesos de las falanges, conserva cuatro influencias por vértice y resuelve la separación de los dedos vecinos junto con la del dispositivo. En la pista de reposo reduce el cierre lateral de esa mano.
- El brazo conserva el objetivo de la captura y el plano de flexión del codo. En la llamada se calcula el espacio respecto de la cabeza. Para la derecha se reflejan los brazos sobre el pecho teniendo en cuenta los ejes de reposo. Las pistas ajenas se conservan.
- En `celular-loop` y `sentado-celular-loop` el modo `browse` desliza, levanta y vuelve a tocar. En `read` y `hold` la yema queda en reposo sobre el cristal. La postura de agarre coincide en los extremos. En la ruta desmontable muestra el objeto una vez completada la transición desde una pose libre y ocúltalo antes de soltarlo.

## Comprobaciones

```sh
# Ruta desmontable. Usar original en vez del JSON y --report para medir la captura sin ajustar.
blender -b --python-exit-code 1 -P tests/check_sms2_contact.py -- ajustado.glb ajustado.phone.json
# Ruta integrada
blender -b --python-exit-code 1 -P tests/check_sms2_contact.py -- ajustado.glb niveles/Ana-receta.json
# En un proyecto temporal de Godot con project.godot
cp tests/check_phone_godot.gd examples/Smartphones/phone_attachment.gd ajustado.glb ajustado.phone.json "$PROYECTO/"
godot --headless --path "$PROYECTO" --editor --import
godot --headless --path "$PROYECTO" --script res://check_phone_godot.gd -- res://ajustado.glb
# Verificar también las mallas interpoladas guardadas por Godot en ajustado.hands
blender -b --python-exit-code 1 -P tests/check_sms2_contact.py -- "$PROYECTO/ajustado.glb" ajustado.phone.json --blends
```

Blender evalúa la malla de piel en cada cuadro. Informa el menor margen de separación de los triángulos de piel, el de los dedos de apoyo, la distancia de la yema al vidrio y la coordenada longitudinal, en mm. Un margen negativo indica solapamiento por ejes separadores, una medida distinta de la profundidad de un vértice. El test requiere apoyo a menos de 1,5 mm y más de 15 mm de recorrido en contacto para navegar. Godot carga la escena importada, aplica el skinning de los triángulos de la mano y recorta cada candidato con las seis caras del equipo a 48 Hz. En la ruta integrada, usa la receta en lugar del perfil también al ejecutar Blender con `--blends`.

La prueba de Blender une los vértices coincidentes de las costuras para contar los triángulos incidentes por arista. Comprueba el color y la normal del atlas en los vértices, puntos medios y centro UV de cada triángulo de la mano mediante muestreo bilineal. El detector de cruces compara triángulos sin vértices compartidos mediante BVH en los cuadros y medios cuadros de cada clip. La comprobación de mezclas usa las posiciones deformadas que registra Godot a 48 Hz en la secuencia reposo, lectura de pie, lectura sentada, llamada y reposo. Repite la secuencia interrumpiendo el deslizamiento a mitad del gesto. Incluye los intervalos en los que la caja está oculta para comprobar la piel contra sí misma.

El adaptador espera el rig SMS2 del generador y los nombres de clips del simulador. Usa el atlas de detalle bajo o medio. La ropa, el pelo, las mezclas arbitrarias de clips y los cambios de proporciones posteriores al ajuste requieren revisión aparte. Un fallo de ajuste exige revisar la receta y la captura.

## Reproducción con Tomás

En Blender 4.3.2, el fotograma 96 de `celular-loop` se renderizó con tres cámaras ortográficas fijas en ambos niveles. Se usaron capturas de SMS2 aplicadas a copias locales. Para la caja se reprodujo la geometría de cuerpo y pantalla del juego. Para el atlas se usó `--smartphone pro --phone-action browse`.

- [Piel, con textura, sin textura y corregida](../examples/Smartphones/sms2-piel.jpg)
- [Caja desmontable, antes y después](../examples/Smartphones/sms2-caja.jpg)
- [Atlas, antes y después](../examples/Smartphones/sms2-atlas.jpg)
- [Deslizamiento y toque en el atlas de 8k, vídeo de 3,3 s](../examples/Smartphones/contacto.mp4)

## Regresión de manos con retratos MakeHuman

El nivel de retrato usa la misma reducción de los antebrazos que el NPC estándar. Un corte lateral por fracción de la estatura protegía el meñique pero podía dejar al índice sin superficie de apoyo en un cuerpo estrecho. Para reproducir la comprobación sin capturas ni geometría del juego, tras instalar las muestras de MakeHuman:

```sh
python -B scripts/create.py --npc --rig sms2 --detail low --finish natural --triangles 8000 14000 --skip-previews --samples 2 --npc-texture 512 --makehuman --preset ines --skin-age 34 --out /tmp/ines
python -B scripts/create.py --npc --rig sms2 --detail low --finish natural --triangles 8000 14000 --skip-previews --samples 2 --npc-texture 512 --makehuman --preset tomas --skin-age 66 --hair-gray .65 --cap --watch --out /tmp/tomas
python -B tests/check_sms2_dynamic.py /tmp/ines/*-npc.glb /tmp/tomas/*-npc.glb
```

Esta prueba recorre 289 poses por nivel en el espacio de la muñeca. Exige separación de la caja, apoyo a menos de 1,5 mm y más de 15 mm de recorrido de la yema junto al cristal. Después de aplicar las capturas hay que repetir las pruebas de Blender y Godot para revisar también el brazo, las transiciones y la piel contra sí misma.

Si una falange de apoyo agota su giro y todavía cruza la caja desmontable, el ajuste proyecta una corrección máxima de 1 mm sobre los planos separadores antes de calcular el gesto del pulgar. Un ajuste incompatible se rechaza.

## Captura compartida al cambiar de nivel

En la ruta desmontable, dos capturas resueltas por separado pueden poner el celular en sitios distintos aun cuando coinciden las fases. Usa el mismo movimiento de referencia del brazo izquierdo para ambos niveles. La referencia es el GLB animado **antes** del ajuste. Se comprueban las matrices de enlace del brazo y la duración de cada clip de lectura. La solución de dedos y el archivo de anclaje siguen siendo propios de cada malla.

```sh
python -B scripts/sms2_phone.py alto.glb alto-ajustado.glb
python -B scripts/sms2_phone.py bajo.glb bajo-ajustado.glb --motion-reference alto.glb
```

Usa la misma persona, animación base de tronco y fase. Cambia la malla y su perfil de anclaje juntos. El cambio no interpola la topología de los dedos. En llamadas, que se ajustan contra la cara de cada nivel, pospón el cambio hasta ocultar el dispositivo. Tras la compresión se corrigen también las normales de la mano que apuntan al hemisferio opuesto, conservando en PNG el mapa afectado.

En llamada se vuelve a resolver el codo y el espacio contra la mejilla al inclinar la caja hacia el antebrazo. Se busca que el ángulo entre la prolongación del antebrazo y la mano no supere 58° en cinco correcciones. Es un objetivo geométrico para evitar pliegues de piel, no un diagnóstico anatómico. Al comparar niveles en lectura, mide también el centro del dispositivo respecto de la pelvis. La captura puede corregir la altura del cuerpo entero para apoyar cada suela en el piso.
