import serial
import serial.tools.list_ports
import time
import psutil
import requests
import mmap
import struct
import os
import re
import glob
import platform
import subprocess
import threading
from urllib.parse import unquote
import pyautogui
import pyperclip

IS_WINDOWS = (os.name == 'nt')

if IS_WINDOWS:
    import winreg
    from comtypes import CoInitialize
    from pycaw.pycaw import AudioUtilities

# ==========================================
# CONFIGURAÇÕES GERAIS
# ==========================================
VELOCIDADE = 115200
IGNORAR_APPIDS = {"228980", "1070560", "1391110", "1493710", "1628350", "1826330", "2180100", "2805730"}
serial_lock = threading.Lock()

# ==========================================
# DETECÇÃO AUTOMÁTICA DA PORTA SERIAL
# ==========================================
def encontrar_porta_esp32():
    portas = serial.tools.list_ports.comports()
    for p in portas:
        desc = (p.description or "").lower()
        if any(chip in desc for chip in ["cp210", "ch340", "ch910", "usb serial", "uart", "esp32"]):
            return p.device
    return 'COM3' if IS_WINDOWS else '/dev/ttyUSB0'

# ==========================================
# DETECÇÃO DINÂMICA DE HARDWARE (CPU / GPU / iGPU)
# ==========================================
def detectar_hardware_sistema():
    cpu_nome = "CPU"
    gpu_nome = "GPU"
    vram_total = 0.0
    tipo_gpu = "iGPU"

    if IS_WINDOWS:
        try:
            chave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            cpu_nome, _ = winreg.QueryValueEx(chave, "ProcessorNameString")
            cpu_nome = cpu_nome.replace("AMD ", "").replace("Intel(R) Core(TM) ", "").replace(" Processor", "").strip()
        except Exception:
            cpu_nome = platform.processor() or "CPU Windows"

        try:
            base_video = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_video) as k:
                for i in range(10):
                    try:
                        sub = winreg.OpenKey(k, f"{i:04d}")
                        desc, _ = winreg.QueryValueEx(sub, "DriverDesc")
                        if "basic display" not in desc.lower():
                            gpu_nome = desc.replace("AMD ", "").replace("NVIDIA ", "").strip()
                            try:
                                qw_mem, _ = winreg.QueryValueEx(sub, "HardwareInformation.qwMemorySize")
                                vram_gb = round(qw_mem / (1024**3), 1)
                                if vram_gb >= 1.0:
                                    vram_total = vram_gb
                                    tipo_gpu = "VRAM"
                            except Exception:
                                pass
                            break
                    except OSError:
                        break
        except Exception:
            pass
    else:
        try:
            with open("/proc/cpuinfo", "r") as f:
                for linha in f:
                    if "model name" in linha:
                        cpu_nome = linha.split(":")[1].replace("AMD ", "").replace("Intel(R) Core(TM) ", "").strip()
                        break
        except Exception:
            cpu_nome = "CPU Linux"

        try:
            out = subprocess.check_output(["lspci"], text=True)
            for linha in out.splitlines():
                if "VGA compatible controller" in linha or "3D controller" in linha:
                    gpu_nome = linha.split(":")[-1].strip()[:28]
                    break
            vram_files = glob.glob("/sys/class/drm/card*/device/mem_info_vram_total")
            if vram_files:
                with open(vram_files[0], "r") as f:
                    bytes_vram = int(f.read().strip())
                    if bytes_vram > 512 * 1024 * 1024:
                        vram_total = round(bytes_vram / (1024**3), 1)
                        tipo_gpu = "VRAM"
        except Exception:
            pass

    if tipo_gpu == "iGPU" or vram_total <= 0.0:
        tipo_gpu = "iGPU"
        vram_total = round((psutil.virtual_memory().total / (1024**3)) / 2, 1)

    return cpu_nome[:24], gpu_nome[:24], vram_total, tipo_gpu

