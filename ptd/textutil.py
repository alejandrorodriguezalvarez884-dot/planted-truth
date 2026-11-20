"""Utilidades de texto: normalización y localización de citas dentro de un documento.

Todo es stdlib. La localización es deliberadamente tolerante con espacios, saltos de
línea, comillas tipográficas y mayúsculas, porque los revisores copian citas a mano.
"""
import difflib
import math
import re

_MAP = {
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
    "‘": "'", "’": "'", "‚": "'",
    "–": "-", "—": "-", "‐": "-", "‑": "-", "−": "-",
    " ": " ", " ": " ", "​": "",
}


def normalize_with_map(text):
    """Devuelve (norm, idx): texto normalizado e índice en `text` de cada carácter de `norm`."""
    out, idx = [], []
    prev_space = True
    for i, ch in enumerate(text):
        ch = _MAP.get(ch, ch)
        if ch == "":
            continue
        if ch.isspace():
            if not prev_space:
                out.append(" ")
                idx.append(i)
                prev_space = True
            continue
        low = ch.lower()
        out.append(low if len(low) == 1 else ch)
        idx.append(i)
        prev_space = False
    if out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def normalize(text):
    return normalize_with_map(text)[0]


_STRIP = " \"'.,;:()[]"
_ELLIPSIS = re.compile(r"\.{3,}|…|\[\s*\.{2,}\s*\]|\[\s*…\s*\]")


def _find_all(doc_norm, doc_idx, sub, limit=6):
    res, start = [], 0
    while len(res) < limit:
        j = doc_norm.find(sub, start)
        if j < 0:
            break
        res.append((doc_idx[j], doc_idx[j + len(sub) - 1] + 1))
        start = j + 1
    return res


def locate_quote(doc_norm, doc_idx, quote, min_len=8, max_hits=2):
    """Localiza una cita en el documento.

    Devuelve (spans, estado) con estado en {"exacta", "fragmento", "difusa", "ambigua",
    "no_encontrada", "corta"}. Las citas que aparecen en más de `max_hits` sitios se
    consideran ambiguas y no localizan nada (evita falsos emparejamientos con frases hechas).
    """
    q = normalize(quote or "").strip(_STRIP)
    if len(q) < min_len:
        return [], "corta"
    hits = _find_all(doc_norm, doc_idx, q)
    if hits:
        return (hits, "exacta") if len(hits) <= max_hits else ([], "ambigua")
    parts = [p.strip(_STRIP) for p in _ELLIPSIS.split(q)]
    parts = [p for p in parts if len(p) >= max(min_len, 12)]
    for p in sorted(parts, key=len, reverse=True):
        hits = _find_all(doc_norm, doc_idx, p)
        if hits:
            return (hits, "fragmento") if len(hits) <= max_hits else ([], "ambigua")
    sm = difflib.SequenceMatcher(None, doc_norm, q, autojunk=False)
    m = sm.find_longest_match(0, len(doc_norm), 0, len(q))
    if m.size >= max(20, int(0.5 * len(q))):
        frag = doc_norm[m.a:m.a + m.size]
        hits = _find_all(doc_norm, doc_idx, frag)
        if 0 < len(hits) <= max_hits:
            return hits, "difusa"
        return [], "ambigua"
    return [], "no_encontrada"


def overlaps(a, b, pad=0):
    return a[0] < b[1] + pad and b[0] - pad < a[1]


def count_norm(doc_norm, needle):
    n = normalize(needle)
    if not n:
        return 0
    return len(_find_all(doc_norm, list(range(len(doc_norm))), n, limit=50))


def wilson(k, n, z=1.96):
    """Intervalo de Wilson al 95 % para una proporción. Devuelve (p, lo, hi)."""
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, max(0.0, centre - half), min(1.0, centre + half))


def _phi_inv(p):
    """Inversa de la normal estándar (Acklam). Suficiente para d'."""
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl, ph = 0.02425, 1 - 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > ph:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def dprime(hits, n_signal, fas, n_noise):
    """d' con corrección log-lineal (suma 0,5 a aciertos y falsas alarmas, 1 a los totales)."""
    if n_signal == 0 or n_noise == 0:
        return float("nan")
    h = (hits + 0.5) / (n_signal + 1)
    f = (fas + 0.5) / (n_noise + 1)
    return _phi_inv(h) - _phi_inv(f)
