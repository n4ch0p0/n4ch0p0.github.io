# Motor de datos de la web de la Copa

La web (`copa/index.html`, `app.js`, `style.css`) solo lee `copa/datos.json`. Este directorio lo genera.

**La Copa ha terminado: los resultados están congelados en `final_pool.json`.** Con ese archivo en git,
`build_web.py live` (el robot) ya no descarga nada: rehace `datos.json` con esos resultados, que no cambian aunque una
web de resultados deje de responder. El 20/12 a las 21:15 (hora española) el robot dejó de recibir las webs de Madrid, la
C. Valenciana y Aragón y esos clubes volvieron a sus marcas de inscripción, con puntos que no eran los reales; por eso se
congelaron. `final_pool.json` se hizo con `build_web.py congelar` (descarga por última vez todas las fases en directo y
guarda el pool ya sin nombres de otros clubes, el programa de series y el horario). Un cambio en `castalia.json`
(alineación, mejores marcas) se sigue aplicando. Para volver al modo en directo (otra competición), borra `final_pool.json`.
En `datos.json` sale `"final": true` y `cv_live` vacío: la web dice «Copa terminada» y deja de leer natacion.app.

**21/12: corregido el lector de actas de Splash (`copa/splash.py`) y vueltos a congelar los resultados.** Se saltaba a los
nadadores cuyo nombre no cabe en una línea: Splash pone el nombre solo y en la línea siguiente el año, el club y la marca
(«3. LOPEZ RAMIREZ, Angel Francisco» / «09  C.D. El Valle  1:50.98»), o en las actas de la FEGAN los apellidos con el año y
debajo la inicial («1. AMOR DA SILVA E PINHO SARREIRA,21» / «T.  GALAICO  4:32.87»). Tampoco leía los empates sin puesto
con el año pegado al nombre («DEL VILLAR VENTURA, Gonzalo05»). Faltaban 27 marcas (El Valle 7, Galaico 4, Ponteareas 4,
Alcobendas 4, Safa 3, Leganés 2, Ciudad de Ávila, Parquesol y Stadium Casablanca 1) y la clasificación cambió: Galaico
pasa a 6º y Castalia a 7º.
Comprobado marca a marca contra una simulación externa con las mismas actas (2.495 marcas de los 72 clubes de la
composición oficial de 2ª masculina): solo le faltan a la nuestra 9 marcas sin puntos (del puesto 69º en adelante) y,
quitando de la suya tres clubes que no son de 2ª masculina (C.N. Vilafranca y Zarautz, que solo están en 2ª femenina, y
C.N. Aguacan, que no figura en 2026-27), las dos clasificaciones coinciden punto por punto en todos los clubes.

- `build_web.py live`: lo que hace GitHub Actions (`.github/workflows/copa-directo.yml`) cada 10 minutos del 18 al 21/12.
  Parte de `base_pool.json` (clasificación nacional sin nombres de nadadores de otros clubes), busca en live.swimrankings.net
  las fases de la Copa que se están nadando (Castellón, Santiago, Leganés, Valladolid; patrones en `web.json`), descarga sus
  resultados y rehace `datos.json`. Si una fase sale en otra web, pon su URL `https://live.swimrankings.net/<ID>/` en
  `copa/sources.json` (`CV_live`, `GAL_live`, `MAD_live`, `CYL_res`) con `"enabled": true`.
  Vale cualquier web de resultados de Splash (índice con `ResultList_N.pdf`). Galicia (`GAL_live`) y Madrid (`MAD_live`)
  no salen en live.swimrankings.net: se leen de la web de Splash de la FEGAN (fegan.org/fegan/mm/...) y de la FMN
  (resultadosnatacionfmn.es). Aragón (`ARA_live`) se lee de
  `http://fanaragon.com/Splash/C_%20COPAARAGON2627/` (por https la conexión se corta) y `"pruebas"` limita la descarga
  a los números de las pruebas masculinas.
  La C. Valenciana (`CV_live`, tipo `lsr_json`) usa natacion.app (natacion.app/eventos/12106), que tira de la API en JSON de
  live.swimrankings.net: `https://live.swimrankings.net/meets/12106/` + `events.json`, `eventsBySession.json`,
  `athletes.json` y `results/<id>.json` (solo las pruebas masculinas ya terminadas, estado 5). La página HTML
  `live.swimrankings.net/12106/` da 404 y la prueba no sale en la portada, por eso la búsqueda automática no la encontraba.
  Para otra competición de natacion.app basta con cambiar el número en la URL. Ojo: desde los servidores de GitHub
  esa API suele devolver una página HTML de control anti-bots en vez del JSON; entonces la fuente se salta (sin parar
  las demás) y se mantiene lo último bueno. Mientras una prueba está en marcha, el resultado de un club solo entra
  cuando han nadado todos sus inscritos en ella según el listado de series.
  Cuando una prueba ya ha terminado en una federación, el club que no tiene resultado en ella (descalificado, baja, no
  presentado) no puntúa: se le quita la marca de inscripción. Una prueba está terminada si no tiene filas «parciales»
  (natacion.app marca las pruebas en marcha) y ya hay resultados de una prueba posterior del programa, o de todas (las
  listas de Splash no dicen si la prueba ha acabado, pero el orden de pruebas es obligatorio). Lo mismo hace `app.js`
  con lo que lee de natacion.app.
  Por eso la web (`app.js`) lee además esos resultados **desde el navegador** de quien la mira, como hace la propia
  natacion.app (la API permite peticiones de cualquier web: `access-control-allow-origin: *`), con la configuración que
  deja `build_web.py` en `datos.json` → `cv_live` (URL, clubes, inscritos por club y prueba, nadadores de Castalia), y
  recalcula la clasificación igual que `copa.score` (probado: mismo resultado que Python con los mismos ficheros).
