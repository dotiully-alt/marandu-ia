# Configuración de marandu.ia — editá acá sin tocar el resto del código.

CUENTA = "@marandu.ia"
NOMBRE = "marandu.ia"

# Fuentes RSS de noticias de Paraguay. Si alguna deja de funcionar, el
# script la salta y sigue con las demás (queda anotado en el log).
FUENTES = {
    "ABC Color": "https://www.abc.com.py/arc/outboundfeeds/rss/?outputType=xml",
    "Última Hora": "https://www.ultimahora.com/arc/outboundfeeds/rss/?outputType=xml",
    "La Nación": "https://www.lanacion.com.py/arc/outboundfeeds/rss/?outputType=xml",
    "Agencia IP": "https://www.ip.gov.py/ip/feed/",
    "Hoy": "https://www.hoy.com.py/arc/outboundfeeds/rss/?outputType=xml",
    "Valor Agro": "https://valoragro.com.py/feed/",
}

HORAS_ATRAS = 14          # solo noticias de las últimas N horas
CANTIDAD_NOTICIAS = 6     # láminas de noticias por carrusel (máx. 8 + portada + cierre = 10)

# Modelos de Gemini (API de Google AI Studio)
MODELO_TEXTO = "gemini-3.5-flash"
MODELOS_RESPALDO = ["gemini-3.5-flash-lite", "gemini-3.6-flash"]  # si el principal está saturado
MODELO_IMAGEN = "gemini-3.1-flash-image"   # portada generada; poné None para desactivar

# Temas sensibles: si la IA marca una noticia como "delicada", no se publica sola
FILTRAR_DELICADAS = True

# Colores de marca (tomados del logo)
COLOR_FONDO = (52, 74, 32)
COLOR_ACENTO = (180, 71, 46)
COLOR_DORADO = (226, 174, 56)
COLOR_TEXTO = (243, 234, 222)
COLOR_SUAVE = (214, 200, 160)
