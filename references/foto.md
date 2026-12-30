# Transferir detalles de piel desde una foto frontal

Usa una foto propia o con permiso de uso. La fotografía se procesa localmente. El resultado conserva la forma de la cabeza, el tono base de la receta, los labios y los ojos del personaje. La opción añade variaciones de color y luminosidad de la piel al mapa de pigmentación existente. El relieve y la rugosidad combinan una base procedural con detalles estimados a partir de la misma referencia.

## Preparación

1. Elige un retrato de frente, expresión relajada, luz difusa, sin filtros. Evita sombras duras. Usa al menos 40 píxeles entre pupilas y preferentemente más de 200.
2. Abre la imagen en la orientación que muestra un visor que respeta EXIF. Anota las coordenadas en píxeles, medidas desde la esquina superior izquierda, con X hacia la derecha e Y hacia abajo.
3. Crea un archivo local como este ejemplo para una foto de 800 × 1.000. Reemplaza los valores por los de tu referencia.

```json
{
  "image": "retrato.jpg",
  "eyes": [[285, 400], [515, 400]],
  "nose": [400, 555],
  "mouth": [400, 637],
  "mask": "piel.png",
  "strength": 0.8
}
```

- En `eyes` marca los centros de las pupilas en orden de izquierda a derecha según se ven en la imagen.
- En `nose` usa el centro de la base de la nariz, debajo de la punta. En `mouth` marca el centro de la unión de los labios.
- Las rutas se resuelven desde el JSON. Puedes omitir `mask` si el rostro está despejado. Para anteojos, flequillo, barba o fondo cercano usa una máscara de igual tamaño en escala de grises. Pinta de blanco la piel aprovechable y de negro lo demás. El canal alfa de la foto también excluye zonas. Los bordes se suavizan hacia dentro.
- `strength` toma valores mayores que cero y hasta uno. Por defecto vale 0.8. Prueba 0.45 si se marca demasiado una sombra.

## Generación y comprobación

```bash
python -B scripts/create.py --preset mateo --finish natural --face-rig basic --demo --portrait --triangles 80000 30000 --skin-photo referencia.json --out prueba-foto
```

Genera el control en otra carpeta con la misma receta y sin `--skin-photo`. Compara frente y tres cuartos, revisa la nuca y reproduce el parpadeo. En Godot conserva la textura de color multiplicada por los colores de vértice. Los puntos se ajustan a los ojos, la base nasal y la boca de la malla en reposo. Al cambiar de nivel de detalle se repite la proyección a la resolución de ese nivel.

El método atenúa los cambios amplios de iluminación mediante contraste local. Puede conservar brillos, maquillaje o sombras pequeñas. Las zonas fuera de la máscara mantienen la pigmentación generada. No reconstruye el perfil ni ajusta proporciones. La proyección requiere el acabado natural.

### Relieve y rugosidad estimados

Con `--skin-photo` se aplica por defecto `--photo-pbr 0.8`. Se admite un valor entre 0 y 1. Usa 0 para reproducir el tratamiento anterior de la foto, que solo afectaba a la pigmentación. La intensidad final también depende de `strength`, la máscara y la resolución útil de la cara. Sin fotografía, el generador conserva el acabado procedural.

La foto se alinea una sola vez por escala mediante los mismos puntos para todos los canales. Se separan variaciones locales de luminosidad en varias escalas. Los gradientes pequeños modifican la normal tangente, mientras que la textura fina y los brillos locales modulan la rugosidad. Se atenúan los cambios fuertes de color o iluminación y el aporte se desvanece hacia el borde de la máscara. El mapa de superficie conserva el canal rojo para la dispersión en Blender y el azul para la metalicidad. El verde contiene la rugosidad.

Para evaluar este cambio genera dos versiones con la misma receta y referencia en carpetas distintas. Cambia solo `--photo-pbr 0` por `--photo-pbr 0.8`. Compara la mejilla y la nariz con luz lateral y revisa que los bordes de anteojos o el pelo no se hayan transferido. Una foto no permite separar con certeza las sombras, la pigmentación y el relieve físico. Si aparece una marca artificial, corrige la máscara o reduce el aporte.

