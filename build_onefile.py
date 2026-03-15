"""
build_onefile.py — Build Shield Desk into a SINGLE .exe file.

Usage:
    python build_onefile.py

Output:
    dist/ShieldDesk.exe   (One single file, easy to share)

PROS: 
  - Just one file to download and run.
CONS:
  - Slow startup (5-15 seconds) because it extracts files every time.
"""

import subprocess
import sys
import os

def main():
    print("=" * 50)
    print("  Building Shield Desk SINGLE-FILE EXE")
    print("=" * 50)

    project_root = os.path.dirname(os.path.abspath(__file__))
    main_script = os.path.join(project_root, "main.py")
    data_dir = os.path.join(project_root, "data")
    assets_dir = os.path.join(project_root, "assets")

    # Clean previous build artifacts
    import shutil
    for folder in ["build", "dist"]:
        if os.path.exists(folder):
            print(f"Cleaning previous {folder} folder...")
            try:
                shutil.rmtree(folder)
            except Exception as e:
                print(f"Warning: Could not delete {folder}: {e}")

    # Build command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "ShieldDesk",
        "--onefile",             # THE MAGIC FLAG: Bundles everything into one EXE
        "--noconfirm",
        "--clean",
        "--windowed",            # No console window

        # Exclude unnecessary modules
        "--exclude-module", "tensorboard",
        "--exclude-module", "pytest",
        "--exclude-module", "ipython",

        # Collect packages
        "--collect-all", "transformers",
        "--collect-all", "torch",
        "--collect-all", "customtkinter",
        "--collect-all", "PIL",
        "--collect-all", "mss",
        "--collect-all", "numpy",
        "--collect-all", "pygame",
        "--collect-all", "timm",
        "--collect-all", "einops",

        # Hidden imports
        "--hidden-import", "core",
        "--hidden-import", "ui",
        "--hidden-import", "psutil",
        "--hidden-import", "pygetwindow",
        "--hidden-import", "sqlite3",
        "--hidden-import", "tkinter",

        # Include source folders
        "--add-data", f"{os.path.join(project_root, 'core')};core",
        "--add-data", f"{os.path.join(project_root, 'ui')};ui",
    ]

    # Add assets directory if it exists
    if os.path.isdir(assets_dir):
        cmd.extend(["--add-data", f"{assets_dir};assets"])

    # Ensure data folder is created
    cmd.extend(["--add-data", f"{data_dir};data"]) if os.path.isdir(data_dir) else None

    cmd.append(main_script)

    # Increase recursion depth
    sys.setrecursionlimit(sys.getrecursionlimit() * 5)

    print(f"\nRunning PyInstaller (One-File mode)...")
    result = subprocess.run(cmd, cwd=project_root)

    if result.returncode == 0:
        print("\n" + "=" * 50)
        print("  ✅ SINGLE-FILE BUILD SUCCESSFUL!")
        print("=" * 50)
        print(f"\n  Executable: dist/ShieldDesk.exe")
        print(f"\n  You can now share this one file with your clients!")
    else:
        print("\n  ❌ Build failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
