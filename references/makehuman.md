# Retrato multivista para SMS2

Primero prepara las 15 muestras y los perfiles de las prendas una sola vez con `python3 -B scripts/setup_makehuman.py --download` en el entorno del generador. Descarga aproximadamente 470 MiB al caché y verifica cada archivo con SHA-256. Para instalar sin conexión usa `--source CARPETA` con base.obj y los ZIP CC0 renombrados como en SHA256 en el script (por ejemplo, skins01.zip). La exportación posterior no usa la red.

Activa el acabado con `--makehuman`. Se puede usar con una receta sola o con el detector de [varias fotos](foto.md). Para el detector usa el entorno y los modelos descritos en esa guía.

```sh
python3 -B scripts/detect_face.py frente.jpg \
  --more izquierda25.jpg derecha25.jpg izquierda40.jpg derecha40.jpg \
  --auto-mask piel.png --out privada.json

python3 -B scripts/create.py --base receta.json --makehuman \
  --fit-face privada.json --skin-photo privada.json \
  --npc --rig sms2 --detail low --finish natural --triangles 14000 \
  --npc-texture 2048 --out salida
```

Para generar sin fotos, omite el primer comando y ambas opciones que usan privada.json. Abre el archivo terminado en `-14000-npc.glb` para revisar los materiales horneados. Revisa el informe de control para comprobar el ajuste facial y el conteo real. 14.000 es el máximo del personaje completo. La resolución del atlas se elige por separado.

El ajuste combina puntos de distintas vistas para estimar proporciones. Conviene usar una toma frontal nítida como primera foto, con luz pareja y los ojos abiertos. De ella sale la capa de color enmascarada. El generador conserva ojos propios y mezcla la piel con [muestras de MakeHuman](../assets/makehuman/README.md). La mirada, las cejas, las pestañas, las fibras del pelo y la barba, las telas y la gorra se resuelven al generar y hornear el NPC.

Elige colores, vestuario, accesorios y peinado con la receta. Para pelo largo ondulado con flequillo añade `--cut waves --no-cap`. Ajusta la expresión en reposo con `--smile` entre 0 y 1. Estas opciones requieren el acabado MakeHuman. Usa el rig corporal SMS2 sin kit ni rig facial. Conserva el JSON privado y sus archivos locales si necesitas volver a proyectar el color. Al regenerar repite las opciones de foto. Evita publicar las fotos, máscaras, coordenadas, modelos y renders derivados sin permiso.

### Control del perfil

Revisa la misma exportación de frente, en tres cuartos y a 90° con una cámara ortográfica. El puente debe enlazar con la punta sin escalones y la mejilla debe mantener su volumen al sonreír. El mapa de profundidad se aplica a la superficie de la cara antes de generar los detalles. Las aletas y los orificios nasales siguen esa superficie. La sonrisa modifica las comisuras y eleva suavemente el pómulo sin estrechar la mandíbula.

Para aislar el efecto de la expresión conserva la receta y las fotos y compara `--smile 0` y `--smile 1`. Las pruebas de `test_makehuman.py` comprueban la continuidad del perfil nasal, la orientación de los orificios y el orden de los puntos de la mejilla en la sonrisa máxima.

Si aparecen manchas junto a las comisuras, compara el material iluminado con el color base sin iluminación y con una copia de la malla en gris. Si la marca aparece solo al activar el color, revisa la proyección de piel. En las mejillas próximas a la boca, el generador separa las variaciones finas del color de las sombras de la expresión. El radio del filtro depende de la distancia entre los ojos. Los píxeles excluidos por la máscara no contribuyen al promedio local.

### Labios y distancia a la nariz

Con `--makehuman` los dos labios comparten una curva de cierre. Cada superficie conserva cinco filas de 19 puntos durante la reducción. Las dos juntas ocupan 288 triángulos dentro del límite total. El color depende de la piel de la receta y la sombra de contacto se hornea en el mismo atlas corporal. El surco entre la nariz y el labio superior forma parte de la piel.

El ajuste frontal usa la curva de cierre y la sonrisa de la receta para estimar la distancia de la base nasal a la boca en unidades de distancia entre los ojos. En multivista se mide sobre los puntos combinados. Es una estimación con límites para cada control. Cuando se activa la protección por expresión se conserva la posición de boca de la receta. Para fijar posiciones explícitas usa `--mouth-height` y `--nose-height`. Sin fotos también se generan las dos superficies y la sombra de contacto.

