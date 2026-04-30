import sys
import os
import json
import asyncio
import subprocess
import time
import math
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtWebEngineWidgets import QWebEngineView
from qasync import QEventLoop, asyncSlot
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# Paths
BASE_DIR = r"E:\2026\Dessertation\Dessertation"
SCRIPTS_DIR = BASE_DIR
SERVER_RUNNER = os.path.join(SCRIPTS_DIR, "cloud_server", "run_server.py")
IDENTITY_SERVER_RUNNER = os.path.join(SCRIPTS_DIR, "identity_server", "run_identity_server.py")
CLIENT_RUNNER = os.path.join(SCRIPTS_DIR, "edge_client", "client.py")
RESULTS_PATH = os.path.join(SCRIPTS_DIR, "results", "performance_analysis.json")


class MplCanvas(FigureCanvas):
    clicked = QtCore.pyqtSignal() # Custom signal for click detection

    def __init__(self, parent=None, width=5, height=4, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.ax_latency = fig.add_subplot(211)
        self.ax_summary = fig.add_subplot(212)
        fig.tight_layout(pad=3.0)
        super(MplCanvas, self).__init__(fig)
        self.setCursor(QtCore.Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


class GraphModal(QtWidgets.QDialog):
    def __init__(self, parent=None, results=None):
        super().__init__(parent)
        self.setWindowTitle("Research Visualization - Expanded View")
        self.resize(1000, 800)
        self.results = results
        
        layout = QtWidgets.QVBoxLayout(self)
        
        # Larger Canvas
        self.canvas = MplCanvas(self, width=10, height=8, dpi=120)
        layout.addWidget(self.canvas)
        
        # Control Buttons
        btn_layout = QtWidgets.QHBoxLayout()
        save_btn = QtWidgets.QPushButton("💾 Download / Save Graph (PNG)")
        save_btn.setStyleSheet("background-color: #38BDF8; color: #0B1220; font-weight: bold; padding: 10px;")
        save_btn.clicked.connect(self.save_graph)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        
        btn_layout.addWidget(save_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)
        
        if self.results:
            self.plot_results()

    def plot_results(self):
        # Determine if single or dual mode
        if "tls" in self.results and "mtls" in self.results:
            tls = self.results["tls"]
            mtls = self.results["mtls"]
            # Re-use the existing plotting logic
            self.update_charts(tls["latencies"], mtls["latencies"], tls["average_latency"], mtls["average_latency"])
        elif "latencies" in self.results:
            mode = self.results.get("mode", "tls")
            self.update_charts_single(mode, self.results["latencies"], self.results["average_latency"])

    def update_charts(self, tls_l, mtls_l, tls_a, mtls_a):
        ax1 = self.canvas.ax_latency
        ax2 = self.canvas.ax_summary
        ax1.clear()
        ax2.clear()
        
        x_tls = list(range(1, len(tls_l) + 1))
        x_mtls = list(range(1, len(mtls_l) + 1))
        ax1.plot(x_tls, tls_l, label="Standard TLS", color="#2196F3", marker="o", lw=2)
        ax1.plot(x_mtls, mtls_l, label="Mutual TLS (mTLS)", color="#FF9800", marker="s", ls="--", lw=2)
        ax1.set_title("Handshake & Data Transfer Latency Comparison", fontsize=14, fontweight='bold')
        ax1.set_xlabel("Request Iteration")
        ax1.set_ylabel("Latency (ms)")
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        modes = ["Standard TLS", "Mutual TLS (mTLS)"]
        values = [tls_a, mtls_a]
        bars = ax2.bar(modes, values, color=["#2196F3", "#FF9800"], alpha=0.8)
        ax2.set_title("Average Authentication Performance", fontsize=14, fontweight='bold')
        ax2.set_ylabel("Average Latency (ms)")
        
        for bar in bars:
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2.0, height, f"{height:.2f}ms", ha="center", va="bottom", fontweight="bold")
        
        self.canvas.draw()

    def update_charts_single(self, mode, lats, avg):
        ax1 = self.canvas.ax_latency
        ax2 = self.canvas.ax_summary
        ax1.clear()
        ax2.clear()
        
        x_vals = list(range(1, len(lats) + 1))
        label = mode.upper()
        color = "#2196F3" if mode == "tls" else "#FF9800"
        
        ax1.plot(x_vals, lats, label=label, color=color, marker="o", lw=2)
        ax1.set_title(f"Performance Analysis: {label} Mode", fontsize=14, fontweight='bold')
        ax1.set_xlabel("Iteration")
        ax1.set_ylabel("Latency (ms)")
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        bar = ax2.bar([label], [avg], color=[color])[0]
        ax2.set_title(f"Average Latency ({label})", fontsize=14, fontweight='bold')
        ax2.set_ylabel("ms")
        ax2.text(bar.get_x() + bar.get_width() / 2.0, avg, f"{avg:.2f}ms", ha="center", va="bottom", fontweight="bold")
        
        self.canvas.draw()

    def save_graph(self):
        file_path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Graph", "performance_research.png", "PNG Images (*.png);;All Files (*)"
        )
        if file_path:
            self.canvas.figure.savefig(file_path, dpi=300, bbox_inches='tight')
            QtWidgets.QMessageBox.information(self, "Success", f"Graph saved to:\n{file_path}")

