/**
 * System Resource Monitor - Main JavaScript
 * Real-time monitoring with Socket.IO and Chart.js
 */

// ===== Global State =====
let socket;
let charts = {};
let isMonitoring = false;
let monitoringStartTime = null;
let monitoringDuration = 300; // 5 minutes in seconds
let dataPointCount = 0;
let timerInterval = null;

const MAX_DATA_POINTS = 60;

// ===== Chart Configuration =====
const chartColors = {
    cpu: { main: '#00d9ff', gradient: ['rgba(0, 217, 255, 0.3)', 'rgba(0, 217, 255, 0)'] },
    memory: { main: '#ff6b6b', gradient: ['rgba(255, 107, 107, 0.3)', 'rgba(255, 107, 107, 0)'] },
    networkSend: { main: '#4ecdc4', gradient: ['rgba(78, 205, 196, 0.3)', 'rgba(78, 205, 196, 0)'] },
    networkRecv: { main: '#ffe66d', gradient: ['rgba(255, 230, 109, 0.3)', 'rgba(255, 230, 109, 0)'] },
    gpu: { main: '#a855f7', gradient: ['rgba(168, 85, 247, 0.3)', 'rgba(168, 85, 247, 0)'] },
    gpuMem: { main: '#f472b6', gradient: ['rgba(244, 114, 182, 0.3)', 'rgba(244, 114, 182, 0)'] }
};

const defaultChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 300 },
    plugins: {
        legend: { display: false }
    },
    scales: {
        x: {
            display: false,
            grid: { display: false }
        },
        y: {
            min: 0,
            max: 100,
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: { color: 'rgba(255, 255, 255, 0.5)', font: { size: 10 } }
        }
    },
    elements: {
        point: { radius: 0 },
        line: { tension: 0.4 }
    }
};

// ===== Initialization =====
document.addEventListener('DOMContentLoaded', () => {
    initCharts();
    initSocket();
    initEventListeners();
    fetchInitialStats();
});

function initCharts() {
    // CPU Chart
    charts.cpu = createChart('cpuChart', chartColors.cpu, 'CPU %');
    
    // Memory Chart
    charts.memory = createChart('memoryChart', chartColors.memory, 'Memory %');
    
    // Network Chart (dual line)
    charts.network = createDualChart('networkChart', 
        chartColors.networkSend, chartColors.networkRecv,
        'Send', 'Recv', { max: undefined });
    
    // GPU Chart (dual line)
    charts.gpu = createDualChart('gpuChart',
        chartColors.gpu, chartColors.gpuMem,
        'GPU', 'VRAM');
}

function createChart(canvasId, colors, label) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, 0, 150);
    gradient.addColorStop(0, colors.gradient[0]);
    gradient.addColorStop(1, colors.gradient[1]);
    
    return new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: label,
                data: [],
                borderColor: colors.main,
                backgroundColor: gradient,
                fill: true,
                borderWidth: 2
            }]
        },
        options: { ...defaultChartOptions }
    });
}

function createDualChart(canvasId, colors1, colors2, label1, label2, options = {}) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    const gradient1 = ctx.createLinearGradient(0, 0, 0, 150);
    gradient1.addColorStop(0, colors1.gradient[0]);
    gradient1.addColorStop(1, colors1.gradient[1]);
    
    const gradient2 = ctx.createLinearGradient(0, 0, 0, 150);
    gradient2.addColorStop(0, colors2.gradient[0]);
    gradient2.addColorStop(1, colors2.gradient[1]);
    
    const chartOptions = { ...defaultChartOptions };
    if (options.max !== undefined) {
        chartOptions.scales = {
            ...chartOptions.scales,
            y: { ...chartOptions.scales.y, max: options.max }
        };
    }
    
    return new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: label1,
                    data: [],
                    borderColor: colors1.main,
                    backgroundColor: gradient1,
                    fill: true,
                    borderWidth: 2
                },
                {
                    label: label2,
                    data: [],
                    borderColor: colors2.main,
                    backgroundColor: 'transparent',
                    fill: false,
                    borderWidth: 2
                }
            ]
        },
        options: chartOptions
    });
}

// ===== Socket.IO =====
function initSocket() {
    socket = io();
    
    socket.on('connect', () => {
        updateConnectionStatus('connected');
    });
    
    socket.on('disconnect', () => {
        updateConnectionStatus('disconnected');
    });
    
    socket.on('connected', (data) => {
        console.log('Connected to server:', data);
    });
    
    socket.on('stats_update', (data) => {
        updateDashboard(data);
        if (isMonitoring) {
            dataPointCount++;
            updateMonitoringInfo();
        }
    });
    
    socket.on('monitoring_stopped', (data) => {
        stopMonitoringUI();
        showToast(`모니터링 완료! ${data.data_points}개의 데이터 수집됨`, 'success');
    });
}

