# Kits

Archivos oficiales gratuitos descargables dentro de la app para estudio.

La tienda de temas de SkylarHub lee `tienda.json` de este repositorio. Un paquete nuevo aparece en la app sin publicar una actualización.

## Subir un paquete

1. Crea un release con la etiqueta `nombre-v1` (por ejemplo, `cardiologia-v1`) y adjunta **un solo** archivo `.skylarhub`.
   La etiqueta, sin la versión, es el identificador del paquete y no se cambia después.
2. En unos minutos, la acción «Actualizar la tienda» lee el archivo y actualiza `tienda.json` y `portadas/`. Si algo falta (portada, descripción), lo avisa en la pestaña Actions.
3. En la app, con el modo de administración: Estudio › Tienda de temas › el paquete › **Publicar**. El servidor lo revisa y lo firma. Hasta entonces se ve en la tienda, pero nadie puede descargarlo.

**Versión nueva:** otro release con la misma etiqueta y el número siguiente (`cardiologia-v2`), y otra vez el paso 3.

Quien ya lo tenga conserva su avance, sus ediciones y sus tarjetas al actualizar. Las tarjetas se reconocen por su pregunta: puedes corregir, agregar o cambiar de lugar sin cuidar los ids.

**Retirar un paquete:** ponle `"oculto": true` en `ajustes.json`. Quien ya lo tiene lo conserva.

## Secciones de la tienda

Cada materia es una sección. Aparece sola con el primer paquete que la use.

Para anunciar una sección que todavía no tiene temas, crea su carpeta dentro de `secciones/`. En GitHub: **Add file › Create new file** y escribe `secciones/Derecho/seccion.json` con `{}` adentro. En unos minutos la app la muestra con el aviso «Próximamente». En cuanto publiques un paquete con esa materia, el aviso se cambia por el paquete.

Dentro de `seccion.json` todo es opcional:

```json
{
  "nombre": "Derecho",
  "descripcion": "Constitucional, penal y civil.",
  "mensaje": "Estamos preparando los primeros temas. Llegan en febrero.",
  "orden": 2
}
```

`orden` acomoda las secciones (1 va primero) y `"oculto": true` la quita. El nombre debe ser igual a la `materia` de los paquetes; mayúsculas y acentos no importan.

## Muestra

De cada paquete se guardan en `muestras/` la lista de temas y tres tarjetas, para que se vean en la app antes de obtenerlo. Se elige sola.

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

**Cifras en la descripción:** escribe `{temas}`, `{tarjetas}`, `{preguntas}` o `{imagenes}` y se llenan solas con lo que trae el archivo. `{temas}` es exacto; las demás se redondean hacia abajo a centenas, así que van con «más de». `\n\n` separa párrafos. Máximo 600 letras; en la lista de la tienda sólo se ven las tres primeras líneas.

`orden` lo pone al principio de la tienda (1 va primero). Sin él, salen primero los más nuevos.

**Portada:** cuadrada, 512 × 512 px, PNG o WEBP, 300 KB o menos.

**Varios íconos para elegir (opcional).** Mientras se descarga, la app hace la pregunta y usa el ícono elegido en la biblioteca de la persona. En la tienda siempre se ve `portada`. El contenido no cambia. Van de 2 a 6 opciones, con las mismas medidas que la portada:

```json
"iconos": {
  "pregunta": "¿Qué tipo de especialidad buscas?",
  "opciones": [
    { "id": "clinica", "nombre": "Clínica", "portada": "portadas/enarm-clinica.png" },
    { "id": "quirurgica", "nombre": "Quirúrgica", "portada": "portadas/enarm-quirurgica.png" }
  ]
}
```

El `id` de una opción no se cambia después: con él se recuerda lo que eligió cada quien. Para cambiar un dibujo sin subir una versión nueva del paquete, usa un nombre de archivo nuevo.

Para probar un archivo sin subirlo: `python3 herramientas/armar_tienda.py --local archivo.skylarhub --etiqueta nombre-v1`
