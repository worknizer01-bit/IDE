# WhatsApp Data Exporter — Android

This is a separate Android target for the existing WhatsApp Data Exporter. It is designed to run on the phone without a PC, Termux, or a hosted backend.

## Architecture

- React Native provides the Android application shell and WebView.
- Node.js Mobile embeds a Node.js runtime in the APK.
- Baileys runs locally inside that embedded runtime.
- Authentication and exports are written to the app-private Android files directory.
- No WhatsApp messages, QR codes, or session credentials are sent to GitHub Actions or a cloud API.

## Important compatibility note

The embedded Node.js Mobile runtime currently packages Node.js 18.20.4. The Android build therefore uses the Baileys 6.7.22 line and must pass dependency/runtime checks before it is considered usable. This is a different runtime from the Windows desktop build.

## Build

The GitHub Actions workflow **Build WhatsApp Data Exporter Android APK** creates a native React Native Android project, installs the embedded Node runtime and app dependencies, packages the local Node backend, and builds a debug APK.

The first APK is a development build. It must be installed and tested on a real Android device for QR login, chat sync, and exports before being treated as stable.

## Privacy

- Never commit .local/auth, exports, QR codes, credentials, contacts, or message data.
- The Android app stores its session and exports in Android app-private storage.
- Baileys is an unofficial WhatsApp Web client and may stop working when WhatsApp changes its protocol. Use only accounts you own or are authorized to administer.
- History sync is not guaranteed to contain every historical message.
