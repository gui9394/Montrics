#!/usr/bin/env python3
import time
import json
import random
import sys

try:
    import serial
except ImportError:
    print("Erro: A biblioteca 'pyserial' não está instalada.")
    print("Instale executando: pip install pyserial")
    sys.exit(1)

PORT = '/dev/ttyUSB0'
BAUD_RATE = 115200

def get_device_search_payload():
    return {
        "type": "device_search",
        "device": "PcMon"
    }

def get_config_payload():
    return {
        "type": "device_config",
        "cpu_title": "CPU",
        "cpu_subtitle_1": "Intel Core",
        "cpu_subtitle_2": "i5 11600K",
        "gpu_title": "GPU",
        "gpu_subtitle_1": "AMD Radeon",
        "gpu_subtitle_2": "RX 6600XT",
        "fps_title": "App",
        "ft_title": "Frametime",
        "temp_unit": "C",
        "mem_unit": "GB",
        "freq_unit": "MHz",
        "fps_min_unit": "1%",
        "bg_color": "#000000",
        
        # 1. Cores CPU
        "cpu_title_color":      "#FFFFFF", # Branco
        "cpu_subtitle_1_color": "#757575", # Cinza
        "cpu_subtitle_2_color": "#0068B5", # Azul Intel
        "cpu_vals_color":       "#FFFFFF", # Branco
        "cpu_units_color":      "#B0BEC5", # Cinza claro
        "cpu_icon_color":       "#0068B5", # Azul Intel (Ícone CPU)
        
        # 2. Cores GPU
        "gpu_title_color":      "#FFFFFF", # Branco
        "gpu_subtitle_1_color": "#757575", # Cinza
        "gpu_subtitle_2_color": "#ED1C24", # Vermelho AMD
        "gpu_vals_color":       "#FFFFFF", # Branco
        "gpu_units_color":      "#B0BEC5", # Cinza claro
        "gpu_icon_color":       "#ED1C24", # Vermelho AMD (Ícone GPU)
        
        # 3. Cores FPS
        "fps_title_color":    "#FFFFFF", # Branco
        "fps_val_color":      "#00E676", # Verde
        "fps_unit_color":     "#B0BEC5", # Cinza claro
        "fps_min_val_color":  "#FFFFFF", # Branco
        "fps_min_unit_color": "#B0BEC5", # Cinza claro
        "fps_chart_color":    "#00E676", # Verde
        "fps_icon_color":     "#00E676", # Verde (Ícone FPS)
        
        # 4. Cores FT
        "ft_title_color":  "#FFFFFF", # Branco
        "ft_val_color":    "#FFD600", # Amarelo
        "ft_unit_color":   "#B0BEC5", # Cinza claro
        "ft_chart_color":  "#FFD600", # Amarelo
        "ft_icon_color":   "#FFD600"  # Amarelo (Ícone FT)
    }

def generate_telemetry_data():
    fps = random.randint(90, 140)
    fps_min = random.randint(45, 65)
    frametime = round(1000.0 / fps, 1)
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
        
        "fps": fps,
        "fps_min": fps_min,
        "ft": frametime
    }

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else PORT
    print(f"Tentando conectar na porta {port} a {BAUD_RATE} bps...")
    
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=2)
        time.sleep(2)
        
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
            print("[AVISO]: Nenhuma resposta recebida para o search (dispositivo em modo escuta passiva ou inicializando).")

        time.sleep(0.5)

        # 3. Envia Pacote de Configuração Inicial (device_config)
        config_data = get_config_payload()
        config_payload = json.dumps(config_data) + "\n"
        ser.write(config_payload.encode('utf-8'))
        print(f"[DEVICE_CONFIG Enviado]: {config_payload.strip()}")
        time.sleep(0.5)

        print("\nEnviando telemetria 'data' a cada 500ms... (Ctrl+C para parar)\n")
        
        # 4. Loop de telemetria leve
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
