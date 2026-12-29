"""Collect exact license metadata and texts from installed runtime packages."""

from __future__ import annotations

import importlib.metadata as md
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
EXCLUDE_PACKAGES = frozenset({"winrobo", "pytest", "iniconfig", "pluggy", "pygments"})

LICENSE_FILE_PREFIXES = ("license", "copying", "notice", "copyright")


def _detect_license_name(meta: md.PackageMetadata) -> str:
    expr = (meta.get("License-Expression") or "").strip()
    if expr:
        return expr
    lic = (meta.get("License") or "").strip()
    if lic and len(lic) <= 120 and "\n" not in lic:
        return lic
    classifiers = [c for c in meta.get_all("Classifier", []) if c.startswith("License ::")]
    if classifiers:
        return "; ".join(c.split(" :: ")[-1] for c in classifiers)
    if lic:
        return lic.splitlines()[0][:100]
    return "See package license text"


def _find_license_texts(dist: md.Distribution) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    seen: set[str] = set()
    files = dist.files or []
    for f in files:
        name_l = Path(str(f)).name.lower()
        parts_l = [p.lower() for p in Path(str(f)).parts]
        in_dist_info = any(p.endswith(".dist-info") for p in parts_l)
        if not in_dist_info:
            continue
        if any(name_l.startswith(pref) for pref in LICENSE_FILE_PREFIXES):
            try:
                resolved = Path(str(dist.locate_file(f)))
                if resolved.is_file() and str(resolved) not in seen:
                    seen.add(str(resolved))
                    content = resolved.read_text(encoding="utf-8", errors="replace").strip()
                    if content:
                        texts.append((resolved.name, content))
            except Exception:
                continue
    return texts


def generate_third_party_licenses() -> str:
    dists = sorted(
        (d for d in md.distributions() if (d.metadata.get("Name") or "").lower() not in EXCLUDE_PACKAGES),
        key=lambda d: (d.metadata.get("Name") or "").lower(),
    )

    lines: list[str] = [
        "WinRobo - Third-Party Open Source Software Licenses",
        "===================================================",
        "",
        "WinRobo incorporates and dynamically links against the following open-source",
        "software packages. In particular, PySide6 / Qt6 and pynput are licensed under",
        "the GNU Lesser General Public License v3 (LGPLv3); in standalone distributions,",
        "Qt shared libraries are distributed as dynamically linked DLLs.",
        "",
        "Summary Table",
        "-------------",
    ]

    for dist in dists:
        meta = dist.metadata
        name = meta.get("Name") or dist.name
        ver = dist.version
        lic = _detect_license_name(meta)
        lines.append(f"- {name} ({ver}): {lic}")

    lines.extend(["", "Detailed License Notices", "========================", ""])

    for dist in dists:
        meta = dist.metadata
        name = meta.get("Name") or dist.name
        ver = dist.version
        lic = _detect_license_name(meta)
        home = meta.get("Home-page") or ""
        if not home:
            for pu in meta.get_all("Project-URL", []):
                if "," in pu:
                    home = pu.split(",", 1)[1].strip()
                    break

        lines.append("-" * 72)
        lines.append(f"Package: {name} {ver}")
        lines.append(f"License: {lic}")
        if home:
            lines.append(f"URL:     {home}")
        lines.append("")

        texts = _find_license_texts(dist)
        if texts:
            for fname, content in texts:
                lines.append(f"[{fname}]")
                lines.append(content)
                lines.append("")
        else:
            raw_lic = (meta.get("License") or "").strip()
            if raw_lic:
                lines.append(raw_lic)
                lines.append("")
            else:
                lines.append("(Full license text distributed in upstream package metadata.)")
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    text = generate_third_party_licenses()
    out_root = ROOT_DIR / "THIRD_PARTY_LICENSES.txt"
    out_asset = ROOT_DIR / "src" / "winrobo" / "assets" / "THIRD_PARTY_LICENSES.txt"
    out_root.write_text(text, encoding="utf-8")
    out_asset.parent.mkdir(parents=True, exist_ok=True)
    out_asset.write_text(text, encoding="utf-8")
    print(f"Generated {out_root} ({len(text)} chars) and {out_asset}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
