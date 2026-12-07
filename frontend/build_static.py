"""Bundle React frontend (esbuild + local Tailwind utility CSS) into backend/static/."""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
STATIC_DIR = PROJECT_ROOT / "backend" / "static"
ASSETS_DIR = STATIC_DIR / "assets"
ESBUILD = ROOT / "node_modules" / "@esbuild" / "win32-x64" / "esbuild.exe"

COLORS = {
    "transparent": "transparent",
    "white": "#ffffff",
    "black": "#000000",
    "softwhite": "#F7F9FB",
    "charcoal": "#1E293B",
    "mint-50": "#ECFDF5",
    "mint-100": "#D1FAE5",
    "mint-200": "#A7F3D0",
    "mint-500": "#10B981",
    "mint-600": "#059669",
    "mint-700": "#047857",
    "lavender-50": "#F5F3FF",
    "lavender-100": "#EDE9FE",
    "lavender-500": "#8B5CF6",
    "lavender-600": "#7C3AED",
    "slate-50": "#F8FAFC",
    "slate-100": "#F1F5F9",
    "slate-200": "#E2E8F0",
    "slate-300": "#CBD5E1",
    "slate-400": "#94A3B8",
    "slate-500": "#64748B",
    "slate-600": "#475569",
    "slate-700": "#334155",
    "slate-900": "#0F172A",
    "rose-50": "#FFF1F2",
    "rose-100": "#FFE4E6",
    "rose-200": "#FECDD3",
    "rose-500": "#F43F5E",
    "rose-600": "#E11D48",
    "rose-700": "#BE123C",
    "rose-800": "#9F1239",
    "amber-50": "#FFFBEB",
    "amber-100": "#FEF3C7",
    "amber-200": "#FDE68A",
    "amber-500": "#F59E0B",
    "amber-700": "#B45309",
    "amber-800": "#92400E",
    "amber-900": "#78350F",
}

SPACING = {
    "0": "0px",
    "0.5": "0.125rem",
    "1": "0.25rem",
    "1.5": "0.375rem",
    "2": "0.5rem",
    "2.5": "0.625rem",
    "3": "0.75rem",
    "3.5": "0.875rem",
    "4": "1rem",
    "5": "1.25rem",
    "6": "1.5rem",
    "7": "1.75rem",
    "8": "2rem",
    "9": "2.25rem",
    "10": "2.5rem",
    "11": "2.75rem",
    "12": "3rem",
    "14": "3.5rem",
    "16": "4rem",
    "20": "5rem",
    "24": "6rem",
    "28": "7rem",
    "32": "8rem",
    "44": "11rem",
    "56": "14rem",
    "64": "16rem",
    "full": "100%",
    "1/2": "50%",
    "screen": "100vh",
}

TEXT_SIZES = {
    "xs": ("0.75rem", "1rem"),
    "sm": ("0.875rem", "1.25rem"),
    "base": ("1rem", "1.5rem"),
    "lg": ("1.125rem", "1.75rem"),
    "xl": ("1.25rem", "1.75rem"),
    "2xl": ("1.5rem", "2rem"),
    "3xl": ("1.875rem", "2.25rem"),
}

RADII = {
    "rounded": "0.25rem",
    "rounded-sm": "0.125rem",
    "rounded-md": "0.375rem",
    "rounded-lg": "0.5rem",
    "rounded-xl": "0.75rem",
    "rounded-2xl": "1rem",
    "rounded-3xl": "1.5rem",
    "rounded-full": "9999px",
}

BREAKPOINTS = {
    "sm": "640px",
    "md": "768px",
    "lg": "1024px",
    "xl": "1280px",
}


def _hex_to_rgb(hex_val: str) -> str:
    h = hex_val.lstrip("#")
    return f"{int(h[0:2], 16)} {int(h[2:4], 16)} {int(h[4:6], 16)}"


def _resolve_color(token: str) -> str | None:
    alpha = None
    base = token
    if "/" in token:
        base, alpha_s = token.split("/", 1)
        alpha = int(alpha_s) / 100.0
    if base.startswith("[") and base.endswith("]"):
        val = base[1:-1]
    else:
        val = COLORS.get(base)
    if not val:
        return None
    if alpha is not None and val.startswith("#"):
        r, g, b = _hex_to_rgb(val).split()
        return f"rgba({r}, {g}, {b}, {alpha:.2f})"
    return val


