import sys
import os

def sanitize(file_path):
    if not os.path.exists(file_path):
        print(f"[ERROR] File not found: {file_path}")
        return

    try:
        # 1. Read binary
        with open(file_path, 'rb') as f:
            raw = f.read()

        # 2. Check for BOM and strip it
        if raw.startswith(b'\xef\xbb\xbf'):
            raw = raw[3:]
        
        # 3. Try to decode UTF-8, then fallback to ISO-8859-1 or cp1252
        try:
            content = raw.decode('utf-8')
        except UnicodeDecodeError:
            try:
                content = raw.decode('cp1252')
            except UnicodeDecodeError:
                content = raw.decode('iso-8859-1')

        # 4. Normalize Line Endings to LF (Absolute Lean for Bash compatibility)
        content = content.replace('\r\n', '\n')

        # 5. Write back strictly as UTF-8 No-BOM
        with open(file_path, 'wb') as f:
            f.write(content.encode('utf-8'))

        print(f"[OK] DNA Sanitized: {file_path}")
    except Exception as e:
        print(f"[ERROR] Failed to sanitize {file_path}: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)
    
    sanitize(sys.argv[1])
