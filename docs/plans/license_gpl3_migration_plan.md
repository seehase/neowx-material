# Switch Project License to GPL-3.0-or-later Plan

## Overview

Switch the repository's distribution license from MIT to **GNU General Public
License v3.0 or later (`GPL-3.0-or-later`)** to align with WeeWX and resolve
the MIT/GPL conflict with bundled GPL extensions, while preserving all required
third-party copyright and license notices (including Neoground GmbH's original
MIT notice and Leaflet's BSD-2-Clause license).

---

## Planned Changes

1. **Root License (`LICENSE`)**
   * Replace the root `LICENSE` file with the official full text of the
     **GNU General Public License Version 3** (`GPL-3.0-or-later`).

2. **Third-Party License Notices (`THIRD_PARTY_LICENSES.md`)**
   * Add a new `THIRD_PARTY_LICENSES.md` in the repository root preserving:
     * **Neoground GmbH** (`neowx-material` upstream skin): full original MIT
       copyright and license text.
     * **Leaflet 1.9.4**: full BSD-2-Clause copyright and license text.
     * **Bootstrap 4.6.2**, **MDB Free 4.20.0**, **jQuery 3.7.1**,
       **Popper.js 1.16.1**, **Moment.js 2.30.1**, **ApexCharts**,
       **Weather Icons** (SIL OFL 1.1 / MIT), **Rubik Font** (SIL OFL 1.1),
       **Natural Earth GeoJSON** (Public Domain), and third-party GPL
       extensions (`historygenerator.py`, `openmeteo.py`).

3. **Own-Created Python Extensions (`bin/user/*.py`)**
   * Update the license header to explicitly specify
     `SPDX-License-Identifier: GPL-3.0-or-later` /
     `GNU General Public License v3.0 or later` (and bump patch `VERSION` per
     project rules) in the 5 own-created extensions:
     * `bin/user/legal.py`
     * `bin/user/neowx_archive.py`
     * `bin/user/onlinecheck.py`
     * `bin/user/panelorder.py`
     * `bin/user/updatecheck.py`
   * **Excluded (third-party, untouched)**:
     * `bin/user/openmeteo.py` (`Copyright (c) 2025 Tomáš Filo`)
     * `bin/user/historygenerator.py` (`Copyright (c) 2013-2016 Nick Dajda`)

4. **Package Metadata & Documentation**
   * Update `"license": "GPL-3.0-or-later"` in
     `skins/neowx-material/package.json` (and sync `package-lock.json`).
   * Update the License line in `README.md` to state `GPL-3.0-or-later` and
     link to `LICENSE` and `THIRD_PARTY_LICENSES.md`.

5. **Optional Unused File Cleanup**
   * Remove unused `skins/neowx-material/js/modules/wow.min.js` (not referenced
     anywhere in templates or JS) and remove its entry from `install.py`.

---

## Verification Plan

* Run `python3 -m py_compile bin/user/*.py install.py`.
* Run `markdownlint-cli2` on `THIRD_PARTY_LICENSES.md`, `README.md`, and this
  plan file.
* Verify `LICENSE` contains the complete official GPL-3.0 text and
  `THIRD_PARTY_LICENSES.md` preserves Neoground GmbH's MIT notice and
  Leaflet's BSD-2-Clause notice.
* Verify `bin/user/openmeteo.py` and `bin/user/historygenerator.py` are
  untouched (`git diff`).
* Confirm native line endings (CRLF on `README.md` / `install.py`) are
  preserved.
