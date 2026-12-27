#
# Copyright (c) 2026 Legal Extension for NeoWX Material
#
# Distributed under the terms of the GNU GENERAL PUBLIC LICENSE
#

"""Provides customizable Impressum and Privacy Policy (Datenschutz) content
for WeeWX skins by rendering overridable Markdown templates with optional
operator/contact details configured in skin.conf.

To use, add `user.legal.Legal` to `search_list_extensions` under
`[CheetahGenerator]` in `skin.conf`, and configure `[Extras] -> [[Legal]]`:

[Extras]
    [[Legal]]
        enable = yes
        show_impressum = yes
        show_privacy = yes
        name =
        street =
        city =
        country =
        email =
        phone =
        impressum_template = legal/impressum.md
        privacy_template = legal/privacy.md

To customize without being overwritten by skin updates, place
`legal/impressum.custom.md` and/or `legal/privacy.custom.md` inside the skin
directory; they automatically take precedence over the shipped defaults.
"""

import html
import logging
import os
import re

try:
    from weewx.cheetahgenerator import SearchList
except ImportError:
    SearchList = object

VERSION = "1.0.0"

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

_ALLOWED_LINK_SCHEMES = ("http://", "https://", "mailto:")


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


def _build_context(cfg):
    """Build placeholder dictionary from [Extras] -> [[Legal]] config."""
    name = str(cfg.get("name", "") or "").strip()
    street = str(cfg.get("street", "") or "").strip()
    city = str(cfg.get("city", "") or "").strip()
    country = str(cfg.get("country", "") or "").strip()
    email = str(cfg.get("email", "") or "").strip()
    phone = str(cfg.get("phone", "") or "").strip()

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
        contact_lines.append("E-Mail: %s" % email)
    if phone:
        contact_lines.append("Telefon: %s" % phone)
    contact_block = ""
    if contact_lines:
        contact_block = "**Kontakt**  \n" + "  \n".join(contact_lines)

    inline_parts = [p for p in (name, street, city, country) if p]
    if email:
        inline_parts.append("E-Mail: %s" % email)
    if phone:
        inline_parts.append("Tel.: %s" % phone)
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
            # Strip a single leading/trailing newline introduced by block tags
            if body.startswith("\n"):
                body = body[1:]
            if body.endswith("\n"):
                body = body[:-1]
            return body
        return ""

    # Run iteratively in case of sequential or simple nested conditionals
    prev = None
    result = text.replace("\r\n", "\n").replace("\r", "\n")
    while prev != result:
        prev = result
        result = _IF_BLOCK_RE.sub(_replace_if, result)

    def _replace_var(match):
        key = match.group(1)
        return ctx.get(key, "")

    result = _PLACEHOLDER_RE.sub(_replace_var, result)
    # Collapse runs of 3+ blank lines produced by omitted optional sections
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
        tuple[str, str]: (title, rendered_html)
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

        # Continuation line of a bullet list item (indented under `- `)
        if in_list and (raw_line.startswith("  ") or raw_line.startswith("\t")) and out and out[-1].endswith("</li>"):
            out[-1] = out[-1][:-5] + " " + _render_inline(html.escape(stripped, quote=True)) + "</li>"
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


def _custom_override_path(rel_path):
    """Return the *.custom.<ext> sibling path for a relative template path."""
    base, ext = os.path.splitext(rel_path)
    if base.endswith(".custom"):
        return None
    return "%s.custom%s" % (base, ext)


class Legal(SearchList):
    """SearchList extension exposing rendered legal templates as `$legal`."""

    def __init__(self, generator):
        self.generator = generator
        self.skin_dict = getattr(generator, "skin_dict", {}) or {}
        self.config = self.skin_dict.get("Extras", {}).get("Legal", {}) or {}
        self.skin_dir = _resolve_skin_dir(generator)

        log.info("Legal extension version %s", VERSION)
        self._legal_data = self._build_legal_data()

    def _load_and_render(self, rel_path, ctx):
        # Check upgrade-safe *.custom.md override first
        custom_rel = _custom_override_path(rel_path)
        chosen_path = None
        if custom_rel:
            custom_abs = _safe_resolve_template(self.skin_dir, custom_rel)
            if custom_abs and os.path.isfile(custom_abs):
                chosen_path = custom_abs
                log.debug("Legal: Using custom override template %s", custom_abs)

        if not chosen_path:
            default_abs = _safe_resolve_template(self.skin_dir, rel_path)
            if default_abs and os.path.isfile(default_abs):
                chosen_path = default_abs
                log.debug("Legal: Using template %s", default_abs)

        if not chosen_path:
            log.warning("Legal: Template not found: %s", rel_path)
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

        ctx = _build_context(self.config)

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
