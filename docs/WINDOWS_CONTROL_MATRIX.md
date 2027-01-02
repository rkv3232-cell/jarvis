# JARVIS v1.0.0-rc3 — Windows Control Matrix

| Category | Action | Backend | Safety Guard | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Window Mgmt** | List safe visible windows | `WindowInspector.list_safe_windows()` | Protected titles redacted | **Live verified** |
| **Window Mgmt** | Focus / Minimize / Maximize / Restore | `WindowInspector.window_action()` | Protected targets blocked | **Implemented** |
| **UI Controls** | Enumerate child controls (role/name/enabled) | `WindowInspector.enumerate_controls()` | `ES_PASSWORD` & protected windows redacted/blocked | **Implemented** |
| **External Editor** | Launch empty QA Win32 Edit → type → readback → save → SHA-256 → close | `Workflow A` + `adapters/windows_uia.py` | Disposable QA-owned process only; never touches user Notepad | **Live verified** |
| **Calculator** | Detect existing Calc + verify `458 × 24 = 10992` | `Workflow B` | Preserves user Calculator session (`gui_keystrokes_sent: false`) | **Live verified (isolated math)** |
| **Telemetry** | CPU, RAM, Battery, Disks, Display count/res, Time | `WindowInspector.get_system_telemetry_extended()` | Read-only local | **Live verified** |
| **Scoped Files** | Create folder/file, read, append, save-as, list, verify, SHA-256 compare | `ScopedFileOps` | Blocks `..`, abs paths, `.db`/`.dpapi`/`.env`/`.key`, overwrite default `False` | **Locally tested** |
| **System Power / Reg / Shell** | Arbitrary shell, registry edits, killing unrelated apps | None | **Permanently blocked / excluded** | **Blocked** |
