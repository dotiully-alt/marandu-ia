# marandu.ia — resumen automático de noticias de Paraguay

Dos turnos por día (mañana y tarde):

| Hora (PY) | Quién | Qué hace |
|---|---|---|
| 06:30 / 18:30 | GitHub + Gemini | Busca en Google + RSS y deja las noticias en `buzon/` |
| 06:45 / 18:45 | Claude (tarea programada) | Elige, redacta y sube `buzon/redaccion_*.json` (ver `INSTRUCCIONES_CLAUDE.md`) |
| al instante | GitHub + Gemini | Portada con IA, arma el carrusel y publica |
| 07:15 / 19:15 | GitHub + Gemini | Respaldo: si Claude no entregó, redacta Gemini |


## Puesta en marcha (una sola vez)

1. **GitHub:** creá un repositorio **público** llamado `marandu-ia` y subí todos estos archivos.
   Tiene que ser público porque Instagram descarga las imágenes desde ahí, y así Actions es gratis.
2. **Gemini:** en https://aistudio.google.com/apikey creá una API key con facturación activada.
   En el repo: Settings → Secrets and variables → Actions → *New secret* → `GEMINI_API_KEY`.
3. **Probar sin publicar:** pestaña Actions → corré «1 · Buscar» y después «2 · Armar y publicar».
   Mirá las láminas en la carpeta `salida/`. Repetilo unos días hasta que te guste.
4. **Instagram:**
   - La cuenta tiene que ser *Profesional* (Empresa o Creador).
   - En https://developers.facebook.com creá una app con el producto *Instagram API with Instagram Login*.
   - Generá un token de larga duración con permisos `instagram_business_basic` e `instagram_business_content_publish`.
   - Guardá los secrets `IG_USER_ID` y `IG_TOKEN`.
   - Creá la **variable** (no secret) `PUBLICAR` con el valor `si`. Desde ahí se publica sola.
5. **Bio de Instagram:** aclarar que los resúmenes son generados con IA.

## Para tener en cuenta
- El token de Instagram vence a los 60 días: hay que renovarlo (se puede automatizar después).
- GitHub puede atrasar las ejecuciones programadas entre 5 y 30 minutos.
- Si algún RSS deja de funcionar, aparece un aviso en el log y se sigue con los demás.
- Probar el diseño en la PC sin IA: `python generar.py --demo`.
