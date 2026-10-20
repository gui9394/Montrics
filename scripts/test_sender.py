#!/usr/bin/env python3
import argparse
import json
import os
import random
import sys
import time

try:
    import serial
except ImportError:
    print("Erro: A biblioteca 'pyserial' não está instalada.")
    print("Instale executando: pip install pyserial")
    sys.exit(1)

DEFAULT_PORT = '/dev/ttyUSB0'
DEFAULT_BAUD = 115200
DEFAULT_LAYOUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'layouts',
    'default_320x240.json'
)

def get_device_search_payload():
    return {
        "type": "device_search",
        "device": "PcMon"
    }

def load_layout_payload(layout_file: str):
    if not os.path.exists(layout_file):
        raise FileNotFoundError(f"Arquivo de layout não encontrado: {layout_file}")
    with open(layout_file, 'r', encoding='utf-8') as f:
        return json.load(f)

data_counter = 0

def generate_telemetry_data():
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

    return {
        "type": "data",
        "cpu_use": random.randint(40, 85),
        "cpu_clock": random.randint(3800, 4400),
        "cpu_temp": random.randint(55, 75),
        "ram_use": round(random.uniform(6.5, 12.0), 1),
        
        "gpu_use": random.randint(50, 99),
        "gpu_clock": random.randint(2100, 2450),
        "gpu_temp": random.randint(45, 68),
        "vram_use": round(random.uniform(4.5, 7.8), 1),
        
        "fps_app": fps_app,
        "fps_app_min": fps_app_min,
        "ft_app": ft_app,

        "fps_out": fps_out,
        "fps_out_min": fps_out_min,
        "ft_out": ft_out,
        "fg_active": fg_active
    }

def main():
    parser = argparse.ArgumentParser(description="PcMon Dynamic Layout & Telemetry Sender Test")
    parser.add_argument("--port", "-p", default=DEFAULT_PORT, help="Porta serial (padrão: /dev/ttyUSB0)")
    parser.add_argument("--baud", "-b", type=int, default=DEFAULT_BAUD, help="Baud rate (padrão: 115200)")
    parser.add_argument("--layout", "-l", default=DEFAULT_LAYOUT_PATH, help="Caminho do arquivo de layout JSON")
    args = parser.parse_args()

    print(f"Tentando conectar na porta {args.port} a {args.baud} bps...")
    
    try:
        ser = serial.Serial(args.port, args.baud, timeout=2)
        time.sleep(2)  # Aguarda estabilização do ESP32 após conexão DTR
        
        # 1. Envia Pacote de Busca de Dispositivo (device_search)
        search_data = get_device_search_payload()
        search_payload = json.dumps(search_data) + "\n"
        ser.write(search_payload.encode('utf-8'))
        print(f"[SEARCH Enviado]: {search_payload.strip()}")
        
        # 2. Aguarda resposta device_info do firmware
        response_line = ser.readline().decode('utf-8', errors='ignore').strip()
        if response_line:
            print(f"[DEVICE_INFO Recebido]: {response_line}")
        else:
            print("[AVISO]: Nenhuma resposta recebida para o search (dispositivo em modo escuta passiva).")

        time.sleep(0.5)

        # 3. Envia Pacote de Layout Dinâmico (layout_config)
        layout_data = load_layout_payload(args.layout)
        layout_payload = json.dumps(layout_data) + "\n"
        ser.write(layout_payload.encode('utf-8'))
        print(f"[LAYOUT_CONFIG Enviado]: {len(layout_data.get('widgets', []))} widgets configurados.")

        # 4. Aguarda confirmação layout_ack do firmware
        ack_line = ser.readline().decode('utf-8', errors='ignore').strip()
        if ack_line:
            print(f"[LAYOUT_ACK Recebido]: {ack_line}")
        time.sleep(0.5)

        print("\nEnviando telemetria 'data' a cada 500ms... (Ctrl+C para parar)\n")
        
        # 5. Loop contínuo de telemetria desacoplada
        while True:
            data = generate_telemetry_data()
            payload = json.dumps(data) + "\n"
            
            ser.write(payload.encode('utf-8'))
            print(f"[DATA Enviado]: {payload.strip()}")
            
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
