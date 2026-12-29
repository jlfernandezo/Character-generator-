# SMS2 · Conservar las vueltas y la caída de la bufanda

La malla anterior dejaba 35 triángulos para dos vueltas y la caída. Se evita el segundo muestreo de los anillos, se quitan las tapas solapadas y se da más peso a la bufanda en la reducción. La caída mide el ancho completo sobre el pecho. Al llevar cartera, la punta cae al lado opuesto de la correa.

## Reproducción

Comparación independiente con `main@f342f25` (PR 39). Usar una copia local de `tools/people/recetas/` de SMS2 y un directorio nuevo por ejecución.

```bash
python3 -B scripts/create.py --base "$RECETAS/gen_31-catalina.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-bufanda-31"
```

## Comparación

Vistas en reposo rasterizadas directamente desde los GLB NPC con cámara ortográfica e iluminación fija, incluidos el albedo, las normales y el atlas ORM. La pose se revisó reimportando los GLB en Blender 4.3.2. La flexión de prueba gira el antebrazo izquierdo 42° desde el reposo. No se incorpora al GLB. Cada comparación aísla este cambio, por lo que se pueden ver defectos tratados en otras ramas.

### Catalina

Triángulos del NPC completo, de 13885 a 13884.

![Catalina · bufanda](31-bufanda.jpg)

![Catalina · frente](31-frente.jpg)

![Catalina · espalda](31-espalda.jpg)

![Catalina · flexion](31-flexion.jpg)
