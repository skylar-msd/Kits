#!/usr/bin/env python3
"""
Arma tienda.json: el catálogo que lee la tienda de temas de SkylarHub.

Recorre los releases de este repositorio. De cada archivo .skylarhub saca el nombre, la ficha (materia, descripción), la
portada, y cuenta temas y tarjetas. Lo que ponga ajustes.json gana sobre lo que diga el paquete.

  - El identificador sale de la etiqueta del release, sin la versión: "enarm-v2" es la versión nueva de "enarm".
  - Las secciones de la tienda son las materias de los paquetes, más las carpetas de secciones/: una carpeta sin paquetes sale
    como «próximamente». Dentro puede llevar un seccion.json: {"nombre", "descripcion", "mensaje", "orden", "oculto"}.
  - De cada paquete se guarda en muestras/ la lista de temas y tres tarjetas, para verlas en la app antes de obtenerlo.
  - De cada identificador cuenta el release más reciente. Los borradores y las versiones preliminares no salen.

Uso:  python3 herramientas/armar_tienda.py                      (lo corre solo GitHub al crear un release)
      python3 herramientas/armar_tienda.py --local archivo.skylarhub --etiqueta enarm-v1    (probar sin subir nada)
Sólo usa la biblioteca estándar de Python 3.9 o posterior.
"""
import argparse, hashlib, io, json, os, re, struct, sys, urllib.request, zipfile
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get('GITHUB_REPOSITORY') or 'skylar-msd/Kits'
MARCA = 'skylarhub-img:'
MAX_PORTADA = 600 * 1024
CAMPOS_AJUSTES = ('nombre', 'materia', 'descripcion', 'idioma', 'orden', 'oculto', 'portada')


def aviso(texto):
    print(('::warning::' if os.environ.get('GITHUB_ACTIONS') else 'AVISO: ') + texto)


