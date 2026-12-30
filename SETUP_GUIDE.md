# WhatsApp Smart Lookup & Launcher — 100% Free & Zero-Config iPhone Guide

This folder contains your **100% free, zero-API-key, zero-setup, Apple-signed iPhone Shortcut**.

## Files Included
- **`WhatsApp_Smart_Lookup.shortcut`** — Officially signed via Apple's `shortcuts sign --mode anyone` (54 KB). AirDrop to your iPhone (or tap it from iCloud Drive / Files) to add in 1 tap.
- **`WhatsApp_Smart_Lookup_unsigned.shortcut`** — Unsigned binary plist version (for inspection or re-signing).
- **`build_shortcut.py`** — Clean modular Python generator & test suite (368 actions, 234 ITU-T prefixes, 277 per-country E.164 length rules, 1,016 country-name aliases).

---

## 1. Install on Your iPhone (Zero Setup Required)

1. **AirDrop** `WhatsApp_Smart_Lookup.shortcut` from your Mac to your iPhone (or open it from **iCloud Drive → Files**).
2. Tap **Add Shortcut**.
3. *(Recommended)* Open **Shortcuts** → tap **`•••`** on **WhatsApp Smart Lookup** → **Share** → **Add to Home Screen** (or add to **Lock Screen**, **Control Center**, **Action Button**, or **Back Tap**).
4. *(Recommended)* Go to **Settings → Apps → Shortcuts → Paste from Other Apps → Allow** so copied phone numbers auto-fill with zero prompts.
5. **First Local Number Run:** The first time you type a local number without `+`/`00`, iOS asks once for Location permission so the shortcut can auto-detect your country code — tap **Always Allow**.

---

## 2. How It Works (100% Free, Zero API Keys)

- **Automatic Country Code Detection (No Default Code Setup):**
  - **International numbers (`+44...`, `0092...`, `971501234567`):** Recognized instantly without using Location or Network.
  - **Local numbers (`050 123 4567`, `501234567`, `0300 1234567`, `4155551234`):**
    1. **Tier 1 (On-Device iOS Location, ~0.2s):** Coarse `Three Kilometers` location → reads your current country → attaches its calling code automatically.
    2. **Tier 2 (Free Keyless Network Fallback):** Only runs if Location is unavailable or iPhone is in a non-English language — calls free keyless `ipwho.is` after checking internet reachability.
    3. **Tier 3 (Offline Safety Net):** Only if both Location and Internet are off, asks once for the calling code.
- **Offline Country, Flag & Typo Validation:**
  - Detects **234 countries & territories** offline, normalizes Arabic-Indic (`٠-٩`) & Persian (`۰-۹`) digits, and checks per-country E.164 digit length — showing **`✅ Valid Number • Ready for WhatsApp`** or **`⚠️ Unusual Digit Length for This Country (Double-Check)`** if you accidentally missed or added a digit!
- **WhatsApp Verification (Free Native Handoff):**
  - Meta/WhatsApp blocks anonymous pre-checks over HTTP without a paid/authenticated WhatsApp session. Instead of requiring any API key or subscription, this shortcut validates the number format & country offline and hands off directly to **WhatsApp Business** or **Normal WhatsApp**, where WhatsApp natively verifies the account for free the instant it opens.
- **Interactive Action Menu:**
  - **💬 Chat** → Account Chooser → Opens direct chat without saving contact
  - **📞 Call (WhatsApp)** → Account Chooser → Opens chat thread with a 1-tap banner to tap Phone/Video at top right *(iOS/WhatsApp does not allow direct auto-dialing unsaved numbers via URL scheme)*
  - **✍️ Chat with Quick Message** → Saved greetings or custom text
  - **📱 Regular Phone Call** → Instant 1-tap cellular call (`tel://`)
  - **✉️ Send SMS / iMessage** → Instant SMS (`sms://`)
  - **🌍 Change Country Code** → Swap calling code in 1 tap without re-typing
  - **👤 Save to Contacts** → Native vCard 3.0 (`.vcf`) sheet (*Create New Contact* / *Add to Existing Contact*)
  - **🔗 Copy `wa.me` Link** → Copies `https://wa.me/<number>` to clipboard
  - **🔄 Check for Update** → Checks GitHub (`version.json`) immediately and opens the 1-tap **Replace** screen if a newer release is available *(in addition to the automatic silent once-per-day check)*
- **Explicit WhatsApp Account Switcher:**
  - **💼 WhatsApp Business** (`whatsapp-smb://send?phone=...`)
  - **💚 Normal WhatsApp** (`whatsapp-consumer://send?phone=...`)
  - **🌐 Universal Link (`wa.me`)** — Built-in fallback if only one app is installed.

---

## 3. On-Device Verification Checklist

1. **Bare local number without `0`:** Enter `501234567` (in UAE) or your local mobile without `0` → allow Location once → confirm it auto-attaches your country code and displays `✅ Valid Number • Ready for WhatsApp`.
2. **Typo detection:** Enter a number missing 1 digit (e.g., `+971 50123456`) → confirm it flags `⚠️ Unusual Digit Length for This Country (Double-Check)`.
3. **Foreign number:** Enter `+44 7700 900077` → confirm instant `🇬🇧 United Kingdom (+44)` detection.
4. **Arabic numerals & noisy Share Sheet text:** Copy `٠٥٠ ١٢٣ ٤٥٦٧` or share a message with text + a phone number → confirm clean extraction.
5. **Account Switcher:** Tap **💬 Chat** → test both **💼 WhatsApp Business** and **💚 Normal WhatsApp**.

---

## Rebuilding on Mac

```bash
python3 build_shortcut.py --test --output WhatsApp_Smart_Lookup_unsigned.shortcut
shortcuts sign --mode anyone --input WhatsApp_Smart_Lookup_unsigned.shortcut --output WhatsApp_Smart_Lookup.shortcut
```