function updateConnectionStatus(status) {
    const statusEl = document.getElementById('connectionStatus');
    const indicator = statusEl.querySelector('.status-indicator');
    const text = statusEl.querySelector('.status-text');
    
    indicator.className = 'status-indicator ' + status;
    
    switch (status) {
        case 'connected':
            text.textContent = '연결됨';
            break;
        case 'disconnected':
            text.textContent = '연결 끊김';
            break;
        default:
            text.textContent = '연결 중...';
    }
}

// ===== Event Listeners =====
function initEventListeners() {
    document.getElementById('startBtn').addEventListener('click', startMonitoring);
    document.getElementById('stopBtn').addEventListener('click', stopMonitoring);
    document.getElementById('reportBtn').addEventListener('click', generateReport);
}

async function startMonitoring() {
    try {
        const response = await fetch('/api/start-monitoring', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ duration: monitoringDuration })
        });
        
        const data = await response.json();
        
        if (response.ok) {
            isMonitoring = true;
            monitoringStartTime = Date.now();
            dataPointCount = 0;
            
            document.getElementById('startBtn').disabled = true;
            document.getElementById('stopBtn').disabled = false;
            document.getElementById('reportBtn').disabled = true;
            document.getElementById('progressContainer').style.display = 'flex';
            
            // Start timer for progress
            timerInterval = setInterval(updateProgress, 1000);
            
            showToast('5분 모니터링 시작됨', 'info');
        } else {
            showToast(data.error || '모니터링 시작 실패', 'error');
        }
    } catch (error) {
        showToast('서버 연결 오류', 'error');
    }
}

async function stopMonitoring() {
    try {
        const response = await fetch('/api/stop-monitoring', { method: 'POST' });
        const data = await response.json();
        
        if (response.ok) {
            stopMonitoringUI();
            showToast('모니터링 중지됨', 'info');
        }
    } catch (error) {
        showToast('서버 연결 오류', 'error');
    }
}

function stopMonitoringUI() {
    isMonitoring = false;
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
    
    document.getElementById('startBtn').disabled = false;
    document.getElementById('stopBtn').disabled = true;
    document.getElementById('reportBtn').disabled = false;
}

async function generateReport() {
    try {
        showToast('PDF 리포트 생성 중...', 'info');
        
        const response = await fetch('/api/generate-report', { method: 'POST' });
        const data = await response.json();
        
        if (response.ok) {
            showToast('PDF 리포트가 생성되었습니다!', 'success');
            
            // Download the file
            window.location.href = `/api/download-report/${data.filename}`;
        } else {
            showToast(data.error || 'PDF 생성 실패', 'error');
        }
    } catch (error) {
        showToast('서버 연결 오류', 'error');
    }
}

function updateProgress() {
    if (!monitoringStartTime) return;
    
    const elapsed = (Date.now() - monitoringStartTime) / 1000;
    const progress = Math.min((elapsed / monitoringDuration) * 100, 100);
    
    document.getElementById('progressFill').style.width = `${progress}%`;
    document.getElementById('progressText').textContent = `${Math.round(progress)}%`;
    
    if (progress >= 100) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
}

