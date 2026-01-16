"""
System Resource Monitor Module
Collects CPU, Memory, Disk, Network, and GPU statistics
"""

import psutil
import time
from datetime import datetime
from typing import Dict, Any, Optional
import platform

# Try to import GPU monitoring libraries
try:
    import pynvml
    pynvml.nvmlInit()
    NVIDIA_GPU_AVAILABLE = True
except:
    NVIDIA_GPU_AVAILABLE = False

# Try to import WMI for Windows temperature monitoring
try:
    import wmi
    WMI_AVAILABLE = True
except:
    WMI_AVAILABLE = False


class SystemMonitor:
    def __init__(self):
        self.last_net_io = psutil.net_io_counters()
        self.last_disk_io = psutil.disk_io_counters()
        self.last_time = time.time()
        
    def get_cpu_stats(self) -> Dict[str, Any]:
        """Get CPU usage and temperature"""
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_percent_per_core = psutil.cpu_percent(interval=0.1, percpu=True)
        cpu_freq = psutil.cpu_freq()
        cpu_count = psutil.cpu_count()
        cpu_count_physical = psutil.cpu_count(logical=False)
        
        # Try to get CPU temperature
        cpu_temp = None
        if WMI_AVAILABLE and platform.system() == 'Windows':
            try:
                w = wmi.WMI(namespace="root\\OpenHardwareMonitor")
                temperature_infos = w.Sensor()
                for sensor in temperature_infos:
                    if sensor.SensorType == 'Temperature' and 'CPU' in sensor.Name:
                        cpu_temp = sensor.Value
                        break
            except:
                pass
        
        # Try psutil sensors (Linux)
        if cpu_temp is None:
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    for name, entries in temps.items():
                        for entry in entries:
                            if 'cpu' in name.lower() or 'core' in entry.label.lower():
                                cpu_temp = entry.current
                                break
                        if cpu_temp:
                            break
            except:
                pass
        
        return {
            'percent': cpu_percent,
            'percent_per_core': cpu_percent_per_core,
            'frequency_current': cpu_freq.current if cpu_freq else None,
            'frequency_max': cpu_freq.max if cpu_freq else None,
            'cores_logical': cpu_count,
            'cores_physical': cpu_count_physical,
            'temperature': cpu_temp
        }
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory usage statistics"""
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        return {
            'total': mem.total,
            'available': mem.available,
            'used': mem.used,
            'percent': mem.percent,
            'total_gb': round(mem.total / (1024**3), 2),
            'used_gb': round(mem.used / (1024**3), 2),
            'available_gb': round(mem.available / (1024**3), 2),
            'swap_total': swap.total,
            'swap_used': swap.used,
            'swap_percent': swap.percent
        }
    
    def get_disk_stats(self) -> Dict[str, Any]:
        """Get disk usage and I/O statistics"""
        partitions = []
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                partitions.append({
                    'device': partition.device,
                    'mountpoint': partition.mountpoint,
                    'fstype': partition.fstype,
                    'total_gb': round(usage.total / (1024**3), 2),
                    'used_gb': round(usage.used / (1024**3), 2),
                    'free_gb': round(usage.free / (1024**3), 2),
                    'percent': usage.percent
                })
            except:
                pass
        
        # Calculate disk I/O speed
        current_disk_io = psutil.disk_io_counters()
        current_time = time.time()
        time_delta = current_time - self.last_time
        
        if time_delta > 0:
            read_speed = (current_disk_io.read_bytes - self.last_disk_io.read_bytes) / time_delta
            write_speed = (current_disk_io.write_bytes - self.last_disk_io.write_bytes) / time_delta
        else:
            read_speed = 0
            write_speed = 0
        
        return {
            'partitions': partitions,
            'read_speed_mb': round(read_speed / (1024**2), 2),
            'write_speed_mb': round(write_speed / (1024**2), 2),
            'read_count': current_disk_io.read_count,
            'write_count': current_disk_io.write_count
        }
    
    def get_network_stats(self) -> Dict[str, Any]:
        """Get network traffic statistics"""
        current_net_io = psutil.net_io_counters()
        current_time = time.time()
        time_delta = current_time - self.last_time
        
        if time_delta > 0:
            bytes_sent_speed = (current_net_io.bytes_sent - self.last_net_io.bytes_sent) / time_delta
            bytes_recv_speed = (current_net_io.bytes_recv - self.last_net_io.bytes_recv) / time_delta
        else:
            bytes_sent_speed = 0
            bytes_recv_speed = 0
        
        # Get per-interface stats
        interfaces = {}
        try:
            net_if_stats = psutil.net_if_stats()
            net_if_addrs = psutil.net_if_addrs()
            for iface, stats in net_if_stats.items():
                interfaces[iface] = {
                    'isup': stats.isup,
                    'speed': stats.speed
                }
        except:
            pass
        
        return {
            'bytes_sent_total': current_net_io.bytes_sent,
            'bytes_recv_total': current_net_io.bytes_recv,
            'bytes_sent_total_mb': round(current_net_io.bytes_sent / (1024**2), 2),
            'bytes_recv_total_mb': round(current_net_io.bytes_recv / (1024**2), 2),
            'send_speed_mb': round(bytes_sent_speed / (1024**2), 2),
            'recv_speed_mb': round(bytes_recv_speed / (1024**2), 2),
            'send_speed_kb': round(bytes_sent_speed / 1024, 2),
            'recv_speed_kb': round(bytes_recv_speed / 1024, 2),
            'packets_sent': current_net_io.packets_sent,
            'packets_recv': current_net_io.packets_recv,
            'interfaces': interfaces
        }
    
    def get_gpu_stats(self) -> Optional[Dict[str, Any]]:
        """Get GPU statistics (NVIDIA only)"""
        if not NVIDIA_GPU_AVAILABLE:
            return None
        
        try:
            gpu_count = pynvml.nvmlDeviceGetCount()
            gpus = []
            
            for i in range(gpu_count):
                handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                name = pynvml.nvmlDeviceGetName(handle)
                if isinstance(name, bytes):
                    name = name.decode('utf-8')
                
                memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
                utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                
                try:
                    temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                except:
                    temperature = None
                
                try:
                    power = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000  # Convert to Watts
                except:
                    power = None
                
                gpus.append({
                    'id': i,
                    'name': name,
                    'memory_total_mb': round(memory.total / (1024**2), 2),
                    'memory_used_mb': round(memory.used / (1024**2), 2),
                    'memory_free_mb': round(memory.free / (1024**2), 2),
                    'memory_percent': round((memory.used / memory.total) * 100, 1),
                    'utilization_gpu': utilization.gpu,
                    'utilization_memory': utilization.memory,
                    'temperature': temperature,
                    'power_watts': round(power, 1) if power else None
                })
            
            return {'count': gpu_count, 'gpus': gpus}
        except Exception as e:
            return None
    
    def get_all_stats(self) -> Dict[str, Any]:
        """Get all system statistics"""
        stats = {
            'timestamp': datetime.now().isoformat(),
            'cpu': self.get_cpu_stats(),
            'memory': self.get_memory_stats(),
            'disk': self.get_disk_stats(),
            'network': self.get_network_stats(),
            'gpu': self.get_gpu_stats()
        }
        
        # Update last values for rate calculations
        self.last_net_io = psutil.net_io_counters()
        self.last_disk_io = psutil.disk_io_counters()
        self.last_time = time.time()
        
        return stats


# Singleton instance
_monitor = None

def get_monitor() -> SystemMonitor:
    global _monitor
    if _monitor is None:
        _monitor = SystemMonitor()
    return _monitor


if __name__ == "__main__":
    # Test the monitor
    monitor = SystemMonitor()
    import json
    print(json.dumps(monitor.get_all_stats(), indent=2))