El informe de control registra `skin_photo: true` y el valor de `photo_pbr`. La receta exportada omite la referencia, su ruta y sus puntos. Para repetir el resultado conserva en privado el JSON, la imagen y la máscara y vuelve a indicar `--skin-photo` y la intensidad de `--photo-pbr` junto a `--base`. Los archivos Blender y GLB contienen la textura derivada y pueden conservar rasgos identificables.

## Obtener los puntos automáticamente

El detector opcional se ejecuta en un proceso separado. Se probó con Python 3.12 en Linux. Instala sus dependencias en un entorno aparte para conservar las versiones de NumPy y SciPy del generador.

```bash
python3.12 -m venv .venv-foto
.venv-foto/bin/python -m pip install mediapipe==0.10.21 Pillow scipy
.venv-foto/bin/python scripts/detect_face.py retrato.jpg --mask piel.png --out referencia.json
```

Omite `--mask piel.png` si no necesitas excluir elementos. El modelo de MediaPipe Face Mesh incluido en esa versión procesa la foto localmente y requiere un solo rostro. El JSON conserva rutas relativas, centros del iris, base nasal, punto medio entre labios y pares de puntos para medir proporciones. El detector no sobrescribe un archivo existente.

Para no dibujar la máscara a mano, usa `--auto-mask piel.png` en lugar de `--mask`. Se conserva la piel dentro del contorno de la cara cuyo color se parece al de la nariz, la frente y las mejillas. Quedan fuera la barba, el pelo, la montura de los lentes, el fondo, la boca y una zona amplia alrededor de cada ojo, porque la piel vista a través del cristal cambia de tono. El JSON guarda además `skin_photo_rgb`, la mediana de la piel enmascarada. Sirve de punto de partida para `--skin`: la foto está iluminada y el albedo suele ser algo más oscuro. Revisa la máscara superpuesta a la foto antes de usarla.

Revisa los puntos antes de usar la referencia con `--skin-photo`. La mirada lateral, la barba, los reflejos en anteojos y los gestos pueden desplazar las marcas. Corrige el JSON a mano cuando sea necesario. Guarda el JSON y las fotos fuera del repositorio.

## Ajustar la geometría a la referencia

Para una toma frontal neutra, con la mirada a cámara, usa el JSON completo del detector. Esta segunda etapa funciona en el entorno habitual del generador y solo necesita las medidas del JSON.

```bash
python -B scripts/create.py --preset mateo --finish natural --face-rig basic --fit-face referencia.json --demo --portrait --triangles 80000 30000 --out ajustado
```

Añade `--skin-photo referencia.json` para transferir también los detalles de piel. El ajuste geométrico por sí solo no abre la foto. Es posible partir de una receta existente con `--base` en lugar de un preset. La receta de salida contiene los valores ajustados y se reutiliza sin volver a aplicar el ajuste.

El generador normaliza seis medidas por la separación de los iris y busca una aproximación en proyección frontal ortográfica. Prueba puntos de la cabeza con las mismas deformaciones que usa la malla. Ajusta tamaño ocular, descenso de párpados, ancho y altura nasal, ancho y altura de la boca y longitud del tercio medio. El cambio máximo por ejecución es de 0.055 por control, excepto los párpados, que pueden variar 0.10. Los límites del catálogo siguen vigentes. Si fijas un control en la línea de comandos, por ejemplo `--eye-size 1.0`, queda bloqueado.

