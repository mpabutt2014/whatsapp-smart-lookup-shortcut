# 📱 WhatsApp Smart Lookup & Launcher (iPhone Shortcut)

A **100% free, zero-API-key, zero-setup** Apple Shortcut for iPhone that turns any phone number into an instant WhatsApp Chat or Call — without saving the number to Contacts — and includes a **built-in GitHub self-updater** with 1-tap **Replace**.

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
- **Built-In Self-Updater (100% Free, Zero Rate Limits):**
  - Silently checks `version.json` once per day when online (0ms skip on every other run that day; skipped cleanly offline).
  - Includes a manual **🔄 Check for Update** button in the Action Menu.
  - Opens the new signed `.shortcut` straight into Apple Shortcuts — just tap **Replace** to update in-place without deleting the old Shortcut!
- **Built-In Utilities:** Quick message templates, 1-tap **🌍 Change Country Code** override, regular cellular call (`tel://`), SMS/iMessage (`sms://`), native **vCard 3.0** contact saving, and 1-tap `wa.me` link copy.

---

## 📲 Quick Install on iPhone

1. Tap the permanent latest download link on your iPhone:
   **[Download Latest `WhatsApp_Smart_Lookup.shortcut`](https://github.com/mpabutt2014/whatsapp-smart-lookup-shortcut/releases/latest/download/WhatsApp_Smart_Lookup.shortcut)**
2. Tap **Add Shortcut** (or **Replace** when updating an existing version).
3. *(Optional)* Add it to your **Home Screen**, **Lock Screen**, **Control Center**, or **Action Button**.
4. *(Recommended)* In iPhone **Settings → Apps → Shortcuts → Paste from Other Apps**, select **Allow** for seamless Clipboard auto-fill.

See [SETUP_GUIDE.md](SETUP_GUIDE.md) for full usage tips and the on-device testing checklist.

---

## 🛠️ Editing & Shipping Updates on macOS

Every change to [`build_shortcut.py`](build_shortcut.py) can be tested, signed, pushed, and published to all iPhone users in **one command**:

```bash
./release.sh 1.2.0 "Describe what changed in this release"
```

That automatically updates `version.json` + the embedded Shortcut version, runs all unit tests, lints the plist, signs `WhatsApp_Smart_Lookup.shortcut`, pushes `main`, and publishes the GitHub Release so iPhone users get notified on their next daily check (or via **🔄 Check for Update**).

---

## 📄 License

Released under the [MIT License](LICENSE).
