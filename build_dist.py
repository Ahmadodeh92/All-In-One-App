import os
import subprocess
import sys

def build():
    print("=== All-In-One App Build System ===")
    
    # 1. Check for PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("Error: PyInstaller not found. Installing it now...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # 2. Define Paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    main_script = os.path.join(script_dir, "main.py")
    assets_dir = os.path.join(script_dir, "app_code", "assets")
    
    # 3. Build Command
    # --onefile: Bundle everything into one EXE
    # --noconsole: Don't show a black CMD window when opening the app
    # --add-data: Include the assets folder
    # --hidden-import: Ensure COM libraries are included
    
    cmd = [
        "pyinstaller",
        "--noconsole",
        "--onefile",
        f"--add-data={assets_dir};app_code/assets",
        "--hidden-import=comtypes",
        "--hidden-import=wmi",
        "--name=AllInOneApp",
        main_script
    ]
    
    print(f"Running: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("\n=== Build Successful! ===")
        print("Your EXE is located in the 'dist/' folder.")
    except Exception as e:
        print(f"\n=== Build Failed ===\n{e}")

if __name__ == "__main__":
    build()
