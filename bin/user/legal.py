#
# Copyright (c) 2026 Legal Extension for NeoWX Material
#
# SPDX-License-Identifier: GPL-3.0-or-later
# Distributed under the terms of the GNU General Public License v3.0 or later
#

"""Provides customizable, multi-language Impressum and Privacy Policy
(Datenschutz) content for WeeWX skins by rendering overridable Markdown
templates with optional operator/contact details configured in skin.conf.

To use, add `user.legal.Legal` to `search_list_extensions` under
`[CheetahGenerator]` in `skin.conf`, and configure `[Extras] -> [[Legal]]`:

[Extras]
    [[Legal]]
        enable = yes
        show_impressum = yes
        show_privacy = yes
        language =
        name =
        street =
        city =
        country =
        email =
        phone =
        impressum_template = legal/impressum.md
        privacy_template = legal/privacy.md

Templates are selected automatically based on the WeeWX installation language
(`legal/impressum_<lang>.md` and `legal/privacy_<lang>.md`, falling back to
English). To customize without being overwritten by skin updates, place
`legal/impressum_<lang>.custom.md` (or `legal/impressum.custom.md`) and/or
`legal/privacy_<lang>.custom.md` (or `legal/privacy.custom.md`) inside the
skin directory.
"""

import html
import logging
import os
import re

try:
    from weewx.cheetahgenerator import SearchList
except ImportError:
    SearchList = object

VERSION = "1.1.0"

log = logging.getLogger(__name__)

_IF_BLOCK_RE = re.compile(
    r"\{\{#if\s+([a-zA-Z0-9_]+)\s*\}\}(.*?)\{\{/if\}\}",
    re.DOTALL,
)
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
_LANG_CODE_RE = re.compile(r"^[a-z]{2,3}$")

_ALLOWED_LINK_SCHEMES = ("http://", "https://", "mailto:")

_LANG_ALIASES = {
    "sv": "se",
}

_CONTACT_LABELS = {
    "ca": ("Contacte", "Correu electrònic", "Telèfon", "Tel."),
    "da": ("Kontakt", "E-mail", "Telefon", "Tlf."),
    "de": ("Kontakt", "E-Mail", "Telefon", "Tel."),
    "en": ("Contact", "Email", "Phone", "Tel."),
    "es": ("Contacto", "Correo electrónico", "Teléfono", "Tel."),
    "fi": ("Yhteystiedot", "Sähköposti", "Puhelin", "Puh."),
    "fr": ("Contact", "E-mail", "Téléphone", "Tél."),
    "it": ("Contatti", "E-mail", "Telefono", "Tel."),
    "nl": ("Contact", "E-mail", "Telefoon", "Tel."),
    "pl": ("Kontakt", "E-mail", "Telefon", "Tel."),
    "se": ("Kontakt", "E-post", "Telefon", "Tel."),
    "sk": ("Kontakt", "E-mail", "Telefón", "Tel."),
}


def _to_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("yes", "true", "1", "on"):
        return True
    if s in ("no", "false", "0", "off"):
        return False
    return default


def _normalize_lang(raw_lang):
    """Normalize a WeeWX/locale language string to a safe 2-3 letter code."""
    if not raw_lang:
        return ""
    s = str(raw_lang).strip().lower()
    if not s:
        return ""
    # Strip encoding (e.g. de_DE.UTF-8) and region (e.g. de_DE, en-US)
    s = s.split(".", 1)[0]
    s = re.split(r"[-_]", s, maxsplit=1)[0]
    s = _LANG_ALIASES.get(s, s)
    if not _LANG_CODE_RE.match(s):
        return ""
    return s


def _resolve_language(generator, legal_cfg):
    """Resolve active language from [[Legal]], skin_dict, or StdReport defaults."""
    explicit = _normalize_lang(legal_cfg.get("language", ""))
    if explicit:
        return explicit

    skin_dict = getattr(generator, "skin_dict", {}) or {}
    skin_lang = _normalize_lang(skin_dict.get("lang", ""))
    if skin_lang:
        return skin_lang

    config_dict = getattr(generator, "config_dict", {}) or {}
    std_report = config_dict.get("StdReport", {}) or {}
    defaults_lang = _normalize_lang(
        (std_report.get("Defaults", {}) or {}).get("lang", "")
    )
    if defaults_lang:
        return defaults_lang

    return "en"


