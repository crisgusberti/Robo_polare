"""Proteção de segredos usando Windows DPAPI (ctypes)."""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes

DPAPI_PREFIX = "dpapi:"
CRYPTPROTECT_UI_FORBIDDEN = 0x01


class DATA_BLOB(ctypes.Structure):
    """Estrutura DATA_BLOB da API Win32 Crypto."""

    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


_crypt32 = ctypes.windll.crypt32
_kernel32 = ctypes.windll.kernel32

_crypt32.CryptProtectData.argtypes = [
    ctypes.POINTER(DATA_BLOB),
    wintypes.LPCWSTR,
    ctypes.POINTER(DATA_BLOB),
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(DATA_BLOB),
]
_crypt32.CryptProtectData.restype = wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    ctypes.POINTER(DATA_BLOB),
    ctypes.POINTER(wintypes.LPWSTR),
    ctypes.POINTER(DATA_BLOB),
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(DATA_BLOB),
]
_crypt32.CryptUnprotectData.restype = wintypes.BOOL

_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p


def _bytes_para_blob(dados: bytes) -> tuple[DATA_BLOB, ctypes.Array[ctypes.c_char]]:
    buf = ctypes.create_string_buffer(dados, len(dados))
    blob = DATA_BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    return blob, buf


def proteger_segredo(texto: str) -> str:
    """Criptografa texto UTF-8 com DPAPI e retorna com prefixo `dpapi:`."""
    if not texto:
        return ""
    if texto.startswith(DPAPI_PREFIX):
        return texto

    raw = texto.encode("utf-8")
    blob_in, _buf_in = _bytes_para_blob(raw)
    blob_out = DATA_BLOB()

    ok = _crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise ctypes.WinError()

    try:
        cifrado = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        if blob_out.pbData:
            _kernel32.LocalFree(blob_out.pbData)

    return DPAPI_PREFIX + base64.b64encode(cifrado).decode("ascii")


def desproteger_segredo(valor: str) -> str:
    """Descriptografa segredo protegido com DPAPI; retorna texto legado sem prefixo intacto."""
    if not valor:
        return ""
    if not valor.startswith(DPAPI_PREFIX):
        return valor

    try:
        cifrado = base64.b64decode(valor[len(DPAPI_PREFIX) :].encode("ascii"))
        if not cifrado:
            return ""

        blob_in, _buf_in = _bytes_para_blob(cifrado)
        blob_out = DATA_BLOB()

        ok = _crypt32.CryptUnprotectData(
            ctypes.byref(blob_in),
            None,
            None,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(blob_out),
        )
        if not ok:
            return ""

        try:
            decifrado = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            if blob_out.pbData:
                _kernel32.LocalFree(blob_out.pbData)

        return decifrado.decode("utf-8")
    except Exception:
        return ""
