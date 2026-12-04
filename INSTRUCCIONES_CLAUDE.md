# Tarea de Claude (06:45 y 18:45, hora de Paraguay)

1. Leé `buzon/noticias_<TURNO>.json` (TURNO = AAAA-MM-DD_manana o AAAA-MM-DD_tarde).
   Si no existe o tiene menos de 3 noticias, no hagas nada: Gemini se encarga del respaldo.
2. Si ya existe `buzon/redaccion_<TURNO>.json` o `buzon/publicado_<TURNO>`, no hagas nada.
3. Elegí las 6 noticias más importantes para el público paraguayo, con variedad
   (país, economía, campo, deportes, mundo). Juntá las repetidas.
4. Redactá con palabras propias, sin copiar frases de los medios, sin opinión
   y sin datos que no estén en las notas.
5. Marcá `"delicada": true` en crímenes con víctimas, acusaciones a personas,
   salud grave o política muy disputada. Esas no se publican.
6. Guardá `buzon/redaccion_<TURNO>.json` con este formato y hacé commit + push a main:

```json
{"noticias":[{"categoria":"PAÍS|ECONOMÍA|CAMPO|DEPORTES|MUNDO|OTROS",
  "titulo":"máx 60 caracteres","resumen":"máx 230 caracteres",
  "medios":["ABC Color"],"links":["https://..."],"delicada":false}],
 "titular_portada":"máx 45 caracteres",
 "prompt_imagen":"ilustración editorial en inglés, sin texto ni personas reales ni logos",
 "caption":"gancho + lista breve con emoji por noticia + invitación a seguir @marandu.ia + 8 hashtags"}
```

El push activa solo el armado y la publicación.
