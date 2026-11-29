import sys

"""
fix-encoding.py — Corrige NEURAL-TREE.md corrompida (mojibake cp1252)
Uso: python fix-encoding.py
Idempotente — pode rodar N vezes sem dano.
"""

TARGET = r'D:\neuralclaw\docs\NEURAL-TREE.md'

def get_corrupted(char):
    utf8 = char.encode('utf-8')
    corrupted = b''
    win1252_extra = {
        0x80: '\u20ac', 0x82: '\u201a', 0x83: '\u0192', 0x84: '\u201e',
        0x85: '\u2026', 0x86: '\u2020', 0x87: '\u2021', 0x88: '\u02c6',
        0x89: '\u2030', 0x8a: '\u0160', 0x8b: '\u2039', 0x8c: '\u0152',
        0x8d: '\u008d', 0x8e: '\u017d', 0x8f: '\u008f',
        0x90: '\u0090', 0x91: '\u2018', 0x92: '\u2019', 0x93: '\u201c',
        0x94: '\u201d', 0x95: '\u2022', 0x96: '\u2013', 0x97: '\u2014',
        0x98: '\u02dc', 0x99: '\u2122', 0x9a: '\u0161', 0x9b: '\u203a',
        0x9c: '\u0153', 0x9e: '\u017e', 0x9f: '\u0178',
    }
    for byte in utf8:
        if byte < 0x80:
            corrupted += bytes([byte])
        else:
            try:
                corrupted += bytes([byte]).decode('cp1252').encode('utf-8')
            except:
                if byte in win1252_extra:
                    corrupted += win1252_extra[byte].encode('utf-8')
                else:
                    corrupted += bytes([byte])
    return corrupted

all_chars = set(
    'ÍÁÀÈÌÒÙÉÓÚéáàèìòùóúãõâêôîûÃÕÂÊÔÎÛçÇñÑüÜïÏäëöÄËÖ'
    '\u2014\u2013\u2018\u2019\u201c\u201d\u2026\u00b7\u00d7'
    '\u00f7\u00b1\u00b0\u00a9\u00ae\u2122\u00a7\u00b6'
    '\u2020\u2021\u2022\u2030\u2039\u203a\u00ab\u00bb\u00a1\u00bf'
    '\u250c\u2510\u2514\u2518\u2502\u2500\u251c\u2524\u252c\u2534\u253c'
    '\u2554\u2557\u255a\u255d\u2551\u2550\u2560\u2563\u2566\u2569\u256c'
)

replacements = []
seen = set()
for char in all_chars:
    original = char.encode('utf-8')
    corrupted = get_corrupted(char)
    if corrupted != original and len(corrupted) > len(original) and corrupted not in seen:
        seen.add(corrupted)
        replacements.append((corrupted, original))

# Extra manual fixes for undefined cp1252 positions
extra = [
    (b'\xc3\x83\xc2\x81', b'\xc3\x81'),  # Á
    (b'\xc3\x83\xc2\xad', b'\xc3\xad'),  # í
    (b'\xc3\x83\xe2\x80\x9c', b'\xc3\x93'),  # Ó
]
for e in extra:
    if e[0] not in seen:
        seen.add(e[0])
        replacements.append(e)

replacements.sort(key=lambda x: len(x[0]), reverse=True)

with open(TARGET, 'rb') as f:
    raw = f.read()

# Proteção de Pointers: não corromper arquivos .offset
if TARGET.lower().endswith('.offset'):
    print(f'SKIP — {TARGET} ignorado (Proteção de Pointer).')
    sys.exit(0)

fixed = raw
for bad, good in replacements:
    if bad in fixed:
        fixed = fixed.replace(bad, good)

fixed = fixed.replace(b'\r\n', b'\n')

try:
    text = fixed.decode('utf-8')
    with open(TARGET, 'wb') as f:
        f.write(fixed)
    print(f'OK — {TARGET} corrigida. {len(fixed)} bytes. UTF-8 limpo.')
except Exception as e:
    print(f'ERRO: {e}')
    print('Arquivo NAO modificado.')
