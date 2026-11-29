import os
import sys
import time
import logging
import datetime
import ctypes
from ctypes import wintypes

DMZ_LOCK_FILE = os.path.join(os.environ.get("TEMP", r"C:\TEMP"), "dmz_war_room.lock")
WAR_ROOM_FILE = r"%USERPROFILE%\Obsidian\Vault\00_WAR_ROOM.md"
MAX_ENTRIES = 10

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

# Hack de Metal: Lock Nativo Win32 (Chunk 3)
LOCKFILE_EXCLUSIVE_LOCK = 0x00000002

class OVERLAPPED(ctypes.Structure):
    _fields_ = [('Internal', wintypes.LPVOID),
                ('InternalHigh', wintypes.LPVOID),
                ('Offset', wintypes.DWORD),
                ('OffsetHigh', wintypes.DWORD),
                ('hEvent', wintypes.HANDLE)]

def cross_process_lock(file_handle):
    """Implementação nativa via Kernel32 LockFileEx."""
    overlapped = OVERLAPPED()
    # LockFileEx(hFile, dwFlags, dwReserved, nNumberOfBytesToLockLow, nNumberOfBytesToLockHigh, lpOverlapped)
    result = ctypes.windll.kernel32.LockFileEx(
        file_handle, 
        LOCKFILE_EXCLUSIVE_LOCK, 
        0, 
        0xFFFFFFFF, 0xFFFFFFFF, 
        ctypes.byref(overlapped)
    )
    return bool(result)

def acquire_dmz_lock(timeout=5):
    """
    Sovereign Mutex - Tenta criar a trava lógica para a DMZ do Obsidian.
    """
    """
    Sovereign Mutex - Tenta criar a trava lógica para a DMZ do Obsidian.
    """
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            # Tenta criar o arquivo de forma exclusiva
            fd = os.open(DMZ_LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return True
        except FileExistsError:
            time.sleep(0.1)
    return False

def release_dmz_lock():
    """Libera a trava da DMZ."""
    try:
        os.remove(DMZ_LOCK_FILE)
    except FileNotFoundError:
        pass

def append_war_room(payload, agent_name, motor_name="OpenCore"):
    """
    Adiciona uma entrada ao 00_WAR_ROOM.md respeitando a Rolling Window (max 10 entradas).
    """
    if not acquire_dmz_lock():
        logging.error("❌ Mutex timeout: Não foi possível obter o lock para escrever no WAR_ROOM. O arquivo está em uso.")
        return False
        
    try:
        # Garante que o diretório do Vault exista
        os.makedirs(os.path.dirname(WAR_ROOM_FILE), exist_ok=True)
        
        # Garante que o arquivo existe
        if not os.path.exists(WAR_ROOM_FILE):
            with open(WAR_ROOM_FILE, "w", encoding="utf-8") as f:
                f.write("# ⚔️ 00_WAR_ROOM (DMZ Soberana)\n\n> RAM Compartilhada dos 4 Motores (Max 10 Logs)\n\n---\n\n")
        
        # Lê o conteúdo atual
        with open(WAR_ROOM_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        # Separa o cabeçalho das entradas
        header = []
        entries = []
        current_entry = []
        
        for line in lines:
            if line.startswith("## ["):
                if current_entry:
                    entries.append("".join(current_entry))
                current_entry = [line]
            elif not entries:
                header.append(line)
            else:
                current_entry.append(line)
                
        if current_entry:
            entries.append("".join(current_entry))
            
        # Cria a nova entrada
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_entry = f"## [{timestamp}] {agent_name} ({motor_name})\n\n{payload}\n\n---\n\n"
        
        entries.append(new_entry)
        
        # Rolling Window (Max 10 entradas)
        if len(entries) > MAX_ENTRIES:
            entries = entries[-MAX_ENTRIES:]
            
        # Escreve de volta
        with open(WAR_ROOM_FILE, "w", encoding="utf-8") as f:
            f.writelines(header)
            for e in entries:
                f.write(e)
                
        logging.info(f"✅ Anexado ao War Room com sucesso ({agent_name} via {motor_name}).")
        return True
        
    except Exception as e:
        logging.error(f"❌ Erro ao escrever no War Room: {e}")
        return False
    finally:
        release_dmz_lock()

if __name__ == "__main__":
    if len(sys.argv) > 2:
        arg_payload = sys.argv[1]
        arg_agent = sys.argv[2]
        arg_motor = sys.argv[3] if len(sys.argv) > 3 else "Unknown"
        append_war_room(arg_payload, arg_agent, arg_motor)
    else:
        print("Uso: python mutex_lock.py '<payload>' '@agent' 'Motor X'")
