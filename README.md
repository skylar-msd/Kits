# Kits

Archivos oficiales gratuitos descargables dentro de la app para estudio.

La tienda de temas de SkylarHub lee `tienda.json` de este repositorio. Un paquete nuevo aparece en la app sin publicar una actualización.

## Subir un paquete

1. Crea un release con la etiqueta `nombre-v1` (por ejemplo, `cardiologia-v1`) y adjunta **un solo** archivo `.skylarhub`.
   La etiqueta, sin la versión, es el identificador del paquete y no se cambia después.
2. En unos minutos, la acción «Actualizar la tienda» lee el archivo y actualiza `tienda.json` y `portadas/`. Si algo falta (portada, descripción), lo avisa en la pestaña Actions.
3. En la app, con el modo de administración: Estudio › Tienda de temas › el paquete › **Publicar**. El servidor lo revisa y lo firma. Hasta entonces se ve en la tienda, pero nadie puede descargarlo.

**Versión nueva:** otro release con la misma etiqueta y el número siguiente (`cardiologia-v2`), y otra vez el paso 3.

**Retirar un paquete:** ponle `"oculto": true` en `ajustes.json`. Quien ya lo tiene lo conserva.

## De dónde sale cada dato

Del propio paquete: nombre, portada (`portadaOficial`), materia, descripción e idioma (`ficha`), y el número de temas y tarjetas.

`ajustes.json` gana sobre el paquete. Sirve para corregir un texto o completar uno que no trae ficha:

```json
{
  "cardiologia": {
    "nombre": "Cardiología",
    "materia": "Medicina",
    "descripcion": "De qué trata, en una o dos frases.",
    "portada": "portadas/cardiologia.png",
    "orden": 1
  }
}
```

`orden` lo pone al principio de la tienda (1 va primero). Sin él, salen primero los más nuevos.

**Portada:** cuadrada, 512 × 512 px, PNG o WEBP, 300 KB o menos.

Para probar un archivo sin subirlo: `python3 herramientas/armar_tienda.py --local archivo.skylarhub --etiqueta nombre-v1`