function updateMonitoringInfo() {
    document.getElementById('dataPoints').textContent = `데이터 포인트: ${dataPointCount}`;
    
    if (monitoringStartTime) {
        const elapsed = Math.floor((Date.now() - monitoringStartTime) / 1000);
        const minutes = Math.floor(elapsed / 60);
        const seconds = elapsed % 60;
        document.getElementById('monitoringTime').textContent = 
            `경과 시간: ${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    }
}

// ===== Dashboard Updates =====
async function fetchInitialStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        updateDashboard(data);
    } catch (error) {
        console.error('Failed to fetch initial stats:', error);
    }
    
    // Continue polling for real-time updates
    setInterval(async () => {
        if (!isMonitoring) {
            try {
                const response = await fetch('/api/stats');
                const data = await response.json();
                updateDashboard(data);
            } catch (error) {
                console.error('Failed to fetch stats:', error);
            }
        }
    }, 1000);
}

function updateDashboard(data) {
    updateCPU(data.cpu);
    updateMemory(data.memory);
    updateNetwork(data.network);
    updateGPU(data.gpu);
    updateDisk(data.disk);
}

function updateChart(chart, value, maxPoints = MAX_DATA_POINTS) {
    const now = new Date().toLocaleTimeString();
    
    chart.data.labels.push(now);
    chart.data.datasets[0].data.push(value);
    
    if (chart.data.labels.length > maxPoints) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }
    
    chart.update('none');
}

function updateDualChartData(chart, value1, value2, maxPoints = MAX_DATA_POINTS) {
    const now = new Date().toLocaleTimeString();
    
    chart.data.labels.push(now);
    chart.data.datasets[0].data.push(value1);
    chart.data.datasets[1].data.push(value2);
    
    if (chart.data.labels.length > maxPoints) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
        chart.data.datasets[1].data.shift();
    }
    
    // Auto-scale for network chart
    const allValues = [...chart.data.datasets[0].data, ...chart.data.datasets[1].data];
    const maxValue = Math.max(...allValues, 1);
    chart.options.scales.y.max = Math.ceil(maxValue * 1.2);
    
    chart.update('none');
}

function updateCPU(cpu) {
    document.getElementById('cpuValue').textContent = `${cpu.percent.toFixed(1)}%`;
    document.getElementById('cpuCores').textContent = `${cpu.cores_physical}C/${cpu.cores_logical}T`;
    document.getElementById('cpuFreq').textContent = cpu.frequency_current 
        ? `${(cpu.frequency_current / 1000).toFixed(2)} GHz` : '-';
    document.getElementById('cpuTemp').textContent = cpu.temperature 
        ? `${cpu.temperature.toFixed(1)}°C` : '-';
    
    updateChart(charts.cpu, cpu.percent);
}

function updateMemory(memory) {
    document.getElementById('memValue').textContent = `${memory.percent.toFixed(1)}%`;
    document.getElementById('memUsed').textContent = `${memory.used_gb} GB`;
    document.getElementById('memFree').textContent = `${memory.available_gb} GB`;
    document.getElementById('memTotal').textContent = `${memory.total_gb} GB`;
    
    updateChart(charts.memory, memory.percent);
}

function updateNetwork(network) {
    const totalSpeed = network.send_speed_kb + network.recv_speed_kb;
    document.getElementById('netValue').textContent = `${totalSpeed.toFixed(1)} KB/s`;
    document.getElementById('netSend').textContent = `${network.send_speed_kb.toFixed(1)} KB/s`;
    document.getElementById('netRecv').textContent = `${network.recv_speed_kb.toFixed(1)} KB/s`;
    document.getElementById('netTotal').textContent = 
        `${(network.bytes_sent_total_mb + network.bytes_recv_total_mb).toFixed(1)} MB`;
    
    updateDualChartData(charts.network, network.send_speed_kb, network.recv_speed_kb);
}

function updateGPU(gpu) {
    if (!gpu || !gpu.gpus || gpu.gpus.length === 0) {
        document.getElementById('gpuValue').textContent = 'N/A';
        document.getElementById('gpuVram').textContent = '-';
        document.getElementById('gpuTemp').textContent = '-';
        document.getElementById('gpuPower').textContent = '-';
        return;
    }
    
    const g = gpu.gpus[0];
    document.getElementById('gpuValue').textContent = `${g.utilization_gpu}%`;
    document.getElementById('gpuVram').textContent = 
        `${g.memory_used_mb.toFixed(0)}/${g.memory_total_mb.toFixed(0)} MB`;
    document.getElementById('gpuTemp').textContent = g.temperature ? `${g.temperature}°C` : '-';
    document.getElementById('gpuPower').textContent = g.power_watts ? `${g.power_watts} W` : '-';
    
    updateDualChartData(charts.gpu, g.utilization_gpu, g.memory_percent);
}

function updateDisk(disk) {
    const container = document.getElementById('diskPartitions');
    container.innerHTML = '';
    
    disk.partitions.forEach(partition => {
        const fillClass = partition.percent > 90 ? 'danger' : 
                         partition.percent > 70 ? 'warning' : '';
        
        const html = `
            <div class="partition-item">
                <div class="partition-header">
                    <span class="partition-name">${partition.mountpoint}</span>
                    <span class="partition-percent">${partition.percent}%</span>
                </div>
                <div class="partition-bar">
                    <div class="partition-fill ${fillClass}" style="width: ${partition.percent}%"></div>
                </div>
                <div class="partition-info">
                    ${partition.used_gb} GB / ${partition.total_gb} GB
                </div>
            </div>
        `;
        container.innerHTML += html;
    });
    
    document.getElementById('diskRead').textContent = `${disk.read_speed_mb.toFixed(2)} MB/s`;
    document.getElementById('diskWrite').textContent = `${disk.write_speed_mb.toFixed(2)} MB/s`;
    document.getElementById('diskValue').textContent = 
        `R: ${disk.read_speed_mb.toFixed(1)} / W: ${disk.write_speed_mb.toFixed(1)} MB/s`;
}

// ===== Toast Notification =====
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast ${type} show`;
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}