def _build_context(cfg, lang="en"):
    """Build placeholder dictionary from [Extras] -> [[Legal]] config."""
    name = str(cfg.get("name", "") or "").strip()
    street = str(cfg.get("street", "") or "").strip()
    city = str(cfg.get("city", "") or "").strip()
    country = str(cfg.get("country", "") or "").strip()
    email = str(cfg.get("email", "") or "").strip()
    phone = str(cfg.get("phone", "") or "").strip()

    contact_heading, email_label, phone_label, tel_short = _CONTACT_LABELS.get(
        lang, _CONTACT_LABELS["en"]
    )

    addr_lines = []
    if name:
        addr_lines.append("**%s**" % name)
    if street:
        addr_lines.append(street)
    if city:
        addr_lines.append(city)
    if country:
        addr_lines.append(country)
    address_block = "  \n".join(addr_lines)

    contact_lines = []
    if email:
        contact_lines.append("%s: %s" % (email_label, email))
    if phone:
        contact_lines.append("%s: %s" % (phone_label, phone))
    contact_block = ""
    if contact_lines:
        contact_block = "**%s**  \n" % contact_heading + "  \n".join(contact_lines)

    inline_parts = [p for p in (name, street, city, country) if p]
    if email:
        inline_parts.append("%s: %s" % (email_label, email))
    if phone:
        inline_parts.append("%s: %s" % (tel_short, phone))
    address_inline = ", ".join(inline_parts)

    return {
        "name": name,
        "street": street,
        "city": city,
        "country": country,
        "email": email,
        "phone": phone,
        "address_block": address_block,
        "contact_block": contact_block,
        "address_inline": address_inline,
    }


def _apply_placeholders(text, ctx):
    """Evaluate {{#if key}}...{{/if}} blocks and substitute {{key}} tokens."""

    def _replace_if(match):
        key = match.group(1)
        body = match.group(2)
        if ctx.get(key):
            if body.startswith("\n"):
                body = body[1:]
            if body.endswith("\n"):
                body = body[:-1]
            return body
        return ""

    prev = None
    result = text.replace("\r\n", "\n").replace("\r", "\n")
    while prev != result:
        prev = result
        result = _IF_BLOCK_RE.sub(_replace_if, result)

    def _replace_var(match):
        key = match.group(1)
        return ctx.get(key, "")

    result = _PLACEHOLDER_RE.sub(_replace_var, result)
    result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result


def _render_inline(escaped_text):
    """Render safe inline Markdown on already HTML-escaped text."""
    code_tokens = []

    def _save_code(match):
        idx = len(code_tokens)
        code_tokens.append("<code>%s</code>" % match.group(1))
        return "\x00CODE%d\x00" % idx

    text = _INLINE_CODE_RE.sub(_save_code, escaped_text)

    def _render_link(match):
        label = match.group(1)
        raw_url = html.unescape(match.group(2)).strip()
        lower_url = raw_url.lower()
        if not any(lower_url.startswith(scheme) for scheme in _ALLOWED_LINK_SCHEMES):
            return label
        safe_url = html.escape(raw_url, quote=True)
        if lower_url.startswith("mailto:"):
            return '<a href="%s">%s</a>' % (safe_url, label)
        return '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
            safe_url,
            label,
        )

    text = _LINK_RE.sub(_render_link, text)
    text = _BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = _ITALIC_RE.sub(r"<em>\1</em>", text)

    for idx, token in enumerate(code_tokens):
        text = text.replace("\x00CODE%d\x00" % idx, token)

    return text


