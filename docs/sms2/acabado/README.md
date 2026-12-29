# SMS2 · Diferenciar tejido y piel en el material horneado

La tela recibe un grano orientado y más contraste en pliegues. El atlas ORM limita el brillo de piel y tejido por separado y conserva la respuesta de ojos, metal y cintas reflectantes. El acabado sigue usando el mismo atlas de 1024 px y un material opaco. La diferencia se aprecia en el tejido, especialmente en el chaleco. Se conserva la forma original del rostro y la silueta del pelo, que aún se ven estilizadas.

## Reproducción

Comparación independiente con `main@f342f25` (PR 39). Usar una copia local de `tools/people/recetas/` de SMS2 y un directorio nuevo por ejecución.

```bash
python3 -B scripts/create.py --base "$RECETAS/gen_21-manuel.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-acabado-21"
python3 -B scripts/create.py --base "$RECETAS/gen_31-catalina.json" --npc --rig sms2 --detail low --triangles 14000 --out "salida-acabado-31"
```

## Comparación

Vistas en reposo rasterizadas directamente desde los GLB NPC con cámara ortográfica e iluminación fija, incluidos el albedo, las normales y el atlas ORM. La pose se revisó reimportando los GLB en Blender 4.3.2. La flexión de prueba gira el antebrazo izquierdo 42° desde el reposo. No se incorpora al GLB. Cada comparación aísla este cambio, por lo que se pueden ver defectos tratados en otras ramas.

### Manuel

Triángulos del NPC completo, de 13833 a 13833.

![Manuel · acabado](21-acabado.jpg)

![Manuel · frente](21-frente.jpg)

![Manuel · espalda](21-espalda.jpg)

![Manuel · flexion](21-flexion.jpg)

### Catalina

Triángulos del NPC completo, de 13885 a 13885.

![Catalina · acabado](31-acabado.jpg)

![Catalina · frente](31-frente.jpg)

![Catalina · espalda](31-espalda.jpg)

![Catalina · flexion](31-flexion.jpg)
