#!/usr/bin/env python3
"""
suture-edit.py — Bisturi V2 de Edição Segura
Modos:
  --mode search-replace (default): {"file_path": "...", "search_block": "...", "replace_block": "..."}
  --mode diff           (V103.0):  {"file_path": "...", "diff": "<POSIX unified diff string>"}
"""
import sys
import ast
import json
import os
import re
import argparse

def normalize(text: str) -> str:
    # CRLF VACCINE: normalizes all EOL variants to LF
    return text.replace("\r\n", "\n").replace("\r", "\n")

def validate_syntax(file_path: str, content: str) -> None:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".py":
        try:
            ast.parse(content)
        except SyntaxError as e:
            raise ValueError(f"AST SYNTAX ERROR (line {e.lineno}): {e.msg}")
    elif ext == ".json":
        try:
            json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON SYNTAX ERROR (line {e.lineno}): {e.msg}")

def apply_unified_diff(original: str, diff_text: str) -> str:
    """
    Aplica um patch POSIX unified diff (-U0 ou -U3) em memória.
    Retorna o conteúdo patchado sem tocar o disco.
    Suporta múltiplos hunks. Falha explicitamente se o contexto não bater.
    """
    lines = original.split("\n")
    # Garante lista mutável indexada por 1
    result = [""] + lines  # result[1] = linha 1 original

    hunk_header_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    diff_lines = normalize(diff_text).split("\n")

    # Coletar hunks numa passagem única
    hunks = []
    i = 0
    while i < len(diff_lines):
        m = hunk_header_re.match(diff_lines[i])
        if m:
            src_start = int(m.group(1))
            src_count = int(m.group(2)) if m.group(2) is not None else 1
            hunk_body = []
            i += 1
            while i < len(diff_lines) and not hunk_header_re.match(diff_lines[i]) \
                    and not diff_lines[i].startswith("--- ") \
                    and not diff_lines[i].startswith("+++ "):
                hunk_body.append(diff_lines[i])
                i += 1
            hunks.append((src_start, src_count, hunk_body))
        else:
            i += 1

    # Aplicar hunks em ordem inversa para não deslocar índices
    for src_start, src_count, body in reversed(hunks):
        removed = [l[1:] for l in body if l.startswith("-")]
        added   = [l[1:] for l in body if l.startswith("+")]
        ctx     = [l[1:] for l in body if l.startswith(" ")]

        # Verificar contexto (linhas que não mudam)
        if ctx:
            src_ctx = [result[src_start + j] for j in range(len(ctx)) if src_start + j < len(result)]
            if src_ctx != ctx:
                raise ValueError(f"DIFF CONTEXT MISMATCH at src line {src_start}. "
                                  f"Expected: {ctx}, Got: {src_ctx}")

        # Substituir bloco: linhas src_start..src_start+src_count pela lista added
        end = src_start + max(src_count, 0)
        result[src_start:end] = added

    return "\n".join(result[1:])  # Reconstituir sem o sentinel vazio

def main():
    parser = argparse.ArgumentParser(description="Suture-Edit Bisturi V2")
    parser.add_argument("--payload", required=True, help="Path to the JSON payload file")
    parser.add_argument("--mode", default="search-replace",
                        choices=["search-replace", "diff"],
                        help="Edit mode: 'search-replace' (default) or 'diff' (Unified Diff)")
    args = parser.parse_args()

    # 1. LOAD PAYLOAD
    if not os.path.isfile(args.payload):
        print(f"❌ PAYLOAD NOT FOUND: {args.payload}", file=sys.stderr)
        sys.exit(1)
    with open(args.payload, "r", encoding="utf-8-sig") as f:
        try:
            payload = json.load(f)
        except json.JSONDecodeError as e:
            print(f"❌ INVALID PAYLOAD JSON: {e}", file=sys.stderr)
            sys.exit(1)

    file_path = payload.get("file_path")
    if not file_path:
        print("❌ PAYLOAD INCOMPLETE: requires file_path.", file=sys.stderr)
        sys.exit(1)

    # 2. READ TARGET FILE
    if not os.path.isfile(file_path):
        print(f"❌ TARGET FILE NOT FOUND: {file_path}", file=sys.stderr)
        sys.exit(1)
    with open(file_path, "r", encoding="utf-8-sig") as f:
        original = f.read()

    # 3. BRANCH POR MODO
    if args.mode == "diff":
        diff_text = payload.get("diff")
        if diff_text is None:
            print("❌ PAYLOAD INCOMPLETE (diff mode): requires 'diff' key.", file=sys.stderr)
            sys.exit(1)

        try:
            new_content = apply_unified_diff(normalize(original), diff_text)
        except ValueError as e:
            print(f"❌ DIFF ABORT: {e}", file=sys.stderr)
            sys.exit(1)

    else:  # search-replace (modo original)
        search_block = payload.get("search_block")
        replace_block = payload.get("replace_block", "")

        if search_block is None:
            print("❌ PAYLOAD INCOMPLETE: requires search_block.", file=sys.stderr)
            sys.exit(1)

        original_norm = normalize(original)
        search_norm = normalize(search_block)
        replace_norm = normalize(replace_block)

        # IDEMPOTENCY CHECK (Titanium Shield)
        suture_marker = "// [TITANIUM SUTURE:"
        if suture_marker in original_norm and suture_marker in replace_norm:
            match = re.search(r"// \[TITANIUM SUTURE: ([^\]]+)\]", replace_norm)
            if match:
                marker_specific = match.group(0)
                if marker_specific in original_norm:
                    # ✅ SUTURE ALREADY PRESENT (Silent Success)
                    sys.exit(0)

        # MATCH VERIFICATION (literal — zero regex)
        occurrences = original_norm.count(search_norm)
        if occurrences == 0:
            print("❌ SUTURE ABORTED: Block not found in target file.", file=sys.stderr)
            sys.exit(1)
        if occurrences > 1:
            print(f"❌ SUTURE ABORTED: Ambiguous search block. Found {occurrences} times.", file=sys.stderr)
            sys.exit(1)

        new_content = original_norm.replace(search_norm, replace_norm, 1)

    # MONITORAMENTO DE REGRESSÃO LÓGICA (V106.1)
    old_lines = len(original.splitlines())
    new_lines = len(new_content.splitlines())
    if old_lines > 10 and new_lines < (old_lines * 0.5):
        print(f"⚠️ WARNING REGRESSÃO LÓGICA: O arquivo foi reduzido para {new_lines} linhas (<50% das {old_lines} originais). O Bisturi permitiu pois a sintaxe está intacta, mas audite as remoções.", file=sys.stderr)

    # 4. AST / JSON VALIDATION (PRE-SAVE SHIELD) — comum a ambos os modos
    try:
        validate_syntax(file_path, new_content)
    except ValueError as e:
        print("❌ SUTURE ABORTED — Pre-Save Shield triggered.", file=sys.stderr)
        print(f"   {e}", file=sys.stderr)
        sys.exit(1)

    # 5. WRITE & CLEANUP
    with open(file_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_content)
    os.remove(args.payload)

    # Absolute Lean: Mudo no sucesso.
    sys.exit(0)

if __name__ == "__main__":
    main()
