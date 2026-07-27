import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any
import json
import os

from config import ConfigManager, DaemonConfig
from core.serial_manager import SerialManager
from providers import LinuxCPUProvider, AmdSysfsGPUProvider, VulkanFrameProvider, HardwareMonitor

app = FastAPI(title="PcMon Daemon")

# Allow CORS for the GUI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Providers and ConfigManager globally
cpu_provider = None
gpu_provider = None
frame_provider = None
provider = None
serial_manager = None
config_manager = ConfigManager()

@app.on_event("startup")
async def startup_event():
    global cpu_provider, gpu_provider, frame_provider, provider, serial_manager
    config = config_manager.load()
    cpu_provider = LinuxCPUProvider()
    gpu_provider = AmdSysfsGPUProvider()
    frame_provider = VulkanFrameProvider()
    provider = HardwareMonitor(cpu_provider, gpu_provider, frame_provider, config)
    serial_manager = SerialManager(provider, config)
    serial_manager.start()

@app.on_event("shutdown")
async def shutdown_event():
    if serial_manager:
        serial_manager.stop()

@app.get("/api/config")
async def get_config():
    if serial_manager:
        return serial_manager.get_device_config_payload()
    return config_manager.load().to_dict()

@app.post("/api/config")
async def update_config(config_data: Dict[str, Any]):
    config = DaemonConfig.from_dict(config_data)
    config_manager.save(config)
    if provider:
        provider.config = config
    if serial_manager:
        serial_manager.update_config(config)
    return {"status": "success", "message": "Config updated and sent to device"}

@app.get("/api/status")
async def get_status():
    is_connected = serial_manager is not None and serial_manager.serial_port is not None and serial_manager.serial_port.is_open
    return {
        "connected": is_connected,
        "port": serial_manager.serial_port.port if is_connected else None
    }

if __name__ == "__main__":
    uvicorn.run("daemon:app", host="127.0.0.1", port=8080, log_level="info")