class WebAuthDashboard(QWebEngineView):
    """
    Modern web-based dashboard for security visualization.
    Supports ?mode=tls or ?mode=mtls URL params.
    """
    def __init__(self, mode="tls", parent=None):
        super().__init__(parent)
        self.mode = mode.lower()
        self.setMinimumHeight(350)
        self.page().setBackgroundColor(QtGui.QColor("#0B1220"))
        
        # Load the HTML file with mode parameter
        html_path = os.path.join(BASE_DIR, "gui", "dashboard_animation.html")
        if os.path.exists(html_path):
            url = QtCore.QUrl.fromLocalFile(html_path)
            # Add mode as query parameter
            query = QtCore.QUrlQuery()
            query.addQueryItem("mode", self.mode)
            url.setQuery(query)
            self.load(url)
        else:
            print(f"[ERR] Dashboard HTML not found at {html_path}")

    def run_handshake(self):
        """Trigger the JS handshake sequence."""
        self.page().runJavaScript("runHandshake()")

    def start_transfer(self):
        """Trigger the looping JS transfer animation."""
        self.page().runJavaScript("startTransfer()")

    def stop_animation(self):
        """Stop any looping JS transfer animation."""
        self.page().runJavaScript("stopAnimation()")

    def set_status(self, text: str, type: str = "info"):
        self.page().runJavaScript(f"setStatus('{text}', '{type}')")

    def stop(self):
        self.stop_animation()
        self.page().runJavaScript("resetNodes()")

