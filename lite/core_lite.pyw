import time
import socket
import json
import psutil
import mmap
import struct
import os
import sys
import ctypes
import re
import glob
import platform
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
import pyautogui
import pyperclip

IS_WINDOWS = (os.name == 'nt')

def iniciar_como_admin():
    try:
        eh_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        eh_admin = False
    if not eh_admin:
        args = " ".join(f'"{a}"' for a in [os.path.abspath(sys.argv[0]), *sys.argv[1:]])
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, args, None, 1)
        sys.exit(0)

def limpar_bloqueio_web(diretorio):
    for nome in os.listdir(diretorio):
        if nome.lower().endswith(".dll"):
            fluxo = os.path.join(diretorio, nome) + ":Zone.Identifier"
            if os.path.exists(fluxo):
                try:
                    os.remove(fluxo)
                except OSError:
                    pass

if IS_WINDOWS:
    iniciar_como_admin()
    import winreg
    from comtypes import CoInitialize
    from pycaw.pycaw import AudioUtilities
    import clr
    LHM_COMPUTER = None
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        limpar_bloqueio_web(base_dir)
        dll_path = os.path.join(base_dir, "LibreHardwareMonitorLib.dll")
        clr.AddReference(dll_path)
        from LibreHardwareMonitor.Hardware import Computer
        LHM_COMPUTER = Computer()
        LHM_COMPUTER.IsCpuEnabled = True
        LHM_COMPUTER.IsGpuEnabled = True
        LHM_COMPUTER.Open()
    except Exception as e:
        print(f"Aviso DLL LHM: {e}")

        

PORTA_WEB = 8899
import tkinter as tk
from tkinter import simpledialog

def obter_ou_criar_pin():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, "coredeck_config.json")
    
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f).get("pin", "")
        except Exception:
            pass

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    pin = simpledialog.askstring(
        "CoreDeck - Configuração Inicial",
        "Crie um PIN de segurança para controlar o PC pelo celular:\n(Deixe em branco para usar sem senha)",
        show="*"
    )
    root.destroy()
    
    pin_final = pin.strip() if pin else ""
    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump({"pin": pin_final}, f)
    except Exception:
        pass
    return pin_final

PIN_SEGURANCA = obter_ou_criar_pin()

IGNORAR_APPIDS = {"228980", "1070560", "1391110", "1493710", "1628350", "1826330", "2180100", "2805730"}
ultimo_clique_pesado = 0

def obter_ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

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

    return f"{cpu_nome[:24]} • {gpu_nome[:24]} • Lite", vram_total, tipo_gpu

def ler_volume():
    if IS_WINDOWS:
        try:
            CoInitialize()
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            return 0 if vol.GetMute() else int(round(vol.GetMasterVolumeLevelScalar() * 100))
        except Exception:
            return -1
    else:
        try:
            out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True)
            return 0 if "MUTED" in out else int(round(float(out.split()[1]) * 100))
        except Exception:
            return -1

def definir_volume(porcentagem):
    porcentagem = max(0, min(100, porcentagem))
    if IS_WINDOWS:
        try:
            CoInitialize()
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            if porcentagem > 0:
                vol.SetMute(0, None)
            vol.SetMasterVolumeLevelScalar(porcentagem / 100.0, None)
        except Exception:
            pass
    else:
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{porcentagem}%"], check=False)

def alternar_mudo():
    if IS_WINDOWS:
        try:
            CoInitialize()
            vol = AudioUtilities.GetSpeakers().EndpointVolume
            vol.SetMute(not vol.GetMute(), None)
        except Exception:
            pass
    else:
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], check=False)

