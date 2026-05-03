# Privacy Guard System

A high-performance, real-time webcam motion detection system designed to protect your privacy. When motion is detected (like someone walking into your room or looking over your shoulder), Privacy Guard instantly minimizes or force-closes specific applications and can optionally open a decoy/alert URL in Microsoft Edge.

## 🚀 Features

*   **Real-time Motion Detection:** Low-latency OpenCV processing to instantly detect movement.
*   **Action Manager:** 
    *   **Target (Minimize):** Instantly minimizes sensitive applications.
    *   **Force-Close (Kill):** Immediately terminates high-priority applications to leave no trace.
*   **In-Frame UI Menu:** Adjust settings, manage apps, and select cameras directly from the video feed overlay without needing a separate terminal.
*   **Region of Interest (ROI):** Select a specific area of the camera frame to monitor (e.g., just the doorway).
*   **Decoy URL:** Automatically opens a preset URL (like a YouTube video) in Microsoft Edge when motion is triggered.
*   **Standalone Executable:** Fully bundled into a single `.exe` file that can be run with a console window for easy debugging and usage.

## ⚙️ How it Works

Privacy Guard captures your webcam feed (including virtual cameras like Phone Link) and uses background subtraction and contour detection to spot movement. Based on your sensitivity settings, it monitors the frame (or a specific ROI). Once motion exceeds the threshold, it hooks into the Windows process list (`psutil`) and window manager (`pygetwindow`) to execute your predefined actions.

## ⌨️ Controls & Shortcuts

All interactions happen directly on the camera window using the keyboard:

*   **`[C]`** - Select Camera (dynamically probes available cameras)
*   **`[S]`** - Sensitivity Picker (1 = hair-trigger, 10 = almost never fires)
*   **`[R]`** - Resolution Picker (e.g., 640x480, 1280x720)
*   **`[A]`** - App Manager (Add/Remove apps, choose Target or Force-Close)
*   **`[Z]`** - Set Region of Interest (ROI)
*   **`[X]`** - Clear ROI (Monitor full frame)
*   **`[F]`** - Toggle Fullscreen Mode
*   **`[T]`** - Toggle Test Mode (Highlights detected motion without triggering actions)
*   **`[H]`** - Hide Camera Feed
*   **`[U]`** - Toggle Alert URL ON/OFF
*   **`[Q]`** - Quit Application

*Note: When typing app names or paths in the App Manager, you can use `[Ctrl+V]` to paste from your clipboard!*

## 🛠️ Building the Executable

If you are modifying the source code and want to rebuild the `.exe`:

1. Ensure Python 3.x is installed and added to your PATH.
2. Install the required dependencies:
   ```cmd
   pip install -r requirements.txt
   ```
3. Run the PyInstaller build command:
   ```cmd
   python -m PyInstaller --onefile --add-data "config.json;." privacy_guard.py
   ```
4. The newly built executable will be located in the `dist/` folder.

## 📂 Configuration

All settings (sensitivity, resolutions, ROI, targeted apps) are saved automatically to `config.json` in the same directory as the executable. You can manually edit this file, but using the in-app `[A]` App Manager is recommended for adding target applications safely.