class DissertationGUI(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        self.setWindowTitle("Dissertation: mTLS Edge-Cloud Performance Analyzer")
        self.setGeometry(100, 100, 1100, 820)

        # Main widget and layout
        main_widget = QtWidgets.QWidget()
        self.setCentralWidget(main_widget)
        layout = QtWidgets.QVBoxLayout(main_widget)

        # Header
        header = QtWidgets.QLabel("Mutual TLS Security Performance Evaluation")
        header.setFont(QtGui.QFont("Arial", 16, QtGui.QFont.Bold))
        header.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(header)

        # Control Panel (upper)
        control_panel = QtWidgets.QHBoxLayout()
        layout.addLayout(control_panel)

        # Iterations
        control_panel.addWidget(QtWidgets.QLabel("Iterations:"))
        self.iter_input = QtWidgets.QSpinBox()
        self.iter_input.setRange(1, 1000)
        self.iter_input.setValue(10)
        control_panel.addWidget(self.iter_input)

        # Devices
        control_panel.addWidget(QtWidgets.QLabel("Devices:"))
        self.devices_input = QtWidgets.QSpinBox()
        self.devices_input.setRange(1, 100)
        self.devices_input.setValue(1)
        control_panel.addWidget(self.devices_input)

        # TLS / mTLS mode selection
        control_panel.addWidget(QtWidgets.QLabel("Modes:"))
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.addItems(["TLS & mTLS", "TLS only", "mTLS only"])
        control_panel.addWidget(self.mode_combo)

        # Payload type
        control_panel.addWidget(QtWidgets.QLabel("Workload:"))
        self.payload_combo = QtWidgets.QComboBox()
        self.payload_combo.addItems(["JSON payload", "File upload"])
        control_panel.addWidget(self.payload_combo)

        # Cooldown between modes
        control_panel.addWidget(QtWidgets.QLabel("Cooldown (s):"))
        self.cooldown_input = QtWidgets.QSpinBox()
        self.cooldown_input.setRange(0, 120)
        self.cooldown_input.setValue(5)
        control_panel.addWidget(self.cooldown_input)

        # File selector (only used for file upload workload)
        self.file_path_edit = QtWidgets.QLineEdit()
        self.file_path_edit.setPlaceholderText("Select file for upload benchmark...")
        self.file_browse_btn = QtWidgets.QPushButton("Browse")
        self.file_browse_btn.clicked.connect(self.browse_file)

        file_layout = QtWidgets.QHBoxLayout()
        file_layout.addWidget(self.file_path_edit)
        file_layout.addWidget(self.file_browse_btn)
        layout.addLayout(file_layout)

        self.payload_combo.currentIndexChanged.connect(self.on_payload_changed)
        self.on_payload_changed(self.payload_combo.currentIndex())

        self.run_btn = QtWidgets.QPushButton("Run Benchmark")
        self.run_btn.setMinimumHeight(40)
        self.run_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; font-weight: bold;"
        )
        self.run_btn.clicked.connect(self.start_benchmark)
        layout.addWidget(self.run_btn)

        # Premium Web Dashboards (Side-by-side comparison)
        auth_group = QtWidgets.QGroupBox("Network & Trust Map (Web Graphics)")
        auth_layout = QtWidgets.QHBoxLayout() # Horizontal for side-by-side
        auth_group.setLayout(auth_layout)

        # TLS Panel Container
        self.tls_container = QtWidgets.QWidget()
        tls_panel = QtWidgets.QVBoxLayout(self.tls_container)
        tls_panel.setContentsMargins(0,0,0,0)
        tls_title = QtWidgets.QLabel("STANDARD TLS")
        tls_title.setFont(QtGui.QFont("Arial", 10, QtGui.QFont.Bold))
        tls_title.setStyleSheet("color: #38BDF8;")
        tls_title.setAlignment(QtCore.Qt.AlignCenter)
        self.web_dashboard_tls = WebAuthDashboard("tls", self)
        tls_panel.addWidget(tls_title)
        tls_panel.addWidget(self.web_dashboard_tls)
        auth_layout.addWidget(self.tls_container)

        # mTLS Panel Container
        self.mtls_container = QtWidgets.QWidget()
        mtls_panel = QtWidgets.QVBoxLayout(self.mtls_container)
        mtls_panel.setContentsMargins(0,0,0,0)
        mtls_title = QtWidgets.QLabel("MUTUAL TLS (mTLS)")
        mtls_title.setFont(QtGui.QFont("Arial", 10, QtGui.QFont.Bold))
        mtls_title.setStyleSheet("color: #F59E0B;")
        mtls_title.setAlignment(QtCore.Qt.AlignCenter)
        self.web_dashboard_mtls = WebAuthDashboard("mtls", self)
        mtls_panel.addWidget(mtls_title)
        mtls_panel.addWidget(self.web_dashboard_mtls)
        auth_layout.addWidget(self.mtls_container)
        
        layout.addWidget(auth_group)

        # Keep animation in sync with selection
        self.mode_combo.currentIndexChanged.connect(self.sync_auth_widgets)
        self.sync_auth_widgets()

        # Progress and Status
        self.status_label = QtWidgets.QLabel("Status: Ready")
        layout.addWidget(self.status_label)

        self.progress_bar = QtWidgets.QProgressBar()
        layout.addWidget(self.progress_bar)

        # Lower Section: Results and Chart
        results_layout = QtWidgets.QHBoxLayout()
        layout.addLayout(results_layout)

        # Log/Table Area
        self.log_area = QtWidgets.QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumWidth(320)
        results_layout.addWidget(self.log_area)

        self.canvas = MplCanvas(self, width=6, height=5, dpi=100)
        self.canvas.clicked.connect(self.open_graph_modal)
        results_layout.addWidget(self.canvas)
        
        self.current_results = None

        # Summary Labels
        summary_group = QtWidgets.QGroupBox("Benchmarking Summary")
        summary_layout = QtWidgets.QGridLayout()
        summary_group.setLayout(summary_layout)

        self.workload_lbl = QtWidgets.QLabel("Workload: --")
        self.file_size_lbl = QtWidgets.QLabel("File Size: --")
        self.tls_avg_lbl = QtWidgets.QLabel("TLS Avg Latency: --")
        self.mtls_avg_lbl = QtWidgets.QLabel("mTLS Avg Latency: --")
        self.overhead_ms_lbl = QtWidgets.QLabel("Auth Overhead (ms): --")
        self.overhead_pct_lbl = QtWidgets.QLabel("Auth Overhead (%): --")
        self.tls_throughput_lbl = QtWidgets.QLabel("TLS Avg Throughput: --")
        self.mtls_throughput_lbl = QtWidgets.QLabel("mTLS Avg Throughput: --")

        summary_layout.addWidget(self.workload_lbl, 0, 0, 1, 2)
        summary_layout.addWidget(self.file_size_lbl, 1, 0, 1, 2)
        summary_layout.addWidget(self.tls_avg_lbl, 2, 0)
        summary_layout.addWidget(self.mtls_avg_lbl, 2, 1)
        summary_layout.addWidget(self.overhead_ms_lbl, 3, 0)
        summary_layout.addWidget(self.overhead_pct_lbl, 3, 1)
        summary_layout.addWidget(self.tls_throughput_lbl, 4, 0)
        summary_layout.addWidget(self.mtls_throughput_lbl, 4, 1)

        layout.addWidget(summary_group)

    def capture_screenshot(self, name):
        """Capture the current UI state and save to results/screenshots/."""
        shot_dir = os.path.join(BASE_DIR, "results", "screenshots")
        os.makedirs(shot_dir, exist_ok=True)
        path = os.path.join(shot_dir, f"{name}.png")
        self.grab().save(path)
        print(f"[REPORTER] Captured: {path}")

    def open_graph_modal(self):
        """Open a large modal window with the current benchmark results."""
        if self.current_results:
            self.current_modal = GraphModal(self, self.current_results)
            # If in auto-report, use show() (non-blocking) so automation can continue
            if getattr(self, "auto_report_active", False):
                self.current_modal.show()
            else:
                self.current_modal.exec_()
        else:
            QtWidgets.QMessageBox.information(
                self, "No Results", 
                "Please run a benchmark first to generate data for visualization."
            )

    def on_payload_changed(self, index: int):
        is_file = index == 1
        self.file_path_edit.setEnabled(is_file)
        self.file_browse_btn.setEnabled(is_file)

    def browse_file(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select file for upload benchmark", "", "All Files (*.*)"
        )
        if path:
            self.file_path_edit.setText(path)

    def log(self, message):
        self.log_area.append(f"[{time.strftime('%H:%M:%S')}] {message}")
        self.status_label.setText(f"Status: {message}")

    @asyncSlot()
    async def start_benchmark(self):
        iterations = self.iter_input.value()
        devices = self.devices_input.value()
        payload_type = (
            "file" if self.payload_combo.currentIndex() == 1 else "json"
        )
        file_path = self.file_path_edit.text().strip() if payload_type == "file" else None
        mode_choice = self.mode_combo.currentIndex()
        run_tls = mode_choice in (0, 1)
        run_mtls = mode_choice in (0, 2)
        cooldown = self.cooldown_input.value()

        if payload_type == "file" and not file_path:
            QtWidgets.QMessageBox.warning(
                self,
                "File required",
                "Please select a file to upload for the file-based benchmark.",
            )
            return

        self.run_btn.setEnabled(False)
        self.log_area.clear()
        self.progress_bar.setValue(0)
        self.log(
            f"Starting benchmark suite with {iterations} iterations, "
            f"{devices} device(s), workload={payload_type}, "
            f"modes={'TLS & mTLS' if mode_choice == 0 else ('TLS only' if mode_choice == 1 else 'mTLS only')}..."
        )
        
        self.sync_auth_widgets()

        # Start Identity Server globally for the duration of the entire benchmark
        identity_log_path = os.path.join(BASE_DIR, "results", "gui_identity.log")
        identity_proc = None
        
        try:
            with open(identity_log_path, "w") as f_id:
                identity_proc = subprocess.Popen(
                    ["python", IDENTITY_SERVER_RUNNER],
                    cwd=os.path.join(BASE_DIR, "identity_server"),
                    stdout=f_id,
                    stderr=f_id,
                )

            # Parallel Benchmarking
            self.progress_bar.setRange(0, 0) # Pulsing / Indeterminate
            tasks = []
            if run_tls:
                tasks.append(self.run_mode_benchmark(
                    "tls", iterations, payload_type, file_path, devices, port=8443
                ))
            if run_mtls:
                # Wait a tiny bit to start mTLS so logs don't perfectly interleave
                if run_tls: await asyncio.sleep(0.5)
                tasks.append(self.run_mode_benchmark(
                    "mtls", iterations, payload_type, file_path, devices, port=8444
                ))

            results = await asyncio.gather(*tasks)
            
            # Since gather returns in order of the tasks list:
            tls_data = None
            mtls_data = None
            
            res_idx = 0
            if run_tls:
                tls_data = results[res_idx]
                res_idx += 1
            if run_mtls:
                mtls_data = results[res_idx]

            # 3. Process Results
            if run_tls and run_mtls:
                self.process_final_results(
                    tls_data, mtls_data, payload_type, file_path, devices
                )
            elif run_tls:
                self.process_single_mode_results(
                    "tls", tls_data, payload_type, file_path, devices
                )
            elif run_mtls:
                self.process_single_mode_results(
                    "mtls", mtls_data, payload_type, file_path, devices
                )

        except Exception as e:
            self.log(f"Critical Error: {str(e)}")
        finally:
            if identity_proc:
                identity_proc.terminate()
                identity_proc.wait()
            self.run_btn.setEnabled(True)
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
            self.web_dashboard_tls.stop()
            self.web_dashboard_mtls.stop()
            self.sync_auth_widgets()

    async def run_mode_benchmark(
        self, mode: str, iterations: int, payload_type: str, file_path: str | None, devices: int, port: int = 8443
    ):
        self.log(
            f"--- Benchmarking {mode.upper()} "
            f"(payload_type={payload_type}, port={port}) ---"
        )
        
        latencies = [] # FIX: Initialize latencies list

        # Run handshake animation
        if mode == "tls":
            self.web_dashboard_tls.run_handshake()
        else:
            self.web_dashboard_mtls.run_handshake()
        
        await asyncio.sleep(1.0) # Visual pause

        # Start Server with mode in environment
        server_log_path = os.path.join(BASE_DIR, "results", f"gui_server_{mode}.log")
        os.makedirs(os.path.dirname(server_log_path), exist_ok=True)
        
        env = os.environ.copy()
        env["APP_MODE"] = mode.lower()
        
        with open(server_log_path, "w") as f:
            server_proc = subprocess.Popen(
                ["python", SERVER_RUNNER, mode, str(port)],
                cwd=os.path.join(BASE_DIR, "cloud_server"),
                stdout=f,
                stderr=f,
                env=env
            )

        # Wait for servers
        self.log(f"Waiting for {mode.upper()} server on {port}...")
        server_ready = False
        import requests

        for _ in range(20):
            await asyncio.sleep(0.5)
            try:
                cert_dir = os.path.join(BASE_DIR, "certs")
                if mode == "mtls":
                    requests.get(
                        f"https://localhost:{port}/health",
                        verify=False,
                        cert=(
                            os.path.join(cert_dir, "client_cert.pem"),
                            os.path.join(cert_dir, "client_key.pem"),
                        ),
                        timeout=0.5,
                    )
                else:
                    requests.get(
                        f"https://localhost:{port}/health",
                        verify=False,
                        timeout=0.5,
                    )
                server_ready = True
                break
            except Exception:
                continue

        if not server_ready:
            self.log(f"Error: {mode.upper()} Server failed to respond on port {port}.")
            server_proc.terminate()
            return None

        self.log(f"{mode.upper()} System ready. Collecting data...")
        # Start looping data transfer animation
        if mode == "tls":
            self.web_dashboard_tls.start_transfer()
        else:
            self.web_dashboard_mtls.start_transfer()

        for i in range(iterations):
            await asyncio.sleep(0.01)  # Yield to UI

            try:
                device_index = (i % max(devices, 1)) + 1
                device_id = f"edge-{mode}-{device_index}"

                cmd = ["python", CLIENT_RUNNER, mode, payload_type]
                if payload_type == "file":
                    cmd.append(file_path)
                    cmd.append(device_id)
                    cmd.append(str(port))
                else:
                    cmd.append(device_id)
                    cmd.append(str(port))

                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await proc.communicate()
                output = stdout.decode()
                
                if "Latency:" in output:
                    val = float(output.split("Latency:")[1].split("ms")[0].strip())
                    latencies.append(val)
                else:
                    self.log(f"[{mode.upper()}] Iteration {i+1} unexpected output.")
            except Exception as e:
                self.log(f"[{mode.upper()}] Iteration error: {e}")

        # Stop animation
        if mode == "tls":
            self.web_dashboard_tls.stop_animation()
        else:
            self.web_dashboard_mtls.stop_animation()

        # Shutdown Server
        server_proc.terminate()
        server_proc.wait()

        avg = sum(latencies) / len(latencies) if latencies else 0
        self.log(f"{mode.upper()} Completed. Avg: {avg:.2f}ms")
        return {"latencies": latencies, "avg": avg}

    def process_single_mode_results(
        self,
        mode: str,
        data: dict,
        payload_type: str,
        file_path: str | None,
        devices: int,
    ):
        """Handle summary + charts when only TLS or only mTLS is run."""
        self.log("Analysis Complete (single mode).")

        avg = data["avg"]
        file_size = None
        throughput = None

        if payload_type == "file" and file_path and os.path.isfile(file_path):
            file_size = os.path.getsize(file_path)
            if avg > 0:
                throughput = (file_size / 1024.0) / (avg / 1000.0)

        # Save for modal
        self.current_results = {
            "mode": mode,
            "latencies": data["latencies"],
            "average_latency": avg
        }

        workload_desc = "File upload" if payload_type == "file" else "JSON payload"
        self.workload_lbl.setText(
            f"Workload: {workload_desc} | Devices: {devices} | Mode: {mode.upper()} only"
        )
        if file_size:
            self.file_size_lbl.setText(f"File Size: {file_size} bytes")
        else:
            self.file_size_lbl.setText("File Size: --")

        if mode == "tls":
            self.tls_avg_lbl.setText(f"TLS Avg Latency: {avg:.4f} ms")
            self.mtls_avg_lbl.setText("mTLS Avg Latency: --")
        else:
            self.tls_avg_lbl.setText("TLS Avg Latency: --")
            self.mtls_avg_lbl.setText(f"mTLS Avg Latency: {avg:.4f} ms")

        self.overhead_ms_lbl.setText("Auth Overhead: N/A")
        self.overhead_pct_lbl.setText("Auth Overhead: N/A")

        if mode == "tls":
            if throughput is not None:
                self.tls_throughput_lbl.setText(
                    f"TLS Avg Throughput: {throughput:.2f} KB/s"
                )
            else:
                self.tls_throughput_lbl.setText("TLS Avg Throughput: --")
            self.mtls_throughput_lbl.setText("mTLS Avg Throughput: --")
        else:
            self.tls_throughput_lbl.setText("TLS Avg Throughput: --")
            if throughput is not None:
                self.mtls_throughput_lbl.setText(
                    f"mTLS Avg Throughput: {throughput:.2f} KB/s"
                )
            else:
                self.mtls_throughput_lbl.setText("mTLS Avg Throughput: --")

        # Update charts with a single series
        self.update_charts_single_mode(mode, data["latencies"], avg)

        # Save to file
        final_results = {
            "timestamp": time.ctime(),
            "iterations": len(data["latencies"]),
            "payload_type": payload_type,
            "file_path": file_path,
            "devices": devices,
            "mode": mode,
            "average_latency": avg,
            "latencies": data["latencies"],
            "throughput_kbps": throughput,
        }
        os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
        with open(RESULTS_PATH, "w") as f:
            json.dump(final_results, f, indent=4)
        self.log(f"Results saved to {RESULTS_PATH}")

    def process_final_results(
        self,
        tls,
        mtls,
        payload_type: str,
        file_path: str | None,
        devices: int,
    ):
        self.log("Analysis Complete.")

        tls_avg = tls["avg"]
        mtls_avg = mtls["avg"]
        overhead_ms = mtls_avg - tls_avg
        overhead_pct = (overhead_ms / tls_avg * 100) if tls_avg > 0 else 0

        # Throughput (only meaningful for file workload)
        file_size = None
        tls_throughput = None
        mtls_throughput = None
        if payload_type == "file" and file_path and os.path.isfile(file_path):
            file_size = os.path.getsize(file_path)
            if tls_avg > 0:
                tls_throughput = (file_size / 1024.0) / (tls_avg / 1000.0)
            if mtls_avg > 0:
                mtls_throughput = (file_size / 1024.0) / (mtls_avg / 1000.0)

        # Update Labels
        workload_desc = "File upload" if payload_type == "file" else "JSON payload"
        self.workload_lbl.setText(
            f"Workload: {workload_desc} | Devices: {devices}"
        )
        if file_size:
            self.file_size_lbl.setText(f"File Size: {file_size} bytes")
        else:
            self.file_size_lbl.setText("File Size: --")

        self.tls_avg_lbl.setText(f"TLS Avg Latency: {tls_avg:.4f} ms")
        self.mtls_avg_lbl.setText(f"mTLS Avg Latency: {mtls_avg:.4f} ms")
        self.overhead_ms_lbl.setText(f"Auth Overhead: {overhead_ms:.4f} ms")
        self.overhead_pct_lbl.setText(f"Auth Overhead: {overhead_pct:.2f} %")

        if tls_throughput is not None:
            self.tls_throughput_lbl.setText(
                f"TLS Avg Throughput: {tls_throughput:.2f} KB/s"
            )
        else:
            self.tls_throughput_lbl.setText("TLS Avg Throughput: --")

        if mtls_throughput is not None:
            self.mtls_throughput_lbl.setText(
                f"mTLS Avg Throughput: {mtls_throughput:.2f} KB/s"
            )
        else:
            self.mtls_throughput_lbl.setText("mTLS Avg Throughput: --")

        # Prepare results dictionary
        final_results = {
            "timestamp": time.ctime(),
            "iterations": len(tls["latencies"]),
            "payload_type": payload_type,
            "file_path": file_path,
            "devices": devices,
            "tls": {
                "average_latency": tls_avg,
                "latencies": tls["latencies"],
                "throughput_kbps": tls_throughput,
            },
            "mtls": {
                "average_latency": mtls_avg,
                "latencies": mtls["latencies"],
                "throughput_kbps": mtls_throughput,
            },
            "overhead_ms": overhead_ms,
            "overhead_percentage": overhead_pct,
        }

        # Save for modal
        self.current_results = final_results

        # Update Charts (per-iteration latency + summary bar chart)
        self.update_charts(tls["latencies"], mtls["latencies"], tls_avg, mtls_avg)
        os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
        with open(RESULTS_PATH, "w") as f:
            json.dump(final_results, f, indent=4)
        self.log(f"Results saved to {RESULTS_PATH}")

    def update_charts(self, tls_latencies, mtls_latencies, tls_avg, mtls_avg):
        # Per-iteration latency plot
        self.canvas.ax_latency.clear()
        x_tls = list(range(1, len(tls_latencies) + 1))
        x_mtls = list(range(1, len(mtls_latencies) + 1))
        self.canvas.ax_latency.plot(
            x_tls, tls_latencies, label="TLS", color="#2196F3", marker="o", linestyle="-"
        )
        self.canvas.ax_latency.plot(
            x_mtls,
            mtls_latencies,
            label="mTLS",
            color="#FF9800",
            marker="s",
            linestyle="--",
        )
        self.canvas.ax_latency.set_xlabel("Iteration")
        self.canvas.ax_latency.set_ylabel("Latency (ms)")
        self.canvas.ax_latency.set_title("Per-Iteration Latency")
        self.canvas.ax_latency.grid(True, alpha=0.3)
        self.canvas.ax_latency.legend()

        # Summary bar chart
        self.canvas.ax_summary.clear()
        modes = ["Standard TLS", "Mutual TLS (mTLS)"]
        values = [tls_avg, mtls_avg]
        bars = self.canvas.ax_summary.bar(
            modes, values, color=["#2196F3", "#FF9800"]
        )
        self.canvas.ax_summary.set_ylabel("Average Latency (ms)")
        self.canvas.ax_summary.set_title("Authentication Latency Comparison")

        for bar in bars:
            height = bar.get_height()
            self.canvas.ax_summary.text(
                bar.get_x() + bar.get_width() / 2.0,
                height,
                f"{height:.2f}ms",
                ha="center",
                va="bottom",
                fontweight="bold",
            )

        self.canvas.draw()

    def update_charts_single_mode(self, mode: str, latencies, avg: float):
        """Simplified charts when only one of TLS / mTLS is selected."""
        self.canvas.ax_latency.clear()
        x_vals = list(range(1, len(latencies) + 1))
        label = "TLS" if mode == "tls" else "mTLS"
        color = "#2196F3" if mode == "tls" else "#FF9800"
        self.canvas.ax_latency.plot(
            x_vals, latencies, label=label, color=color, marker="o", linestyle="-"
        )
        self.canvas.ax_latency.set_xlabel("Iteration")
        self.canvas.ax_latency.set_ylabel("Latency (ms)")
        self.canvas.ax_latency.set_title(f"Per-Iteration Latency ({label})")
        self.canvas.ax_latency.grid(True, alpha=0.3)
        self.canvas.ax_latency.legend()

        self.canvas.ax_summary.clear()
        bar = self.canvas.ax_summary.bar([label], [avg], color=[color])[0]
        self.canvas.ax_summary.set_ylabel("Average Latency (ms)")
        self.canvas.ax_summary.set_title(f"Average Latency ({label})")
        height = bar.get_height()
        self.canvas.ax_summary.text(
            bar.get_x() + bar.get_width() / 2.0,
            height,
            f"{height:.2f}ms",
            ha="center",
            va="bottom",
            fontweight="bold",
        )

        self.canvas.draw()

    def sync_auth_widgets(self):
        """Show only the relevant dashboard based on selected mode."""
        mode_choice = self.mode_combo.currentIndex()
        if mode_choice == 1:  # TLS only
            self.web_dashboard_tls.setVisible(True)
            self.web_dashboard_mtls.setVisible(False)
        elif mode_choice == 2:  # mTLS only
            self.web_dashboard_tls.setVisible(False)
            self.web_dashboard_mtls.setVisible(True)
        else:  # TLS & mTLS (Side-by-side)
            self.web_dashboard_tls.setVisible(True)
            self.web_dashboard_mtls.setVisible(True)


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    gui = DissertationGUI()
    gui.show()
    
    # Automation for Report Generation
    if "--auto-report" in sys.argv:
        print("[REPORTER] Automated Report Mode Active")
        gui.auto_report_active = True
        
        async def run_automation():
            # 1. Setup (Let UI settle)
            await asyncio.sleep(2)
            gui.mode_combo.setCurrentIndex(0) # TLS & mTLS
            gui.iter_input.setValue(5)
            
            # 2. Start Benchmark
            print("[REPORTER] Starting benchmark...")
            asyncio.ensure_future(gui.start_benchmark())
            
            # 3. Capture Handshake
            await asyncio.sleep(3)
            gui.capture_screenshot("1_handshake")
            
            # 4. Capture Benchmark Active
            await asyncio.sleep(8)
            gui.capture_screenshot("2_benchmark_active")
            
            # 5. Wait for completion
            # (5 iterations with 1 device takes ~15-20s)
            await asyncio.sleep(15) 
            gui.capture_screenshot("3_final_results")
            
            # 6. Capture Modal
            print("[REPORTER] Opening Modal...")
            gui.open_graph_modal()
            await asyncio.sleep(2)
            if hasattr(gui, "current_modal"):
                shot_dir = os.path.join(BASE_DIR, "results", "screenshots")
                gui.current_modal.grab().save(os.path.join(shot_dir, "4_graph_expanded.png"))
                print("[REPORTER] Captured Modal View")
            
            print("[REPORTER] Automation Complete. Exiting.")
            app.quit()

        asyncio.ensure_future(run_automation())

    with loop:
        loop.run_forever()
