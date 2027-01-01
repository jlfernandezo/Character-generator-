# Apoyos de pie en Godot 4.5.1

Copia `standing/` al proyecto del juego. La exportación sigue usando `--npc --rig sms2`. El modificador se ejecuta después de la animación sobre los 53 huesos del rig game engine de MakeHuman. No edita los GLB, sus materiales, sus pesos ni las pistas. Al cambiar de LOD, vincula primero el nuevo Skeleton3D en el mismo coche. Sincroniza la fase del clip y la transformación. Llama a `nuevo.inherit_grips(anterior)` antes de retirar el modelo anterior. Si devuelve false, libera el anterior con `detach()` y deja que el nuevo vuelva a buscar.

## Contrato para cualquier vehículo

Usa un SupportSpace por instancia de vehículo, en metros locales, +Y arriba. El rig mira hacia −Z. Para Merval u otro juego con el mismo rig basta con definir la geometría local y el estado del pasajero.

```gdscript
const Grip = preload("res://standing/standing_grip.gd")
var space := Grip.Space.new()

func setup(frame: Node3D, sk: Skeleton3D) -> Grip:
    # Extremos útiles del segmento y capacidad en manos.
    space.add(Vector3(-0.8, 1.8, -0.3), Vector3(0.8, 1.8, -0.3), 0.018, 4)
    # Tramo inferior de una anilla como punto, con eje y normal hacia el usuario.
    var handle := Vector3(0.2, 1.65, -0.4)
    space.add(handle, handle, 0.016, 1, Vector3.RIGHT, Vector3.BACK)
    var grip := Grip.new()
    sk.add_child(grip)
    if not grip.bind(frame, space):
        grip.queue_free()
        return null
    return grip
```

Registra la geometría una vez, antes de vincular a los pasajeros. Para un segmento, el eje se deriva de los extremos. Una normal nula admite ambos lados. Reserva 13 cm entre centros. La búsqueda local compara posiciones cada 15 cm cerca del hombro. Al acelerar por encima de 1,25 m/s² busca una segunda mano si está libre, y por debajo de 0,8 vuelve a una. Si faltan apoyos conserva el clip con una inclinación amortiguada del tronco. La aproximación dura unos 0,48 s, la liberación 0,42 s y los reintentos se espacian 0,18 s.

- Actualiza `grip.standing`, `grip.acceleration` en m/s² locales y `grip.occupied` antes del modificador. Combina `Grip.LEFT | Grip.RIGHT` para las dos ocupadas. Si cambia de actividad, anticipa la liberación antes de mostrar un objeto. Una mano ocupada cede inmediatamente el control a la animación.
- Registra asientos, bolsos voluminosos y otros obstáculos en `space.obstacles` como AABB locales. Actualiza `space.bodies[id]` con dos centros y el radio de la cápsula de cada vecino. Usa `grip.get_instance_id()` como id propio. Llama a `detach()` al reciclar o desactivar, incluso con animación suspendida.
- Comprueba `space.can_stand(id, pies, altura, piso, radio)` antes de asignar una plaza. Si falla, el movimiento del juego debe buscar otra plaza válida. El modificador no traslada al pasajero ni modifica los pies. Una mala altura de origen o un clip con deslizamiento necesitan corrección en la locomoción.

## Cambios propuestos en SMS2, pendientes de autorización

Referencia de solo lectura `0dedca89203c98c753f6ec4fef52d93812fff787`. En `game/scripts/passengers.gd`, durante `setup`, crea un adaptador por coche después de llenar `salones`. No lo compartas aunque dos coches compartan el mismo Salon. En `_spawn` guarda el Skeleton3D encontrado después de `poses.fit`. Vincúlalo una vez tras entrar al coche, también para los pasajeros que ya vienen a bordo. La rama que asigna la plaza marca al pasajero como aboard antes de que termine de caminar.

```gdscript
const Supports = preload("res://standing/sms2.gd")
# setup, dentro del bucle por coche
apoyos.append(Supports.new(cars[j], salones[j].barras, Fleet.floor_y()))
# tras colocar o reparentar al pasajero
p.grip = apoyos[p.car].attach(sk)
# en _update, después de avanzar el trayecto y giro de cada pasajero
if p.get("grip"):
    apoyos[p.car].sync(p.grip, p, slots[p.car][p.slot], aceleracion_local, manos_ocupadas)
```

En `game/scripts/main.gd`, junto a `passengers.update`, pasa la aceleración de `game/scripts/train.gd` (`train.accel`) proyectada sobre el sentido de avance en cada coche, típicamente `Vector3.FORWARD * train.accel`. Revisa el signo en coches invertidos. Al anunciar la bajada, pon `standing = false` antes de caminar y deja correr el modificador hasta que libere. Retíralo antes de devolver el NPC al andén. Sincroniza también la ocupación de viajeros en tránsito y sentados, incluidos los que duermen por distancia.

