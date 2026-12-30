# KM Fahrzeug-Toolkit RC15 · Windows components

Die unveränderte RC15-Prüffassung richtet sich an alle Interessierten für lokale Tests. Die nachfolgenden Hinweise gelten für die jeweiligen Komponenten. Der Versionsstand steht im mitgelieferten SBOM.json. Die Testfassung enthält keine Fahrzeugfirmware, OEM-Diagnosedaten, Freischaltungen oder Adaptertreiber.

## Qt, PySide6 Essentials and Shiboken6

This application uses unmodified, dynamically linked Qt 6.8.3 libraries, PySide6 Essentials 6.8.3 and Shiboken6 6.8.3. Copyright The Qt Company Ltd and other contributors. These components are used under the GNU Lesser General Public License version 3. Copies of the GNU LGPL v3 and GNU GPL v3 are supplied alongside this notice. No commercial Qt license is claimed. Any commercial license reference supplied in the upstream wheel describes an alternative.

The portable application uses shared libraries in its _internal directory. Users may replace the LGPL libraries with interface-compatible modified versions and may reverse engineer the combined work to debug changes to those libraries. Keep the original installer and work on a separate portable copy. Changes invalidate its original integrity inventory.

Corresponding source and version-specific references, available at no charge:

- [Qt for Python and Shiboken 6.8.3](https://github.com/qtproject/pyside-pyside-setup/tree/v6.8.3) · [Qt for Python source releases](https://download.qt.io/official_releases/QtForPython/pyside6/)
- [Qt Base 6.8.3](https://github.com/qt/qtbase/tree/v6.8.3) · [Qt SVG 6.8.3](https://github.com/qt/qtsvg/tree/v6.8.3) · [Qt image formats 6.8.3](https://github.com/qt/qtimageformats/tree/v6.8.3) · [Qt source archives](https://download.qt.io/archive/qt/6.8/6.8.3/single/)
- [Qt third-party component notices](https://doc.qt.io/qt-6.8/licenses-used-in-qt.html) · [LGPL text as shipped by Qt](https://github.com/qt/qtbase/blob/v6.8.3/LICENSES/LGPL-3.0-only.txt)

## Runtime and build components

- CPython 3.12.10, Python Software Foundation and contributors. See Python.txt and the [CPython source](https://github.com/python/cpython/tree/v3.12.10).
- PyInstaller 6.14.2 bootloader, PyInstaller Development Team and contributors. The bootloader linking and distribution exception is reproduced in PyInstaller-COPYING.txt. [Upstream notice](https://github.com/pyinstaller/pyinstaller/blob/v6.14.2/COPYING.txt).
- The model index is an extract under the [MIT license](lifeofcapo-MIT.txt). The vehicle index never identifies a connected ECU.
- This test build is unsigned. The presence of notices is not an independent legal review for a commercial release. Review all binary dependencies and their third-party notices before a wider distribution.