def leer_json(ruta, vacio):
    try:
        with open(os.path.join(RAIZ, ruta), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return vacio


def pedir(url, json_=True):
    cab = {'User-Agent': 'armar-tienda', 'Accept': 'application/vnd.github+json' if json_ else 'application/octet-stream'}
    if os.environ.get('GITHUB_TOKEN') and url.startswith('https://api.github.com/'):
        cab['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=300) as r:
        cuerpo = r.read()
    return json.loads(cuerpo) if json_ else cuerpo


def id_de_etiqueta(etiqueta):
    sin = re.sub(r'[-_.]?v?\d+(\.\d+)*$', '', etiqueta, flags=re.I)
    ident = re.sub(r'^-+|-+$', '', re.sub(r'[^a-z0-9]+', '-', sin.lower()))[:40]
    return ident if len(ident) >= 3 else None


def medidas(datos):
    """(extensión, ancho, alto) de un PNG, JPG o WEBP; None si no es ninguno."""
    if datos[:8] == b'\x89PNG\r\n\x1a\n':
        return ('png', *struct.unpack('>II', datos[16:24]))
    if datos[:4] == b'RIFF' and datos[8:12] == b'WEBP':
        tipo = datos[12:16]
        if tipo == b'VP8X':
            return 'webp', 1 + int.from_bytes(datos[24:27], 'little'), 1 + int.from_bytes(datos[27:30], 'little')
        if tipo == b'VP8 ':
            a, b = struct.unpack('<HH', datos[26:30])
            return 'webp', a & 0x3FFF, b & 0x3FFF
        if tipo == b'VP8L':
            n = int.from_bytes(datos[21:25], 'little')
            return 'webp', (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
    if datos[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(datos):
            if datos[i] != 0xFF:
                i += 1
                continue
            m = datos[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                alto, ancho = struct.unpack('>HH', datos[i + 5:i + 9])
                return 'jpg', ancho, alto
            i += 2 + struct.unpack('>H', datos[i + 2:i + 4])[0]
    return None


def contar(item):
    if item.get('tipo') == 'carpeta':
        partes = [contar(h) for h in item.get('hijos') or []]
        return sum(p[0] for p in partes), sum(p[1] for p in partes)
    return 1, sum(len(m.get('tarjetas') or []) for m in item.get('mazosFlashcards') or [] if isinstance(m, dict))


def plano(texto):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>|\*\*|__', '', str(texto or ''))).strip()


def cifras(raiz, temas, tarjetas):
    """Lo que se puede escribir en una descripción: {temas} exacto; {tarjetas}, {preguntas} (de opción múltiple, sin repetir) e
    {imagenes} (tarjetas con imagen) hacia abajo, a centenas. Así el texto no se queda viejo ni promete de más cuando sale otra versión."""
    preguntas, con_imagen = set(), []

    def juntar(x):
        for h in x.get('hijos') or []:
            juntar(h)
        for m in x.get('mazosFlashcards') or []:
            preguntas.update(plano(c.get('termino')) for c in m.get('tarjetas') or [] if c.get('tipo') == 'cuestionario')
            con_imagen.extend(1 for c in m.get('tarjetas') or [] if c.get('imagenAnverso') or c.get('imagenReverso'))

    juntar(raiz)

    def centenas(n):
        return f'{n // 100 * 100 if n >= 100 else n:,}'.replace(',', '\u00a0')

    return {'{temas}': str(temas), '{tarjetas}': centenas(tarjetas), '{preguntas}': centenas(len(preguntas)), '{imagenes}': centenas(len(con_imagen))}


def armar_muestra(raiz):
    """{temas: [{seccion, nombres}], tarjetas: [{pregunta, respuesta}]}. Las tres tarjetas salen de partes distintas del paquete."""
    grupos, buenas = [], []

    def temas_de(x):
        return [x] if x.get('tipo') != 'carpeta' else [t for h in x.get('hijos') or [] for t in temas_de(h)]

    sueltos = []
    for h in raiz.get('hijos') or []:
        temas = temas_de(h)
        nombres = [plano(t.get('nombre'))[:90] for t in temas]
        if h.get('tipo') == 'carpeta':
            grupos.append({'seccion': plano(h.get('nombre'))[:90], 'nombres': nombres})
        else:
            sueltos += nombres
        buenas.append([
            {'pregunta': plano(c.get('termino')), 'respuesta': plano(c.get('definicion'))}
            for t in temas for m in t.get('mazosFlashcards') or [] for c in m.get('tarjetas') or []
            if c.get('tipo') == 'clasica' and not c.get('imagenAnverso') and not c.get('imagenReverso') and not c.get('textoCaso')
            and 20 <= len(plano(c.get('termino'))) <= 110 and 25 <= len(plano(c.get('definicion'))) <= 170
        ])
    if sueltos:
        grupos.append({'seccion': '', 'nombres': sueltos})
    buenas = [b for b in buenas if b]
    elegidas = []
    for i in range(3):
        if len(buenas) >= 3:
            b = buenas[(i * (len(buenas) - 1)) // 2]
            elegidas.append(b[len(b) // 2])
        else:
            todas = [c for b in buenas for c in b]
            if len(todas) > i:
                elegidas.append(todas[(i * len(todas)) // 3])
    return {'temas': grupos, 'tarjetas': elegidas}


def guardar_muestra(ident, raiz):
    ruta = f'muestras/{ident}.json'
    os.makedirs(os.path.join(RAIZ, 'muestras'), exist_ok=True)
    with open(os.path.join(RAIZ, ruta), 'w', encoding='utf-8') as f:
        json.dump(armar_muestra(raiz), f, ensure_ascii=False, separators=(',', ':'))
    return ruta


def leer_secciones():
    """Las carpetas de secciones/, en orden. Basta con que la carpeta exista (GitHub pide que tenga algún archivo)."""
    base, salida = os.path.join(RAIZ, 'secciones'), []
    for carpeta in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if not os.path.isdir(os.path.join(base, carpeta)) or carpeta.startswith('.'):
            continue
        try:
            x = leer_json(f'secciones/{carpeta}/seccion.json', {})
            x = x if isinstance(x, dict) else {}
        except ValueError as err:
            aviso(f'secciones/{carpeta}/seccion.json tiene un error de escritura ({err}); se usa sólo el nombre de la carpeta')
            x = {}
        if x.get('oculto') is True:
            continue
        s = {'nombre': plano(x.get('nombre') or carpeta)[:40]}
        s.update({k: plano(x[k])[:300] for k in ('descripcion', 'mensaje') if x.get(k)})
        orden = x.get('orden')
        salida.append((orden if isinstance(orden, (int, float)) else 10 ** 9, s))
    return [s for _, s in sorted(salida, key=lambda y: (y[0], y[1]['nombre'].lower()))]


def leer_paquete(datos):
    """(sobre, portada en bytes o None) de un .skylarhub, sea ZIP o JSON."""
    if datos[:2] != b'PK':
        return json.loads(datos), None
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        sobre = json.loads(z.read('paquete.json'))
        marca = str(sobre.get('item', {}).get('portadaOficial') or '')
        portada = None
        if marca.startswith(MARCA):
            nombre = marca[len(MARCA):]
            ruta = next((n for n in z.namelist() if n.split('/')[-1] == nombre), None)
            portada = z.read(ruta) if ruta else None
            if portada is None:
                aviso(f'el paquete dice que su portada es {nombre}, pero no la trae')
        return sobre, portada


def guardar_portada(ident, datos):
    m = medidas(datos)
    if not m:
        aviso(f'{ident}: la portada no es PNG, JPG ni WEBP')
        return None
    ext, ancho, alto = m
    if ancho != alto:
        aviso(f'{ident}: la portada mide {ancho}x{alto}; debe ser cuadrada (512x512)')
    if len(datos) > MAX_PORTADA:
        aviso(f'{ident}: la portada pesa {len(datos) // 1024} KB y el máximo es {MAX_PORTADA // 1024}; no se usa')
        return None
    ruta = f'portadas/{ident}.{ext}'
    os.makedirs(os.path.join(RAIZ, 'portadas'), exist_ok=True)
    with open(os.path.join(RAIZ, ruta), 'wb') as f:
        f.write(datos)
    return ruta


def leer_iconos(ident, x):
    """Los íconos para elegir ({pregunta, opciones: [{id, nombre, portada}]}) sin los que no sirven; None si quedan menos de dos."""
    if not x:
        return None
    buenas = []
    for o in x.get('opciones') or []:
        ruta = os.path.join(RAIZ, str(o.get('portada') or 'falta'))
        if not re.fullmatch(r'[a-z0-9-]{1,30}', str(o.get('id') or '')) or not o.get('nombre'):
            aviso(f'{ident}: un ícono necesita "id" (minúsculas, números y guiones) y "nombre"')
        elif not os.path.isfile(ruta):
            aviso(f"{ident}: no existe la imagen del ícono {o['id']} ({o.get('portada')})")
        else:
            with open(ruta, 'rb') as f:
                m = medidas(f.read())
            if not m or m[1] != m[2]:
                aviso(f"{ident}: el ícono {o['id']} debe ser PNG, JPG o WEBP, y cuadrado (512x512)")
            if m:
                buenas.append({k: o[k] for k in ('id', 'nombre', 'portada')})
    if len(buenas) < 2:
        aviso(f'{ident}: hacen falta al menos dos íconos para que la app pregunte')
        return None
    return {'pregunta': x.get('pregunta') or 'Elige su ícono', 'opciones': buenas}


def entrada(ident, datos, enlace, fecha, ajustes):
    sobre, portada = leer_paquete(datos)
    if sobre.get('formato') != 'skylarhub' or sobre.get('item', {}).get('tipo') != 'carpeta':
        raise ValueError('no es un paquete de SkylarHub con una carpeta')
    raiz = sobre['item']
    ficha = raiz.get('ficha') if isinstance(raiz.get('ficha'), dict) else {}
    temas, tarjetas = contar(raiz)
    e = {
        'id': ident,
        'nombre': raiz.get('nombre') or ident,
        'materia': ficha.get('materia') or '',
        'descripcion': ficha.get('descripcion') or '',
        'idioma': ficha.get('idioma') or 'es',
        'portada': guardar_portada(ident, portada) if portada else None,
        'temas': temas,
        'tarjetas': tarjetas,
        'muestra': guardar_muestra(ident, raiz),
        'bytes': len(datos),
        'sha256': hashlib.sha256(datos).hexdigest(),
        'formato': sobre.get('version') or 1,
        'enlace': enlace,
        'fecha': fecha,
    }
    propios = ajustes.get(ident) or {}
    e.update({k: propios[k] for k in CAMPOS_AJUSTES if propios.get(k) not in (None, '')})
    for marca, valor in cifras(raiz, temas, tarjetas).items():
        e['descripcion'] = e['descripcion'].replace(marca, valor)
    if len(e['descripcion']) > 600:
        aviso(f"{ident}: la descripción pasa de 600 letras; la app corta el resto")
    if e['portada'] and not os.path.exists(os.path.join(RAIZ, e['portada'])):
        aviso(f"{ident}: no existe {e['portada']}")
        e['portada'] = None
    iconos = leer_iconos(ident, propios.get('iconos'))
    if iconos:
        e['iconos'] = iconos
    for campo in ('materia', 'descripcion', 'portada'):
        if not e[campo]:
            aviso(f'{ident}: falta {campo}. Ponla en el paquete o en ajustes.json')
    return e


def de_releases(ajustes, anterior):
    vistos, salida, pagina = set(), [], 1
    while True:
        tanda = pedir(f'https://api.github.com/repos/{REPO}/releases?per_page=100&page={pagina}')
        for r in sorted(tanda, key=lambda x: x.get('published_at') or '', reverse=True):
            if r['draft'] or r['prerelease']:
                continue
            archivos = [a for a in r['assets'] if a['name'].lower().endswith('.skylarhub')]
            ident = id_de_etiqueta(r['tag_name'])
            if not archivos or not ident or ident in vistos:
                continue
            if len(archivos) > 1:
                aviso(f"{r['tag_name']}: tiene {len(archivos)} archivos .skylarhub; va uno por release. Se usa {archivos[0]['name']}")
            a = archivos[0]
            try:
                salida.append(entrada(ident, pedir(a['browser_download_url'], False), a['browser_download_url'], (a.get('updated_at') or r['published_at'])[:10], ajustes))
                vistos.add(ident)
            except Exception as err:  # un paquete dañado no debe borrar a los demás de la tienda
                aviso(f"{r['tag_name']}: no se pudo leer ({err})")
                if ident in anterior:
                    salida.append(anterior[ident])
                    vistos.add(ident)
        if len(tanda) < 100:
            return salida
        pagina += 1


def main():
    ap = argparse.ArgumentParser(description='Arma el catálogo de la tienda de temas.')
    ap.add_argument('--local', help='un .skylarhub de esta computadora, en vez de los releases')
    ap.add_argument('--etiqueta', help='con --local: la etiqueta que tendrá su release, p. ej. enarm-v1')
    A = ap.parse_args()
    ajustes = leer_json('ajustes.json', {})
    viejo = leer_json('tienda.json', {})
    anterior = {p['id']: p for p in viejo.get('paquetes', [])}
    if A.local:
        ident = id_de_etiqueta(A.etiqueta or '')
        if not ident:
            ap.error('--local necesita --etiqueta, p. ej. enarm-v1')
        with open(A.local, 'rb') as f:
            datos = f.read()
        enlace = f'https://github.com/{REPO}/releases/download/{A.etiqueta}/{os.path.basename(A.local)}'
        anterior[ident] = entrada(ident, datos, enlace, datetime.now(timezone.utc).strftime('%Y-%m-%d'), ajustes)
        paquetes = list(anterior.values())
    else:
        paquetes = de_releases(ajustes, anterior)
    # Primero los que tengan "orden" en ajustes.json (de menor a mayor); luego, los más nuevos.
    paquetes.sort(key=lambda p: p['nombre'])
    paquetes.sort(key=lambda p: p['fecha'], reverse=True)
    paquetes.sort(key=lambda p: p.get('orden') if isinstance(p.get('orden'), (int, float)) else 10 ** 9)
    secciones = leer_secciones()
    if viejo.get('paquetes') == paquetes and viejo.get('secciones', []) == secciones:
        print('Sin cambios.')
        return
    nuevo = {'formato': 'skylarhub-tienda', 'version': 1, 'actualizado': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'secciones': secciones, 'paquetes': paquetes}
    with open(os.path.join(RAIZ, 'tienda.json'), 'w', encoding='utf-8') as f:
        json.dump(nuevo, f, ensure_ascii=False, indent=2)
        f.write('\n')
    vacias = [s['nombre'] for s in secciones if s['nombre'].lower() not in {p['materia'].lower() for p in paquetes}]
    print('Secciones:', ', '.join(s['nombre'] for s in secciones) or 'ninguna', '· sin paquetes todavía:', ', '.join(vacias) or 'ninguna')
    for p in paquetes:
        print(f"{p['id']}: {p['nombre']} · {p['temas']} temas · {p['tarjetas']} tarjetas · {p['bytes'] / 1048576:.1f} MB")


if __name__ == '__main__':
    sys.exit(main())