def escanear_jogos_steam():
    bibliotecas = []
    if IS_WINDOWS:
        try:
            chave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
            caminho_steam, _ = winreg.QueryValueEx(chave, "SteamPath")
            sa = os.path.join(os.path.normpath(caminho_steam), "steamapps")
            if os.path.exists(sa):
                bibliotecas.append(sa)
        except Exception:
            padrao = r"C:\Program Files (x86)\Steam\steamapps"
            if os.path.exists(padrao):
                bibliotecas.append(padrao)
    else:
        for c in [os.path.expanduser("~/.local/share/Steam/steamapps"), os.path.expanduser("~/.steam/steam/steamapps")]:
            if os.path.exists(c):
                bibliotecas.append(c)

    for base in list(bibliotecas):
        vdf = os.path.join(base, "libraryfolders.vdf")
        if os.path.exists(vdf):
            try:
                with open(vdf, "r", encoding="utf-8", errors="ignore") as f:
                    for c in re.findall(r'"path"\s+"([^"]+)"', f.read()):
                        sa = os.path.join(os.path.normpath(c.replace("\\\\", "\\")), "steamapps")
                        if os.path.exists(sa) and sa not in bibliotecas:
                            bibliotecas.append(sa)
            except Exception:
                pass

    jogos, vistos = [], set()
    for lib in bibliotecas:
        for acf in glob.glob(os.path.join(lib, "appmanifest_*.acf")):
            try:
                with open(acf, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
                aid = re.search(r'"appid"\s+"(\d+)"', txt)
                nm = re.search(r'"name"\s+"([^"]+)"', txt)
                if aid and nm and aid.group(1) not in IGNORAR_APPIDS and aid.group(1) not in vistos:
                    vistos.add(aid.group(1))
                    jogos.append(f"{nm.group(1).replace(';', '').replace('|', '')}|{aid.group(1)}")
            except Exception:
                pass
    jogos.sort()
    return ";".join(jogos)
def pegar_fps_rtss():
    if not IS_WINDOWS:
        return 0
    try:
        with mmap.mmap(-1, 20, tagname="RTSSSharedMemoryV2", access=mmap.ACCESS_READ) as mm_h:
            sig, ver, size, off, arr_size = struct.unpack('<5I', mm_h[0:20])
        if sig == 0x52545353 and arr_size > 0:
            with mmap.mmap(-1, off + (arr_size * size), tagname="RTSSSharedMemoryV2", access=mmap.ACCESS_READ) as mm:
                for i in range(arr_size):
                    pos = off + (i * size)
                    if struct.unpack('<I', mm[pos:pos+4])[0] != 0:
                        t0, t1, frames = struct.unpack('<3I', mm[pos+268:pos+280])
                        if frames > 0 and (t1 - t0) > 0:
                            fps = int((frames * 1000.0) / (t1 - t0))
                            if 1 <= fps <= 1000:
                                return fps
    except Exception:
        pass
    return 0
memoria_cpu = 0
def estabilizar_leituras(cpu_agora, temp_c, temp_g, eh_integrada):
    global memoria_cpu
    if cpu_agora > 0: memoria_cpu = cpu_agora
    temp_g_final = temp_c if (eh_integrada and temp_g == 0) else temp_g
    return memoria_cpu, temp_g_final
    
def ler_telemetria_json():
    hw_str, vram_total, tipo_gpu = HW_CACHE
    dados = {'cpu_temp': 0.0, 'gpu_temp': 0.0, 'gpu_uso': 0, 'vram_usada': 0.0}

    if IS_WINDOWS and LHM_COMPUTER:
        try:
            for hw in LHM_COMPUTER.Hardware:
                hw.Update()
                for sensor in hw.Sensors:
                    s_type = str(sensor.SensorType)
                    s_name = str(sensor.Name)
                    val = sensor.Value
                    if val is None:
                        continue
                    if s_type == "Temperature":
                        if any(k in s_name for k in ["Package", "Tctl", "Core Max", "Core #0"]):
                            dados['cpu_temp'] = float(val)
                        elif "GPU" in s_name:
                            dados['gpu_temp'] = float(val)
                    elif s_type == "Load":
                        if s_name in ["GPU Core", "D3D 3D"]:
                            dados['gpu_uso'] = max(dados['gpu_uso'], int(val))
                    elif s_type == "SmallData" and "Dedicated Memory Used" in s_name:
                        dados['vram_usada'] = round(float(val) / 1024, 1)
        except Exception:
            pass

    else:
        for hwmon in glob.glob("/sys/class/hwmon/hwmon*"):
            try:
                with open(os.path.join(hwmon, "name")) as f: nome = f.read().strip()
                with open(os.path.join(hwmon, "temp1_input")) as f: tc = int(f.read().strip()) / 1000.0
                if nome in ["k10temp", "coretemp", "zenpower"]: dados['cpu_temp'] = tc
                elif nome in ["amdgpu", "nouveau"]: dados['gpu_temp'] = tc
            except Exception:
                pass

    if tipo_gpu == "iGPU" and dados['vram_usada'] == 0.0:
        dados['vram_usada'] = round((psutil.virtual_memory().used / (1024**3)) / 2, 1)

    cpu_ok, gpu_t_ok = estabilizar_leituras(
        int(psutil.cpu_percent(interval=0.1)),
        dados['cpu_temp'],
        dados['gpu_temp'],
        tipo_gpu == "iGPU"
    )

    return json.dumps({
        "fps": pegar_fps_rtss(),
        "cpuUso": cpu_ok,
        "cpuTemp": round(dados['cpu_temp'], 1),
        "gpuUso": dados['gpu_uso'],
        "gpuTemp": round(gpu_t_ok, 1),
        "vramUsada": dados['vram_usada'],
        "vramTotal": vram_total,
        "vol": ler_volume(),
        "hw": hw_str,
        "tipoGpu": tipo_gpu,
        "jogos": JOGOS_CACHE
    })

def executar_acao(chave):
    global ultimo_clique_pesado
    if chave.startswith("VOL:"):
        definir_volume(int(chave[4:].strip()))
    elif chave == "MUTE":
        alternar_mudo()
    elif chave.startswith("TXT:"):
        texto = unquote(chave[4:])
        try: backup = pyperclip.paste()
        except Exception: backup = ""
        pyperclip.copy(texto)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.05)
        try: pyperclip.copy(backup)
        except Exception: pass
    elif chave.startswith("KEY:"):
        tecla = chave[4:]
        pyautogui.hotkey('alt', 'tab') if tecla == "alttab" else pyautogui.press(tecla)
    else:
        agora = time.time()
        if agora - ultimo_clique_pesado < 2.0:
            return
        ultimo_clique_pesado = agora
        if chave.startswith("JOGO:") and chave[5:].isdigit():
            uri = f"steam://rungameid/{chave[5:]}"
            os.startfile(uri) if IS_WINDOWS else subprocess.Popen(["xdg-open", uri])
        elif chave == "bigpicture":
            os.startfile("steam://open/bigpicture") if IS_WINDOWS else subprocess.Popen(["xdg-open", "steam://open/bigpicture"])
        elif chave == "fechar_jogo":
            for p in psutil.process_iter(['exe']):
                try:
                    exe = (p.info['exe'] or "").lower()
                    if "steamapps\\common" in exe or "steamapps/common" in exe: p.kill()
                except Exception: pass
        elif chave == "desligar_pc":
            os.system("shutdown /s /t 5" if IS_WINDOWS else "shutdown -h now")

