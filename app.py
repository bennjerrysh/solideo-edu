"""
System Resource Monitor - Flask Application
Real-time system monitoring with WebSocket support
"""

import os
import time
import threading
from datetime import datetime
from flask import Flask, render_template, jsonify, send_file, request
from flask_socketio import SocketIO, emit

from monitor import get_monitor
from pdf_generator import PDFReportGenerator

app = Flask(__name__)
app.config['SECRET_KEY'] = 'system-monitor-secret-key'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global state
monitoring_data = []
is_collecting = False
collection_thread = None
monitor = get_monitor()


def collect_data():
    """Background thread for collecting monitoring data"""
    global monitoring_data, is_collecting
    
    while is_collecting:
        try:
            stats = monitor.get_all_stats()
            monitoring_data.append(stats)
            socketio.emit('stats_update', stats)
            time.sleep(1)  # Collect every second
        except Exception as e:
            print(f"Error collecting data: {e}")
            time.sleep(1)


@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('index.html')


@app.route('/api/stats')
def get_stats():
    """Get current system stats"""
    return jsonify(monitor.get_all_stats())


@app.route('/api/start-monitoring', methods=['POST'])
def start_monitoring():
    """Start 5-minute monitoring session"""
    global monitoring_data, is_collecting, collection_thread
    
    if is_collecting:
        return jsonify({'error': 'Monitoring already in progress'}), 400
    
    duration = request.json.get('duration', 300)  # Default 5 minutes (300 seconds)
    
    monitoring_data = []
    is_collecting = True
    
    collection_thread = threading.Thread(target=collect_data, daemon=True)
    collection_thread.start()
    
    # Schedule stop after duration
    def stop_after_duration():
        time.sleep(duration)
        stop_collection()
    
    threading.Thread(target=stop_after_duration, daemon=True).start()
    
    return jsonify({
        'status': 'started',
        'duration': duration,
        'message': f'Monitoring started for {duration} seconds'
    })


@app.route('/api/stop-monitoring', methods=['POST'])
def stop_monitoring():
    """Stop monitoring and generate report"""
    stop_collection()
    return jsonify({
        'status': 'stopped',
        'data_points': len(monitoring_data)
    })


def stop_collection():
    """Stop data collection"""
    global is_collecting
    is_collecting = False
    socketio.emit('monitoring_stopped', {
        'data_points': len(monitoring_data)
    })


@app.route('/api/generate-report', methods=['POST'])
def generate_report():
    """Generate PDF report from collected data"""
    global monitoring_data
    
    if not monitoring_data:
        return jsonify({'error': 'No monitoring data available'}), 400
    
    try:
        reports_dir = os.path.join(os.path.dirname(__file__), 'reports')
        generator = PDFReportGenerator(reports_dir)
        
        duration_minutes = len(monitoring_data) // 60 + 1
        filepath = generator.generate_report(monitoring_data, duration_minutes)
        
        return jsonify({
            'status': 'success',
            'filepath': filepath,
            'filename': os.path.basename(filepath)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download-report/<filename>')
def download_report(filename):
    """Download generated PDF report"""
    reports_dir = os.path.join(os.path.dirname(__file__), 'reports')
    filepath = os.path.join(reports_dir, filename)
    
    if os.path.exists(filepath):
        return send_file(filepath, as_attachment=True)
    else:
        return jsonify({'error': 'Report not found'}), 404


@app.route('/api/monitoring-status')
def monitoring_status():
    """Get current monitoring status"""
    return jsonify({
        'is_collecting': is_collecting,
        'data_points': len(monitoring_data)
    })


@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print('Client connected')
    emit('connected', {'status': 'connected'})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print('Client disconnected')


@socketio.on('request_stats')
def handle_request_stats():
    """Handle manual stats request"""
    stats = monitor.get_all_stats()
    emit('stats_update', stats)


if __name__ == '__main__':
    # Create reports directory
    os.makedirs('reports', exist_ok=True)
    
    print("=" * 50)
    print("System Resource Monitor")
    print("=" * 50)
    print("Starting server at http://localhost:5000")
    print("Press Ctrl+C to stop")
    print("=" * 50)
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
