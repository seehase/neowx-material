# Multi-Language Legal Templates Plan

## Overview

Extend the built-in Impressum and Privacy Policy popup feature so legal
templates are localized per language (`impressum_<lang>.md` and
`privacy_<lang>.md` for all 12 supported skin languages) and automatically
selected based on the active WeeWX installation language, with English
fallback and upgrade-safe user overrides.

---

## Requirements & Design Decisions

1. **Per-Language Markdown Templates (`skins/neowx-material/legal/`)**
   * Provide translated `impressum_<lang>.md` and `privacy_<lang>.md` files for
     all 12 languages supported by `neowx-material` (`ca`, `da`, `de`, `en`,
     `es`, `fi`, `fr`, `it`, `nl`, `pl`, `se`, `sk`) — 24 files total.
   * Replace the previous single-language `legal/impressum.md` and
     `legal/privacy.md` with the language-suffixed set (`impressum_de.md` /
     `privacy_de.md` for German, `impressum_en.md` / `privacy_en.md` for
     English, plus the remaining 10 languages).
   * Keep the same optional `skin.conf` placeholders (`{{address_block}}`,
     `{{contact_block}}`, `{{address_inline}}`, `{{email}}`, etc.) and
     `{{#if ...}}...{{/if}}` guards in every translated template.
   * Keep the WeeWX-accurate cookie / `localStorage` / `sessionStorage`
     disclosure across all translations (no cookies, no user accounts, no
     tracking/ads).

2. **Automatic Language Detection & Resolution Order (`bin/user/legal.py`)**
   * Bump `VERSION` in `bin/user/legal.py` from `"1.0.0"` to `"1.1.0"`.
   * Detect the active installation language from WeeWX configuration:
     1. `skin_dict.get("lang")`
     2. `config_dict.get("StdReport", {}).get("Defaults", {}).get("lang")`
     3. Optional override `language` under `[Extras] -> [[Legal]]` (if set,
        takes precedence over WeeWX's global `lang`).
     4. Default fallback: `"en"`.
   * Normalize locale values (e.g. `de_DE` or `de-AT` -> `de`, `en_US` -> `en`,
     `sv` / `sv_SE` -> `se` to match `lang/se.conf`).
   * Resolve template files strictly inside `skin_dir` in the following
     precedence order (given configured base path e.g. `legal/impressum.md`):
     1. `legal/impressum_<lang>.custom.md` (upgrade-safe per-language override)
     2. `legal/impressum.custom.md` (upgrade-safe generic override)
     3. `legal/impressum_<lang>.md` (shipped template for active language)
     4. `legal/impressum_en.md` (English fallback for unsupported languages)
     5. `legal/impressum.md` (exact configured path, if a user points to a
        single custom file)
   * Localize the generated helper labels inside `{{contact_block}}` and
     `{{address_inline}}` (`Contact`, `Email`, `Phone`, `Tel.`) for all 12
     languages instead of hardcoding German strings.

3. **Configuration (`skins/neowx-material/skin.conf`)**
   * Update the `[[Legal]]` comments in `skin.conf` to document automatic
     language selection (`impressum_<lang>.md` / `privacy_<lang>.md`),
     `*.custom.md` overrides, and the optional `language` override key (empty
     by default to follow WeeWX's installation language).

4. **Installer Manifest (`install.py`)**
   * Replace `skins/neowx-material/legal/impressum.md` and
     `skins/neowx-material/legal/privacy.md` with all 24
     `skins/neowx-material/legal/{impressum,privacy}_<lang>.md` entries while
     preserving native CRLF line endings.

---

## Files to Create / Modify / Remove

* `skins/neowx-material/legal/impressum_<lang>.md` (Create, 12 files):
  Translated Impressum templates for `ca`, `da`, `de`, `en`, `es`, `fi`, `fr`,
  `it`, `nl`, `pl`, `se`, `sk`.
* `skins/neowx-material/legal/privacy_<lang>.md` (Create, 12 files):
  Translated Privacy Policy templates for all 12 languages.
* `skins/neowx-material/legal/impressum.md` & `privacy.md` (Remove): Replaced
  by the per-language files.
* `bin/user/legal.py` (Modify, bump to `1.1.0`): Add language detection,
  locale normalization, multi-language template resolution & fallback, and
  localized contact labels.
* `skins/neowx-material/skin.conf` (Modify): Document multi-language template
  selection and optional `language =` override under `[[Legal]]`.
* `install.py` (Modify): Register all 24 per-language legal template files.

---

## Verification Plan

### Functional Verification

1. **Unit tests for `bin/user/legal.py`**:
   * Verify every supported language (`ca`, `da`, `de`, `en`, `es`, `fi`, `fr`,
     `it`, `nl`, `pl`, `se`, `sk`) resolves its matching `impressum_<lang>.md`
     and `privacy_<lang>.md` and renders localized contact labels.
   * Verify locale normalization (`de_DE` -> `de`, `en-US` -> `en`,
     `sv_SE` -> `se`).
   * Verify unsupported language (e.g. `ja`) falls back cleanly to `_en.md`.
   * Verify override precedence (`impressum_<lang>.custom.md` >
     `impressum.custom.md` > `impressum_<lang>.md` > `impressum_en.md`).
   * Verify explicit `[[Legal]] -> language` override works.
2. **Build, Syntax & Lint Verification**:
   * Run `python3 -m py_compile bin/user/legal.py install.py`.
   * Run `markdownlint-cli2` on this plan and all 24 legal `.md` files.
   * Verify every file in `skins/neowx-material/legal/` is listed in
     `install.py` and `install.py` keeps CRLF line endings.

### Security Verification

* **Path Traversal Prevention**:
  * Verify crafted `lang` values (e.g. `../../etc`, `../de`) are sanitized to
    strict lowercase ASCII letters (`^[a-z]{2,3}$`) and all resolved paths
    remain strictly inside `skin_dir + os.sep`.
* **XSS Prevention**:
  * Verify all 24 templates and localized contact labels continue to pass
    through `html.escape(..., quote=True)` with no unescaped HTML injection.