- `build_web.py base`: en local, con todas las fuentes descargadas (`python3 copa/motor/copa/copa.py fetch`), rehace
  `base_pool.json`. Hace falta si cambia una lista de inscritos o se añade una federación.
- `castalia.json`: mejores marcas de los nadadores de Castalia (actas FNCV y máster RFEN/FNCV, pasadas a 25 m) y mínimas
  del Campeonato de España Open/Junior P50 2027 (tabla B, 25 m). Se generó a mano con el análisis previo.
  `alineacion` tiene la alineación real del club: `cambios` (quién causa baja y quién entra en su serie y calle, por prueba) y
  la composición y orden de cada relevo. `build_web.py` la aplica: en la web y en los puntos, el que entra cuenta con su mejor
  marca hasta que haya resultado. Si cambia la alineación, se edita ahí y se vuelve a ejecutar `build_web.py live`.
  Los nadadores de Castalia inscritos sin marca (NT) en el listado de series también cuentan con su mejor marca hasta que
  haya resultado (los de otros clubes con NT no se pueden estimar y cuentan 0).
- `records.json`: récords del club en piscina de 25 m (masculino) de las categorías de los nadadores del equipo (15, 16 y 17 años y
  absoluto; la categoría es 2026 menos el año de nacimiento) y los récords absolutos de relevos. Se genera con
  `python3 records.py <hoja de récords del club.xlsx> records.json '15 años,16 años,17 años,Absoluto'` (necesita openpyxl);
  la hoja no se sube al repositorio. La web los enseña en cada prueba y avisa en el «¿Y si hago…?» si el tiempo bate el récord.
- No se usan resultados de otras temporadas (las fuentes `P2526_*` y `P2425_*` de `copa/sources.json` están desactivadas).
  Los clubes de federaciones sin ningún dato de esta temporada salen aparte en la web, sin puntos.
- `web.json`: URLs de series, horario e inscritos de la FNCV, calendario de federaciones y patrones de detección del directo.
  `calendario.<federación>.oficial` son los enlaces a los resultados oficiales de cada fase que salen en la pestaña
  «Resultados» de la web (si no hay enlace, `oficial_nota` explica de dónde salen).
- Pestaña «Resultados» (`app.js`, `renderResultados`): clasificación final contando solo resultados oficiales (filas `R` de
  `campo` y resultados de Castalia, sin marcas de inscripción ni estimaciones), con los empates a puntos decididos por
  número de primeros, segundos y terceros puestos; resultados de Castalia con su puesto nacional; resultados por prueba
  (2 por club, 1 relevo) y enlaces a las actas de cada federación. La clasificación oficial definitiva es la de la RFEN.

Actualizar a mano (sin Actions): `python3 copa/motor/build_web.py live`, y luego `git add copa/datos.json`, commit y push a `main`.
Necesita Python 3, `curl` y `pdftotext` (paquete poppler-utils).
