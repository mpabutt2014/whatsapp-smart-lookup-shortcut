# 📱 WhatsApp Smart Lookup & Launcher (iPhone Shortcut)

A **100% free, zero-API-key, zero-setup** Apple Shortcut for iPhone that turns any phone number into an instant WhatsApp Chat or Call — without saving the number to Contacts.

## ✨ Features

- **Zero-Config Automatic Country Code Detection:** Never set a default country code. Local numbers (`050 123 4567` or bare `501234567`) automatically detect your calling code via:
  1. Native iOS coarse Location (`Three Kilometers` — fast, private, works offline)
  2. Free keyless network fallback (`ipwho.is`, connectivity-guarded)
  3. Offline manual prompt safety net
- **Smart E.164 Classifier:** Distinguishes explicit international (`+`, `00`), local trunk `0`, bare local numbers without `0`, and bare international numbers using **234 ITU-T prefixes** and **277 per-country E.164 digit-length rules** — catching missing/extra digit typos offline.
- **Native Phone Extraction (`NSDataDetector`):** Works from your Home Screen, Lock Screen, Control Center, Action Button, Clipboard (auto-filled), and **iOS Share Sheet** (extracts phone numbers cleanly from Contacts, SMS, emails, or web pages).
- **Arabic-Indic & Persian Numerals:** Automatically converts `٠–٩` and `۰–۹` digits and strips hidden iOS Unicode directional characters.
- **WhatsApp Business vs. Normal WhatsApp Switcher:**
  - **💼 WhatsApp Business** (`whatsapp-smb://send?phone=...`)
  - **💚 Normal WhatsApp** (`whatsapp-consumer://send?phone=...`)
  - **🌐 Universal Link** (`https://wa.me/...`) fallback
- **Built-In Utilities:** Quick message templates, 1-tap **🌍 Change Country Code** override, regular cellular call (`tel://`), SMS/iMessage (`sms://`), native **vCard 3.0** contact saving, and 1-tap `wa.me` link copy.

---

## 📲 Quick Install on iPhone

1. Download **`WhatsApp_Smart_Lookup.shortcut`** from this repository on your iPhone (or AirDrop it from your Mac).
2. Tap the file and choose **Add Shortcut**.
3. *(Optional)* Add it to your **Home Screen**, **Lock Screen**, **Control Center**, or **Action Button**.
4. *(Recommended)* In iPhone **Settings → Apps → Shortcuts → Paste from Other Apps**, select **Allow** for seamless Clipboard auto-fill.

See [SETUP_GUIDE.md](SETUP_GUIDE.md) for full usage tips and the on-device testing checklist.

---

## 🛠️ Editing & Rebuilding on macOS

The shortcut is generated programmatically from [`build_shortcut.py`](build_shortcut.py) so every change is version-controlled, testable, and reproducible:

```bash
# 1. Run all unit tests, E.164 regression checks, & plist validation
python3 build_shortcut.py --test --output WhatsApp_Smart_Lookup_unsigned.shortcut

# 2. Lint the binary property list
plutil -lint WhatsApp_Smart_Lookup_unsigned.shortcut

# 3. Sign with Apple's native macOS Shortcuts CLI for iPhone import
shortcuts sign --mode anyone \
  --input WhatsApp_Smart_Lookup_unsigned.shortcut \
  --output WhatsApp_Smart_Lookup.shortcut
```

---

## 📄 License

Released under the [MIT License](LICENSE).
