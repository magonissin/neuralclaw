import logging
from logging.handlers import RotatingFileHandler
import os

# Isolamento absoluto: Os logs habitam o Cofre Efêmero
LOG_DIR = ".claw/logs"
LOG_FILE = os.path.join(LOG_DIR, "neuralclaw_matrix.log")

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.DEBUG) # O arquivo grava tudo

        formatter = logging.Formatter('[%(asctime)s] [%(levelname)s] [%(name)s] -> %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

        # Rotação Atômica: Máximo de 5MB por arquivo, mantém os últimos 3 (15MB total de pegada no metal)
        file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5*1024*1024, backupCount=3, encoding='utf-8')
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.DEBUG)

        # O terminal (Console) recebe apenas avisos críticos para não poluir a visão do usuário
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING)
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    return logger