En los atlas de 512 y 1024 píxeles cada labio usa una zona continua junto a los ojos. Esta distribución conserva el cierre incluso cuando las islas de la proyección automática ocuparían menos de un píxel. No requiere otra textura ni otra llamada de dibujo.

## Ropa y visera

Si ya tenías el acabado anterior, vuelve a ejecutar `python3 -B scripts/setup_makehuman.py --download`. Se reutilizan los paquetes de la caché y se añade hats01. Los personajes sin `--makehuman` mantienen el flujo anterior.

El generador corta las mallas CC0 en 25 alturas y mide 48 radios por sección. Transfiere la variación de esos radios sobre el cuerpo de cada receta antes de reducir la malla. La polera y el tejido de punto usan las secciones del torso, el cargo usa la pierna y el jeans conserva el largo de la receta con la parte superior del short de mezclilla. El abrigo y el chaleco reflectante conservan patrones propios con pliegues independientes. La bufanda cruza las vueltas por debajo de la mandíbula. Cada tela se hornea en el material del cuerpo.

La gorra de detalle bajo ocupa 122 triángulos, 72 en la copa y 50 en la visera. El forro y el exterior usan las mismas diagonales. El canto cierra el frente y ambos lados. Para comprobarlo, revisa la vista frontal, a 52 grados y de perfil, en especial la unión con la frente y la silueta de los ojos. Compara los archivos terminados en `-npc.glb` con igual resolución de atlas y luz.

### NPC de 8.000 y 14.000 con el mismo rostro

```sh
python -B scripts/create.py --preset tomas --cap --hair-gray .65 --skin-age 66 \
  --makehuman --npc --rig sms2 --detail low --finish natural \
  --triangles 14000 8000 --npc-texture 1024 --skip-previews --out pasajeros
```

Los niveles se pueden pedir juntos o por separado. Cada nivel ajusta el relieve de la córnea a la piel ya reducida. Los ojos conservan la misma cuadrícula y los labios comparten la curva de cierre. El atlas de la gorra con reloj reserva ambos lados de la visera y de la copa. Para revisar los PNG de estudio omite `--skip-previews`, que evita el coste de esas vistas en lotes.

`--skin-age` admite enteros de 18 a 85. Modula líneas de expresión en la frente y junto al extremo externo del ojo. Es un recurso visual, sin predicción de edad ni cambios automáticos de color, canas o forma de cara. La intensidad alcanza el máximo a los 74 años. El ajuste de `--lid-rest` baja el borde superior del ojo manteniendo el inferior en su sitio. El ajuste frontal y multivista usa la misma abertura al estimar la altura.

En el GLB terminado en `-npc.glb`, anima el peso `blink` de piel y cejas de 0 a 1 y de vuelta a 0. Para la mirada usa `lookLeft` o `lookRight` en piel, volviendo a cero al parpadear. Son deformaciones de la superficie visible del ojo. El rig mantiene los 53 huesos y sale sin clips. La separación en mallas de SMS2 genera más superficies que materiales. Usa el conteo de llamadas de `*-control.json` como estimación por pasada.

### Comprobación reproducible

Consulta las [capturas de Godot y las mediciones por plantilla](../examples/NPC/Rostros/README.md).

Desde la raíz, con los recursos instalados y Godot 4.5.1 en PATH, usa un directorio vacío para el proyecto de revisión. Para guardar las imágenes hace falta una pantalla real o virtual y renderizado activo.

```sh
python -B tools/measure_npc_faces.py .
blender -b pasajeros/Tomas-8000.blend --python-exit-code 1 -P tools/npc_contacts.py
mkdir -p revision
touch revision/project.godot
godot --path "$PWD/revision" --rendering-method gl_compatibility --audio-driver Dummy \
  -s "$PWD/tools/npc_faces.gd" -- "$PWD"/pasajeros/*-npc.glb
```

El primer script mide las superficies previas a la reducción. Para la referencia usa el mismo script con la ruta a un checkout de `4d25d03` con muestras y `--levels 14000`. El segundo muestrea vértices y centroides contra la piel reducida desde delante. Una muestra en el lado incorrecto requiere revisar el modelo. La prueba no cubre todos los puntos interiores de los triángulos ni toda la trayectoria del movimiento. El tercero carga directamente el GLB y guarda frente, 42°, perfil y cuerpo a 3,4 m, además de estados de mirada y cierre si encuentra los morfos. Mantiene constantes las distancias de cámara y las luces. Esta escena de control es independiente del salón de SMS2.
