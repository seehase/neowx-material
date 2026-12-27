# Custom Impressum & Privacy Policy Popup Plan

## Overview

Add built-in, customizable **Impressum** and **Privacy / Datenschutz** popup
modals to `neowx-material`, move **Hardware** and **Altitude** from the footer
**About** box to the **Station Uptime** box (renamed to **Station
Information**), and provide overridable Markdown templates copied and adapted
from `/Users/seehausen/work/legal/` with optional operator/address fields
configured in `skin.conf`.

---

## Requirements & Design Decisions

1. **Footer Column Restructuring (`skins/neowx-material/inc/footer.inc`)**
   * Move **Hardware** (`$station.hardware`) and **Altitude**
     (`$station.altitude`), still gated by
     `$Extras.Footer.get('show_about_data', 'yes') == "yes"`, from Column 1
     (**About**) into Column 2.
   * Rename Column 2 heading from `$gettext("station_uptime")` to
     `$gettext("station_information")`.
   * Update Column 2 visibility (`$show_station_info_col`) so it displays
     whenever any of `show_about_data == "yes"`, `show_uptime == "yes"`,
     `box_title != ""`, or `box_content != ""` is true.
   * Add **Impressum** and **Privacy / Datenschutz** rows with
     `.nwm-footer-btn-chip` trigger buttons to Column 1 (**About**), opening
     the corresponding Bootstrap 4 modal popup.
   * Also display clickable **Impressum** and **Privacy / Datenschutz** modal
     links directly in the **always-visible compact bottom bar**
     (`.nwm-footer-bar`) whenever `[[Legal]]` is enabled (and no external
     `imprint_url` / `privacy_url` is set), so legal notices remain always
     visible and one click away even while the footer drawer is collapsed.
   * Preserve existing `imprint_url` and `privacy_url` links in the compact
     bottom bar for backward compatibility.

2. **Overridable Legal Markdown Templates (`skins/neowx-material/legal/`)**
   * Copy and adapt `/Users/seehausen/work/legal/impressum.md` and
     `/Users/seehausen/work/legal/privacy.md` into:
     * `skins/neowx-material/legal/impressum.md`
     * `skins/neowx-material/legal/privacy.md`
   * Remove hardcoded personal details and replace them with optional
     `skin.conf` placeholders:
     * `{{name}}`, `{{street}}`, `{{city}}`, `{{country}}`, `{{email}}`,
       `{{phone}}`
     * Formatted composite helpers: `{{address_block}}`, `{{address_inline}}`,
       `{{contact_block}}`
     * Conditional blocks `{{#if <key>}}...{{/if}}` so omitted optional fields
       leave no empty headings or trailing punctuation.
   * Adapt `privacy.md` specifically for WeeWX / `neowx-material`:
     * **Server-Logs**: IP address and timestamp for technical delivery and
       abuse/bot defense (Art. 6 Abs. 1 lit. f DSGVO).
     * **Cookies & Local Storage**: Clarify that this skin sets **no cookies**
       and only uses technically necessary browser `localStorage` /
       `sessionStorage` entries for UI state (collapsed panels, footer drawer
       state, dismissed update banner, and optional cached earthquake data) per
       § 25 Abs. 2 Nr. 2 TDDDG — no user accounts, no advertising, no tracking,
       no third-party analytics.
     * **Ihre Rechte**: General GDPR rights (Art. 15–21, 77 DSGVO), referencing
       the configured contact email when set.
   * **Upgrade-safe user override mechanism**:
     * If `skins/neowx-material/legal/impressum.custom.md` or
       `skins/neowx-material/legal/privacy.custom.md` exists, it automatically
       takes precedence over the default template without being overwritten by
       skin upgrades.
     * Users can also edit `legal/impressum.md` / `legal/privacy.md` directly
       or configure custom relative filenames under `[Extras] -> [[Legal]]` in
       `skin.conf`.

3. **Python SearchList Extension (`bin/user/legal.py`)**
   * Add `bin/user/legal.py` (`VERSION = "1.0.0"`, `class Legal(SearchList)`),
     registered in `[CheetahGenerator]` `search_list_extensions` as
     `user.legal.Legal`.
   * Zero external Python dependencies (uses Python stdlib only: `html`, `os`,
     `re`, `logging`).
   * Safely resolves template files inside the skin directory (rejecting path
     traversal outside `skin_dir`).
   * Substitutes optional `[Extras] -> [[Legal]]` placeholders and converts a
     safe Markdown subset (`#`, `##`, `###`, `**bold**`, `*italic*`, `` `code` ``,
     `[text](url)` restricted to `http://`, `https://`, `mailto:`, unordered
     `-` lists, paragraphs, and line breaks) into HTML-escaped, sanitized HTML.
   * Exposes `$legal` to Cheetah templates with:
     * `enabled`, `show_impressum`, `show_privacy`
     * `impressum_html`, `privacy_html`
     * `impressum_title`, `privacy_title` (extracted from first `#` heading
       with fallback to localized label)

