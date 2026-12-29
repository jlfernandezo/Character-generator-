# SMS2 · Propuesta opcional de primer plano para cara, pelo y manos

Solo para revisión. El modo normal queda intacto. La propuesta da más espacio del atlas al rostro y las manos, protege los dedos durante la reducción y añade hebras en el nacimiento y los mechones. Se prueba únicamente en Catalina. Para reproducirla, anteponer `SMS2_CLOSE_PREVIEW=1` al comando de la propuesta. No activar en lote sin revisión. El contorno de los labios se define mejor. Las puntas y las uñas aún son angulosas y el pelo mantiene un volumen compacto. No recomiendo activar esta variante de forma general.

## Reproducción

Comparación independiente con `main@f342f25` (PR 39). Usar una copia local de `tools/people/recetas/` de SMS2 y un directorio nuevo por ejecución.

```bash
SMS2_CLOSE_PREVIEW=1 python3 -B scripts/create.py --base "$RECETAS/gen_31-catalina.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-detalle-31"
```

## Comparación

Vistas en reposo rasterizadas directamente desde los GLB NPC con cámara ortográfica e iluminación fija, incluidos el albedo, las normales y el atlas ORM. La pose se revisó reimportando los GLB en Blender 4.3.2. La flexión de prueba gira el antebrazo izquierdo 42° desde el reposo. No se incorpora al GLB. Cada comparación aísla este cambio, por lo que se pueden ver defectos tratados en otras ramas.

### Catalina

Triángulos del NPC completo, de 13885 a 13886.

![Catalina · detalle](31-detalle.jpg)

![Catalina · mano](31-mano.jpg)

![Catalina · frente](31-frente.jpg)

![Catalina · espalda](31-espalda.jpg)

![Catalina · flexion](31-flexion.jpg)