def render_markdown(md_text):
    """Convert a safe subset of Markdown to HTML and extract the first H1 title.

    All text is HTML-escaped via html.escape(..., quote=True) before any
    allow-listed Markdown formatting is applied, preventing HTML/XSS injection.

    Returns:
        tuple[str, str]: (escaped_title, rendered_html)
    """
    title = ""
    out = []
    lines = md_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    in_list = False
    para_lines = []

    def _flush_para():
        if not para_lines:
            return
        parts = []
        for idx, (raw_l, hard_break) in enumerate(para_lines):
            rendered = _render_inline(html.escape(raw_l, quote=True))
            parts.append(rendered)
            if idx < len(para_lines) - 1:
                parts.append("<br>" if hard_break else " ")
        out.append("<p>%s</p>" % "".join(parts))
        para_lines.clear()

    def _close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw_line in lines:
        stripped = raw_line.strip()

        if not stripped:
            _flush_para()
            _close_list()
            continue

        if stripped.startswith("# "):
            _flush_para()
            _close_list()
            heading_text = stripped[2:].strip()
            if not title:
                title = heading_text
            else:
                out.append(
                    "<h4>%s</h4>" % _render_inline(html.escape(heading_text, quote=True))
                )
            continue

        if stripped.startswith("## "):
            _flush_para()
            _close_list()
            heading_text = stripped[3:].strip()
            out.append(
                "<h5>%s</h5>" % _render_inline(html.escape(heading_text, quote=True))
            )
            continue

        if stripped.startswith("### "):
            _flush_para()
            _close_list()
            heading_text = stripped[4:].strip()
            out.append(
                "<h6>%s</h6>" % _render_inline(html.escape(heading_text, quote=True))
            )
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            _flush_para()
            if not in_list:
                out.append("<ul>")
                in_list = True
            item_text = stripped[2:].strip()
            out.append(
                "<li>%s</li>" % _render_inline(html.escape(item_text, quote=True))
            )
            continue

        if (
            in_list
            and (raw_line.startswith("  ") or raw_line.startswith("\t"))
            and out
            and out[-1].endswith("</li>")
        ):
            out[-1] = (
                out[-1][:-5]
                + " "
                + _render_inline(html.escape(stripped, quote=True))
                + "</li>"
            )
            continue

        _close_list()
        hard_break = raw_line.endswith("  ") or raw_line.endswith("\\")
        clean_line = stripped[:-1].rstrip() if raw_line.endswith("\\") else stripped
        para_lines.append((clean_line, hard_break))

    _flush_para()
    _close_list()

    return html.escape(title, quote=True), "\n".join(out)


def _resolve_skin_dir(generator):
    """Resolve the active skin directory path from the WeeWX generator."""
    config_dict = getattr(generator, "config_dict", {}) or {}
    skin_dict = getattr(generator, "skin_dict", {}) or {}

    weewx_root = config_dict.get("WEEWX_ROOT", "")
    skin_root = config_dict.get("StdReport", {}).get(
        "SKIN_ROOT", skin_dict.get("SKIN_ROOT", "skins")
    )
    skin_name = skin_dict.get("skin", "")

    if weewx_root and skin_name:
        return os.path.realpath(os.path.join(weewx_root, skin_root, skin_name))
    if skin_root and skin_name:
        return os.path.realpath(os.path.join(skin_root, skin_name))
    return ""


def _safe_resolve_template(skin_dir, rel_path):
    """Resolve a template path strictly inside skin_dir to prevent traversal."""
    if not skin_dir or not rel_path:
        return None
    rel_path = str(rel_path).strip()
    if not rel_path or os.path.isabs(rel_path):
        log.warning("Legal: Refusing absolute or empty template path: %r", rel_path)
        return None

    skin_root_real = os.path.realpath(skin_dir)
    candidate = os.path.realpath(os.path.join(skin_root_real, rel_path))
    if not candidate.startswith(skin_root_real + os.sep):
        log.warning(
            "Legal: Refusing template path outside skin directory: %r", rel_path
        )
        return None
    return candidate


