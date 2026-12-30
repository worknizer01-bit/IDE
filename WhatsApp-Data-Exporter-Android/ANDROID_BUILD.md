# Android build environment

The CI build uses JDK 17, Node.js supplied by the GitHub-hosted Ubuntu runner, Android platform 35, build-tools 35.0.0, NDK 26.1.10909125, and CMake 3.22.1.

The Android SDK setup action is pinned to its current v4 release to avoid the retired SDK `tools` package requested by older v3 defaults.
