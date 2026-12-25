"""Fail-closed sanitizer for static Graphviz SVGs, not arbitrary SVG documents."""

import re
from xml.etree import ElementTree as ET

from backend.app.repositories.process_reports import InvalidReport

SVG_NS = "http://www.w3.org/2000/svg"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

# Graphviz emits this external DTD declaration. Remove it without resolving any DTD.
GRAPHVIZ_DTD = re.compile(
    r'<!DOCTYPE\s+svg\s+PUBLIC\s+"-//W3C//DTD SVG 1\.1//EN"\s+'
    r'"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>'
)
XML_DECLARATION = re.compile(r"^\s*<\?xml\s+[^?]*\?>")
ALLOWED_TAGS = frozenset({
    "svg", "g", "title", "desc", "text", "tspan", "path", "polygon",
    "polyline", "ellipse", "circle", "rect", "line",
})
ALLOWED_ATTRS = frozenset({
    "id", "class", "width", "height", "viewBox", "preserveAspectRatio",
    "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
    "d", "points", "transform", "fill", "fill-opacity", "fill-rule", "stroke",
    "stroke-width", "stroke-opacity", "stroke-dasharray", "stroke-dashoffset",
    "stroke-linejoin", "stroke-linecap", "opacity", "font-family", "font-size",
    "font-weight", "font-style", "text-anchor", "dominant-baseline", "dx", "dy",
    XML_SPACE,
})
PAINT = re.compile(r"(?:#[0-9a-fA-F]{3,8}|[a-zA-Z]+)\Z")


def sanitize_svg(raw: bytes) -> bytes:
    """Preserve supported static graphics; reject active or unsupported markup."""
    try:
        source = raw.decode("utf-8-sig")
        source = XML_DECLARATION.sub("", source, count=1)
        source = GRAPHVIZ_DTD.sub("", source, count=1)
        # Reject all other DTDs, entities and processing instructions before parsing.
        if any(part in source for part in ("<!DOCTYPE", "<!ENTITY", "<?")):
            raise InvalidReport("Unsafe SVG declaration")
        root = ET.fromstring(source)
        if root.tag != f"{{{SVG_NS}}}svg":
            raise InvalidReport("Unexpected SVG root")
        for element in root.iter():
            if (
                not element.tag.startswith(f"{{{SVG_NS}}}")
                or element.tag.rsplit("}", 1)[-1] not in ALLOWED_TAGS
            ):
                raise InvalidReport("Unsafe SVG element")
            for key, value in element.attrib.items():
                if key not in ALLOWED_ATTRS:
                    raise InvalidReport("Unsafe SVG attribute")
                if key in {"fill", "stroke"} and not PAINT.fullmatch(value):
                    raise InvalidReport("Unsupported SVG paint")
                # No CSS URL values, links, event handlers, foreign objects or scripts.
                normalized = re.sub(r"\s+", "", value).lower()
                if any(part in normalized for part in ("url(", "javascript:", "data:")):
                    raise InvalidReport("Unsafe SVG attribute value")
        # Re-serialize only the parsed tree: no original DTD, comments or PIs survive.
        ET.register_namespace("", SVG_NS)
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)
    except (UnicodeError, ET.ParseError, RecursionError) as exc:
        raise InvalidReport("Invalid SVG report") from exc
