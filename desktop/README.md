# Desktop development launcher

Install the normal Python dependencies and run `python desktop/launch.py`. It runs Linkora on loopback only, opens the default browser, uses OS-appropriate persistent local storage, and stops with Ctrl+C. `--port 0` chooses a free port; `--no-browser` runs without opening a window. This is a desktop launcher for the PWA, not a native virtual-camera, keyboard/mouse driver, or Tauri app. It does not connect two separate local instances to one another. For remote communication, use the same trusted shared server through the browser.

The `desktop-debug.yml` workflow builds experimental, unsigned PyInstaller bundles for Windows, macOS and Linux; no package has been built in this environment. Native installers, signing, notarization and device-level integrations remain pending.
