"""
Generador de PDF mínimos para los datos de demostración.

El prototipo necesita hojas de vida de ejemplo que sean archivos PDF
reales, porque el validador comprueba la firma interna ``%PDF`` (RNF03).
Esta función construye un PDF de una página sin bibliotecas externas,
calculando la tabla de referencias cruzadas (xref) a partir de las
posiciones reales de cada objeto.
"""


def generar_pdf(lineas, titulo: str = "Hoja de vida") -> bytes:
    """Devuelve los bytes de un PDF de una página con las líneas indicadas."""
    texto = _flujo_de_texto([titulo, ""] + list(lineas))
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(texto)).encode() + b" >>\nstream\n" + texto + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>",
    ]

    salida = bytearray(b"%PDF-1.4\n")
    posiciones = []
    for numero, cuerpo in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += f"{numero} 0 obj\n".encode() + cuerpo + b"\nendobj\n"

    inicio_xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n".encode()
    salida += b"0000000000 65535 f \n"
    for posicion in posiciones:
        salida += f"{posicion:010d} 00000 n \n".encode()
    salida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n"
    ).encode()
    return bytes(salida)


def _flujo_de_texto(lineas) -> bytes:
    """Arma el flujo de contenido con una línea de texto por renglón."""
    partes = ["BT", "/F1 11 Tf", "14 TL", "1 0 0 1 56 736 Tm"]
    for linea in lineas:
        partes.append(f"({_escapar(linea)}) Tj")
        partes.append("T*")
    partes.append("ET")
    return "\n".join(partes).encode("latin-1", errors="replace")


def _escapar(texto: str) -> str:
    """Escapa los caracteres que tienen significado propio en un PDF."""
    return (
        str(texto)
        .replace("\\", r"\\")
        .replace("(", r"\(")
        .replace(")", r"\)")
    )
