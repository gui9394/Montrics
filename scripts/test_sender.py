#!/usr/bin/env python3
import argparse
import json
import os
import random
import struct
import sys
import time

try:
    import serial
except ImportError:
    print("Erro: A biblioteca 'pyserial' não está instalada.")
    print("Instale executando: pip install pyserial")
    sys.exit(1)

try:
    import msgpack
except ImportError:
    print("Erro: A biblioteca 'msgpack' não está instalada.")
    print("Instale executando: pip install msgpack")
    sys.exit(1)

try:
    import yaml
except ImportError:
    print("Erro: A biblioteca 'pyyaml' não está instalada.")
    print("Instale executando: pip install pyyaml")
    sys.exit(1)

MAGIC_HEADER = b"\xAA\x55"
DEFAULT_PORT = '/dev/ttyUSB0'
DEFAULT_BAUD = 460800
DEFAULT_LAYOUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'device-layout',
    'default_320x240',
    'layout.yml'
)

# Adiciona diretório do daemon ao sys.path para reutilizar utilitários
_daemon_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "daemon")
if _daemon_dir not in sys.path:
    sys.path.insert(0, _daemon_dir)

try:
    from montrics_daemon.device.image_converter import process_layout_icons
    from montrics_daemon.device.font_converter import process_layout_fonts
except ImportError:
    process_layout_icons = None
    process_layout_fonts = None


def encode_frame(payload_dict: dict) -> bytes:
    """Empacota um dicionário em MessagePack com cabeçalho 0xAA 0x55 + tamanho uint16."""
    packed = msgpack.packb(payload_dict, use_bin_type=True)
    length = len(packed)
    header = MAGIC_HEADER + struct.pack(">H", length)
    return header + packed


