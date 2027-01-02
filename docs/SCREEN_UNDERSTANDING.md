# JARVIS v1.0.0-rc4 — Screen Understanding & Vision Policy

## Strict Separation of Signals (Never Conflated!)

| Signal | Source | `is_visual_understanding` | Status |
| :--- | :--- | :---: | :---: |
| **Pixel Diff** (`compare_frames`) | Local `numpy` RGB delta on one-shot `PrintWindow` frames | **`false`** (`pixel_diff_only`) | **Verified (`LIVE_E2E`: `78.62%` change)** |
| **Accessibility Tree Summary** (`explain_accessibility_tree`) | Safe Win32/UIA control metadata (`ES_PASSWORD` redacted) | **`false`** (`accessibility_tree_metadata`) | **Verified (`LIVE_E2E`)** |
| **One-Shot Crop** (`crop_frame`) | RAM-only bounded crop (`max 4` frames, SHA-256 recomputed) | **`false`** | **Verified (`LIVE_E2E`: `120×80`)** |
| **Cloud Vision Understanding** | External zero-cost multimodal model | `true` (only if approved!) | **`BLOCKED`** |

## Privacy & Consent Locks
- **Continuous Screen Capture:** Hard-locked **`OFF`**.
- **Explicit Window Selection:** Required (no silent full-desktop capture).
- **Earliest Metadata Guard (`ScreenPrivacyGuard`):** Blocks Aadhaar/UCL/UIDAI/sansodhan, banking/UPI/checkout, password vaults/OTP/authenticator, `.dpapi`/private keys, incognito/wallets before reading pixels or child controls.
- **Zero Local OCR/Vision Models:** Disabled per 8 GB Laptop policy.
- **Zero Automatic Screenshot Upload:** Cloud vision requires ALL THREE: (a) separate `explicit_vision_consent`, (b) `preview_approved` for the exact outgoing frame, and (c) an authorized non-rate-limited zero-cost vision provider.

## Zero-Cost Vision Provider Metadata Evaluation (Read-Only, Zero Uploads)
- Inspected OpenRouter catalog metadata (`providers/free_model_router.py` / `ModelCapabilityRegistry`):
  - `google/gemma-4-31b-it:free` (`text, image`, `verified_free`) — previously hit **HTTP `429 RATE_LIMITED`** on bounded text probe.
  - `particle-ai/particle-1:free` (`text, image`, `verified_free`) — previously hit **HTTP `429 RATE_LIMITED`**.
- **Conclusion:** **`CLOUD_VISION: BLOCKED`** (`live_vision_uploaded: false`). No artificial or real screenshot was uploaded automatically.
