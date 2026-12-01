# Release preparation

## Local validation and packages

1. Install Python 3.10 or newer, then run `python launcher.py install --dev`.
2. Run `python launcher.py validate` to check dependencies, compile Python files, and run the application tests.
3. Create the source archive with `python launcher.py build-source`; verify its `.sha256` file with your platform's checksum tool.
4. On Windows or macOS, install the dependencies in `packaging/build-requirements.txt` and run `python launcher.py build-desktop`. Windows also needs Inno Setup 6.
5. Install the desktop package on a clean user account. Check first start, local port selection, company entry, backup, restore, and automatic startup.

The Linux compatibility workflow validates Ubuntu, Debian, Fedora, and Arch Linux. The desktop workflow runs on Windows and macOS, validates the existing test suite, and uploads the Windows installer and macOS app archive as workflow artifacts.

## Signing configuration

Desktop builds are unsigned when signing credentials are not configured. GitHub repository or organization secrets can enable signing:

| Platform | Secrets | Result |
| --- | --- | --- |
| Windows | `WINDOWS_CERTIFICATE_BASE64`, `WINDOWS_CERTIFICATE_PASSWORD` | Signs the PyInstaller executable before Inno Setup packages it, then signs the installer with SHA-256 and a timestamp. |
| macOS | `APPLE_CERTIFICATE_BASE64`, `APPLE_CERTIFICATE_PASSWORD`, `APPLE_CODESIGN_IDENTITY` | Imports a Developer ID certificate and signs the PyInstaller app with hardened runtime. |
| macOS notarization | `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_APP_SPECIFIC_PASSWORD` | Submits the signed app to Apple's notarization service and staples the approved ticket. Configure these together with the signing secrets. |

The certificate secrets contain base64-encoded PFX (`.pfx`) or PKCS#12 (`.p12`) files. Protect and rotate them like release credentials. The build workflow does not publish releases; it uploads artifacts to the workflow run.

## Data protection and publication

The source archive uses an explicit file list. It excludes the local database, generated session secret, backups, environment files, and virtual environment. Keep real company information out of Git and release artifacts. Check the repository history before the first public release.

Packages listen on `127.0.0.1` and store user data outside the application install directory. Do not add a public reverse proxy, tunnel, or cloud service. Before release, set the version, test an upgrade with existing user data, and check the target USB backup device on each supported operating system.