def _escape_cls(cls: str) -> str:
    return re.sub(r"([^a-zA-Z0-9_-])", r"\\\1", cls)


def _rule_for_utility(util: str) -> tuple[str, str]:
    """Return (selector_suffix, css_declarations) for a bare Tailwind utility."""
    if util == "flex":
        return "", "display: flex;"
    if util == "inline-flex":
        return "", "display: inline-flex;"
    if util == "grid":
        return "", "display: grid;"
    if util == "block":
        return "", "display: block;"
    if util == "inline-block":
        return "", "display: inline-block;"
    if util == "hidden":
        return "", "display: none;"
    if util == "flex-col":
        return "", "flex-direction: column;"
    if util == "flex-row":
        return "", "flex-direction: row;"
    if util == "flex-wrap":
        return "", "flex-wrap: wrap;"
    if util == "flex-1":
        return "", "flex: 1 1 0%;"
    if util == "shrink-0":
        return "", "flex-shrink: 0;"
    if util == "items-center":
        return "", "align-items: center;"
    if util == "items-start":
        return "", "align-items: flex-start;"
    if util == "items-end":
        return "", "align-items: flex-end;"
    if util == "justify-center":
        return "", "justify-content: center;"
    if util == "justify-between":
        return "", "justify-content: space-between;"
    if util == "justify-around":
        return "", "justify-content: space-around;"
    if util == "justify-end":
        return "", "justify-content: flex-end;"
    if util == "justify-start":
        return "", "justify-content: flex-start;"
    if util == "self-start":
        return "", "align-self: flex-start;"
    if util == "self-center":
        return "", "align-self: center;"

    if util.startswith("grid-cols-"):
        n = util.split("-")[-1]
        return "", f"grid-template-columns: repeat({n}, minmax(0, 1fr));"
    if util.startswith("col-span-"):
        n = util.split("-")[-1]
        return "", f"grid-column: span {n} / span {n};"

    if util.startswith("gap-x-"):
        v = SPACING.get(util[6:])
        if v:
            return "", f"column-gap: {v};"
    if util.startswith("gap-y-"):
        v = SPACING.get(util[6:])
        if v:
            return "", f"row-gap: {v};"
    if util.startswith("gap-"):
        v = SPACING.get(util[4:])
        if v:
            return "", f"gap: {v};"

    if util.startswith("space-y-"):
        v = SPACING.get(util[8:])
        if v:
            return " > :not([hidden]) ~ :not([hidden])", f"margin-top: {v};"
    if util == "divide-y":
        return " > :not([hidden]) ~ :not([hidden])", "border-top-width: 1px; border-bottom-width: 0px;"
    if util.startswith("divide-"):
        c = _resolve_color(util[7:])
        if c:
            return " > :not([hidden]) ~ :not([hidden])", f"border-color: {c};"

    for prefix, prop in [
        ("p-", ("padding",)),
        ("px-", ("padding-left", "padding-right")),
        ("py-", ("padding-top", "padding-bottom")),
        ("pt-", ("padding-top",)),
        ("pr-", ("padding-right",)),
        ("pb-", ("padding-bottom",)),
        ("pl-", ("padding-left",)),
        ("m-", ("margin",)),
        ("mx-", ("margin-left", "margin-right")),
        ("my-", ("margin-top", "margin-bottom")),
        ("mt-", ("margin-top",)),
        ("mr-", ("margin-right",)),
        ("mb-", ("margin-bottom",)),
        ("ml-", ("margin-left",)),
    ]:
        if util.startswith(prefix):
            key = util[len(prefix):]
            val = "auto" if key == "auto" else SPACING.get(key)
            if val:
                return "", " ".join(f"{p}: {val};" for p in prop)

    if util.startswith("w-"):
        k = util[2:]
        if k.startswith("[") and k.endswith("]"):
            return "", f"width: {k[1:-1]};"
        if k in SPACING:
            return "", f"width: {SPACING[k]};"
    if util.startswith("h-"):
        k = util[2:]
        if k.startswith("[") and k.endswith("]"):
            return "", f"height: {k[1:-1]};"
        if k in SPACING:
            return "", f"height: {SPACING[k]};"
    if util == "min-h-screen":
        return "", "min-height: 100vh;"
    if util.startswith("min-w-["):
        return "", f"min-width: {util[7:-1]};"
    if util.startswith("max-w-"):
        mw = {"sm": "24rem", "md": "28rem", "lg": "32rem", "6xl": "72rem"}
        k = util[6:]
        if k.startswith("["):
            return "", f"max-width: {k[1:-1]};"
        if k in mw:
            return "", f"max-width: {mw[k]};"
    if util == "max-h-28":
        return "", "max-height: 7rem;"

    if util in ("fixed", "absolute", "relative", "sticky"):
        return "", f"position: {util};"
    if util == "inset-0":
        return "", "inset: 0px;"
    if util == "inset-x-0":
        return "", "left: 0px; right: 0px;"
    if util == "inset-y-0":
        return "", "top: 0px; bottom: 0px;"
    if util == "top-0":
        return "", "top: 0px;"
    if util == "top-1":
        return "", "top: 0.25rem;"
    if util == "top-1/2":
        return "", "top: 50%;"
    if util == "bottom-0":
        return "", "bottom: 0px;"
    if util == "right-1":
        return "", "right: 0.25rem;"
    if util == "right-2.5":
        return "", "right: 0.625rem;"
    if util == "left-3.5":
        return "", "left: 0.875rem;"
    if util == "-translate-y-1/2":
        return "", "transform: translateY(-50%);"
    if util.startswith("z-"):
        return "", f"z-index: {util[2:]};"

    if util == "overflow-hidden":
        return "", "overflow: hidden;"
    if util == "overflow-x-auto":
        return "", "overflow-x: auto;"
    if util == "overflow-y-auto":
        return "", "overflow-y: auto;"
    if util == "truncate":
        return "", "overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"
    if util == "whitespace-pre-wrap":
        return "", "white-space: pre-wrap;"
    if util == "resize-none":
        return "", "resize: none;"

    if util in RADII:
        return "", f"border-radius: {RADII[util]};"
    if util == "rounded-tl-sm":
        return "", "border-top-left-radius: 0.125rem;"
    if util == "rounded-tr-sm":
        return "", "border-top-right-radius: 0.125rem;"

    if util == "border":
        return "", "border-width: 1px; border-style: solid;"
    if util == "border-t":
        return "", "border-top-width: 1px; border-top-style: solid;"
    if util == "border-b":
        return "", "border-bottom-width: 1px; border-bottom-style: solid;"
    if util == "border-r":
        return "", "border-right-width: 1px; border-right-style: solid;"
    if util.startswith("border-"):
        c = _resolve_color(util[7:])
        if c:
            return "", f"border-color: {c};"

    if util == "bg-gradient-to-r":
        return "", "background-image: linear-gradient(to right, var(--tw-gradient-stops));"
    if util == "bg-gradient-to-br":
        return "", "background-image: linear-gradient(to bottom right, var(--tw-gradient-stops));"
    if util.startswith("from-"):
        c = _resolve_color(util[5:])
        if c:
            return "", f"--tw-gradient-from: {c}; --tw-gradient-to: rgb(255 255 255 / 0); --tw-gradient-stops: var(--tw-gradient-from), var(--tw-gradient-to);"
    if util.startswith("via-"):
        c = _resolve_color(util[4:])
        if c:
            return "", f"--tw-gradient-to: rgb(255 255 255 / 0); --tw-gradient-stops: var(--tw-gradient-from), {c}, var(--tw-gradient-to);"
    if util.startswith("to-"):
        c = _resolve_color(util[3:])
        if c:
            return "", f"--tw-gradient-to: {c};"
    if util.startswith("bg-"):
        c = _resolve_color(util[3:])
        if c:
            return "", f"background-color: {c};"

    if util.startswith("text-"):
        k = util[5:]
        if k in TEXT_SIZES:
            fs, lh = TEXT_SIZES[k]
            return "", f"font-size: {fs}; line-height: {lh};"
        if k.startswith("[") and k.endswith("px]"):
            return "", f"font-size: {k[1:-1]};"
        if k in ("left", "center", "right"):
            return "", f"text-align: {k};"
        c = _resolve_color(k)
        if c:
            return "", f"color: {c};"

    if util == "font-normal":
        return "", "font-weight: 400;"
    if util == "font-medium":
        return "", "font-weight: 500;"
    if util == "font-semibold":
        return "", "font-weight: 600;"
    if util == "font-bold":
        return "", "font-weight: 700;"
    if util == "uppercase":
        return "", "text-transform: uppercase;"
    if util == "antialiased":
        return "", "-webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;"
    if util == "leading-relaxed":
        return "", "line-height: 1.625;"
    if util == "tracking-tight":
        return "", "letter-spacing: -0.025em;"
    if util == "tracking-wide":
        return "", "letter-spacing: 0.025em;"
    if util == "tracking-wider":
        return "", "letter-spacing: 0.05em;"
    if util == "underline":
        return "", "text-decoration-line: underline;"

    if util == "shadow-xs":
        return "", "box-shadow: 0 1px 2px 0 rgba(15, 23, 42, 0.04);"
    if util == "shadow-sm":
        return "", "box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);"
    if util == "shadow-card":
        return "", "box-shadow: 0 2px 12px -2px rgba(15, 23, 42, 0.06), 0 1px 3px rgba(15, 23, 42, 0.04);"
    if util == "shadow-xl":
        return "", "box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1);"

    if util == "ring-1":
        return "", "box-shadow: 0 0 0 1px var(--tw-ring-color, rgba(16, 185, 129, 0.3));"
    if util == "ring-2":
        return "", "box-shadow: 0 0 0 2px var(--tw-ring-color, #10B981);"
    if util.startswith("ring-"):
        c = _resolve_color(util[5:])
        if c:
            return "", f"--tw-ring-color: {c};"

    if util == "outline-none":
        return "", "outline: 2px solid transparent; outline-offset: 2px;"
    if util == "opacity-40":
        return "", "opacity: 0.4;"
    if util == "opacity-50":
        return "", "opacity: 0.5;"
    if util == "cursor-not-allowed":
        return "", "cursor: not-allowed;"
    if util in ("transition", "transition-all"):
        return "", "transition-property: all; transition-timing-function: cubic-bezier(0.4, 0, 0.2, 1); transition-duration: 150ms;"
    if util == "backdrop-blur":
        return "", "backdrop-filter: blur(8px);"
    if util == "backdrop-blur-[1px]":
        return "", "backdrop-filter: blur(1px);"
    if util == "animate-bounce":
        return "", "animation: bounce 1s infinite;"

    return "", ""