Con un JSON del detector actual el ajuste también mide el contorno de la cara. Usa el largo de la línea de los ojos al mentón y el ancho a la altura de los ojos, ambos en separaciones de iris. Usa además el ancho a la altura de la base nasal, de la boca y de la mandíbula, como fracciones del ancho a la altura de los ojos. Para cada forma de cara (`--face-shape`) busca la mejor combinación de `face`, `face_height`, `lower_cheek`, `cheeks` y `jaw`, con un cambio de hasta 0.10 por control y ejecución, y conserva la forma que mejor reproduce el contorno. Las proporciones de ancho tomadas sobre la misma silueta casi no cambian con la distancia de una selfie. El ancho a la altura de los ojos pesa poco, porque en una selfie los costados de la cara salen más angostos.

Face Mesh dibuja el contorno de la mandíbula y del mentón por debajo de la barba. El ajuste lo compara con la piel del modelo. Para la barba, el detector mide cuánto baja el vello oscuro bajo el mentón (`outline.beard_below`) y `--fit-face` lo convierte en `beard_volume`. Si el vello se funde con un cuello o una prenda oscura, no se estima: ajusta `--beard-volume` a mano. Con una sonrisa o la boca abierta solo se usan el largo y el ancho a la altura de la nariz. Si la receta lleva `--glasses`, no se ajustan el tamaño de los ojos ni los párpados: los lentes graduados agrandan o achican los ojos en la foto.

`face_fit.outline` del informe compara la foto con el modelo. Indica `--face-shape` o cualquiera de esos controles para conservarlos. Los JSON anteriores no tienen contorno y se ajustan como antes. Para revisar el parecido, compara una vista frontal ortográfica alineada por los ojos. El retrato de tres cuartos del estudio adelgaza la cara frente a una foto frontal.

`--fit-face` funciona con o sin `--face-rig basic`. Sin rig, se mide con el modelo de párpados del rig y la receta queda sin él. Así se puede combinar con `--npc --rig sms2`.

El campo `face_fit.changed` del informe enumera los controles modificados. Si la boca está abierta o es muy ancha, `expression_guard` limita el ajuste al tamaño ocular y a la nariz. Es una heurística y puede activarse también en una boca naturalmente ancha. Conserva la forma de la mandíbula y el mentón. Revisa el resultado con expresiones y en tres cuartos. Una sola foto no determina la profundidad de la cara, y la perspectiva de una selfie puede sesgar las medidas.

## Ajustar la profundidad con dos o tres fotografías

Usa la misma persona de frente y girada hacia uno o ambos lados, con la boca cerrada, expresión neutra y la cámara a la altura de los ojos. Mantén la distancia y la focal. Evita selfies cercanas y cambios de inclinación. El giro se indica a mano, entre 20 y 45 grados. Es positivo si la nariz apunta a la derecha de la imagen. Comprueba la orientación en la foto guardada, especialmente con cámaras frontales. No uses dos copias reflejadas de una foto.

Regenera el JSON frontal con el detector actualizado. Los JSON anteriores siguen funcionando con el ajuste frontal. Ejemplo con dos giros de 35 grados y el entorno del detector preparado antes.

```bash
detector=.venv-foto/bin/python
"$detector" scripts/detect_face.py frente.jpg --out frente.json
"$detector" scripts/detect_face.py izquierda.jpg --yaw -35 --out izq.json
"$detector" scripts/detect_face.py derecha.jpg --yaw 35 --out der.json
python -B scripts/create.py --preset ana --face-rig basic --fit-face frente.json --fit-views izq.json der.json --triangles 40000 --demo --out multi
```

Para una sola vista oblicua omite el segundo JSON lateral. Se normalizan la escala y la rotación en el plano con las comisuras de los ojos. Al restar la posición frontal, el desplazamiento horizontal relativo a la raíz nasal permite estimar profundidad bajo perspectiva débil. Se ponderan los dos lados por el cuadrado de la tangente del giro. Los controles `bridge_curve`, `tip_depth`, `mouth_depth` y `chin_depth` pueden variar hasta 0.075 por ejecución dentro de sus límites. Los valores explícitos de la línea de comandos quedan bloqueados. Las señales de mentón menores o iguales al 4 % de la distancia entre centros oculares se descartan. Consulta `face_fit.depth` en el informe.

