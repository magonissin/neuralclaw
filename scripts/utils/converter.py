import os
import sys
import subprocess
import shutil

def get_ffmpeg_bin() -> str:
    """
    Localiza o binário do FFmpeg no host Windows dinamicamente.
    """
    ffmpeg_in_path = shutil.which("ffmpeg")
    if ffmpeg_in_path:
        return ffmpeg_in_path
        
    paths = [
        r"%USERPROFILE%\skills\neural-relay\node_modules\ffmpeg-static\ffmpeg.exe",
        r"%USERPROFILE%\AppData\Local\CapCut\Apps\4.8.0.1820\ffmpeg.exe"
    ]
    for p in paths:
        if os.path.exists(p):
            return p
            
    return "ffmpeg"

def convert_image_to_video(input_path: str, output_path: str, duration_sec: int = 3, fps: int = 24) -> bool:
    """
    Converte uma imagem (.jpg, .png) em um vídeo vertical 1080x1920 .mp4 de N segundos.
    Aplica canvas preto para centralizar e manter proporções.
    """
    print(f"[CONVERTER] Convertendo {input_path} -> {output_path}...")
    
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Imagem de entrada não encontrada: {input_path}")

    try:
        import cv2
        import numpy as np
        img = cv2.imread(input_path)
        if img is None:
            raise ValueError("Falha ao ler a imagem com OpenCV.")
            
        h, w, _ = img.shape
        target_w, target_h = 1080, 1920
        
        # Redimensionamento mantendo a proporção (fit-canvas)
        scale = min(target_w / w, target_h / h)
        new_w = int(w * scale)
        new_h = int(h * scale)
        resized = cv2.resize(img, (new_w, new_h))
        
        # Cria o canvas preto vertical
        canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        x_offset = (target_w - new_w) // 2
        y_offset = (target_h - new_h) // 2
        canvas[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = resized
        
        # Codec mp4v
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (target_w, target_h))
        
        total_frames = duration_sec * fps
        for _ in range(total_frames):
            out.write(canvas)
            
        out.release()
        print("[CONVERTER] Conversão concluída via OpenCV (Canvas vertical 1080x1920).")
        return True
    except Exception as cv_err:
        print(f"[CONVERTER] Falha no OpenCV: {cv_err}. Tentando fallback via FFmpeg...")

    # Fallback FFmpeg
    ffmpeg_bin = get_ffmpeg_bin()
    try:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-loop", "1",
            "-i", input_path,
            "-t", str(duration_sec),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(1080-iw)/2:(1920-ih)/2,setsar=1",
            "-pix_fmt", "yuv420p",
            output_path
        ]
        if "CapCut" not in ffmpeg_bin:
            cmd.insert(7, "-c:v")
            cmd.insert(8, "libx264")
            
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"[CONVERTER] Conversão concluída via FFmpeg fallback.")
        return True
    except Exception as ff_err:
        print(f"[CONVERTER ERROR] Falha no FFmpeg fallback: {ff_err}")

    raise RuntimeError("Todas as tentativas de conversão falharam.")

