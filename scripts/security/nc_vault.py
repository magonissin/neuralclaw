import ctypes
import ctypes.wintypes
import json
import os
import sys

class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_char))]

crypt32 = ctypes.windll.crypt32

def encrypt_data(data: bytes) -> bytes:
    dataIn = DATA_BLOB(len(data), ctypes.cast(ctypes.c_char_p(data), ctypes.POINTER(ctypes.c_char)))
    dataOut = DATA_BLOB()
    # CRYPTPROTECT_UI_FORBIDDEN = 0x1
    if crypt32.CryptProtectData(ctypes.byref(dataIn), None, None, None, None, 0x1, ctypes.byref(dataOut)):
        result = ctypes.string_at(dataOut.pbData, dataOut.cbData)
        crypt32.CryptMemFree(dataOut.pbData)
        return result
    else:
        raise Exception("CryptProtectData failed")

def decrypt_data(data: bytes) -> bytes:
    dataIn = DATA_BLOB(len(data), ctypes.cast(ctypes.c_char_p(data), ctypes.POINTER(ctypes.c_char)))
    dataOut = DATA_BLOB()
    # CRYPTPROTECT_UI_FORBIDDEN = 0x1
    if crypt32.CryptUnprotectData(ctypes.byref(dataIn), None, None, None, None, 0x1, ctypes.byref(dataOut)):
        result = ctypes.string_at(dataOut.pbData, dataOut.cbData)
        crypt32.CryptMemFree(dataOut.pbData)
        return result
    else:
        raise Exception("CryptUnprotectData failed")

VAULT_PATH = r"D:\neuralclaw\security\.vault"

def save_vault(data: dict):
    """Encripta e salva o dicionário no cofre."""
    os.makedirs(os.path.dirname(VAULT_PATH), exist_ok=True)
    json_data = json.dumps(data).encode('utf-8')
    encrypted = encrypt_data(json_data)
    with open(VAULT_PATH, "wb") as f:
        f.write(encrypted)

def load_vault() -> dict:
    """Carrega e decripta o dicionário do cofre."""
    if not os.path.exists(VAULT_PATH):
        return {}
    with open(VAULT_PATH, "rb") as f:
        encrypted = f.read()
    try:
        decrypted = decrypt_data(encrypted)
        return json.loads(decrypted.decode('utf-8'))
    except Exception as e:
        sys.stderr.write(f"[VAULT_ERR] Falha ao ler cofre DPAPI: {e}\n")
        return {}
