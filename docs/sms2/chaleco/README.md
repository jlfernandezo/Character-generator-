# SMS2 · Regularizar el ruedo del chaleco sobre la polera

La polera se ensanchaba hasta un 8,4 % a la altura del ruedo. Al llevar chaleco, la polera se recoge gradualmente y el borde del chaleco mantiene un radio mínimo suavizado alrededor del torso.

## Reproducción

Comparación independiente con `main@f342f25` (PR 39). Usar una copia local de `tools/people/recetas/` de SMS2 y un directorio nuevo por ejecución.

```bash
python3 -B scripts/create.py --base "$RECETAS/gen_21-manuel.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-chaleco-21"
```

## Comparación

Vistas en reposo rasterizadas directamente desde los GLB NPC con cámara ortográfica e iluminación fija, incluidos el albedo, las normales y el atlas ORM. La pose se revisó reimportando los GLB en Blender 4.3.2. La flexión de prueba gira el antebrazo izquierdo 42° desde el reposo. No se incorpora al GLB. Cada comparación aísla este cambio, por lo que se pueden ver defectos tratados en otras ramas.

### Manuel

Triángulos del NPC completo, de 13833 a 13834.

![Manuel · chaleco](21-chaleco.jpg)

![Manuel · frente](21-frente.jpg)

![Manuel · espalda](21-espalda.jpg)

![Manuel · flexion](21-flexion.jpg)
