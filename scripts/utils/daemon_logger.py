"""
daemon_logger.py — Logger Assíncrono Não-Bloqueante (V260.152-S)
=================================================================
Arquitetura: QueueHandler → queue.Queue → QueueListener (atexit stop) → RotatingFileHandler

- O event loop do FastAPI chama logger.error() → enfileira na Queue (operação não-bloqueante).
- QueueListener drena a queue em sua própria thread interna e escreve no disco.
- atexit.register(listener.stop) garante flush ordenado no shutdown do processo WinSW.
"""

import atexit
import logging
import queue
import os
from logging.handlers import RotatingFileHandler, QueueHandler, QueueListener

# ── Constantes ─────────────────────────────────────────────────────────────
LOG_PATH     = r"d:\neuralclaw\logs\daemon_errors.log"
MAX_BYTES    = 10 * 1024 * 1024   # 10 MB por arquivo
BACKUP_COUNT = 5                   # 5 rotações → máximo 50 MB em disco
LOG_FORMAT   = (
    "%(asctime)s | %(levelname)s"
    " | platform=%(platform)s"
    " | url=%(url)s"
    " | selector=%(selector)s"
    " | status_code=%(status_code)s"
    " | product_id=%(product_id)s"
    " | %(message)s"
)
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


class _DaemonLogFilter(logging.Filter):
    """Injeta valores padrão nos campos extra ausentes. Evita KeyError no Formatter."""

    _DEFAULTS: dict = {
        "platform":    "-",
        "url":         "-",
        "selector":    "-",
        "status_code": "-",
        "product_id":  "-",
    }

    def filter(self, record: logging.LogRecord) -> bool:
        for field, default in self._DEFAULTS.items():
            if not hasattr(record, field):
                setattr(record, field, default)
        return True


def _build_listener() -> tuple[logging.Logger, QueueListener]:
    """Constrói o pipeline de logging assíncrono. Retorna (logger, listener)."""
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

    file_handler = RotatingFileHandler(
        LOG_PATH,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
    file_handler.addFilter(_DaemonLogFilter())

    # Queue ilimitada (-1): nunca bloqueia o caller
    log_queue: queue.Queue = queue.Queue(-1)

    listener = QueueListener(log_queue, file_handler, respect_handler_level=True)
    listener.start()
    # Garante flush ordenado no encerramento do processo (WinSW SIGTERM / Python atexit)
    atexit.register(listener.stop)

    logger = logging.getLogger("neuralclaw.daemon")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False   # Não polui o root logger do uvicorn
    logger.addHandler(QueueHandler(log_queue))

    return logger, listener


# ── Singleton ───────────────────────────────────────────────────────────────
_logger:   logging.Logger | None   = None
_listener: QueueListener  | None   = None


def get_daemon_logger() -> logging.Logger:
    """
    Retorna o singleton do logger do daemon.
    Thread-safe por ser single-process (GIL garante atomicidade da atribuição).
    """
    global _logger, _listener
    if _logger is None:
        _logger, _listener = _build_listener()
    return _logger


def shutdown_daemon_logger() -> None:
    """
    Para o QueueListener ordenadamente.
    Chamar no @app.on_event('shutdown') ou no lifespan handler do FastAPI.
    O atexit já cobre o caso de shutdown abrupto; esta função é para shutdown graceful.
    """
    global _listener
    if _listener is not None:
        _listener.stop()
        _listener = None
