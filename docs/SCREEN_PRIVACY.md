# JARVIS v1.0.0-rc3 — Screen Privacy & Vision Policy (Tier 3)

## Non-Negotiable Rules
1. **Continuous Screen Capture = HARD-LOCKED `OFF`:** `evaluate_capture_target(..., one_shot_only=False)` always returns `CONTINUOUS_CAPTURE_LOCKED_OFF`.
2. **Explicit Window Selection Required:** No silent full-desktop capture (`EXPLICIT_TARGET_REQUIRED`).
3. **Earliest-Boundary Protected Target Guard (`ScreenPrivacyGuard`):** Uses ONLY window title and process name metadata — **never** captures or inspects window contents to decide eligibility. Blocks:
   - **Aadhaar / UIDAI / UCL / sansodhan / enrolment client**
   - **Banking / netbanking / UPI / Paytm / PhonePe / GPay / Razorpay / checkout / card payments**
   - **Passwords / Bitwarden / KeePass / 1Password / OTP / authenticator / credential managers**
   - **`.dpapi` / `provider_secrets` / private keys / incognito / wallets / trading orders**
4. **Zero Automatic Upload & Separate Cloud Vision Consent:**
   - Local preview is strictly RAM-only (max `4` frames, `960px` cap, zero disk write, explicit `Discard Frame`).
   - Cloud vision requires ALL THREE: (a) `explicit_vision_consent=True` (separate from Cloud Chat!), (b) `preview_approved=True` for the exact outgoing frame, AND (c) an approved zero-cost vision provider (`verified_zero_cost_vision_provider=False` today → **`CLOUD_VISION: BLOCKED`**!).
5. **No Local OCR / Vision Model Downloads:** Diff comparisons use lightweight `numpy` pixel deltas (zero model weights downloaded).
6. **Private Camera:** Permanently `OFF`.
