"""
PDF Report Generator
Generates PDF reports with charts and tables from monitoring data
"""

import os
from datetime import datetime
from typing import List, Dict, Any
import io

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.figure import Figure

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# Try to register Korean font
try:
    pdfmetrics.registerFont(TTFont('Malgun', 'C:/Windows/Fonts/malgun.ttf'))
    KOREAN_FONT = 'Malgun'
except:
    KOREAN_FONT = 'Helvetica'


class PDFReportGenerator:
    def __init__(self, output_dir: str = "reports"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
    def create_chart(self, timestamps: List[datetime], data_series: Dict[str, List[float]], 
                     title: str, ylabel: str, figsize=(10, 4)) -> bytes:
        """Create a line chart and return as bytes"""
        fig, ax = plt.subplots(figsize=figsize)
        
        colors_list = ['#00D9FF', '#FF6B6B', '#4ECDC4', '#FFE66D', '#95E1D3', '#F38181']
        
        for i, (label, data) in enumerate(data_series.items()):
            color = colors_list[i % len(colors_list)]
            ax.plot(timestamps, data, label=label, color=color, linewidth=2)
        
        ax.set_title(title, fontsize=14, fontweight='bold', pad=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_xlabel('Time', fontsize=10)
        ax.legend(loc='upper right', fontsize=8)
        ax.grid(True, alpha=0.3)
        
        # Format x-axis
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M:%S'))
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        # Save to bytes
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight', 
                   facecolor='white', edgecolor='none')
        buf.seek(0)
        plt.close(fig)
        
        return buf.getvalue()
    
    def generate_report(self, monitoring_data: List[Dict[str, Any]], 
                        duration_minutes: int = 5) -> str:
        """Generate PDF report from monitoring data"""
        
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"system_report_{timestamp_str}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(filepath, pagesize=A4, 
                               rightMargin=1.5*cm, leftMargin=1.5*cm,
                               topMargin=1.5*cm, bottomMargin=1.5*cm)
        
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontName=KOREAN_FONT,
            fontSize=24,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1a1a2e')
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontName=KOREAN_FONT,
            fontSize=16,
            spaceBefore=20,
            spaceAfter=10,
            textColor=colors.HexColor('#16213e')
        )
        
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontName=KOREAN_FONT,
            fontSize=10,
            spaceAfter=6
        )
        
        elements = []
        
        # Title
        elements.append(Paragraph("시스템 리소스 모니터링 리포트", title_style))
        elements.append(Paragraph(f"System Resource Monitoring Report", styles['Heading3']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Report info
        start_time = monitoring_data[0]['timestamp'] if monitoring_data else "N/A"
        end_time = monitoring_data[-1]['timestamp'] if monitoring_data else "N/A"
        
        info_data = [
            ["모니터링 시작", start_time],
            ["모니터링 종료", end_time],
            ["모니터링 기간", f"{duration_minutes}분"],
            ["데이터 포인트", f"{len(monitoring_data)}개"]
        ]
        
        info_table = Table(info_data, colWidths=[3*cm, 8*cm])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f4f8')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#1a1a2e')),
            ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
        ]))
        elements.append(info_table)
        elements.append(Spacer(1, 0.3*inch))
        
        if not monitoring_data:
            elements.append(Paragraph("모니터링 데이터가 없습니다.", normal_style))
            doc.build(elements)
            return filepath
        
        # Parse timestamps
        timestamps = []
        for d in monitoring_data:
            try:
                ts = datetime.fromisoformat(d['timestamp'])
                timestamps.append(ts)
            except:
                timestamps.append(datetime.now())
        
        # CPU Chart
        elements.append(Paragraph("CPU 사용률 (CPU Usage)", heading_style))
        cpu_data = {'CPU %': [d['cpu']['percent'] for d in monitoring_data]}
        cpu_chart = self.create_chart(timestamps, cpu_data, 'CPU Usage Over Time', 'Usage (%)')
        elements.append(Image(io.BytesIO(cpu_chart), width=16*cm, height=6*cm))
        
        # CPU Statistics Table
        cpu_values = [d['cpu']['percent'] for d in monitoring_data]
        cpu_stats = [
            ["항목", "최소", "최대", "평균"],
            ["CPU 사용률 (%)", f"{min(cpu_values):.1f}", f"{max(cpu_values):.1f}", f"{sum(cpu_values)/len(cpu_values):.1f}"]
        ]
        
        # Add temperature if available
        cpu_temps = [d['cpu'].get('temperature') for d in monitoring_data if d['cpu'].get('temperature')]
        if cpu_temps:
            cpu_stats.append(["CPU 온도 (°C)", f"{min(cpu_temps):.1f}", f"{max(cpu_temps):.1f}", f"{sum(cpu_temps)/len(cpu_temps):.1f}"])
        
        cpu_table = Table(cpu_stats, colWidths=[5*cm, 3*cm, 3*cm, 3*cm])
        cpu_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#00D9FF')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
        ]))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(cpu_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Memory Chart
        elements.append(Paragraph("메모리 사용률 (Memory Usage)", heading_style))
        memory_data = {'Memory %': [d['memory']['percent'] for d in monitoring_data]}
        memory_chart = self.create_chart(timestamps, memory_data, 'Memory Usage Over Time', 'Usage (%)')
        elements.append(Image(io.BytesIO(memory_chart), width=16*cm, height=6*cm))
        
        # Memory Statistics Table
        mem_values = [d['memory']['percent'] for d in monitoring_data]
        mem_used = [d['memory']['used_gb'] for d in monitoring_data]
        total_mem = monitoring_data[0]['memory']['total_gb']
        
        mem_stats = [
            ["항목", "최소", "최대", "평균"],
            ["메모리 사용률 (%)", f"{min(mem_values):.1f}", f"{max(mem_values):.1f}", f"{sum(mem_values)/len(mem_values):.1f}"],
            ["메모리 사용량 (GB)", f"{min(mem_used):.2f}", f"{max(mem_used):.2f}", f"{sum(mem_used)/len(mem_used):.2f}"],
            ["총 메모리 (GB)", f"{total_mem}", f"{total_mem}", f"{total_mem}"]
        ]
        
        mem_table = Table(mem_stats, colWidths=[5*cm, 3*cm, 3*cm, 3*cm])
        mem_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FF6B6B')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
        ]))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(mem_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Network Chart
        elements.append(Paragraph("네트워크 트래픽 (Network Traffic)", heading_style))
        network_data = {
            'Send (KB/s)': [d['network']['send_speed_kb'] for d in monitoring_data],
            'Recv (KB/s)': [d['network']['recv_speed_kb'] for d in monitoring_data]
        }
        network_chart = self.create_chart(timestamps, network_data, 'Network Traffic Over Time', 'Speed (KB/s)')
        elements.append(Image(io.BytesIO(network_chart), width=16*cm, height=6*cm))
        
        # Network Statistics Table
        send_values = [d['network']['send_speed_kb'] for d in monitoring_data]
        recv_values = [d['network']['recv_speed_kb'] for d in monitoring_data]
        
        net_stats = [
            ["항목", "최소", "최대", "평균"],
            ["송신 속도 (KB/s)", f"{min(send_values):.2f}", f"{max(send_values):.2f}", f"{sum(send_values)/len(send_values):.2f}"],
            ["수신 속도 (KB/s)", f"{min(recv_values):.2f}", f"{max(recv_values):.2f}", f"{sum(recv_values)/len(recv_values):.2f}"]
        ]
        
        net_table = Table(net_stats, colWidths=[5*cm, 3*cm, 3*cm, 3*cm])
        net_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4ECDC4')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
        ]))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(net_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Disk Statistics
        elements.append(Paragraph("디스크 사용량 (Disk Usage)", heading_style))
        
        # Get latest disk info
        latest_disk = monitoring_data[-1]['disk']
        disk_stats = [["드라이브", "전체 (GB)", "사용 (GB)", "여유 (GB)", "사용률 (%)"]]
        
        for partition in latest_disk['partitions']:
            disk_stats.append([
                partition['mountpoint'],
                f"{partition['total_gb']}",
                f"{partition['used_gb']}",
                f"{partition['free_gb']}",
                f"{partition['percent']}"
            ])
        
        disk_table = Table(disk_stats, colWidths=[3*cm, 3*cm, 3*cm, 3*cm, 2.5*cm])
        disk_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FFE66D')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
            ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
        ]))
        elements.append(disk_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # GPU Statistics (if available)
        has_gpu = any(d['gpu'] is not None for d in monitoring_data)
        if has_gpu:
            elements.append(Paragraph("GPU 사용률 (GPU Usage)", heading_style))
            
            gpu_usage = []
            gpu_memory = []
            gpu_temps = []
            
            for d in monitoring_data:
                if d['gpu'] and d['gpu']['gpus']:
                    gpu = d['gpu']['gpus'][0]
                    gpu_usage.append(gpu['utilization_gpu'])
                    gpu_memory.append(gpu['memory_percent'])
                    if gpu['temperature']:
                        gpu_temps.append(gpu['temperature'])
            
            if gpu_usage:
                gpu_data = {
                    'GPU Usage %': gpu_usage,
                    'VRAM Usage %': gpu_memory
                }
                gpu_chart = self.create_chart(timestamps[:len(gpu_usage)], gpu_data, 
                                             'GPU Usage Over Time', 'Usage (%)')
                elements.append(Image(io.BytesIO(gpu_chart), width=16*cm, height=6*cm))
                
                # GPU Stats Table
                gpu_stats = [
                    ["항목", "최소", "최대", "평균"],
                    ["GPU 사용률 (%)", f"{min(gpu_usage)}", f"{max(gpu_usage)}", f"{sum(gpu_usage)/len(gpu_usage):.1f}"],
                    ["VRAM 사용률 (%)", f"{min(gpu_memory):.1f}", f"{max(gpu_memory):.1f}", f"{sum(gpu_memory)/len(gpu_memory):.1f}"]
                ]
                
                if gpu_temps:
                    gpu_stats.append(["GPU 온도 (°C)", f"{min(gpu_temps)}", f"{max(gpu_temps)}", f"{sum(gpu_temps)/len(gpu_temps):.1f}"])
                
                gpu_table = Table(gpu_stats, colWidths=[5*cm, 3*cm, 3*cm, 3*cm])
                gpu_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#95E1D3')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
                    ('FONTNAME', (0, 0), (-1, -1), KOREAN_FONT),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                    ('PADDING', (0, 0), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')]),
                ]))
                elements.append(Spacer(1, 0.1*inch))
                elements.append(gpu_table)
        
        # Footer
        elements.append(Spacer(1, 0.5*inch))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontName=KOREAN_FONT,
            fontSize=8,
            textColor=colors.grey,
            alignment=TA_CENTER
        )
        elements.append(Paragraph(f"Generated by System Resource Monitor - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", footer_style))
        
        # Build PDF
        doc.build(elements)
        
        return filepath


