"""
data-playback/data_viewer.py
Reads a mission CSV recording and generates a depth vs time plot.
"""

import csv
import json
import sys
import os
import matplotlib.pyplot as plt


def plot_mission(csv_filepath):
    if not os.path.exists(csv_filepath):
        print(f"File not found: {csv_filepath}")
        sys.exit(1)
    
    depth_data = []      # (timestamp, depth)
    thruster_data = []   # (timestamp, vertical_power)
    
    with open(csv_filepath, 'r') as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            print("File is empty.")
            return
        
        for row in reader:
            if not row: continue
            timestamp = float(row[0])
            topic = row[1]
            
            try:
                payload = json.loads(row[2])
            except json.JSONDecodeError:
                continue
            
            if topic == "aqua/sensors/depth":
                depth_data.append((timestamp, payload.get("value", 0)))
            elif topic == "aqua/actuators/thrusters":
                thruster_data.append((timestamp, payload.get("vertical", 0)))
    
    if not depth_data:
        print("No depth data found in file.")
        return
    
    # Normalize time to start from 0
    t0 = depth_data[0][0]
    
    # Create plot with dark theme/premium look
    plt.style.use('bmh')
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(12, 7))
    filename = os.path.basename(csv_filepath)
    fig.suptitle(f"Telemetry Analysis: {filename}", fontsize=14, fontweight='bold')
    
    # Panel 1: Depth
    times_d = [d[0] - t0 for d in depth_data]
    depths = [d[1] for d in depth_data]
    ax1.plot(times_d, depths, color='#3498db', linewidth=2.5, label="Actual Depth")
    ax1.set_ylabel("Depth (meters)", fontsize=11)
    ax1.invert_yaxis()
    ax1.legend(loc='upper right')
    
    # Panel 2: Thruster
    if thruster_data:
        times_t = [t[0] - t0 for t in thruster_data]
        thrusters = [t[1] for t in thruster_data]
        ax2.step(times_t, thrusters, color='#e74c3c', linewidth=2, where='post', label="Thruster Cmd")
        ax2.set_ylabel("Vertical Thruster (norm)", fontsize=11)
        ax2.set_ylim(-1.1, 1.1)
        ax2.legend(loc='upper right')
    else:
        ax2.text(0.5, 0.5, "No thruster telemetry", transform=ax2.transAxes, ha='center')
    
    ax2.set_xlabel("Time (seconds)", fontsize=11)
    
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    
    # Save
    output_file = csv_filepath.replace('.csv', '.png')
    plt.savefig(output_file, dpi=200)
    print(f"\n[VIEWER] Plot generated: {output_file}")
    plt.show()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # Find latest CSV in data-logger/logs/ relative to project root
        import glob
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        log_pattern = os.path.join(base_dir, "data-logger", "logs", "mission_*.csv")
        csv_files = glob.glob(log_pattern)
        
        if csv_files:
            latest = max(csv_files, key=os.path.getmtime)
            print(f"[VIEWER] Analyzing latest recording: {os.path.basename(latest)}")
            plot_mission(latest)
        else:
            print("Usage: python data_viewer.py <path_to_csv>")
            print("No recent logs found in data-logger/logs/")
            sys.exit(1)
    else:
        plot_mission(sys.argv[1])