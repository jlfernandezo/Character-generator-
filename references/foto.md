# Transferir detalles de piel desde una foto frontal

Usa una foto propia o con permiso de uso. La fotografía se procesa localmente. El resultado conserva la forma de la cabeza, el tono base de la receta, los labios y los ojos del personaje. La opción añade variaciones de color y luminosidad de la piel al mapa de pigmentación existente. El relieve y la rugosidad siguen siendo procedurales.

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

El informe de control registra `skin_photo: true`. La receta exportada omite la referencia, su ruta y sus puntos. Para repetir el resultado conserva en privado el JSON, la imagen y la máscara y vuelve a indicar `--skin-photo` junto a `--base`. Los archivos Blender y GLB contienen la textura derivada y pueden conservar rasgos identificables.

## Obtener los puntos automáticamente

El detector opcional se ejecuta en un proceso separado. Se probó con Python 3.12 en Linux. Instala sus dependencias en un entorno aparte para conservar las versiones de NumPy y SciPy del generador.

```bash
python3.12 -m venv .venv-foto
.venv-foto/bin/python -m pip install mediapipe==0.10.21 Pillow scipy
.venv-foto/bin/python scripts/detect_face.py retrato.jpg --mask piel.png --out referencia.json
```

Omite `--mask piel.png` si no necesitas excluir elementos. El modelo de MediaPipe Face Mesh incluido en esa versión procesa la foto localmente y requiere un solo rostro. El JSON conserva rutas relativas, centros del iris, base nasal, punto medio entre labios y pares de puntos para medir proporciones. El detector no sobrescribe un archivo existente.

Revisa los puntos antes de usar la referencia con `--skin-photo`. La mirada lateral, la barba, los reflejos en anteojos y los gestos pueden desplazar las marcas. Corrige el JSON a mano cuando sea necesario. Guarda el JSON y las fotos fuera del repositorio.

## Ajustar la geometría a la referencia

Para una toma frontal neutra, con la mirada a cámara, usa el JSON completo del detector. Esta segunda etapa funciona en el entorno habitual del generador y solo necesita las medidas del JSON.

```bash
python -B scripts/create.py --preset mateo --finish natural --face-rig basic --fit-face referencia.json --demo --portrait --triangles 80000 30000 --out ajustado
```

Añade `--skin-photo referencia.json` para transferir también el pigmento. El ajuste geométrico por sí solo no abre la foto. Es posible partir de una receta existente con `--base` en lugar de un preset. La receta de salida contiene los valores ajustados y se reutiliza sin volver a aplicar el ajuste.

El generador normaliza seis medidas por la separación de los iris y busca una aproximación en proyección frontal ortográfica. Prueba puntos de la cabeza con las mismas deformaciones que usa la malla. Ajusta tamaño ocular, descenso de párpados, ancho y altura nasal, ancho y altura de la boca y longitud del tercio medio. El cambio máximo por ejecución es de 0.055 por control, excepto los párpados, que pueden variar 0.10. Los límites del catálogo siguen vigentes. Si fijas un control en la línea de comandos, por ejemplo `--eye-size 1.0`, queda bloqueado.

El campo `face_fit.changed` del informe enumera los controles modificados. Si la boca está abierta o es muy ancha, `expression_guard` limita el ajuste al tamaño ocular y a la nariz. Es una heurística y puede activarse también en una boca naturalmente ancha. Conserva la forma de la mandíbula y el mentón. Revisa el resultado con expresiones y en tres cuartos. Una sola foto no determina la profundidad de la cara, y la perspectiva de una selfie puede sesgar las medidas.