def build_css(classes: set[str]) -> str:
    base = """*, ::before, ::after { box-sizing: border-box; border-width: 0; border-style: solid; border-color: #e2e8f0; }
html { line-height: 1.5; -webkit-text-size-adjust: 100%; font-family: "Inter", system-ui, -apple-system, sans-serif; }
body { margin: 0; background-color: #F7F9FB; color: #1E293B; font-family: "Inter", system-ui, -apple-system, sans-serif; }
h1, h2, h3, p, ul, li { margin: 0; padding: 0; }
ul { list-style: none; }
a { color: inherit; text-decoration: none; }
button, input, select, textarea { font-family: inherit; font-size: 100%; color: inherit; }
button { background-color: transparent; background-image: none; cursor: pointer; }
img, svg { display: block; vertical-align: middle; }
@keyframes bounce { 0%, 100% { transform: translateY(-25%); animation-timing-function: cubic-bezier(0.8,0,1,1); } 50% { transform: none; animation-timing-function: cubic-bezier(0,0,0.2,1); } }
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-thumb { background: #CBD5E1; border-radius: 9999px; }
::-webkit-scrollbar-thumb:hover { background: #94A3B8; }
"""
    normal_rules: list[str] = []
    media_rules: dict[str, list[str]] = {bp: [] for bp in BREAKPOINTS}

    for full_cls in sorted(classes):
        parts = full_cls.split(":")
        bp = None
        pseudo = None
        util = parts[-1]
        for mod in parts[:-1]:
            if mod in BREAKPOINTS:
                bp = mod
            else:
                pseudo = mod

        suffix, decls = _rule_for_utility(util)
        if not decls:
            continue

        sel = f".{_escape_cls(full_cls)}{suffix}"
        if pseudo == "hover":
            sel = f".{_escape_cls(full_cls)}:hover{suffix}"
        elif pseudo == "focus":
            sel = f".{_escape_cls(full_cls)}:focus{suffix}"
        elif pseudo == "focus-within":
            sel = f".{_escape_cls(full_cls)}:focus-within{suffix}"
        elif pseudo == "disabled":
            sel = f".{_escape_cls(full_cls)}:disabled{suffix}"
        elif pseudo == "placeholder":
            sel = f".{_escape_cls(full_cls)}::placeholder{suffix}"

        rule = f"{sel} {{ {decls} }}"
        if bp:
            media_rules[bp].append(f"  {rule}")
        else:
            normal_rules.append(rule)

    chunks = [base, "\n".join(normal_rules)]
    for bp, min_w in BREAKPOINTS.items():
        if media_rules[bp]:
            chunks.append(f"@media (min-width: {min_w}) {{\n" + "\n".join(media_rules[bp]) + "\n}")
    return "\n".join(chunks) + "\n"


