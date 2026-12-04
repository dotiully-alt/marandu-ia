"""marandu.ia — recolecta noticias, las resume con Gemini y arma el carrusel.

Uso:  python generar.py            (necesita GEMINI_API_KEY)
      python generar.py --demo     (sin internet ni IA, para probar el diseño)
"""
import base64, io, json, os, sys, textwrap, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import config as C

RAIZ = Path(__file__).parent
TZ = timezone(timedelta(hours=-3))          # Paraguay
AHORA = datetime.now(TZ)
SALIDA = RAIZ / "salida" / AHORA.strftime("%Y-%m-%d_%H%M")
HISTORIAL = RAIZ / "datos" / "usadas.json"
BUZON = RAIZ / "buzon"
TURNO = AHORA.strftime("%Y-%m-%d") + ("_manana" if AHORA.hour < 14 else "_tarde")
W, H = 1080, 1350
FUENTE = str(RAIZ / "assets" / "Montserrat.ttf")


# ---------------------------------------------------------------- noticias
def recolectar():
    limite = AHORA - timedelta(hours=C.HORAS_ATRAS)
    usadas = set(json.loads(HISTORIAL.read_text())) if HISTORIAL.exists() else set()
    notas = []
    for medio, url in C.FUENTES.items():
        try:
            feed = feedparser.parse(requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"}).content)
        except Exception as e:
            print(f"[aviso] {medio}: {e}")
            continue
        n = 0
        for e in feed.entries[:40]:
            t = e.get("published_parsed") or e.get("updated_parsed")
            if t and datetime(*t[:6], tzinfo=timezone.utc) < limite:
                continue
            if e.get("link") in usadas:
                continue
            resumen = e.get("summary", "")
            notas.append({"medio": medio, "titulo": e.get("title", "").strip(),
                          "texto": textwrap.shorten(resumen, 400), "link": e.get("link")})
            n += 1
        print(f"{medio}: {n} notas")
    return notas, usadas


def gemini(modelo, partes, json_out=False, imagen=False, buscar=False):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
    cfg = {}
    if json_out:
        cfg["responseMimeType"] = "application/json"
    if imagen:
        cfg["responseModalities"] = ["IMAGE"]
    cuerpo = {"contents": [{"parts": partes}], "generationConfig": cfg}
    if buscar:
        cuerpo["tools"] = [{"google_search": {}}]
    modelos = [modelo] + ([] if imagen else [m for m in C.MODELOS_RESPALDO if m != modelo])
    for m in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        for intento in range(4):
            try:
                r = requests.post(url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                                  json=cuerpo, timeout=240)
            except requests.RequestException as e:
                print(f"[gemini {m}] sin respuesta: {e}")
                time.sleep(15)
                continue
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"]
            print(f"[gemini {m} {r.status_code}] {r.text[:200]}")
            if r.status_code not in (429, 500, 503):
                break
            time.sleep(20 * (intento + 1))
    raise RuntimeError("Gemini no respondió")


PROMPT_BUSQUEDA = """Buscá en Google las noticias más importantes de Paraguay publicadas en las
últimas {horas} horas (hoy es {fecha}). Variedad: país, economía, campo, deportes, y
mundo si afecta a Paraguay. Traé entre 15 y 25 noticias distintas, de medios paraguayos
confiables. Para cada una: titular, 2-3 frases con los datos concretos, medio y URL.
Devolvé SOLO un JSON: [{{"medio":"","titulo":"","texto":"","link":""}}]"""


def buscar_con_gemini():
    try:
        partes = gemini(C.MODELO_TEXTO, [{"text": PROMPT_BUSQUEDA.format(horas=C.HORAS_ATRAS, fecha=AHORA.strftime("%d/%m/%Y %H:%M"))}], buscar=True)
        txt = "".join(p.get("text", "") for p in partes)
        txt = txt[txt.find("["): txt.rfind("]") + 1]
        return json.loads(txt)
    except Exception as e:
        print(f"[aviso] búsqueda de Gemini falló: {e}")
        return []


PROMPT = """Sos el editor de {nombre}, una cuenta de Instagram que resume las noticias de Paraguay.
Abajo hay notas de varios medios. Elegí las {n} más importantes para el público paraguayo
(variedad: país, economía, campo, deportes, mundo). Si varias notas cuentan lo mismo, juntalas.

Reglas:
- Escribí con tus propias palabras; NUNCA copies frases de los medios.
- Español paraguayo neutro, claro, sin opinión ni adjetivos sensacionalistas.
- Solo datos que estén en las notas. No inventes cifras, nombres ni fechas.
- "delicada": true si es un crimen con víctimas, una acusación a una persona, salud
  grave, o un tema político muy disputado.

Devolvé SOLO este JSON:
{{"noticias":[{{"categoria":"PAÍS|ECONOMÍA|CAMPO|DEPORTES|MUNDO|OTROS",
 "titulo":"máx 60 caracteres","resumen":"máx 230 caracteres",
 "medios":["nombre del medio"],"links":["url"],"delicada":false}}],
 "titular_portada":"máx 45 caracteres, el tema más fuerte del día",
 "prompt_imagen":"descripción en inglés de una ilustración editorial para la portada, sin texto, sin personas reales, sin logos",
 "caption":"texto del post: 1 línea de gancho, lista breve con emoji por noticia, cierre invitando a seguir la cuenta, 8 hashtags"}}

NOTAS:
{notas}"""


def redactar(notas):
    lista = "\n".join(f"- [{x['medio']}] {x['titulo']} — {x['texto']} ({x['link']})" for x in notas[:60])
    partes = gemini(C.MODELO_TEXTO, [{"text": PROMPT.format(nombre=C.NOMBRE, n=C.CANTIDAD_NOTICIAS + 2, notas=lista)}], json_out=True)
    data = json.loads(partes[0]["text"])
    if C.FILTRAR_DELICADAS:
        apartadas = [x for x in data["noticias"] if x.get("delicada")]
        data["noticias"] = [x for x in data["noticias"] if not x.get("delicada")]
        data["apartadas"] = apartadas
    data["noticias"] = data["noticias"][:C.CANTIDAD_NOTICIAS]
    return data


def imagen_portada(prompt):
    if not C.MODELO_IMAGEN:
        return None
    try:
        partes = gemini(C.MODELO_IMAGEN, [{"text": prompt + ". Vertical 4:5 composition, editorial illustration, olive green, golden yellow and terracotta palette, no text."}], imagen=True)
        for p in partes:
            if "inlineData" in p:
                return Image.open(io.BytesIO(base64.b64decode(p["inlineData"]["data"]))).convert("RGB")
    except Exception as e:
        print(f"[aviso] portada sin imagen: {e}")
    return None


# ---------------------------------------------------------------- diseño
def fuente(tam, peso=700):
    f = ImageFont.truetype(FUENTE, tam)
    try:
        f.set_variation_by_axes([peso])
    except Exception:
        pass
    return f


def envolver(d, texto, f, ancho):
    lineas, linea = [], ""
    for palabra in texto.split():
        prueba = (linea + " " + palabra).strip()
        if d.textlength(prueba, font=f) <= ancho:
            linea = prueba
        else:
            lineas.append(linea); linea = palabra
    if linea:
        lineas.append(linea)
    return lineas


def bloque(d, xy, texto, f, ancho, color, interlinea=1.25):
    x, y = xy
    for l in envolver(d, texto, f, ancho):
        d.text((x, y), l, font=f, fill=color)
        y += int(f.size * interlinea)
    return y


def nanduti(img, cx, cy, r, color, alpha=40):
    """Motivo de ñandutí (tela de araña radial) como textura de marca."""
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    import math
    c = color + (alpha,)
    for k in range(1, 7):
        rr = r * k / 6
        pts = [(cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))) for a in range(0, 361, 15)]
        d.line(pts, fill=c, width=2)
    for a in range(0, 360, 15):
        d.line([(cx, cy), (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))], fill=c, width=2)
    img.alpha_composite(capa)


