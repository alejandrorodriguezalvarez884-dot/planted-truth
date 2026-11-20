"""Prepara contratos de CUAD como .txt con líneas cortas.

Uso:  python3 tools/prep_cuad.py RUTA/CUADv1.json data/contracts 352,263,266
      python3 tools/prep_cuad.py --txt data/contracts-largos NOMBRE=RUTA.txt [NOMBRE=RUTA.txt ...]

La segunda forma toma ficheros sueltos de `full_contract_txt` de CUAD, que es lo que se puede
traer cuando no hay red para bajar el JSON entero.

Por qué hay que reenvolver: la herramienta Read de Claude Code trunca las líneas de más de
2000 caracteres y CUAD trae párrafos enteros en una sola línea. El envoltorio nunca deja
una línea de continuación empezando por un número, para que "empieza por X.Y" siga
significando "es un encabezado".
"""
import json
import re
import sys

WIDTH = 100


def wrap_line(line, width=WIDTH):
    if len(line) <= width:
        return [line]
    indent = ""
    toks = line.split(" ")
    toks = [t for t in toks if t != ""]
    lines, cur = [], []
    for tok in toks:
        if cur and len(" ".join(cur + [tok])) > width:
            # no empezar una línea de continuación por dígito o "(dígito"
            carry = []
            while re.match(r"^\(?\d", tok) and len(cur) > 1 and len(carry) < 2:
                carry.insert(0, cur.pop())
                if not re.match(r"^\(?\d", carry[0]):
                    break
            lines.append(indent + " ".join(cur))
            cur = carry + [tok]
        else:
            cur.append(tok)
    if cur:
        lines.append(indent + " ".join(cur))
    return lines


def slug(title):
    s = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    return s[:48].strip("-")


def prepare(text):
    """Texto de CUAD con líneas cortas. Devuelve (cuerpo, líneas)."""
    out = []
    for line in text.replace("\r\n", "\n").replace("\t", " ").split("\n"):
        out.extend(wrap_line(line.rstrip()))
    return "\n".join(out).strip() + "\n", out


def write(dst, name, text):
    body, out = prepare(text)
    with open("%s/%s" % (dst, name), "w", encoding="utf-8") as fh:
        fh.write(body)
    print(name, len(body), "chars", body.count("\n"), "lines", "max line", max(len(l) for l in out))


def main():
    if sys.argv[1] == "--txt":
        for spec in sys.argv[3:]:
            name, path = spec.split("=", 1)
            write(sys.argv[2], slug(name) + ".txt", open(path, encoding="utf-8").read())
        return
    src, dst, ids = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")]
    data = json.load(open(src, encoding="utf-8"))["data"]
    for i in ids:
        c = data[i]
        write(dst, "%03d-%s.txt" % (i, slug(c["title"])), c["paragraphs"][0]["context"])


if __name__ == "__main__":
    main()