PAGINA_HTML = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CoreDeck Lite v3.0</title><style>
body{background:#0d1117;color:#e6edf3;font-family:'Segoe UI',sans-serif;text-align:center;margin:0;padding:15px}
h1{color:#00f2fe;font-size:24px;margin-bottom:4px}.badge{background:#238636;color:#fff;font-size:11px;padding:2px 7px;border-radius:10px}
.sub{color:#8b949e;font-size:12px;margin-bottom:16px}.card{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:14px;margin:10px auto;max-width:360px}
.fps-val{font-size:44px;font-weight:bold;color:#3fb950}.grid{display:flex;justify-content:space-around;margin-top:8px}
.val{font-size:24px;font-weight:bold;color:#58a6ff}.lbl{font-size:11px;color:#8b949e;text-transform:uppercase}
.btn-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:10px}
.btn{background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:8px;padding:12px 6px;font-size:13px;font-weight:bold;cursor:pointer}
.btn:active{background:#00f2fe;color:#0d1117}.btn-danger{border-color:#f85149;color:#ff7b72}
.vol-box{display:flex;align-items:center;gap:10px;margin-top:10px}input[type=range]{flex:1;accent-color:#00f2fe}
.txt-box{display:flex;gap:8px;margin-top:10px}input[type=text]{flex:1;background:#0d1117;border:1px solid #30363d;border-radius:8px;color:#fff;padding:10px}
</style></head><body>
<h1>CoreDeck <span class="badge">LITE v3.0</span></h1><div class="sub" id="hw">Conectado</div>
<div class="card"><div class="lbl">FPS</div><div class="fps-val" id="fps">0 FPS</div></div>
<div class="card"><div class="lbl">CPU</div><div class="grid"><div><div class="val" id="cu">0%</div><div class="lbl">Uso</div></div><div><div class="val" id="ct">0°C</div><div class="lbl">Temp</div></div></div></div>
<div class="card"><div class="lbl">GPU</div><div class="grid"><div><div class="val" id="gu">0%</div><div class="lbl">Uso</div></div><div><div class="val" id="gt">0°C</div><div class="lbl">Temp</div></div></div></div>
<div class="card"><div class="lbl" id="lv">VRAM / RAM</div><div class="val" id="vr" style="margin-top:6px">0.0 / 0.0 GB</div></div>
<div class="card"><div class="lbl">Áudio</div><div class="vol-box"><button class="btn" onclick="cmd('MUTE')">Mudo</button>
<input type="range" id="sv" min="0" max="100" oninput="drag=true;document.getElementById('vt').innerText=this.value+'%'" onchange="cmd('VOL:'+this.value);setTimeout(()=>drag=false,800)">
<span id="vt" style="color:#00f2fe;font-weight:bold">50%</span></div></div>
<div class="card"><div class="lbl">Teclado Remoto</div><div class="txt-box"><input type="text" id="tx" placeholder="Digitar..." onkeydown="if(event.key==='Enter')env()">
<button class="btn" onclick="env()">Enviar</button></div><div class="btn-grid" style="grid-template-columns:repeat(4,1fr)">
<button class="btn" onclick="cmd('KEY:enter')">Enter</button><button class="btn" onclick="cmd('KEY:space')">Espaço</button>
<button class="btn" onclick="cmd('KEY:esc')">Esc</button><button class="btn" onclick="cmd('KEY:alttab')">Alt+Tab</button></div></div>
<div class="card"><div class="lbl">Steam</div><div class="btn-grid" id="jg"></div></div>
<div class="card"><div class="lbl">Sistema</div><div class="btn-grid"><button class="btn" onclick="cmd('bigpicture')">Big Picture</button>
<button class="btn" onclick="cmd('fechar_jogo')">Fechar Jogo</button><button class="btn btn-danger" style="grid-column:span 2" onclick="if(confirm('Desligar PC?'))cmd('desligar_pc')">Desligar PC</button></div></div>
<script>
let drag=false,lastJ="";
function cmd(a) {
    let pin = localStorage.getItem('coredeck_pin') || '';
    if (!pin) {
        pin = prompt('Digite o PIN do CoreDeck (deixe vazio se não houver):');
        if (pin === null) return;
        localStorage.setItem('coredeck_pin', pin);
    }
    fetch('/cmd?acao=' + encodeURIComponent(a) + '&pin=' + encodeURIComponent(pin))
        .then(r => {
            if (r.status === 403) {
                localStorage.removeItem('coredeck_pin');
                alert('PIN incorreto! Tente novamente.');
            }
        }).catch(() => {});
}

function env(){const c=document.getElementById('tx');if(c.value.trim()){cmd('TXT:'+c.value);c.value=''}}
setInterval(()=>{fetch('/dados').then(r=>r.json()).then(d=>{
document.getElementById('fps').innerText=d.fps+' FPS';document.getElementById('cu').innerText=d.cpuUso+'%';document.getElementById('ct').innerText=d.cpuTemp+'°C';
document.getElementById('gu').innerText=d.gpuUso+'%';document.getElementById('gt').innerText=d.gpuTemp+'°C';
document.getElementById('vr').innerText=d.vramUsada+' / '+d.vramTotal+' GB';document.getElementById('hw').innerText=d.hw;
document.getElementById('lv').innerText=d.tipoGpu==='iGPU'?'RAM Compartilhada (iGPU)':'VRAM';
if(!drag&&d.vol>=0){document.getElementById('sv').value=d.vol;document.getElementById('vt').innerText=d.vol+'%'}
if(d.jogos!==lastJ){lastJ=d.jogos;const g=document.getElementById('jg');g.innerHTML='';
d.jogos.split(';').forEach(i=>{const p=i.split('|');if(p.length===2){const b=document.createElement('button');b.className='btn';b.innerText=p[0];b.onclick=()=>cmd('JOGO:'+p[1]);g.appendChild(b)}})}}).catch(()=>{})},500);
</script></body></html>"""

class CoreDeckHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(PAGINA_HTML.encode("utf-8"))
        elif parsed.path == "/dados":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(ler_telemetria_json().encode("utf-8"))
               elif parsed.path == "/cmd":
            params = parse_qs(parsed.query)
            acao = params.get("acao", [""])[0]
            pin_recebido = params.get("pin", [""])[0]
            if PIN_SEGURANCA and pin_recebido != PIN_SEGURANCA:
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"PIN Invalido")
                return
            if acao:
                threading.Thread(target=executar_acao, args=(acao,), daemon=True).start()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

def atualizar_cache_jogos():
    global JOGOS_CACHE
    while True:
        JOGOS_CACHE = escanear_jogos_steam()
        time.sleep(10)

if __name__ == "__main__":
    HW_CACHE = detectar_hardware_sistema()
    JOGOS_CACHE = escanear_jogos_steam()
    threading.Thread(target=atualizar_cache_jogos, daemon=True).start()

    ip = obter_ip_local()
    print("==========================================")
    print(" CoreDeck LITE v3.0 Ativo (Sem ESP32)")
    print(f" Hardware: {HW_CACHE[0]} ({HW_CACHE[1]} GB - {HW_CACHE[2]})")
    print(f" Abra no celular: http://{ip}:{PORTA_WEB}")
    print("==========================================")

    server = ThreadingHTTPServer(("0.0.0.0", PORTA_WEB), CoreDeckHandler)
    server.serve_forever()
