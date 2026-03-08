#!/usr/bin/env python3
import subprocess
import os
import sys

def launch_dotnet_app():
    """
    Launches the professional .NET WPF version of the application.
    This ensures the 'Connect Device Animation Start Screen' is always used.
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    dotnet_project_dir = os.path.join(script_dir, "src_dotnet")
    
    print("🚀 Launching All-In-One Device Manager (Pro Edition)...")
    
    try:
        # Check if src_dotnet exists
        if not os.path.exists(dotnet_project_dir):
            print("❌ Error: .NET source directory not found.")
            return

        # Run the dotnet project
        subprocess.run(["dotnet", "run", "--project", "AllInOneApp.WPF"], cwd=dotnet_project_dir)
        
    except Exception as e:
        print(f"❌ Failed to launch .NET application: {e}")

if __name__ == "__main__":
    launch_dotnet_app()
