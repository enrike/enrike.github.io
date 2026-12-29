# Notas para Claude — web personal de Enrike Hurtado

Web: https://enrike.ixi-audio.net (GitHub Pages, rama `master`, dominio en `CNAME`).
El dueño habla en castellano y pide cambios en lenguaje natural
("mete esto en installations", "quita X", "publica"). Responder en castellano, breve.

## Reglas importantes

- **No tocar nunca `phd.html`, `stuff.html`, `index_old.html` (el TiddlyWiki antiguo, guardado por el dueño) ni `backup/`.** Ni leerlas ni cambiarlas.
- **Publicar automáticamente los cambios que solicite el dueño**, salvo que pida que no se publiquen o se detecte un riesgo de romper algo (errores de compilación, conflictos, enlaces rotos introducidos u otros problemas relevantes). En ese caso, informar del riesgo y dejar los cambios en una rama de trabajo hasta resolverlo.
- Publicar = push a `master` sin pisar nada:
  ```
  R=$(git ls-remote origin refs/heads/master | cut -f1) && git merge-base --is-ancestor $R HEAD && git push origin HEAD:master
  ```
  Si `master` tiene commits que no están en HEAD, hacer `git pull --rebase` (o merge) antes.
- "Quita X" de una sección = borrar la entrada entera (y sus imágenes si solo se usan ahí),
  salvo que diga otra cosa.
- Antes de borrar o juntar entradas, mirar si otras páginas enlazan a ellas.
- Si algo ya existe (entrada repetida), avisar y proponer juntarlas; no crear duplicados.
- Al terminar: decir qué ha cambiado y avisar de que tarda 1–2 min (Ctrl+Shift+R si no se ve).

## Cómo está hecha

Estático puro: HTML generado por un script Python sin dependencias. Nada de base de datos ni PHP.

- `content/entries/AAAA-MM-DD-slug.md` — una entrada por fichero. Cabecera:
  ```
  ---
  title: Título
  date: 2025-03-05
  sections: installations        # events | music | installations | publications | software (puede haber varias, o ninguna)
  tags: concert                  # concert | conference (sale como "talk") | news
  date-approx: yes               # opcional: muestra solo el año
  summary: Texto corto           # opcional: línea gris bajo el título en las páginas de sección
  ---
  ```
  Texto en un Markdown sencillo: párrafos, `#`, listas, `**negrita**`, `[texto](url)`,
  `![](/media/foto.webp)`, URLs sueltas se convierten en enlaces, iframes de bandcamp/youtube se dejan tal cual.
  La URL de la entrada es `/archive/AAAA/slug/` (slug = nombre de fichero sin la fecha).
  Cambiar el título no cambia la URL; cambiar la fecha o el nombre de fichero sí.
- `content/home.md` — portada. Bloques `:::next` (próximo concierto, recuadro naranja),
  `:::about` y `:::selection` (selección de música; cada ítem empieza con `####`).
- `media/` — imágenes en WebP (máx. 1600 px de ancho, convertir con Pillow). `imgs/` tiene originales.
- `style.css` — todo el diseño (sans del sistema, 15px, acento naranja #ff9900, un color por tipo, modo oscuro).
- `tools/build.py` — genera todo: `python3 tools/build.py` (con `--local` los enlaces funcionan abriendo
  los ficheros desde disco). **Siempre regenerar y commitear el HTML generado** junto con los `.md`.
  Genera `index.html`, `404.html`, `redirects.json`, `events/`, `music/`, `installations/`,
  `publications/`, `software/` y `archive/` (se borra y regenera entero).
  - `OLD_TITLES` en build.py: títulos antiguos de entradas juntadas o borradas por repetidas →
    título actual. Así los enlaces viejos del TiddlyWiki (`#Título`) siguen funcionando
    (el JS de la portada usa `redirects.json`). `redirects.json` se regenera: no editarlo a mano.
- `tools/migrate.py` — migración única desde el TiddlyWiki antiguo; solo como referencia.

## Secciones

Menú: **Events · Music · Installations · Publications · Software**.
- Una entrada con `sections:` sale en esas secciones.
- **Events** = todas las entradas SIN `sections` o con `events` indicado explícitamente (conciertos, charlas, noticias: becas, residencias,
  entrevistas). Filtros: all / concert / talk / news. Las que no tienen tag salen como "news".
  `/timeline/` redirige a `/events/`.
- Software y Publications muestran el `summary` bajo el título; Software además una miniatura
  (la primera imagen de la entrada).
- Criterios de contenido ya decididos:
  - Publications: `summary` = tipo + dónde, en inglés ("Journal article · Computer Music Journal",
    "Book chapter · …", "Fanzine text · Uhin nº 01", "Conference paper · …").
  - Software: solo apps propias (ixiQuarks, Picker, Connector, Crystals, VideoBat NO son suyas o se quitaron).
  - Colaboraciones en instalaciones de otros: título "Sound design for "Obra" by Artista @ Sala, Ciudad"
    y en el texto "Installation by X. Sound by Enrike Hurtado."
  - Textos de la web en inglés salvo títulos/contenido original en castellano o euskera.

## Comprobar antes de publicar

- `python3 tools/build.py` sin errores.
- Para ver cambios de diseño: `python3 -m http.server 8765` en el repo y captura con Playwright
  (Chromium ya instalado; `NODE_PATH=$(npm root -g) node -e "..."`).
- Algunas webs externas están bloqueadas desde el entorno; si no se puede abrir un enlace,
  buscar la info con WebSearch y decirlo.

## Pendiente / ideas

- Unas 34 entradas antiguas tienen fecha aproximada (`date-approx: yes`); el dueño puede dar las fechas exactas.
- Ramas sobrantes `claude/preview` y `claude/static-site`: el dueño puede borrarlas en GitHub si quiere.