`game/scripts/passenger_layout.gd` ya entrega `barras` en X,Z. No inviertas Z otra vez. Conserva sus plazas revisadas y sus rutas. Antes de vincular pasajeros, corrige cada centro redondeado con `refine_vertical(indice, centro_xz, radio, y_min, y_max)`. Los límites Y absolutos del coche describen el tramo útil para el centro de la mano. Sin esta corrección, el adaptador supone un tramo vertical continuo 1,04–1,60 m sobre el piso y radio 20 mm. Verifica cada modelo antes de activar, especialmente tubos cortos y grupos de tres. Añade extremos reales de horizontales y anillas y cajas de asiento desde la geometría de cada flota. Varias plazas del AS-02 quedan lejos de los postes. No se generan apoyos imaginarios. No hace falta editar los clips ni `passenger_poses.gd`.

## Reproducir

Desde la raíz, con Godot 4.5.1 en PATH y una carpeta nueva por presupuesto:

```sh
python -B scripts/create.py --preset tomas --npc --rig sms2 --triangles 8000 --out salida8
# Opcional, sobre una copia del GLB, con una copia local autorizada de SMS2
mkdir -p salida-clips
cp salida8/Tomas-8000-npc.glb salida-clips/
blender -b -P ../SMS2/tools/people/mocap.py -- "$PWD/../SMS2/tools/people/cmu" "$PWD/salida-clips" Tomas-8000-npc
npc="$PWD/salida-clips/Tomas-8000-npc.glb"
godot --headless --path godot --script test_grip.gd -- "$npc"
godot --headless --path godot --script test_contact.gd -- "$npc"
godot --headless --fixed-fps 60 --path godot --script test_runtime.gd -- "$npc"
godot --headless --path godot --script benchmark.gd -- "$npc"
godot --headless --path godot --script test_sweep.gd -- "$npc"
# Repite la exportación y el agregado de clips para el segundo LOD
godot --headless --path godot --script test_transfer.gd -- "$npc" "$PWD/salida-clips/Tomas-14000-npc.glb"
```

Se probaron Inés (162 cm) y Tomás (187 cm), 8k y 14k, clips reposo, esperar y celular completos a 60 Hz. El test de contacto muestrea la distancia firmada de los vértices de piel deformados a un cilindro ideal durante 72 cuadros a 24 Hz, en la posición relativa de una plaza del NS-74. No mide triángulos contra el coche completo. El benchmark excluye animación base, importación, dibujo y preparación de obstáculos.

### Barrido y cambio de LOD

`test_sweep.gd` proyecta los triángulos de la mano sobre XZ a 120 Hz. Para cada triángulo, calcula la envolvente convexa de los seis vértices de dos muestras consecutivas y su distancia al eje menos el radio. Este límite conservador incluye los puntos intermedios si los vértices se desplazan linealmente. Puede indicar un posible cruce que no ocurre. No cubre arcos arbitrarios entre muestras. Las regiones se clasifican por el hueso de mayor peso de cada vértice y la mayoría dentro de cada cara. Se informa la menor separación en milímetros por región durante el agarre. La palma corresponde a la región del hueso hand, incluido el dorso. El ensayo controla ambas manos con cilindros de 34 y 38 mm. Requiere los clips de SMS2.

`test_transfer.gd` pone dos pasajeros en un mismo espacio. Comprueba las reservas durante el cambio de LOD, el brazo del celular y el reservado para una bolsa, la liberación anticipada y la mezcla hacia caminar o sentarse. Son clips reproducidos en el lugar. La posición del asiento, los pasos y el desplazamiento de cadera los resuelve el juego.

### Ensayo local del NS-74

Se cargó el GLB de cabeza en un proyecto aislado con cuatro pasajeros simultáneos. Dos usaron plazas revisadas del salón y dos posiciones experimentales junto a los accesos. Las cámaras y la iluminación son de prueba. Se simularon +1,4 y −1,6 m/s² y un cambio de 8k a 14k a los 1,25 s. Las cajas del celular y las bolsas representan volumen ocupado. No se reprodujo el comportamiento de los accesorios del juego.

Se midieron los postes en la malla cromada, con secciones de 12 y 14 lados y diámetros de 34 y 38 mm. Se ajustaron los centros locales a la sección real. El análisis externo de las cuatro manos usó los polígonos de cada poste y el mismo principio de barrido que la prueba sintética. No detectó cruces durante 360 muestras por viajero, con cada LOD analizado por separado. En una pose estable de cada LOD las distancias por región fueron de 0,62 a 5,05 mm. El ajuste es aproximado y no certifica contacto simultáneo de todos los dedos. Se comprobaron los triángulos de los cuerpos frente a las superficies naranjas de los asientos en cada muestra y las manos de apoyo frente al volumen principal de los accesorios. El barrido continuo solo se aplicó a mano y poste, sin interpolar entre topologías distintas.

Queda pendiente probar dentro del juego el recorrido de abordaje y descenso, el asiento ajustado, los accesorios definitivos, las pausas por distancia y la geometría de cada flota. Los límites geométricos de hombro, muñeca y codo y las cápsulas de ocupación no sustituyen una prueba con todas las prendas, proporciones y obstáculos.
