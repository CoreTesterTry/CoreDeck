#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Preferences.h>

WebServer server(80);
Adafruit_SSD1306 display(128, 64, &Wire, -1);
Preferences prefs;

const int LED_PLACA = 2;
const int BOTAO_BOOT = 0;

int fps = 0, cpuUso = 0, gpuUso = 0, volumeAtual = 50;
float cpuTemp = 0.0, gpuTemp = 0.0, vramUsada = 0.0, vramTotal = 8.0;

String hwInfo = "Detectando Hardware...";
String tipoGpu = "VRAM";
String listaJogos = "";

bool telaLigada = true;
bool alertaPisca = false;
bool modoConfiguracao = false;
unsigned long ultimoDadoRecebido = 0;
unsigned long ultimaAtualizacaoTela = 0;

const char paginaHTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CoreDeck Definitive v3.0</title>
  <style>
    body { background: #0d1117; color: #e6edf3; font-family: 'Segoe UI', sans-serif; text-align: center; margin: 0; padding: 15px; }
    h1 { color: #00f2fe; font-size: 24px; margin-bottom: 4px; letter-spacing: 1px; }
    .badge { background: #238636; color: #fff; font-size: 11px; padding: 2px 7px; border-radius: 10px; vertical-align: middle; }
    .sub { color: #8b949e; font-size: 12px; margin-bottom: 16px; }
    .card { background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 14px; margin: 10px auto; max-width: 360px; box-shadow: 0 4px 10px rgba(0,0,0,0.4); }
    .fps-val { font-size: 44px; font-weight: bold; color: #3fb950; }
    .grid { display: flex; justify-content: space-around; margin-top: 8px; }
    .val { font-size: 24px; font-weight: bold; color: #58a6ff; }
    .lbl { font-size: 11px; color: #8b949e; text-transform: uppercase; letter-spacing: 0.5px; }
    .alerta { border-color: #f85149 !important; background: #2d1215 !important; }
    .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 10px; }
    .btn { background: #21262d; color: #e6edf3; border: 1px solid #30363d; border-radius: 8px; padding: 12px 6px; font-size: 13px; font-weight: bold; cursor: pointer; transition: 0.15s; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .btn:active { background: #00f2fe; color: #0d1117; transform: scale(0.96); }
    .btn-sys { background: #1c2128; border-color: #444c56; color: #adbac7; }
    .btn-danger { border-color: #f85149; color: #ff7b72; }
    .btn-danger:active { background: #f85149; color: #fff; }
    .vazio { grid-column: span 2; color: #8b949e; font-size: 12px; padding: 10px; }
    .vol-box { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
    input[type=range] { flex: 1; accent-color: #00f2fe; height: 6px; cursor: pointer; }
    .vol-num { font-size: 16px; font-weight: bold; color: #00f2fe; min-width: 42px; }
    .txt-box { display: flex; gap: 8px; margin-top: 10px; }
    input[type=text] { flex: 1; background: #0d1117; border: 1px solid #30363d; border-radius: 8px; color: #e6edf3; padding: 10px; font-size: 14px; outline: none; }
    input[type=text]:focus { border-color: #00f2fe; }
  </style>
</head>
<body>
  <h1>CoreDeck <span class="badge">v3.0</span></h1>
  <div class="sub" id="hw-info">Conectando ao PC...</div>
  <div class="card"><div class="lbl">Taxa de Quadros</div><div class="fps-val" id="fps">0 FPS</div></div>
  <div class="card" id="card-cpu"><div class="lbl">Processador (CPU)</div><div class="grid"><div><div class="val" id="cpu-uso">0%</div><div class="lbl">Uso</div></div><div><div class="val" id="cpu-temp">0°C</div><div class="lbl">Temp</div></div></div></div>
  <div class="card" id="card-gpu"><div class="lbl">Placa de Vídeo (GPU)</div><div class="grid"><div><div class="val" id="gpu-uso">0%</div><div class="lbl">Uso</div></div><div><div class="val" id="gpu-temp">0°C</div><div class="lbl">Temp</div></div></div></div>
  <div class="card"><div class="lbl" id="lbl-vram">Memória de Vídeo (VRAM)</div><div class="val" id="vram" style="margin-top:6px;">0.0 / 8.0 GB</div></div>
  <div class="card"><div class="lbl">Áudio do Sistema</div><div class="vol-box"><button class="btn btn-sys" style="padding: 8px 12px;" onclick="enviarCmd('MUTE')">Mudo</button><input type="range" id="slider-vol" min="0" max="100" value="50" oninput="atualizarVolVisual(this.value)" onchange="enviarVol(this.value)"><span class="vol-num" id="vol-texto">50%</span></div></div>
  <div class="card"><div class="lbl">Teclado Remoto</div><div class="txt-box"><input type="text" id="campo-texto" placeholder="Digitar no PC..." onkeydown="if(event.key==='Enter') enviarTexto()"><button class="btn" style="padding: 10px 14px;" onclick="enviarTexto()">Enviar</button></div><div class="btn-grid" style="grid-template-columns: repeat(4, 1fr); margin-top: 8px;"><button class="btn btn-sys" onclick="enviarCmd('KEY:enter')">Enter</button><button class="btn btn-sys" onclick="enviarCmd('KEY:space')">Espaço</button><button class="btn btn-sys" onclick="enviarCmd('KEY:esc')">Esc</button><button class="btn btn-sys" onclick="enviarCmd('KEY:alttab')">Alt+Tab</button></div></div>
  <div class="card"><div class="lbl">Biblioteca Steam (Tempo Real)</div><div class="btn-grid" id="lista-jogos"><div class="vazio">Sincronizando jogos do PC...</div></div></div>
  <div class="card"><div class="lbl">Controle de Sessão</div><div class="btn-grid"><button class="btn btn-sys" onclick="enviarCmd('bigpicture')">Big Picture</button><button class="btn btn-sys" onclick="enviarCmd('fechar_jogo')">Fechar Jogo</button><button class="btn btn-danger" style="grid-column: span 2;" onclick="confirmarDesligar()">Desligar PC</button></div></div>
  <div style="margin-top:14px;"><a href="/config" style="color:#8b949e;font-size:12px;text-decoration:none;">⚙️ Configurar Rede Wi-Fi</a></div>
  <script>
    let ultimoHashJogos = ""; let arrastandoVol = false;
    function enviarTexto() { const c = document.getElementById('campo-texto'); if (c.value.trim() !== '') { enviarCmd('TXT:' + c.value); c.value = ''; } }
    function enviarCmd(acao) { fetch('/cmd?acao=' + encodeURIComponent(acao)).catch(() => {}); }
    function atualizarVolVisual(val) { arrastandoVol = true; document.getElementById('vol-texto').innerText = val + '%'; }
    function enviarVol(val) { enviarCmd('VOL:' + val); setTimeout(() => { arrastandoVol = false; }, 1000); }
    function confirmarDesligar() { if (confirm('Tem certeza que deseja desligar o PC agora?')) enviarCmd('desligar_pc'); }
    function renderizarJogos(strJogos) {
      if (strJogos === ultimoHashJogos) return; ultimoHashJogos = strJogos;
      const container = document.getElementById('lista-jogos');
      if (!strJogos) { container.innerHTML = '<div class="vazio">Nenhum jogo Steam detectado</div>'; return; }
      container.innerHTML = '';
      strJogos.split(';').forEach(item => {
        const p = item.split('|');
        if (p.length === 2) { const b = document.createElement('button'); b.className = 'btn'; b.innerText = p[0]; b.onclick = () => enviarCmd('JOGO:' + p[1]); container.appendChild(b); }
      });
    }
    setInterval(() => {
      fetch('/dados').then(r => r.json()).then(d => {
        document.getElementById('fps').innerText = d.fps + ' FPS';
        document.getElementById('cpu-uso').innerText = d.cpuUso + '%';
        document.getElementById('cpu-temp').innerText = d.cpuTemp.toFixed(0) + '°C';
        document.getElementById('gpu-uso').innerText = d.gpuUso + '%';
        document.getElementById('gpu-temp').innerText = d.gpuTemp.toFixed(0) + '°C';
        document.getElementById('vram').innerText = d.vramUsada.toFixed(1) + ' / ' + d.vramTotal.toFixed(1) + ' GB';
        if (d.hw) document.getElementById('hw-info').innerText = d.hw;
        document.getElementById('lbl-vram').innerText = (d.tipoGpu === 'iGPU') ? 'RAM Compartilhada (iGPU)' : 'Memória de Vídeo (VRAM)';
        if (!arrastandoVol && d.vol >= 0) { document.getElementById('slider-vol').value = d.vol; document.getElementById('vol-texto').innerText = d.vol + '%'; }
        document.getElementById('card-cpu').classList.toggle('alerta', d.cpuTemp > 80);
        document.getElementById('card-gpu').classList.toggle('alerta', d.gpuTemp > 85);
        renderizarJogos(d.jogos);
      }).catch(() => {});
    }, 500);
  </script>
</body>
</html>
)rawliteral";
const char paginaWifiHTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CoreDeck Wi-Fi Setup</title>
  <style>
    body { background: #0d1117; color: #e6edf3; font-family: 'Segoe UI', sans-serif; text-align: center; margin: 0; padding: 20px; }
    h1 { color: #00f2fe; font-size: 24px; margin-bottom: 5px; }
    .card { background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 16px; margin: 15px auto; max-width: 360px; }
    .btn { background: #238636; color: #fff; border: none; border-radius: 8px; padding: 12px; width: 100%; font-size: 14px; font-weight: bold; cursor: pointer; margin-top: 10px; }
    .btn-scan { background: #21262d; border: 1px solid #30363d; color: #00f2fe; }
    input { width: 100%; box-sizing: border-box; background: #0d1117; border: 1px solid #30363d; border-radius: 8px; color: #fff; padding: 12px; margin-top: 10px; font-size: 14px; }
    .rede-item { background: #0d1117; border: 1px solid #30363d; border-radius: 8px; padding: 10px; margin-top: 8px; cursor: pointer; display: flex; justify-content: space-between; font-size: 13px; }
    .rede-item:hover { border-color: #00f2fe; }
  </style>
</head>
<body>
  <h1>CoreDeck <span style="font-size:12px;color:#8b949e;">Wi-Fi Setup</span></h1>
  <div class="card">
    <button class="btn btn-scan" onclick="escanear()" id="btn-scan">Escanear Redes / Hotspot</button>
    <div id="lista-redes"></div>
    <input type="text" id="ssid" placeholder="Nome da Rede (SSID)">
    <input type="password" id="senha" placeholder="Senha do Wi-Fi">
    <button class="btn" onclick="salvar()">Salvar e Conectar</button>
    <p id="status" style="font-size:12px;color:#8b949e;margin-top:10px;"></p>
  </div>
  <script>
    function escanear() {
      const btn = document.getElementById('btn-scan');
      btn.innerText = 'Buscando redes...';
      fetch('/scan').then(r => r.json()).then(redes => {
        btn.innerText = 'Escanear Novamente';
        const lista = document.getElementById('lista-redes');
        lista.innerHTML = '';
        redes.forEach(r => {
          const div = document.createElement('div');
          div.className = 'rede-item';
          div.innerHTML = '<span>' + r.ssid + '</span><span style="color:#3fb950;">' + r.rssi + ' dBm</span>';
          div.onclick = () => { document.getElementById('ssid').value = r.ssid; };
          lista.appendChild(div);
        });
      }).catch(() => { btn.innerText = 'Erro ao buscar'; });
    }
    function salvar() {
      const s = document.getElementById('ssid').value.trim();
      const p = document.getElementById('senha').value;
      if (!s) return alert('Digite ou escolha uma rede!');
      document.getElementById('status').innerText = 'Salvando na memória e reiniciando...';
      fetch('/wifi?ssid=' + encodeURIComponent(s) + '&senha=' + encodeURIComponent(p));
    }
  </script>
</body>
</html>
)rawliteral";

void telaDeBoot() {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  int yBase = 24;
  int pulso[] = {0, 0, -4, 4, -14, 18, -8, 2, 0, 0}; 
  for (int x = 0; x < 128; x += 2) {
    int offset = (x >= 54 && x <= 72) ? pulso[(x - 54) / 2] : 0;
    display.drawLine(x, yBase, x + 2, yBase + offset, SSD1306_WHITE);
    display.display();
    delay(12);
    yBase += offset;
  }
  delay(150);
  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(16, 14);
  display.println(F("CoreDeck"));
  display.setTextSize(1);
  display.setCursor(48, 34);
  display.println(F("v3.0"));
  display.drawRect(14, 50, 100, 6, SSD1306_WHITE);
  for (int i = 0; i <= 96; i += 8) {
    display.fillRect(16, 52, i, 2, SSD1306_WHITE);
    display.display();
    delay(25);
  }
  delay(300);
  display.clearDisplay();
}

void atualizarOLED() {
  display.clearDisplay();
  display.ssd1306_command(0xC8);
  display.ssd1306_command(0xA1);
  if (modoConfiguracao) {
    display.setTextSize(1);
    display.setCursor(0, 8);
    display.println(F("MODO CONFIGURACAO"));
    display.drawLine(0, 20, 128, 20, SSD1306_WHITE);
    display.setCursor(0, 28);
    display.println(F("Wi-Fi: CoreDeck-Setup"));
    display.setCursor(0, 42);
    display.println(F("Senha: 12345678"));
    display.setCursor(0, 54);
    display.println(F("IP: 192.168.4.1"));
    display.display();
    return;
  }
  display.setTextSize(2);
  display.setCursor(0, 0);
  display.print("FPS: ");
  display.println(fps);
  display.drawLine(0, 18, 128, 18, SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 24);
  display.print("CPU:  "); display.print(cpuUso); display.print("%  | "); display.print(cpuTemp, 0); display.println(" C");
  display.setCursor(0, 38);
  display.print("GPU:  "); display.print(gpuUso); display.print("%  | "); display.print(gpuTemp, 0); display.println(" C");
  display.setCursor(0, 52);
  display.print(tipoGpu == "iGPU" ? "RAM:  " : "VRAM: ");
  display.print(vramUsada, 1); display.print(" / "); display.print(vramTotal, 1); display.println(" GB");
  if (cpuTemp > 80.0 || gpuTemp > 85.0) {
    alertaPisca = !alertaPisca;
    display.invertDisplay(alertaPisca);
  } else {
    display.invertDisplay(false);
  }
  display.display();
}
void enviarPagina() { server.send(200, "text/html", paginaHTML); }
void enviarPaginaConfig() { server.send(200, "text/html", paginaWifiHTML); }

void enviarJSON() {
  String jogosEscapado = listaJogos;
  jogosEscapado.replace("\"", "");
  String hwEscapado = hwInfo;
  hwEscapado.replace("\"", "");

  char bufferHeader[200];
  snprintf(bufferHeader, sizeof(bufferHeader),
    "{\"fps\":%d,\"cpuUso\":%d,\"cpuTemp\":%.1f,\"gpuUso\":%d,\"gpuTemp\":%.1f,\"vramUsada\":%.1f,\"vramTotal\":%.1f,\"vol\":%d,",
    fps, cpuUso, cpuTemp, gpuUso, gpuTemp, vramUsada, vramTotal, volumeAtual);

  String json = String(bufferHeader) + "\"hw\":\"" + hwEscapado + "\",\"tipoGpu\":\"" + tipoGpu + "\",\"jogos\":\"" + jogosEscapado + "\"}";
  server.send(200, "application/json", json);
}

void processarComando() {
  if (server.hasArg("acao")) {
    Serial.println("CMD:" + server.arg("acao"));
    server.send(200, "text/plain", "OK");
  } else {
    server.send(400, "text/plain", "Erro");
  }
}

void escanearRedes() {
  int n = WiFi.scanNetworks();
  String json = "[";
  for (int i = 0; i < n; ++i) {
    if (i > 0) json += ",";
    String nomeRede = WiFi.SSID(i);
    nomeRede.replace("\"", "");
    json += "{\"ssid\":\"" + nomeRede + "\",\"rssi\":" + String(WiFi.RSSI(i)) + "}";
  }
  json += "]";
  server.send(200, "application/json", json);
}

void salvarWifiNVS() {
  if (server.hasArg("ssid") && server.hasArg("senha")) {
    prefs.begin("coredeck", false);
    prefs.putString("ssid", server.arg("ssid"));
    prefs.putString("senha", server.arg("senha"));
    prefs.end();
    server.send(200, "text/plain", "Salvo! Reiniciando...");
    delay(1000);
    ESP.restart();
  } else {
    server.send(400, "text/plain", "Parametros invalidos");
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(LED_PLACA, OUTPUT);
  pinMode(BOTAO_BOOT, INPUT_PULLUP);

  if (display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Wire.setClock(100000);
    telaDeBoot();
  }

  prefs.begin("coredeck", true);
  String ssidSalvo = prefs.getString("ssid", "");
  String senhaSalva = prefs.getString("senha", "");
  prefs.end();

  if (ssidSalvo.length() > 0) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(ssidSalvo.c_str(), senhaSalva.c_str());
    int tentativas = 0;
    while (WiFi.status() != WL_CONNECTED && tentativas < 30) {
      delay(500);
      tentativas++;
    }
  }

  if (WiFi.status() == WL_CONNECTED) {
    modoConfiguracao = false;
    MDNS.begin("coredeck");
    server.on("/", enviarPagina);
  } else {
    modoConfiguracao = true;
    WiFi.mode(WIFI_AP);
    WiFi.softAP("CoreDeck-Setup", "12345678");
    MDNS.begin("coredeck");
    server.on("/", enviarPaginaConfig);
  }

  server.on("/config", enviarPaginaConfig);
  server.on("/scan", escanearRedes);
  server.on("/wifi", salvarWifiNVS);
  server.on("/dados", enviarJSON);
  server.on("/cmd", processarComando);
  server.begin();
  ultimoDadoRecebido = millis();
}

void loop() {
  server.handleClient();

  if (digitalRead(BOTAO_BOOT) == LOW) {
    unsigned long inicioPress = millis();
    while (digitalRead(BOTAO_BOOT) == LOW) {
      if (millis() - inicioPress >= 4000) {
        prefs.begin("coredeck", false);
        prefs.clear();
        prefs.end();
        ESP.restart();
      }
      delay(50);
    }
    telaLigada = !telaLigada;
    display.ssd1306_command(telaLigada ? SSD1306_DISPLAYON : SSD1306_DISPLAYOFF);
  }

  if (Serial.available() > 0) {
    String dado = Serial.readStringUntil('\n');
    dado.trim();

    if (dado.startsWith("JOGOS:")) {
      listaJogos = dado.substring(6);
    } else if (dado.startsWith("INFO:")) {
      String info = dado.substring(5);
      int sep1 = info.indexOf('|');
      int sep2 = info.indexOf('|', sep1 + 1);
      int sep3 = info.indexOf('|', sep2 + 1);
      if (sep3 > 0) {
        vramTotal = info.substring(sep2 + 1, sep3).toFloat();
        tipoGpu = info.substring(sep3 + 1);
        hwInfo = info.substring(0, sep1) + " • " + info.substring(sep1 + 1, sep2) + " • Steam Sync";
      }
    } else if (dado.length() > 0) {
      int p1 = dado.indexOf(',');
      int p2 = dado.indexOf(',', p1 + 1);
      int p3 = dado.indexOf(',', p2 + 1);
      int p4 = dado.indexOf(',', p3 + 1);
      int p5 = dado.indexOf(',', p4 + 1);
      int p6 = dado.indexOf(',', p5 + 1);
      int p7 = dado.indexOf(',', p6 + 1);

      if (p6 > 0) {
        fps       = dado.substring(0, p1).toInt();
        cpuUso    = dado.substring(p1 + 1, p2).toInt();
        cpuTemp   = dado.substring(p2 + 1, p3).toFloat();
        gpuUso    = dado.substring(p3 + 1, p4).toInt();
        gpuTemp   = dado.substring(p4 + 1, p5).toFloat();
        vramUsada = dado.substring(p5 + 1, p6).toFloat();
        if (p7 > 0) {
          vramTotal   = dado.substring(p6 + 1, p7).toFloat();
          volumeAtual = dado.substring(p7 + 1).toInt();
        } else {
          vramTotal = dado.substring(p6 + 1).toFloat();
        }
        digitalWrite(LED_PLACA, !digitalRead(LED_PLACA));
        ultimoDadoRecebido = millis();
        if (!telaLigada) {
          telaLigada = true;
          display.ssd1306_command(SSD1306_DISPLAYON);
        }
      }
    }
  }

  if (!modoConfiguracao && telaLigada && (millis() - ultimoDadoRecebido > 15000)) {
    telaLigada = false;
    display.ssd1306_command(SSD1306_DISPLAYOFF);
  }

  if (telaLigada && (millis() - ultimaAtualizacaoTela >= 400)) {
    ultimaAtualizacaoTela = millis();
    atualizarOLED();
  }
}