if __name__ == "__main__":
    # Test PDF generation with sample data
    from datetime import timedelta
    import random
    
    generator = PDFReportGenerator()
    
    # Create sample data
    sample_data = []
    base_time = datetime.now() - timedelta(minutes=5)
    
    for i in range(60):
        sample_data.append({
            'timestamp': (base_time + timedelta(seconds=i*5)).isoformat(),
            'cpu': {'percent': random.uniform(20, 80), 'temperature': random.uniform(50, 70)},
            'memory': {'percent': random.uniform(40, 70), 'used_gb': random.uniform(8, 12), 'total_gb': 16},
            'disk': {
                'partitions': [
                    {'mountpoint': 'C:', 'total_gb': 500, 'used_gb': 250, 'free_gb': 250, 'percent': 50}
                ],
                'read_speed_mb': random.uniform(0, 100),
                'write_speed_mb': random.uniform(0, 50)
            },
            'network': {
                'send_speed_kb': random.uniform(0, 500),
                'recv_speed_kb': random.uniform(0, 1000)
            },
            'gpu': {
                'gpus': [{
                    'utilization_gpu': random.randint(0, 100),
                    'memory_percent': random.uniform(20, 60),
                    'temperature': random.randint(40, 80)
                }]
            }
        })
    
    filepath = generator.generate_report(sample_data, 5)
    print(f"Report generated: {filepath}")
