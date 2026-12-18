# CX8: parches directos y manejador de excepciones

El diseño final de Windows 7 es **mixto**. Se modificaron los binarios para
evitar excepciones en los sitios optimizados; el manejador #UD residente quedó
como respaldo para los demás sitios y contextos admitidos.

| Componente/revisión | Tratamiento registrado |
| --- | --- |
| Kernel 486 de Windows 7, r4/RC4 | 66 sitios CAS64 con desvíos directos |
| Drivers del perfil 486, r6 RC2 | 342 sitios directos en 28 drivers |
| Candidatos conservados en los drivers | 42 sitios mantienen la ruta anterior y su admisión por #UD |
| Procesadores con ruta nativa admitida | CMPXCHG8B nativo, según selección de perfil/capacidades |

## Kernel

[finish_components.py](sources/windows7-486/finish_components.py) integra el
backend global #UD y, separadamente, los desvíos `direct_kernel_cx8`. El kernel
privado contiene las rutinas auxiliares: el sitio modificado llama a la ruta
admitida directamente, sin generar #UD en cada operación optimizada.

La identificación de esos 66 sitios corresponde a Windows 7. No debe mezclarse
con el inventario de 55 sitios del port anterior de Vista. Los bytes/RVA de la
revisión están en [OFFSETS.csv](tables/OFFSETS.csv), [LABELS.csv](tables/LABELS.csv)
y [PATCH-BYTES.csv](tables/PATCH-BYTES.csv), con identidades de los componentes.

## Drivers

[direct_driver_cas.py](sources/windows7-486/direct_driver_cas.py) añade código
y estado separados a los PE seleccionados. Cada imagen cachea su selección:
comprueba EFLAGS.ID antes de CPUID, la hoja disponible, la familia efectiva y
CX8. Cuando procede usa la instrucción nativa; la alternativa software solo
se admite bajo las condiciones documentadas de uniprocesador/no PAE, memoria
ordinaria de kernel, alineación, página, permisos y atributos de caché.

La implementación conserva sus comprobaciones, registros, IF y las banderas
especificadas por el contrato, incluido el tratamiento de ZF. No acredita
atomicidad general para SMP ni MMIO. El inventario y la justificación exacta
de cada sitio están en [R6-DIRECT-DRIVERS.md](R6-DIRECT-DRIVERS.md).

Los 42 candidatos sin transformación incluyen problemas de alineación PE,
falta de símbolos o límites de función verificados y siete sitios de
MSRPC/storvsc, que pueden paginar la imagen completa. No se añadió a estos
últimos un dispatcher cuyo estado pudiera desaparecer por paginación.
El backend residente conserva sus propias guardas y rutas de rechazo.

NDIS no recibió un parche CAS64 individual en el inventario retenido: no tenía
sitios CAS64 identificados allí. El fallo de NSI/NDIS durante la instalación
se resolvió mediante la corrección central de CAS64 de usuario.

## Rendimiento y CPUID son cuestiones distintas

La comparación de [BENCHMARK-CAS64.md](BENCHMARK-CAS64.md) midió un desvío
directo completo frente a pasar por #UD en un microbenchmark aislado DX4/86Box.
Su resultado 3.61–3.65x no es una medida del rendimiento global de Windows.
No se repitió el experimento para esta documentación.

El soporte [sin CPUID nativo](NO-CPUID.md) también combina comprobaciones
directas y un fallback #UD, pero esa explicación no significa que todas las
operaciones CX8 del kernel y drivers se ejecuten mediante excepciones.
