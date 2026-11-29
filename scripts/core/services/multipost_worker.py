import os
import sys
import json
import asyncio
import redis
import time
import subprocess
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.core.services.api_multipost import CDPDispatcher, REDIS_HOST, REDIS_PORT
from scripts.bridge.emit_radio import emit_radio
from scripts.utils.converter import get_ffmpeg_bin

def validate_media(media_path: str):
    """
    Usa o FFmpeg local para inspecionar os metadados do vídeo e validar
    se ele cumpre as especificações técnicas (resolução, duração e aspecto).
    """
    if not os.path.exists(media_path):
        return False, f"Arquivo de mídia não encontrado no disco: {media_path}"
    
    ffmpeg_bin = get_ffmpeg_bin()
    try:
        result = subprocess.run([ffmpeg_bin, "-i", media_path], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        metadata = result.stderr
        
        # Extrai resolução do fluxo de vídeo
        res_match = re.search(r",\s*(\d{3,4})x(\d{3,4})", metadata)
        if not res_match:
            return False, "Não foi possível extrair a resolução do vídeo via FFmpeg."
            
        width = int(res_match.group(1))
        height = int(res_match.group(2))
        
        # Extrai duração
        dur_match = re.search(r"Duration:\s*(\d{2}):(\d{2}):(\d{2})\.(\d{2})", metadata)
        duration_sec = 0.0
        if dur_match:
            h, m, s, ms = map(int, dur_match.groups())
            duration_sec = h * 3600 + m * 60 + s + ms / 100.0
            
        return True, {
            "width": width,
            "height": height,
            "aspect_ratio": f"{width}:{height}",
            "is_vertical": width < height,
            "duration": duration_sec
        }
    except Exception as e:
        return False, f"Erro crítico na chamada de validação do FFmpeg: {e}"

def main():
    print("[MULTIPOST WORKER] Inicializando Fila Transacional FIFO (Absolute Lean)...")
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    dispatcher = CDPDispatcher(redis_host=REDIS_HOST, redis_port=REDIS_PORT)
    
    print("[MULTIPOST WORKER] Escutando a fila 'multipost:queue' indefinidamente...")
    while True:
        try:
            result = r.blpop("multipost:queue", timeout=0)
            if result:
                _, payload_str = result
                payload = json.loads(payload_str)
                profile = payload.get("profile")
                media_path = payload.get("media_path")
                media_paths = payload.get("media_paths")
                audio_path = payload.get("audio_path")
                platforms = payload.get("platforms", [])
                
                print(f"\n[MULTIPOST WORKER] Payload recebido para perfil: {profile}")
                
                # --- CHUNK 4: Pré-produção de Mídias (Concatenação + Áudio + Limpeza) ---
                processed_media_path = None
                
                # Resolve list of media
                media_list = []
                if isinstance(media_paths, list):
                    media_list = media_paths
                elif isinstance(media_path, list):
                    media_list = media_path
                elif media_path:
                    media_list = [media_path]
                    
                if not media_list:
                    err_msg = "Nenhum media_path ou media_paths fornecido no payload."
                    print(f"[❌] {err_msg}")
                    emit_radio(f"🔴 [MULTIPOST VALIDATION FAIL] Perfil: '{profile}'. Erro: {err_msg}")
                    continue

                try:
                    from scripts.utils.converter import concatenate_media, add_audio_track, strip_metadata
                    
                    scratch_dir = r"d:\neuralclaw\scratch"
                    os.makedirs(scratch_dir, exist_ok=True)
                    
                    # 1. Concatenação de múltiplas mídias
                    temp_concat = os.path.join(scratch_dir, f"worker_concat_{int(time.time())}.mp4")
                    print(f"[MULTIPOST WORKER] Processando concatenação de {len(media_list)} itens...")
                    concatenate_media(media_list, temp_concat)
                    
                    current_video = temp_concat
                    
                    # 2. Fusão opcional de áudio
                    if audio_path and os.path.exists(audio_path):
                        temp_audio = os.path.join(scratch_dir, f"worker_audio_{int(time.time())}.mp4")
                        print(f"[MULTIPOST WORKER] Mesclando áudio {audio_path}...")
                        add_audio_track(current_video, audio_path, temp_audio)
                        if os.path.exists(temp_concat):
                            try:
                                os.remove(temp_concat)
                            except Exception:
                                pass
                        current_video = temp_audio
                        
                    # 3. Limpeza de Metadados (EXIF Stripping) para Evasão de Detecção
                    final_clean = os.path.join(scratch_dir, f"worker_clean_{int(time.time())}.mp4")
                    print(f"[MULTIPOST WORKER] Executando EXIF metadata stripping...")
                    strip_metadata(current_video, final_clean)
                    
                    # Limpa intermediários
                    if os.path.exists(current_video):
                        try:
                            os.remove(current_video)
                        except Exception:
                            pass
                        
                    processed_media_path = final_clean
                    payload["media_path"] = processed_media_path
                    print(f"[MULTIPOST WORKER] Pré-produção finalizada com sucesso! Mídia final: {processed_media_path}")
                    
                except Exception as prep_err:
                    err_msg = f"Falha na pré-produção da mídia: {prep_err}"
                    print(f"[❌] {err_msg}")
                    emit_radio(f"🔴 [MULTIPOST PRE-PRODUCTION FAIL] Perfil: '{profile}'. Erro: {err_msg}")
                    continue

                # --- Validação Estrita de Mídia (Pós-Produção) ---
                success, info = validate_media(processed_media_path)
                if not success:
                    print(f"[❌] Falha na validação de metadados: {info}")
                    emit_radio(f"🔴 [MULTIPOST VALIDATION FAIL] Perfil: '{profile}'. Erro: {info}")
                    # Limpeza
                    if processed_media_path and os.path.exists(processed_media_path):
                        try:
                            os.remove(processed_media_path)
                        except Exception:
                            pass
                    continue
                
                # Regras específicas de redes sociais
                validation_failed = False
                for platform in platforms:
                    if platform == "tiktok":
                        if not info["is_vertical"]:
                            err_msg = f"O vídeo para o TikTok deve ser vertical (9:16). Resolução detectada: {info['aspect_ratio']}"
                            print(f"[❌] {err_msg}")
                            emit_radio(f"🔴 [MULTIPOST VALIDATION FAIL] Perfil: '{profile}' (TikTok). Erro: {err_msg}")
                            validation_failed = True
                            break
                        if info["duration"] < 3.0:
                            err_msg = f"O vídeo para o TikTok deve ter mais de 3 segundos de duração. Duração detectada: {info['duration']}s"
                            print(f"[❌] {err_msg}")
                            emit_radio(f"🔴 [MULTIPOST VALIDATION FAIL] Perfil: '{profile}' (TikTok). Erro: {err_msg}")
                            validation_failed = True
                            break
                            
                if validation_failed:
                    if processed_media_path and os.path.exists(processed_media_path):
                        try:
                            os.remove(processed_media_path)
                        except Exception:
                            pass
                    continue
                    
                print(f"[+] Vídeo validado com sucesso! Resolução: {info['aspect_ratio']}, Duração: {info['duration']}s")
                
                # Executa o dispatch no event loop síncrono do worker
                try:
                    dispatch_result = asyncio.run(dispatcher.dispatch_post_async(profile_name=profile, payload=payload))
                    print(f"[MULTIPOST WORKER] Resultado da operação: {dispatch_result}")
                    
                    if dispatch_result.get("status") == "completed":
                        emit_radio(f"🟢 [MULTIPOST SUCCESS] O vídeo foi publicado com sucesso no perfil '{profile}'!")
                    else:
                        errors = dispatch_result.get("results", {})
                        emit_radio(f"🔴 [MULTIPOST FAIL] Erro ao publicar no perfil '{profile}'. Resultados: {errors}")
                except Exception as ex:
                    print(f"[❌] Falha na execução do dispatcher: {ex}")
                    emit_radio(f"🔴 [MULTIPOST CRITICAL FAIL] Perfil: '{profile}'. Erro durante a publicação: {ex}")
                finally:
                    # Limpeza compulsória do arquivo temporário final pós-postagem
                    if processed_media_path and os.path.exists(processed_media_path):
                        try:
                            os.remove(processed_media_path)
                            print(f"[MULTIPOST WORKER] Arquivo temporário de pré-produção limpo: {processed_media_path}")
                        except Exception as rm_err:
                            print(f"[WARNING] Erro ao limpar arquivo temporário final: {rm_err}")
                    
        except Exception as e:
            print(f"[MULTIPOST WORKER ERROR] Falha grave no loop do worker: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()