def concatenate_media(media_paths: list[str], output_path: str, duration_per_image: int = 3) -> bool:
    """
    Une múltiplos arquivos de mídia (imagens e/ou vídeos) em um único vídeo vertical 1080x1920 MP4.
    """
    import tempfile
    
    ffmpeg_bin = get_ffmpeg_bin()
    temp_files = []
    video_segments = []
    
    try:
        for path in media_paths:
            if not os.path.exists(path):
                raise FileNotFoundError(f"Arquivo de mídia não encontrado: {path}")
                
            ext = os.path.splitext(path)[1].lower()
            if ext in [".jpg", ".jpeg", ".png"]:
                temp_segment = tempfile.mktemp(suffix="_img_segment.mp4", dir=os.path.dirname(output_path))
                convert_image_to_video(path, temp_segment, duration_sec=duration_per_image)
                temp_files.append(temp_segment)
                video_segments.append(temp_segment)
            elif ext in [".mp4", ".mov", ".avi", ".mkv"]:
                video_segments.append(path)
            else:
                print(f"[CONVERTER WARNING] Extensão ignorada: {path}")
                
        if not video_segments:
            raise ValueError("Nenhum segmento válido encontrado.")
            
        if len(video_segments) == 1:
            shutil.copy(video_segments[0], output_path)
            return True
            
        # Cria a lista de concatenação para o demuxer do FFmpeg
        concat_list = tempfile.mktemp(suffix="_concat_list.txt", dir=os.path.dirname(output_path))
        temp_files.append(concat_list)
        
        with open(concat_list, "w", encoding="utf-8") as f:
            for seg in video_segments:
                abs_path = os.path.abspath(seg).replace("\\", "/")
                f.write(f"file '{abs_path}'\n")
                
        cmd = [
            ffmpeg_bin,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_list,
            "-c", "copy",
            output_path
        ]
        
        print(f"[CONVERTER] Executando FFmpeg concat copy...")
        result = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
        
        if result.returncode != 0:
            print("[CONVERTER WARNING] Concatenação direta falhou. Tentando re-encoding...")
            # Fallback re-encode com scale
            inputs = []
            filter_str = ""
            for idx, seg in enumerate(video_segments):
                inputs.extend(["-i", seg])
                filter_str += f"[{idx}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(1080-iw)/2:(1920-ih)/2,setsar=1[{idx}v];"
                
            concat_filter = "".join(f"[{idx}v]" for idx in range(len(video_segments)))
            concat_filter += f"concat=n={len(video_segments)}:v=1:a=0[outv]"
            
            cmd_fallback = [ffmpeg_bin, "-y"] + inputs + [
                "-filter_complex", filter_str + concat_filter,
                "-map", "[outv]",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                output_path
            ]
            result_fallback = subprocess.run(cmd_fallback, capture_output=True, text=True, errors="ignore")
            if result_fallback.returncode != 0:
                raise RuntimeError(f"FFmpeg fallback concat falhou: {result_fallback.stderr}")
                
        print("[CONVERTER] Concatenação concluída com sucesso.")
        return True
        
    finally:
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception as e:
                    print(f"[CONVERTER WARNING] Falha ao remover temporário {temp_file}: {e}")

def add_audio_track(video_path: str, audio_path: str, output_path: str) -> bool:
    """
    Mescla uma trilha de áudio com o vídeo. Corta na menor duração (shortest).
    """
    ffmpeg_bin = get_ffmpeg_bin()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac",
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-shortest",
        output_path
    ]
    print(f"[CONVERTER] Mesclando áudio {audio_path} com vídeo {video_path}...")
    result = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    if result.returncode != 0:
        cmd_fallback = [
            ffmpeg_bin,
            "-y",
            "-i", video_path,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ]
        result_fallback = subprocess.run(cmd_fallback, capture_output=True, text=True, errors="ignore")
        if result_fallback.returncode != 0:
            raise RuntimeError(f"Falha ao mesclar áudio: {result_fallback.stderr}")
            
    print("[CONVERTER] Áudio mesclado com sucesso.")
    return True

def strip_metadata(input_path: str, output_path: str) -> bool:
    """
    Remove todos os metadados (GPS, marca de câmera, etc.) do arquivo de mídia.
    """
    ffmpeg_bin = get_ffmpeg_bin()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", input_path,
        "-map_metadata", "-1",
        "-c:v", "copy",
        "-c:a", "copy",
        output_path
    ]
    print(f"[CONVERTER] Removendo metadados de {input_path}...")
    result = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    if result.returncode != 0:
        raise RuntimeError(f"Falha ao remover metadados: {result.stderr}")
    print("[CONVERTER] Metadados removidos com sucesso.")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python converter.py <imagem_entrada> <video_saida>")
        sys.exit(1)
        
    inp = sys.argv[1]
    out = sys.argv[2]
    try:
        convert_image_to_video(inp, out)
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(2)