# ==========================================
# CONTROLE DE ÁUDIO (WINDOWS & LINUX)
# ==========================================
def ler_volume():
    if IS_WINDOWS:
        try:
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            if vol.GetMute():
                return 0
            return int(round(vol.GetMasterVolumeLevelScalar() * 100))
        except Exception:
            return -1
    else:
        try:
            out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True)
            if "MUTED" in out:
                return 0
            val = float(out.split()[1])
            return int(round(val * 100))
        except Exception:
            return -1

def definir_volume(porcentagem):
    porcentagem = max(0, min(100, porcentagem))
    if IS_WINDOWS:
        try:
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            nivel = porcentagem / 100.0
            if nivel > 0:
                vol.SetMute(0, None)
            vol.SetMasterVolumeLevelScalar(nivel, None)
        except Exception:
            pass
    else:
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{porcentagem}%"], check=False)
        except Exception:
            pass

def alternar_mudo():
    if IS_WINDOWS:
        try:
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            vol.SetMute(not vol.GetMute(), None)
        except Exception:
            pass
    else:
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], check=False)
        except Exception:
            pass

# ==========================================
# BIBLIOTECA STEAM (MULTIPLATAFORMA)
# ==========================================
def encontrar_bibliotecas_steam():
    bibliotecas = []
    if IS_WINDOWS:
        try:
            chave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
            caminho_steam, _ = winreg.QueryValueEx(chave, "SteamPath")
            steamapps_principal = os.path.join(os.path.normpath(caminho_steam), "steamapps")
            if os.path.exists(steamapps_principal):
                bibliotecas.append(steamapps_principal)
        except Exception:
            padrao = r"C:\Program Files (x86)\Steam\steamapps"
            if os.path.exists(padrao):
                bibliotecas.append(padrao)
    else:
        caminhos_linux = [
            os.path.expanduser("~/.local/share/Steam/steamapps"),
            os.path.expanduser("~/.steam/steam/steamapps"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps")
        ]
        for c in caminhos_linux:
            if os.path.exists(c) and c not in bibliotecas:
                bibliotecas.append(c)

    for base in list(bibliotecas):
        vdf_path = os.path.join(base, "libraryfolders.vdf")
        if os.path.exists(vdf_path):
            try:
                with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
                    conteudo = f.read()
                for c in re.findall(r'"path"\s+"([^"]+)"', conteudo):
                    sa = os.path.join(os.path.normpath(c.replace("\\\\", "\\")), "steamapps")
                    if os.path.exists(sa) and sa not in bibliotecas:
                        bibliotecas.append(sa)
            except Exception:
                pass
    return bibliotecas

def escanear_jogos_steam():
    jogos = []
    appids_vistos = set()
    for lib in encontrar_bibliotecas_steam():
        for acf in glob.glob(os.path.join(lib, "appmanifest_*.acf")):
            try:
                with open(acf, "r", encoding="utf-8", errors="ignore") as f:
                    texto = f.read()
                appid_match = re.search(r'"appid"\s+"(\d+)"', texto)
                nome_match = re.search(r'"name"\s+"([^"]+)"', texto)
                if appid_match and nome_match:
                    appid = appid_match.group(1)
                    nome = nome_match.group(1).replace(";", "").replace("|", "")
                    if appid not in IGNORAR_APPIDS and appid not in appids_vistos:
                        appids_vistos.add(appid)
                        jogos.append(f"{nome}|{appid}")
            except Exception:
                pass
    jogos.sort()
    return ";".join(jogos)

# ==========================================
# TELEMETRIA E SENSORES
# ==========================================
def pegar_fps_rtss():
    if not IS_WINDOWS:
        return 0
    try:
        with mmap.mmap(-1, 20, tagname="RTSSSharedMemoryV2", access=mmap.ACCESS_READ) as mm_header:
            dwSignature, dwVersion, dwAppEntrySize, dwAppArrOffset, dwAppArrSize = struct.unpack('<5I', mm_header[0:20])
        if dwSignature == 0x52545353 and dwAppArrSize > 0:
            tamanho_total = dwAppArrOffset + (dwAppArrSize * dwAppEntrySize)
            with mmap.mmap(-1, tamanho_total, tagname="RTSSSharedMemoryV2", access=mmap.ACCESS_READ) as mm:
                for i in range(dwAppArrSize):
                    offset = dwAppArrOffset + (i * dwAppEntrySize)
                    dwProcessID = struct.unpack('<I', mm[offset:offset+4])[0]
                    if dwProcessID != 0:
                        dwTime0, dwTime1, dwFrames = struct.unpack('<3I', mm[offset+268:offset+280])
                        delta_tempo = dwTime1 - dwTime0
                        if dwFrames > 0 and delta_tempo > 0:
                            fps = int((dwFrames * 1000.0) / delta_tempo)
                            if 1 <= fps <= 1000:
                                return fps
    except Exception:
        pass
    return 0

def buscar_sensores_lhm(no, dados):
    texto = no.get('Text', '')
    valor_str = no.get('Value', '')
    if valor_str and any(c.isdigit() for c in valor_str):
        num = float(valor_str.split(' ')[0].replace(',', '.'))
        if 'Tctl/Tdie' in texto or 'CPU Package' in texto:
            dados['cpu_temp'] = num
        elif texto == 'GPU Core' and '°C' in valor_str:
            dados['gpu_temp'] = num
        elif texto == 'GPU Core' and '%' in valor_str:
            dados['gpu_uso'] = int(num)
        elif texto == 'D3D Dedicated Memory Used' and 'MB' in valor_str:
            dados['vram_usada'] = round(num / 1024, 1)
        elif texto == 'D3D Dedicated Memory Used' and 'GB' in valor_str:
            dados['vram_usada'] = round(num, 1)

    for filho in no.get('Children', []):
        buscar_sensores_lhm(filho, dados)

def ler_sensores_linux(dados):
    for hwmon in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            with open(os.path.join(hwmon, "name"), "r") as f:
                nome = f.read().strip()
            temp_file = os.path.join(hwmon, "temp1_input")
            if os.path.exists(temp_file):
                with open(temp_file, "r") as f:
                    temp_c = int(f.read().strip()) / 1000.0
                if nome in ["k10temp", "coretemp", "zenpower"]:
                    dados['cpu_temp'] = temp_c
                elif nome in ["amdgpu", "nouveau"]:
                    dados['gpu_temp'] = temp_c
        except Exception:
            pass

    try:
        busy_files = glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")
        if busy_files:
            with open(busy_files[0], "r") as f:
                dados['gpu_uso'] = int(f.read().strip())
        vram_used_files = glob.glob("/sys/class/drm/card*/device/mem_info_vram_used")
        if vram_used_files:
            with open(vram_used_files[0], "r") as f:
                dados['vram_usada'] = round(int(f.read().strip()) / (1024**3), 1)
    except Exception:
        pass

# ==========================================
# EXECUÇÃO DE COMANDOS REMOTOS
# ==========================================
def abrir_uri(uri):
    if IS_WINDOWS:
        os.startfile(uri)
    else:
        subprocess.Popen(["xdg-open", uri])

def fechar_jogo_steam_ativo():
    for proc in psutil.process_iter(['pid', 'exe']):
        try:
            exe_path = proc.info['exe']
            if exe_path and ("steamapps\\common" in exe_path.lower() or "steamapps/common" in exe_path.lower()):
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

def executar_acao(chave):
    if chave.startswith("VOL:"):
        valor = int(chave.replace("VOL:", "").strip())
        definir_volume(valor)
    elif chave == "MUTE":
        alternar_mudo()
    elif chave.startswith("JOGO:"):
        appid = chave.replace("JOGO:", "").strip()
        if appid.isdigit():
            abrir_uri(f"steam://rungameid/{appid}")
    elif chave == "bigpicture":
        abrir_uri("steam://open/bigpicture")
    elif chave == "fechar_jogo":
        fechar_jogo_steam_ativo()
    elif chave == "desligar_pc":
        if IS_WINDOWS:
            os.system("shutdown /s /t 5")
        else:
            os.system("shutdown -h now")
    elif chave.startswith("TXT:"):
        texto = unquote(chave[4:])
        try:
            backup = pyperclip.paste()
        except Exception:
            backup = ""
        pyperclip.copy(texto)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.05)
        try:
            pyperclip.copy(backup)
        except Exception:
            pass
    elif chave.startswith("KEY:"):
        tecla = chave[4:]
        if tecla == "alttab":
            pyautogui.hotkey('alt', 'tab')
        else:
            pyautogui.press(tecla)