def decode_frame(ser: serial.Serial, timeout: float = 1.5) -> dict:
    """Lê da porta serial aguardando frame MessagePack de resposta."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        b1 = ser.read(1)
        if not b1:
            continue

        # Detecta cabeçalho binário MessagePack 0xAA 0x55
        if b1 == b"\xAA":
            b2 = ser.read(1)
            if b2 == b"\x55":
                len_bytes = ser.read(2)
                if len(len_bytes) == 2:
                    length = struct.unpack(">H", len_bytes)[0]
                    payload_bytes = ser.read(length)
                    if len(payload_bytes) == length:
                        return msgpack.unpackb(payload_bytes, raw=False)
    return {}


def get_device_search_payload():
    return {
        "type": "device_search",
        "device": "Montrics"
    }


def load_layout_payload(layout_file: str) -> dict:
    if not os.path.isfile(layout_file):
        # Tenta resolver relativo à raiz do repositório se executado de subdiretórios
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(root_dir, layout_file)
        if os.path.isfile(candidate):
            layout_file = candidate
        else:
            raise FileNotFoundError(
                f"Arquivo de layout não encontrado: '{layout_file}'. "
                "Informe o caminho direto para o arquivo layout.yml (ex: --layout device-layout/default_320x240/layout.yml)"
            )
    with open(layout_file, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
    if "type" not in data:
        data["type"] = "layout_config"
    if process_layout_icons:
        data = process_layout_icons(data, layout_dir=os.path.dirname(os.path.abspath(layout_file)))
    if process_layout_fonts:
        data = process_layout_fonts(data, layout_dir=os.path.dirname(os.path.abspath(layout_file)))
    return data


data_counter = 0


def generate_telemetry_data(offline_ids=(), include_status=True):
    global data_counter
    data_counter += 1
    
    # Alterna geração de quadros a cada 20 envios (10 segundos a 500ms por ciclo)
    fg_active = (data_counter // 20) % 2 == 0

    fps_app = random.randint(55, 75)
    ft_app = round(1000.0 / fps_app, 2)
    fps_app_min = max(30, fps_app - random.randint(10, 20))

    if fg_active:
        fps_out = fps_app * 2
        fps_out_min = fps_app_min * 2
        ft_out = round(1000.0 / fps_out, 2)
    else:
        fps_out = fps_app
        fps_out_min = fps_app_min
        ft_out = ft_app

    c_clk = random.randint(3800, 4400)
    g_clk = random.randint(2100, 2450)

    payload = {
        "type": "data",
        "cpu": {
            "use": random.randint(40, 85),
            "clock": c_clk,
            "temp": random.randint(55, 75),
            "name": "Intel i5-10400F",
        },
        "ram": {
            "use": random.randint(6656, 12288),
            "swap": random.randint(128, 1024),
        },
        "gpu": {
            "use": random.randint(50, 99),
            "clock": g_clk,
            "temp": random.randint(45, 68),
            "vram_use": random.randint(4096, 6963),
            "vram_shared": random.randint(512, 1280),
            "name": "AMD RX 6600 XT",
        },
        "frame": {
            "fps_app": fps_app,
            "fps_app_min": fps_app_min,
            "ft_app": ft_app,
            "fps_out": fps_out,
            "fps_out_min": fps_out_min,
            "ft_out": ft_out,
            "fg_active": fg_active,
        },
        "net": {
            "down": random.randint(1024, 15360),
            "up": random.randint(256, 4096),
        },
    }
    if include_status:
        offline = set(offline_ids)
        payload["_status"] = {
            monitor_id: monitor_id not in offline
            for monitor_id in payload
            if monitor_id != "type"
        }
    return payload


def main():
    parser = argparse.ArgumentParser(description="Montrics MessagePack & YAML Dynamic Layout Sender")
    parser.add_argument("--port", "-p", default=DEFAULT_PORT, help="Porta serial (padrão: /dev/ttyUSB0)")
    parser.add_argument("--baud", "-b", type=int, default=DEFAULT_BAUD, help="Baud rate (padrão: 115200)")
    parser.add_argument("--layout", "-l", default=DEFAULT_LAYOUT_PATH, help="Caminho do arquivo de layout (YAML)")
    parser.add_argument(
        "--rotation",
        "-r",
        choices=["landscape", "landscape_inverted", "portrait", "portrait_inverted"],
        help="Configurar rotação da tela ('landscape', 'landscape_inverted', 'portrait', 'portrait_inverted')",
    )
    parser.add_argument(
        "--offline",
        action="append",
        default=[],
        metavar="ID",
        help="Marca o monitor ID como indisponível em _status (pode repetir)",
    )
    parser.add_argument(
        "--no-status",
        action="store_true",
        help="Omite _status do pacote data (simula daemon antigo)",
    )
    args = parser.parse_args()

    print(f"Tentando conectar na porta {args.port} a {args.baud} bps...")
    
    try:
        ser = serial.Serial(args.port, args.baud, timeout=1)
        time.sleep(2)  # Aguarda estabilização do ESP32 após conexão DTR
        
        # 1. Envia Busca de Dispositivo em MessagePack
        search_data = get_device_search_payload()
        ser.write(encode_frame(search_data))
        print(f"[SEARCH Enviado via MessagePack]")
        
        # 2. Aguarda resposta device_info
        dev_info = decode_frame(ser, timeout=1.5)
        if not dev_info and ser.baudrate != 115200:
            print(f"[AVISO]: Sem resposta a {ser.baudrate} bps. Testando fallback para 115200 bps...")
            ser.baudrate = 115200
            time.sleep(0.3)
            ser.reset_input_buffer()
            ser.write(encode_frame(search_data))
            dev_info = decode_frame(ser, timeout=1.5)
            if dev_info:
                print(f"[FALLBACK SUCESSO]: Conectado ao dispositivo a 115200 bps.")

        if dev_info:
            print(f"[DEVICE_INFO Recebido]: {dev_info}")
        else:
            print("[AVISO]: Nenhuma resposta recebida para o search (dispositivo em modo escuta passiva).")

        time.sleep(0.3)

        # 3. Envia configuração de rotação se especificada
        if args.rotation:
            config_payload = {
                "type": "config",
                "screen": {
                    "rotation": args.rotation
                },
                "save": True
            }
            ser.write(encode_frame(config_payload))
            print(f"[CONFIG Enviado]: Definindo screen.rotation = '{args.rotation}'")
            cfg_ack = decode_frame(ser, timeout=2.0)
            if cfg_ack:
                print(f"[CONFIG_ACK Recebido]: {cfg_ack}")
            time.sleep(0.3)

        # 3. Carrega e envia Layout Dinâmico (YAML -> MessagePack)
        layout_data = load_layout_payload(args.layout)
        layout_frame = encode_frame(layout_data)
        ser.write(layout_frame)
        widgets_count = len(layout_data.get("widgets", []))
        print(f"[LAYOUT_CONFIG Enviado]: {widgets_count} widgets carregados de '{os.path.basename(args.layout)}' ({len(layout_frame)} bytes binários).")

        # 4. Aguarda confirmação layout_ack
        ack = decode_frame(ser, timeout=2.0)
        if ack:
            print(f"[LAYOUT_ACK Recebido]: {ack}")
        time.sleep(0.5)

        print("\nEnviando telemetria 'data' em MessagePack binário a cada 500ms... (Ctrl+C para parar)\n")
        
        # 5. Loop contínuo de telemetria binária
        while True:
            data = generate_telemetry_data(args.offline, include_status=not args.no_status)
            frame = encode_frame(data)
            ser.write(frame)

            print(f"[DATA MsgPack]: {data}")
            
            time.sleep(0.5)
            
    except serial.SerialException as e:
        print(f"\nErro de conexão na porta serial: {e}")
        print("Verifique se a placa está conectada e se você tem permissões de acesso.")
    except KeyboardInterrupt:
        print("\nTeste encerrado pelo usuário.")
    finally:
        if 'ser' in locals() and ser.is_open:
            ser.close()


if __name__ == "__main__":
    main()
