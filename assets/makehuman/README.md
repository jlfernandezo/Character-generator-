# Muestras de MakeHuman

Las muestras locales generadas por `scripts/setup_makehuman.py` en esta carpeta proceden de la malla base de MakeHuman (base.obj, edición de septiembre de 2020) y de las selecciones **CC0** del [catálogo de MakeHuman Community](https://files.makehumancommunity.org/asset_packs/). Se usaron los ZIP con sufijo `_cc0.zip`, por ejemplo [skins01](https://files.makehumancommunity.org/asset_packs/skins01/skins01_cc0.zip). Las fotos del detector se procesan aparte y nunca son entradas de estas muestras.

| Archivos | Origen y conversión |
|---|---|
| depth.jpg | Proyección frontal suavizada de la profundidad de la malla base. |
| female.jpg | skins01, Toigo Light Skin Female Freckles (32 %) y OnlyTheGhosts Young Eurasian Female (68 %). Proyección facial normalizada sobre la malla base. |
| male.jpg | skins02, Mindfront Skin Male African Middleage (62 %) y Toigo Light Skin Male Freckles (38 %). Mismo proceso. |
| strands.jpg | hair01, Cortu Short Messy Hair, intensidad del difuso. |
| beard.jpg | bodyparts05, WDG Scruffy Beard, opacidad de beard2_texture-SMUDGE2.png. |
| eyebrows01.jpg, eyebrows03.jpg, eyelashes01.jpg | eyebrows01 y eyelashes01, modelos de Mindfront rasterizados como máscaras. |
| knit.jpg | shirts01, Toigo Fisherman Sweater, muestra de shirt-knit.png. |
| wool.jpg, cargo.jpg | pants01, Toigo Wool Pants y Cortu Cargo, muestras de tejido. |

La gorra usa proporciones del perfil de Toigo Baseball Hat (hats01) en geometría propia. Se omiten gráficos y marcas. Los mapas se combinan con el color de la receta en el generador. No se necesita instalar MakeHuman.

## Prendas CC0

- `sections.npz` contiene secciones normalizadas de Toigo Basic Tucked T-Shirt, Toigo Fisherman Sweater (shirts01), Cortu Cargo Pants y Cortu Jeans Shorts (pants01).
- `jersey.jpg` y `mesh.jpg` usan muestras de Toigo Basic Tucked T-Shirt y Namuhekam Male Polo Shirt (shirts01). La segunda se usa para el chaleco de alta visibilidad.
- `denim.jpg` usa Cortu Jeans Shorts (pants01).
- `cap.jpg` se recorta en un panel liso de la gorra de Margaret Toigo (hats01). Los puntos del borde de su visera se adaptan a los anclajes de la copa en `scripts/atlas.py`. Las costuras se calculan en las UV de la visera.
