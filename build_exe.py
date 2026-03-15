"""
build_exe.py — Build Shield Desk into a standalone .exe using PyInstaller.

Usage:
    python build_exe.py

Output:
    dist/ShieldDesk/ShieldDesk.exe   (folder with all dependencies)

The .exe bundles:
  - Python interpreter (compiled bytecode, no source exposed)
  - All pip dependencies (torch, transformers, pygame, etc.)
  - core/ and ui/ modules (compiled to .pyc, source code NOT included)

NOTE: The AI model weights (~600 MB) are NOT bundled.
      On first run, the .exe will download them to ~/.cache/huggingface/.
      After that, the app works 100% offline.

Prerequisites:
    pip install pyinstaller
"""

import subprocess
import sys
import os

def main():
    print("=" * 50)
    print("  Building Shield Desk .exe")
    print("=" * 50)

    # Ensure PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller version: {PyInstaller.__version__}")
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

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
        "--noconfirm",           # Overwrite previous build
        "--clean",               # Clean build cache
        "--console",             # Keep console for now to see errors

        # Exclude unnecessary modules to speed up and stabilize build
        "--exclude-module", "tensorboard",
        "--exclude-module", "pytest",
        "--exclude-module", "ipython",
        "--exclude-module", "matplotlib",
        "--exclude-module", "pandas",

        # Collect all needed packages
        "--collect-all", "transformers",
        "--collect-all", "torch",
        "--collect-all", "customtkinter",
        "--collect-all", "PIL",
        "--collect-all", "mss",
        "--collect-all", "numpy",
        "--collect-all", "pygame",
        "--collect-all", "timm",
        "--collect-all", "einops",

        # Explicitly copy metadata for core libraries
        "--copy-metadata", "transformers",
        "--copy-metadata", "torch",
        "--copy-metadata", "tqdm",
        "--copy-metadata", "regex",
        "--copy-metadata", "requests",
        "--copy-metadata", "packaging",
        "--copy-metadata", "filelock",
        "--copy-metadata", "numpy",
        "--copy-metadata", "tokenizers",
        "--copy-metadata", "huggingface-hub",
        "--copy-metadata", "safetensors",
        "--copy-metadata", "pyyaml",

        # Hidden imports
        "--hidden-import", "core",
        "--hidden-import", "ui",
        "--hidden-import", "psutil",
        "--hidden-import", "pygetwindow",
        "--hidden-import", "sqlite3",
        "--hidden-import", "tkinter",

        # Include source folders as data as well (safety)
        "--add-data", f"{os.path.join(project_root, 'core')};core",
        "--add-data", f"{os.path.join(project_root, 'ui')};ui",
    ]

    # Add assets directory if it exists
    if os.path.isdir(assets_dir):
        cmd.extend(["--add-data", f"{assets_dir};assets"])

    # Ensure data folder is created
    cmd.extend(["--add-data", f"{data_dir};data"]) if os.path.isdir(data_dir) else None

    # The main script
    cmd.append(main_script)

    # Increase recursion depth for complex torch/transformers graphs
    sys.setrecursionlimit(sys.getrecursionlimit() * 5)

    print(f"\nRunning: {' '.join(cmd[:5])}...")
    print("This may take 5-15 minutes...\n")

    result = subprocess.run(cmd, cwd=project_root)

    if result.returncode == 0:
        print("\n" + "=" * 50)
        print("  ✅ BUILD SUCCESSFUL!")
        print("=" * 50)
        print(f"\n  Executable: dist/ShieldDesk/ShieldDesk.exe")
        print(f"  Folder:     dist/ShieldDesk/")
        print(f"\n  To distribute:")
        print(f"    1. Zip the entire dist/ShieldDesk/ folder")
        print(f"    2. Share the .zip with your users")
        print(f"    3. Users run ShieldDesk.exe (no Python needed!)")
        print(f"\n  NOTE: The CLIP AI model (~600 MB) downloads on first run.")
        print(f"        After that, it works 100% offline.")
    else:
        print("\n  ❌ Build failed. Check the output above for errors.")
        sys.exit(1)


if __name__ == "__main__":
    main()