def collect_classes() -> set[str]:
    classes = {
        "ring-1", "ring-mint-500/20", "bg-mint-50", "text-mint-700", "text-mint-600",
        "text-slate-500", "text-slate-600", "hover:bg-slate-50", "hover:text-charcoal",
        "bg-white", "text-charcoal", "shadow-xs", "border-mint-500", "bg-mint-500",
        "text-white", "bg-slate-50", "border-slate-200", "hover:bg-lavender-50",
        "bg-rose-500", "bg-amber-500", "bg-mint-100", "bg-amber-100", "text-amber-800",
        "bg-rose-100", "text-rose-700", "border-mint-200", "border-amber-200", "border-rose-200",
        "bg-lavender-50", "bg-lavender-50/70", "border-lavender-100", "text-rose-600",
    }
    for p in list((ROOT / "src").rglob("*.jsx")) + [ROOT / "index.html"]:
        text = p.read_text(encoding="utf-8")
        for m in re.findall(r'class(?:Name)?=(?:"([^"]+)"|`([^`]+)`|\{`([^`]+)`\})', text):
            raw = m[0] or m[1] or m[2]
            raw_clean = re.sub(r"\$\{[^}]+\}", " ", raw)
            for tok in raw_clean.split():
                tok = tok.strip("\"'?:,()")
                if tok:
                    classes.add(tok)
        for m in re.findall(r"className=\{([^}]+)\}", text):
            for s in re.findall(r'"([^"]+)"', m):
                for tok in s.split():
                    classes.add(tok)
    return classes