def _candidate_templates(rel_path, lang):
    """Return ordered candidate relative template paths for the active language."""
    rel_path = str(rel_path or "").strip()
    if not rel_path:
        return []

    base, ext = os.path.splitext(rel_path)
    candidates = []

    def _add(p):
        if p and p not in candidates:
            candidates.append(p)

    # Support explicit {lang} placeholder if configured
    if "{lang}" in rel_path:
        if lang:
            lang_path = rel_path.replace("{lang}", lang)
            lb, le = os.path.splitext(lang_path)
            if not lb.endswith(".custom"):
                _add("%s.custom%s" % (lb, le))
            _add(lang_path)
        en_path = rel_path.replace("{lang}", "en")
        eb, ee = os.path.splitext(en_path)
        if not eb.endswith(".custom"):
            _add("%s.custom%s" % (eb, ee))
        _add(en_path)
        return candidates

    is_custom = base.endswith(".custom")
    if is_custom:
        _add(rel_path)
        return candidates

    # 1. Per-language custom override (e.g. legal/impressum_de.custom.md)
    if lang:
        _add("%s_%s.custom%s" % (base, lang, ext))
    # 2. Generic custom override (e.g. legal/impressum.custom.md)
    _add("%s.custom%s" % (base, ext))
    # 3. Shipped per-language template (e.g. legal/impressum_de.md)
    if lang:
        _add("%s_%s%s" % (base, lang, ext))
    # 4. English fallback (e.g. legal/impressum_en.md)
    if lang != "en":
        _add("%s_en%s" % (base, ext))
    # 5. Exact configured path (e.g. user pointed to a single custom file)
    _add(rel_path)

    return candidates


class Legal(SearchList):
    """SearchList extension exposing rendered legal templates as `$legal`."""

    def __init__(self, generator):
        self.generator = generator
        self.skin_dict = getattr(generator, "skin_dict", {}) or {}
        self.config = self.skin_dict.get("Extras", {}).get("Legal", {}) or {}
        self.skin_dir = _resolve_skin_dir(generator)
        self.lang = _resolve_language(generator, self.config)

        log.info("Legal extension version %s (lang=%s)", VERSION, self.lang)
        self._legal_data = self._build_legal_data()

    def _load_and_render(self, rel_path, ctx):
        chosen_path = None
        for candidate_rel in _candidate_templates(rel_path, self.lang):
            candidate_abs = _safe_resolve_template(self.skin_dir, candidate_rel)
            if candidate_abs and os.path.isfile(candidate_abs):
                chosen_path = candidate_abs
                log.debug("Legal: Using template %s", candidate_abs)
                break

        if not chosen_path:
            log.warning("Legal: Template not found for %s (lang=%s)", rel_path, self.lang)
            return "", ""

        try:
            with open(chosen_path, "r", encoding="utf-8") as fh:
                raw_md = fh.read()
        except OSError as exc:
            log.warning("Legal: Failed to read template %s: %s", chosen_path, exc)
            return "", ""

        expanded_md = _apply_placeholders(raw_md, ctx)
        return render_markdown(expanded_md)

    def _build_legal_data(self):
        enabled = _to_bool(self.config.get("enable", "yes"), default=True)
        want_impressum = enabled and _to_bool(
            self.config.get("show_impressum", "yes"), default=True
        )
        want_privacy = enabled and _to_bool(
            self.config.get("show_privacy", "yes"), default=True
        )

        ctx = _build_context(self.config, lang=self.lang)

        impressum_title = ""
        impressum_html = ""
        if want_impressum:
            tpl = self.config.get("impressum_template", "legal/impressum.md")
            impressum_title, impressum_html = self._load_and_render(tpl, ctx)

        privacy_title = ""
        privacy_html = ""
        if want_privacy:
            tpl = self.config.get("privacy_template", "legal/privacy.md")
            privacy_title, privacy_html = self._load_and_render(tpl, ctx)

        return {
            "enabled": enabled,
            "language": self.lang,
            "show_impressum": bool(want_impressum and impressum_html),
            "show_privacy": bool(want_privacy and privacy_html),
            "impressum_title": impressum_title,
            "impressum_html": impressum_html,
            "privacy_title": privacy_title,
            "privacy_html": privacy_html,
        }

    def get_extension_list(self, timespan, db_lookup):
        return [{"legal": self._legal_data}]

    def finalize(self):
        pass
