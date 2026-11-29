import os
import sys
import win32event
import winerror

class SovereignMutex:
    """Hack 5: Anti-Ghosting Mutex Pattern (V260.16.6)"""
    def __init__(self, lock_name="Global\\NeuralClawRadio-Mutex-V260"):
        self.lock_name = lock_name
        self.mutex = None

    def engage(self):
        """Assume a soberania via Named Mutex (Kernel Object). V260.17.1: WAIT_ABANDONED recovery."""
        import win32api
        try:
            self.mutex = win32event.CreateMutex(None, False, self.lock_name)
            last_err = win32api.GetLastError()

            # V260.17.1: Detectar mutex abandonado por crash anterior
            wait_result = win32event.WaitForSingleObject(self.mutex, 0)
            if wait_result == win32event.WAIT_ABANDONED:
                # Crash anterior detectado → recupera soberania instantaneamente
                win32event.ReleaseMutex(self.mutex)
                print("🔄 [MUTEX] Mutex órfão recuperado (crash anterior detectado). Soberania assumida.")

            if last_err == winerror.ERROR_ALREADY_EXISTS and wait_result not in (
                win32event.WAIT_OBJECT_0, win32event.WAIT_ABANDONED
            ):
                print(f"❌ [MUTEX] Soberania Negada. Uma instância do Rádio já domina o canal.")
                sys.exit(0)
            if not self.mutex:
                print(f"❌ [MUTEX] Falha crítica ao criar handle. Erro: {last_err}")
                sys.exit(0)
        except Exception as e:
            print(f"❌ [MUTEX] Erro de Segurança/Permissão: {e}")
            sys.exit(0)

    def release(self):
        """Libera o handle do objeto Mutex."""
        if self.mutex:
            try:
                import win32api
                win32api.CloseHandle(self.mutex)
            except:
                pass

if __name__ == "__main__":
    m = SovereignMutex()
    m.engage()
    print(f"✅ Mutex Diamante Engajado (PID {os.getpid()})")
