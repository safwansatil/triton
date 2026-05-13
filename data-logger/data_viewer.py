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
        header = next(reader)  # Skip header row
        
        for row in reader:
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
        sys.exit(1)
    
    # Normalize time to start from 0
    t0 = depth_data[0][0]
    
    # Create plot
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(10, 6))
    filename = os.path.basename(csv_filepath)
    fig.suptitle(f"Mission: {filename}", fontsize=13)
    
    # Panel 1: Depth
    times_d = [d[0] - t0 for d in depth_data]
    depths = [d[1] for d in depth_data]
    ax1.plot(times_d, depths, 'b-', linewidth=2)
    ax1.set_ylabel("Depth (meters)")
    ax1.grid(True, alpha=0.3)
    ax1.invert_yaxis()
    
    # Panel 2: Thruster
    if thruster_data:
        times_t = [t[0] - t0 for t in thruster_data]
        thrusters = [t[1] for t in thruster_data]
        ax2.plot(times_t, thrusters, 'r-', linewidth=2)
        ax2.set_ylabel("Vertical Thruster")
    else:
        ax2.text(0.5, 0.5, "No thruster data", transform=ax2.transAxes, ha='center')
    
    ax2.set_xlabel("Time (seconds)")
    ax2.grid(True, alpha=0.3)
    
    # Save
    output_file = csv_filepath.replace('.csv', '.png')
    plt.savefig(output_file, dpi=150, bbox_inches='tight')
    print(f"Plot saved: {output_file}")
    plt.show()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # If no argument, find latest CSV in data-logger/logs/
        import glob
        csv_files = glob.glob("../data-logger/logs/mission_*.csv")
        if csv_files:
            latest = max(csv_files, key=os.path.getctime)
            print(f"Using latest recording: {latest}")
            plot_mission(latest)
        else:
            print("Usage: python data_viewer.py <path_to_csv>")
            sys.exit(1)
    else:
        plot_mission(sys.argv[1])