def marca(img, d):
    logo = RAIZ / "assets" / "logo.png"
    if logo.exists():
        lg = Image.open(logo).convert("RGBA"); lg.thumbnail((90, 90))
        img.alpha_composite(lg, (70, 60))
        d.text((175, 82), C.NOMBRE, font=fuente(34, 800), fill=C.COLOR_TEXTO)
    else:
        d.text((70, 70), C.NOMBRE, font=fuente(38, 800), fill=C.COLOR_TEXTO)
    fecha = AHORA.strftime("%d/%m/%Y")
    f = fuente(28, 500)
    d.text((W - 70 - d.textlength(fecha, font=f), 78), fecha, font=f, fill=C.COLOR_SUAVE)


def base():
    img = Image.new("RGBA", (W, H), C.COLOR_FONDO + (255,))
    nanduti(img, W - 120, H - 140, 420, C.COLOR_DORADO, 45)
    return img, ImageDraw.Draw(img)


def lamina_portada(titular, foto, n):
    img, d = base()
    if foto:
        foto = foto.copy(); escala = max(W / foto.width, H / foto.height)
        foto = foto.resize((int(foto.width * escala) + 1, int(foto.height * escala) + 1))
        foto = foto.crop(((foto.width - W) // 2, (foto.height - H) // 2, (foto.width - W) // 2 + W, (foto.height - H) // 2 + H))
        img = foto.convert("RGBA")
        sombra = Image.new("RGBA", (W, H))
        sd = ImageDraw.Draw(sombra)
        for y in range(H):
            a = int(235 * max(0, (y - H * 0.30) / (H * 0.70)) ** 0.8)
            sd.line([(0, y), (W, y)], fill=C.COLOR_FONDO + (a,))
        sd.rectangle([0, 0, W, 190], fill=C.COLOR_FONDO + (150,))
        img.alpha_composite(sombra)
        d = ImageDraw.Draw(img)
    marca(img, d)
    momento = "RESUMEN DE LA MAÑANA" if AHORA.hour < 14 else "RESUMEN DE LA TARDE"
    f = fuente(30, 800)
    d.rounded_rectangle([70, 760, 70 + d.textlength(momento, font=f) + 44, 816], 10, fill=C.COLOR_ACENTO)
    d.text((92, 770), momento, font=f, fill=C.COLOR_TEXTO)
    y = bloque(d, (70, 850), titular.upper(), fuente(78, 900), W - 140, C.COLOR_TEXTO, 1.12)
    d.text((70, y + 30), f"+ {n} noticias de Paraguay  →", font=fuente(34, 600), fill=C.COLOR_SUAVE)
    return img


def lamina_noticia(x, i, total):
    img, d = base()
    marca(img, d)
    f = fuente(28, 800)
    cat = x.get("categoria", "PAÍS")
    d.rounded_rectangle([70, 330, 70 + d.textlength(cat, font=f) + 40, 382], 10, fill=C.COLOR_ACENTO)
    d.text((90, 339), cat, font=f, fill=C.COLOR_TEXTO)
    d.text((W - 160, 330), f"{i:02d}/{total:02d}", font=fuente(40, 300), fill=C.COLOR_SUAVE)
    y = bloque(d, (70, 430), x["titulo"], fuente(66, 850), W - 140, C.COLOR_TEXTO, 1.15)
    d.rectangle([70, y + 30, 170, y + 38], fill=C.COLOR_DORADO)
    bloque(d, (70, y + 80), x["resumen"], fuente(40, 450), W - 140, C.COLOR_TEXTO, 1.45)
    medios = "Fuente: " + ", ".join(x.get("medios", []))
    d.text((70, H - 110), medios, font=fuente(26, 500), fill=C.COLOR_SUAVE)
    return img


def lamina_cierre():
    img, d = base()
    marca(img, d)
    lg = Image.open(RAIZ / "assets" / "logo.png").convert("RGBA"); lg.thumbnail((300, 300))
    img.alpha_composite(lg, (70, 190))
    y = bloque(d, (70, 560), "Las noticias de Paraguay, en un minuto.", fuente(72, 900), W - 140, C.COLOR_TEXTO, 1.15)
    bloque(d, (70, y + 40), f"Seguí a {C.CUENTA} para recibir el resumen todas las mañanas y tardes.", fuente(40, 500), W - 140, C.COLOR_SUAVE, 1.4)
    d.text((70, H - 150), "Resúmenes generados con IA a partir de medios paraguayos.", font=fuente(26, 500), fill=C.COLOR_SUAVE)
    d.text((70, H - 110), "Verificá siempre en la fuente original.", font=fuente(26, 500), fill=C.COLOR_SUAVE)
    return img


# ---------------------------------------------------------------- main
DEMO = {
    "titular_portada": "Lluvias alivian la sequía en el Chaco",
    "noticias": [
        {"categoria": "CAMPO", "titulo": "Lluvias mejoran pasturas en el Chaco central",
         "resumen": "Productores reportan acumulados de hasta 80 mm en la última semana, lo que mejora la oferta forrajera tras meses de déficit hídrico.", "medios": ["Valor Agro"]},
        {"categoria": "ECONOMÍA", "titulo": "El dólar cierra estable frente al guaraní",
         "resumen": "La cotización se mantuvo sin grandes cambios en la jornada, según operadores del mercado cambiario local.", "medios": ["ABC Color", "Última Hora"]},
    ],
    "caption": "Ejemplo de caption", "prompt_imagen": "",
}


EMOJI = {"PAÍS": "🇵🇾", "ECONOMÍA": "💰", "CAMPO": "🌾", "DEPORTES": "⚽", "MUNDO": "🌎", "OTROS": "📌"}


def ajustar_textos(data):
    """Portada y caption salen SOLO de las noticias que se publican (nunca de las apartadas)."""
    ns = data["noticias"]
    hubo_apartadas = bool(data.get("apartadas")) or len(data.get("caption", "").splitlines()) > len(ns) + 6
    if hubo_apartadas or not data.get("titular_portada"):
        data["titular_portada"] = ns[0]["titulo"]
    tags = [w for w in data.get("caption", "").split() if w.startswith("#")][:8] or \
        ["#Paraguay", "#NoticiasParaguay", "#marandu"]
    lineas = [f"{EMOJI.get(x.get('categoria', ''), '📌')} {x['titulo']}" for x in ns]
    data["caption"] = ("Lo más importante de hoy en Paraguay 🇵🇾\n\n" + "\n".join(lineas) +
                       f"\n\nSeguí a {C.CUENTA} para recibir el resumen cada mañana y tarde." +
                       "\nResúmenes hechos con IA a partir de medios paraguayos.\n\n" + " ".join(tags))
    return data


def paso_buscar():
    """Paso 1 (GitHub + Gemini): deja las noticias del turno en el buzón."""
    rss, usadas = recolectar()
    web = buscar_con_gemini()
    notas = [n for n in web if n.get("link") not in usadas] + rss
    BUZON.mkdir(exist_ok=True)
    (BUZON / f"noticias_{TURNO}.json").write_text(json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Buzón: {len(notas)} noticias ({len(web)} de Gemini, {len(rss)} de RSS) → noticias_{TURNO}.json")


def paso_armar(demo=False):
    """Paso 3: usa la redacción de Claude; si no llegó, redacta Gemini."""
    hecho = BUZON / f"publicado_{TURNO}"
    if hecho.exists() and not demo:
        print("Este turno ya se publicó."); return False
    if demo:
        data, foto = DEMO, None
    else:
        red = BUZON / f"redaccion_{TURNO}.json"
        if red.exists():
            data = json.loads(red.read_text(encoding="utf-8")); print("Usando redacción de Claude")
        else:
            notas_f = BUZON / f"noticias_{TURNO}.json"
            notas = json.loads(notas_f.read_text(encoding="utf-8")) if notas_f.exists() else recolectar()[0]
            if len(notas) < 3:
                print("Muy pocas noticias; no se genera nada."); return False
            print("Claude no respondió: redacta Gemini (respaldo)")
            data = redactar(notas)
        if C.FILTRAR_DELICADAS:
            data["noticias"] = [x for x in data["noticias"] if not x.get("delicada")]
        data["noticias"] = data["noticias"][:C.CANTIDAD_NOTICIAS]
        data = ajustar_textos(data)
        foto = imagen_portada(data.get("prompt_imagen", ""))
    SALIDA.mkdir(parents=True, exist_ok=True)
    ns = data["noticias"]
    laminas = [lamina_portada(data["titular_portada"], foto, len(ns))]
    laminas += [lamina_noticia(x, i + 1, len(ns)) for i, x in enumerate(ns)]
    laminas.append(lamina_cierre())
    for i, im in enumerate(laminas, 1):
        im.convert("RGB").save(SALIDA / f"{i:02d}.jpg", quality=92)
    (SALIDA / "caption.txt").write_text(data["caption"], encoding="utf-8")
    (SALIDA / "datos.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (RAIZ / "salida" / "ULTIMO").write_text(SALIDA.name)
    if not demo:
        usadas = set(json.loads(HISTORIAL.read_text())) if HISTORIAL.exists() else set()
        for x in ns:
            usadas.update(x.get("links", []))
        HISTORIAL.parent.mkdir(exist_ok=True)
        HISTORIAL.write_text(json.dumps(sorted(usadas)[-2000:]))
        hecho.write_text(SALIDA.name)
    print(f"Listo: {len(laminas)} láminas en {SALIDA}")
    return True


if __name__ == "__main__":
    if "--buscar" in sys.argv:
        paso_buscar()
    else:
        ok = paso_armar("--demo" in sys.argv)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"publicar={'si' if ok else 'no'}\n")
