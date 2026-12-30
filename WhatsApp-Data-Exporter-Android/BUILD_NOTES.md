# Android build notes

The build uses the Android SDK preinstalled on the GitHub-hosted Ubuntu runner. It installs the required platform, build tools, NDK, and CMake packages directly with sdkmanager.

The APK is a debug artifact, not a Play Store release. The first build must still be installed on a physical Android phone and tested for:
- Embedded Node runtime startup
- QR generation and WhatsApp Linked Devices pairing
- Chat and history synchronization
- Number and conversation exports
- Persistent session behavior after closing and reopening the app

No real WhatsApp account or private data is used by the build workflow.
