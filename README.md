# Descargador de vídeos

App gratuita para Windows que descarga vídeo, audio y miniaturas a partir de un enlace.

Desarrollada con IA por **@danigraphic**. Si te resulta útil, sígueme en [Instagram](https://www.instagram.com/danigraphic/), [TikTok](https://www.tiktok.com/@danigraphic), [YouTube](https://www.youtube.com/@danigraphic_yt) y [Facebook](https://www.facebook.com/danigraphic.es/).

Secciones: YouTube, Instagram, TikTok, Pinterest, Facebook, Twitch, X, Threads, Reddit y Kick.

## Qué hace

- Descarga en MP4, MKV o WebM, en la máxima calidad disponible o en la que elijas.
- Extrae el audio en MP3, M4A, Opus, FLAC, WAV o en su formato original.
- Descarga la miniatura.
- Permite bajar solo un fragmento, indicando el inicio y el fin.
- Cola con pausa, cancelación e historial.
- Abre el vídeo original en el navegador al pulsar su título.

## Requisitos

- Windows 11, o Windows 10 actualizado. No funciona en Mac ni en móvil.
- Conexión a internet.
- Alrededor de 1 GB libre.
- `winget`, que viene de serie en Windows 11. Si no lo tienes, instala «Instalador de aplicación» desde Microsoft Store.

**No hace falta tener Python.** El instalador comprueba qué falta (Python, librerías, FFmpeg y Deno) y lo instala.

## Instalación

El zip incluye esta guía en `COMO INSTALAR.txt`.

1. Descarga el archivo `Descargador.v2.1.8.zip` desde **Releases**.
2. Clic derecho > **Extraer todo**, en una carpeta fija (por ejemplo, Documentos). No lo ejecutes desde dentro del zip.
3. Doble clic en `instalar.bat`. La app no está firmada, así que Windows puede mostrar un aviso: **Más información > Ejecutar de todas formas**. El código está aquí para que puedas revisarlo.
4. Espera a que ponga «Listo» sin cerrar la ventana negra. La primera vez tarda unos minutos.
5. Abre la app desde el escritorio o el menú Inicio.

No borres la carpeta después de instalar. Si la mueves, ejecuta `instalar.bat` otra vez.

Para actualizar, extrae la versión nueva encima de la anterior y ejecuta `instalar.bat`.

## Si algo falla

- **No encuentra FFmpeg o Deno:** reinicia el PC y vuelve a ejecutar `instalar.bat`.
- **Una red deja de funcionar:** Ajustes > **Actualizar yt-dlp** y reabre la app.
- **El vídeo pide iniciar sesión:** sigue los pasos del apartado siguiente.

> **Nunca compartas tu `cookies.txt`** ni lo adjuntes en un issue: da acceso a tu cuenta.

## Vídeos que piden iniciar sesión

La mayoría de vídeos públicos no lo necesitan. Solo hace falta en algunos, por ejemplo los que tienen restricción de edad o contenido sensible, y tu cuenta tiene que poder verlos.

- **Firefox:** elígelo en Ajustes > Cuenta e inicio de sesión.
- **Chrome, Edge o Brave:** carga un archivo `cookies.txt`.

Cómo conseguirlo (ejemplo con YouTube en Chrome):

1. Instala [Get cookies.txt LOCALLY](https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc). Comprueba que el nombre termina en «LOCALLY».
2. En `chrome://extensions`, abre «Detalles» y activa «Permitir en modo Incógnito».
3. Abre una ventana de incógnito, inicia sesión en YouTube y comprueba que puedes ver el vídeo.
4. En esa misma pestaña, abre `https://www.youtube.com/robots.txt`.
5. Exporta las cookies con la extensión en formato Netscape.
6. Cierra la ventana sin cerrar la sesión.
7. En la app, Ajustes > **Examinar…** y elige el archivo.

Para otra red, haz lo mismo en su web, sin el paso 4. Si deja de funcionar, vuelve a exportarlo.

## Privacidad

La app no tiene servidor propio, publicidad ni estadísticas. Solo se conecta a las webs de los enlaces que pegas y, al instalar o actualizar, a los repositorios de sus componentes. El historial y los ajustes se guardan en tu PC, en `%LOCALAPPDATA%\Descargador`.

## Uso responsable

**Esta app sirve para descargar vídeos públicos de las plataformas. Cualquier otro uso, y lo que se haga con los vídeos descargados, es responsabilidad de cada usuario.**

Que un vídeo sea público no significa que sea libre de derechos. Descarga solo contenido propio, con permiso del autor o con una licencia que lo permita. Las condiciones de muchas plataformas restringen las descargas: respetarlas, igual que los derechos de autor, es responsabilidad de quien usa la app. No sirve para contenido protegido con DRM. Más detalles en [USO_RESPONSABLE.txt](USO_RESPONSABLE.txt).

## Licencia

Código bajo licencia [MIT](LICENSE). Los componentes externos conservan la suya: ver [LICENCIAS.txt](LICENCIAS.txt). Usa [yt-dlp](https://github.com/yt-dlp/yt-dlp), FFmpeg, Deno y PySide6.

Proyecto independiente, sin relación con YouTube, Instagram, TikTok, Pinterest, Facebook, Twitch, X, Threads, Reddit ni Kick. Los nombres y marcas pertenecen a sus propietarios y solo se usan para identificar cada servicio.

Los iconos de las plataformas que aparecen en la app (YouTube, Instagram, TikTok y las demás) se han dibujado desde cero para este proyecto. Se inspiran en la imagen de cada plataforma solo para identificarla y distinguirla de las demás, pero no son sus logos oficiales: no se ha usado ni se incluye ningún archivo de logo oficial.