4. **Configuration (`skins/neowx-material/skin.conf`)**
   * Add `[Extras] -> [[Legal]]`:

     ```ini
     [[Legal]]
         enable = yes
         show_impressum = yes
         show_privacy = yes

         # Optional operator / contact details (leave empty to omit)
         name =
         street =
         city =
         country =
         email =
         phone =

         # Template files relative to the skin directory
         # (*.custom.md automatically overrides the default if present)
         impressum_template = legal/impressum.md
         privacy_template = legal/privacy.md
     ```

   * Register `user.legal.Legal` in `[CheetahGenerator]`
     `search_list_extensions`.
   * Update the `show_about_data` comment under `[[Footer]]` to reflect its new
     location in **Station Information**.

5. **Modal Popups & Styling**
   * Render two Bootstrap 4 modals (`#nwm-legal-impressum-modal` and
     `#nwm-legal-privacy-modal`) right after `</footer>` in
     `skins/neowx-material/inc/footer.inc` using
     `modal-dialog-centered modal-dialog-scrollable`.
   * Open them declaratively via Bootstrap `data-toggle="modal"` /
     `data-target` — no client-side `innerHTML` or extra network requests, so
     they work identically on `index.html` and nested archive pages.
   * Add `.nwm-legal-modal` and `.nwm-legal-content` rules to
     `skins/neowx-material/scss/_neowx-material.scss` (including `.dark-theme`
     and `@media (prefers-color-scheme: dark) .auto-theme`), and compile CSS
     with `cd skins/neowx-material && yarn run build`.

6. **Localization (`skins/neowx-material/lang/*.conf`)**
   * Add `station_information`, `imprint`, and `privacy` keys to all 12
     language files (`ca`, `da`, `de`, `en`, `es`, `fi`, `fr`, `it`, `nl`,
     `pl`, `se`, `sk`).

7. **Installer Manifest (`install.py`)**
   * Add `skins/neowx-material/legal/impressum.md`,
     `skins/neowx-material/legal/privacy.md`, and `bin/user/legal.py` to
     `files` in `install.py` while preserving native CRLF line endings.

---

## Files to Create / Modify

* `skins/neowx-material/legal/impressum.md` (Create): Default Impressum
  Markdown template with optional placeholders.
* `skins/neowx-material/legal/privacy.md` (Create): Default Privacy /
  Datenschutz Markdown template adapted for WeeWX.
* `bin/user/legal.py` (Create): WeeWX SearchList extension for template
  loading, substitution, and safe Markdown-to-HTML rendering.
* `skins/neowx-material/skin.conf` (Modify): Add `[[Legal]]` config section and
  register `user.legal.Legal`.
* `skins/neowx-material/inc/footer.inc` (Modify): Move Hardware/Altitude to
  Station Information, add Impressum/Privacy buttons & Bootstrap modals.
* `skins/neowx-material/scss/_neowx-material.scss` (Modify): Style legal modals
  (light & dark mode).
* `skins/neowx-material/css/style.css` & `style.min.css` (Rebuild): Compiled
  via `yarn run build`.
* `skins/neowx-material/lang/*.conf` (Modify, 12 files): Add
  `station_information`, `imprint`, `privacy` translations.
* `install.py` (Modify): Register new legal templates and `bin/user/legal.py`.

---

## Verification Plan

### Functional Verification

1. **Unit tests for `bin/user/legal.py`**:
   * Run a Python verification script testing:
     * Default template loading and `*.custom.md` override precedence.
     * Placeholder substitution with all fields set, partial fields set, and
       all optional fields empty (no dangling commas or empty sections).
     * Markdown rendering (`#`/`##`/`###`, bold, italic, inline code, bullet
       lists, links, paragraphs).
     * Disabling `enable = no`, `show_impressum = no`, or `show_privacy = no`.
2. **Build & Syntax Verification**:
   * Run `cd skins/neowx-material && yarn run build` and verify clean SCSS
     compilation.
   * Run `python3 -m py_compile bin/user/legal.py install.py`.
   * Run `markdownlint-cli2` on updated Markdown files.
   * Verify line endings (CRLF preserved on `install.py`).

### Security Verification

* **XSS Prevention**:
  * Verify `bin/user/legal.py` escapes all HTML metacharacters via
    `html.escape(..., quote=True)` before applying the allow-listed Markdown
    transformations (test payloads like `<script>alert(1)</script>`,
    `" onmouseover="alert(1)`, and `[click](javascript:alert(1))` in both
    `skin.conf` values and `.md` templates).
  * Confirm zero use of `innerHTML`, `outerHTML`, `document.write`, or
    `insertAdjacentHTML` in JavaScript; modals use Bootstrap declarative
    attributes and server-side escaped HTML only.
  * Confirm all template HTML attributes are properly quoted.
* **Path Traversal Prevention**:
  * Verify `bin/user/legal.py` resolves configured template paths with
    `os.path.realpath()` and enforces that they stay strictly inside
    `skin_dir + os.sep` (test `../../etc/passwd` and absolute paths outside the
    skin directory).
* **PII / Default Config Safety**:
  * Verify no personal name, street address, or email from
    `/Users/seehausen/work/legal/` is hardcoded in the committed default
    templates or `skin.conf`.