def main() -> None:
    if not ESBUILD.exists():
        raise FileNotFoundError(f"esbuild binary not found at {ESBUILD}")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    js_out = ASSETS_DIR / "app.js"
    css_out = ASSETS_DIR / "app.css"

    cmd = [
        str(ESBUILD),
        str(ROOT / "src" / "main.jsx"),
        "--bundle",
        "--minify",
        "--format=esm",
        "--loader:.js=jsx",
        '--define:import.meta.env.VITE_API_BASE_URL=""',
        '--define:import.meta.env.VITE_SUPABASE_URL=""',
        '--define:import.meta.env.VITE_SUPABASE_ANON_KEY=""',
        f"--outfile={js_out}",
    ]
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr, file=sys.stderr)
        sys.exit(res.returncode)

    classes = collect_classes()
    css_out.write_text(build_css(classes), encoding="utf-8")

    html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>SpendSense AI — Personal Financial Assistant</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"
      rel="stylesheet"
    />
    <link rel="stylesheet" href="/assets/app.css" />
  </head>
  <body class="bg-[#F7F9FB] text-[#1E293B] antialiased">
    <div id="root"></div>
    <script type="module" src="/assets/app.js"></script>
  </body>
</html>
"""
    (STATIC_DIR / "index.html").write_text(html, encoding="utf-8")
    print(f"Built static frontend -> {STATIC_DIR}")


if __name__ == "__main__":
    main()