### Calibración opcional del detector

Primero genera un control con la misma receta, presupuesto y ajuste frontal. Renderiza ese GLB desde los mismos ángulos y pasa las imágenes por el mismo detector. Usa un directorio de calibración nuevo.

```bash
python -B scripts/create.py --preset ana --face-rig basic --fit-face frente.json --triangles 40000 --demo --out base
blender -b --python-exit-code 1 -P scripts/render_views.py -- base/Ana-40000.glb --out control --yaw -35 35
for giro in 0 -35 35; do
  "$detector" scripts/detect_face.py "control/vista-$giro.png" --yaw "$giro" --out "control/$giro.json"
done
python -B scripts/create.py --preset ana --face-rig basic --fit-face frente.json --fit-views izq.json der.json --calibrate-views control/0.json control/-35.json control/35.json --triangles 40000 --demo --out calibrado
```

La calibración usa la diferencia entre las medidas de la referencia y del control. El primer JSON de control siempre es frontal y el resto sigue el orden de los giros de entrada. No uses un control de otra persona o receta. El método no estima cámaras automáticamente ni reconstruye orejas, nuca o pelo. La textura de `--skin-photo` sigue usando solo la foto frontal. Si solo hay una toma frontal, usa `--fit-face` sin vistas adicionales.
## Ajustar la cara con varias fotos sin medir los ángulos

Usa de 2 a 12 fotos autorizadas de la misma persona. Empieza por una frontal y añade vistas de ambos lados. Una buena serie incluye giros de unos 25 y 40 grados por lado. Mantén la cámara a la altura de los ojos, la boca cerrada, la misma expresión y una iluminación pareja. Evita selfies muy cercanas, perfiles completos, fotos espejadas y ojos tapados. El detector no verifica que sea la misma persona.

En el entorno del detector, ejecuta lo siguiente. Guarda los resultados en una carpeta privada fuera del repositorio.

```bash
.venv-foto/bin/python scripts/detect_face.py frente.jpg \
  --more izquierda25.jpg derecha25.jpg izquierda40.jpg derecha40.jpg \
  --auto-mask piel.png --out referencia.json
```

En el entorno del generador, reutiliza el mismo JSON para las proporciones y, opcionalmente, el pigmento.

```bash
python3 -B scripts/create.py --preset ana --finish natural \
  --fit-face referencia.json --skin-photo referencia.json \
  --npc --rig sms2 --detail low --triangles 14000 --out resultado
```

El detector obtiene 478 puntos por foto. Estima giro, escala y traslación con 29 puntos de referencia. Combina las posiciones en píxeles mediante una cámara de perspectiva débil y reduce el peso de las observaciones que discrepan. El eje de profundidad estimado por el detector orienta las cámaras y estabiliza la solución. No es una medición en milímetros. Los ángulos estimados son aproximados, especialmente cuando una mejilla oculta el otro ojo.

El ajuste utiliza el contorno y las proporciones fusionadas y estima la profundidad del puente y la punta nasal, los labios y el mentón. Solo se modifican controles existentes de la receta. La textura y la máscara usan los píxeles originales de la frontal. El pelo, la ropa y los accesorios siguen dependiendo de la receta.

El JSON privado incluye los puntos necesarios para el ajuste y la foto frontal por ruta. No guarda las nubes completas ni las rutas adicionales. El GLB y sus texturas pueden conservar rasgos reconocibles. En el informe de control, revisa `face_fit.depth.views`, `face_fit.skipped` y `face_fit.blink_guard`. Este último indica que la apertura de párpados se mantuvo en el valor de la receta.

Se omiten giros menores de 10 grados y giros casi repetidos (diferencia menor de medio grado). Hace falta al menos un giro estimado de 18 grados. Si el detector encuentra varias caras o una vista incompatible, corrige esa foto y vuelve a ejecutar. Para ángulos conocidos usa por separado el flujo con `--yaw` y `--fit-views`. No mezcles los dos métodos.
