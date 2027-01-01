# Apoyos de pie en Godot 4.5.1

Copia `standing/` al proyecto del juego. La exportación sigue usando `--npc --rig sms2`. El modificador se ejecuta después de la animación sobre los 53 huesos del rig game engine de MakeHuman. No edita los GLB, sus materiales, sus pesos ni las pistas. Al cambiar de LOD con otro Skeleton3D libera el modificador anterior y vincula el nuevo.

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

`game/scripts/passenger_layout.gd` ya entrega `barras` en X,Z. No inviertas Z otra vez. Conserva sus plazas revisadas y sus rutas. El adaptador supone un tramo vertical continuo 1,04–1,60 m sobre el piso y radio 20 mm. Verifica cada modelo antes de activar, especialmente tubos cortos y grupos de tres. Añade extremos reales de horizontales y anillas y cajas de asiento desde la geometría de cada flota. Varias plazas del AS-02 quedan lejos de los postes. No se generan apoyos imaginarios. No hace falta editar los clips ni `passenger_poses.gd`.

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
```

Se probaron Inés (162 cm) y Tomás (187 cm), 8k y 14k, clips reposo, esperar y celular completos a 60 Hz. El test de contacto muestrea la distancia firmada de los vértices de piel deformados a un cilindro ideal durante 72 cuadros a 24 Hz, en la posición relativa de una plaza del NS-74. No mide triángulos contra el coche completo. El benchmark excluye animación base, importación, dibujo y preparación de obstáculos.

El ensayo visual cargó el GLB de cabeza NS-74 en un proyecto aislado, piso 1,05 m, plaza (0, 1,05, −3,14), rumbo 0 y poste (0,28, −3,52). Las cámaras del salón y cabina y la iluminación se colocaron para la prueba. La aceleración fue simulada. Sigue pendiente validar el juego completo, sus pausas por distancia, accesorios y geometría de cada tren. La IK limita alcance y flexión por geometría y orienta el codo hacia fuera. La apertura de los dedos está calibrada para tubos de 40 mm de diámetro. Las cápsulas y cajas son aproximaciones y no garantizan ausencia de cruces durante todas las transiciones.
