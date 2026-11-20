"""Sobre sellado para la clave de respuestas.

No es criptografía: es ofuscación (zlib + XOR con un flujo SHA-256) para que nadie,
persona o agente, lea la verdad plantada por accidente con cat, grep o Read.
Solo los comandos de puntuación abren el sobre.
"""
import hashlib
import json
import os
import zlib

MAGIC = b"PTDSEAL1"


def _stream(n, salt):
    out = bytearray()
    counter = 0
    while len(out) < n:
        out.extend(hashlib.sha256(MAGIC + salt + counter.to_bytes(8, "big")).digest())
        counter += 1
    return bytes(out[:n])


def seal(obj, path):
    data = zlib.compress(json.dumps(obj, ensure_ascii=False).encode("utf-8"), 9)
    salt = os.urandom(16)
    ks = _stream(len(data), salt)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(MAGIC + salt + bytes(x ^ y for x, y in zip(data, ks)))


def unseal(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:8] != MAGIC:
        raise ValueError("no es un sobre sellado: %s" % path)
    salt, body = raw[8:24], raw[24:]
    ks = _stream(len(body), salt)
    return json.loads(zlib.decompress(bytes(x ^ y for x, y in zip(body, ks))).decode("utf-8"))
