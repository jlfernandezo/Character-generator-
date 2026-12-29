# SMS2 · Ajustar la correa trasera de la cartera al abrigo

La proyección trasera del atlas pasaba por cuatro tramos rectos. Cuando hay abrigo, se usan 18 tramos y se mide la profundidad del panel ya deformado a lo largo de la diagonal. Se mantienen las UV dentro del mismo atlas y los anclajes de pecho y cadera.

## Reproducción

Comparación independiente con `main@f342f25` (PR 39). Usar una copia local de `tools/people/recetas/` de SMS2 y un directorio nuevo por ejecución.

```bash
python3 -B scripts/create.py --base "$RECETAS/gen_31-catalina.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-cartera-31"
```

## Comparación

Vistas en reposo rasterizadas directamente desde los GLB NPC con cámara ortográfica e iluminación fija, incluidos el albedo, las normales y el atlas ORM. La pose se revisó reimportando los GLB en Blender 4.3.2. La flexión de prueba gira el antebrazo izquierdo 42° desde el reposo. No se incorpora al GLB. Cada comparación aísla este cambio, por lo que se pueden ver defectos tratados en otras ramas.

### Catalina

Triángulos del NPC completo, de 13885 a 13893.

![Catalina · cartera](31-cartera.jpg)

![Catalina · frente](31-frente.jpg)

![Catalina · espalda](31-espalda.jpg)

![Catalina · flexion](31-flexion.jpg)