def escutar_comandos(conexao_serial):
    if IS_WINDOWS:
        CoInitialize()
    ultimo_clique_pesado = 0
    while True:
        try:
            if conexao_serial.in_waiting > 0:
                linha_recebida = conexao_serial.readline().decode('utf-8', errors='ignore').strip()
                if linha_recebida.startswith("CMD:"):
                    chave = linha_recebida[4:]
                    if chave.startswith(("VOL:", "TXT:", "KEY:")) or chave == "MUTE":
                        executar_acao(chave)
                    else:
                        agora = time.time()
                        if agora - ultimo_clique_pesado >= 2.5:
                            ultimo_clique_pesado = agora
                            executar_acao(chave)
        except Exception:
            pass
        time.sleep(0.05)

# ==========================================
# INICIALIZAÇÃO
# ==========================================
if __name__ == "__main__":
    if IS_WINDOWS:
        CoInitialize()

    porta = encontrar_porta_esp32()
    print(f"Conectando ao CoreDeck na porta {porta}...")
    esp = serial.Serial(porta, VELOCIDADE, timeout=1)
    time.sleep(2)

    cpu_nome, gpu_nome, vram_total, tipo_gpu = detectar_hardware_sistema()
    print(f"Hardware detectado: {cpu_nome} | {gpu_nome} ({vram_total} GB - {tipo_gpu})")

    with serial_lock:
        esp.write(f"INFO:{cpu_nome}|{gpu_nome}|{vram_total:.1f}|{tipo_gpu}\n".encode('utf-8'))

    threading.Thread(target=escutar_comandos, args=(esp,), daemon=True).start()
    print("CoreDeck v3.0 ativo e sincronizado!")

    ultimo_scan_jogos = 0
    while True:
        agora = time.time()

        if (agora - ultimo_scan_jogos) >= 10:
            ultimo_scan_jogos = agora
            string_jogos = escanear_jogos_steam()
            with serial_lock:
                esp.write(f"JOGOS:{string_jogos}\n".encode('utf-8'))

        dados = {'cpu_temp': 0.0, 'gpu_temp': 0.0, 'gpu_uso': 0, 'vram_usada': 0.0}
        if IS_WINDOWS:
            try:
                resposta = requests.get('http://localhost:8085/data.json', timeout=0.8).json()
                buscar_sensores_lhm(resposta, dados)
            except Exception:
                pass
        else:
            ler_sensores_linux(dados)

        if tipo_gpu == "iGPU" and dados['vram_usada'] == 0.0:
            dados['vram_usada'] = round((psutil.virtual_memory().used / (1024**3)) / 2, 1)

        cpu_uso = int(psutil.cpu_percent())
        fps = pegar_fps_rtss()
        vol_atual = ler_volume()

        linha = f"{fps},{cpu_uso},{dados['cpu_temp']:.1f},{dados['gpu_uso']},{dados['gpu_temp']:.1f},{dados['vram_usada']:.1f},{vram_total:.1f},{vol_atual}\n"
        with serial_lock:
            esp.write(linha.encode('utf-8'))

        time.sleep(0.5)
