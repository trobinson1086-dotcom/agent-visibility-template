#!/usr/bin/env python3
"""Build the Spanish home page, public/es/index.html, from public/index.html.

The English page stays the source of truth: change it, then rerun
    python3 scripts/es/build-es.py
Every visible text, alt text and label is looked up in scripts/es/home.es.json
(English -> Spanish). Anything missing from that file is listed and the build
stops, so a new English sentence never slips onto the Spanish page untranslated.
A translation of "" removes that element (used for the English line under
the Spanish section, which the Spanish page doesn't need).
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "public", "index.html")
OUT = os.path.join(ROOT, "public", "es", "index.html")
ES = json.load(open(os.path.join(ROOT, "scripts", "es", "home.es.json"), encoding="utf-8"))

page = open(SRC, encoding="utf-8").read()
missing = []

def tr(text):
    """Spanish for one English string (None when it is left as is)."""
    key = text.strip()
    if not key or not re.search("[A-Za-z]", key):
        return None
    if key in ES:
        return ES[key]
    missing.append(key)
    return None

# Keep scripts out of the text pass: they are handled by name below.
scripts = []
def stash(m):
    scripts.append(m.group(0))
    return f"\x00{len(scripts) - 1}\x00"
page = re.sub(r"<script.*?</script>", stash, page, flags=re.S)
head, body = page.split("<body", 1)

# 1. Form choices without a value keep sending the English word to the server.
body = re.sub(r"<option>([^<]+)", lambda m: f"<option value='{m.group(1)}'>{m.group(1)}", body)

# 2. Attributes people (or screen readers) see.
def attr(m):
    name, q, val = m.group(1), m.group(2), m.group(3)
    es = tr(val)
    if es is None or es == "":
        return m.group(0)
    return f"{name}={q}{es.replace(q, '&#39;' if q == chr(39) else '&quot;')}{q}"
body = re.sub(r"\b(alt|aria-label|data-tip|title|placeholder)=(['\"])(.*?)\2", attr, body)
head = re.sub(r"(<meta (?:name|property)='(?:description|og:description|og:title|og:image:alt)' content=)(['])(.*?)\2",
              lambda m: m.group(1) + "'" + (tr(m.group(3)) or m.group(3)).replace("'", "&#39;") + "'", head)
head = re.sub(r"<title>(.*?)</title>", lambda m: f"<title>{tr(m.group(1)) or m.group(1)}</title>", head)

# 3. Text between tags.
def text(m):
    raw = m.group(1)
    es = tr(raw)
    if es is None:
        return m.group(0)
    lead = raw[: len(raw) - len(raw.lstrip())]
    trail = raw[len(raw.rstrip()):]
    return ">" + lead + es + trail + "<"
body = re.sub(r">([^<>\x00]+)<", text, body)
body = re.sub(r"<p class='sub sub-en'></p>", "", body)

if missing:
    print("Missing Spanish for:", *sorted(set(missing)), sep="\n  ")
    sys.exit(1)

# 4. Spanish-page changes.
page = head + "<body" + body
page = page.replace("<html lang='en'>", "<html lang='es'>", 1)
# Links and images: the page lives at /es/, so relative paths become absolute.
def absolute(m):
    name, q, val = m.group(1), m.group(2), m.group(3)
    def fix(u):
        u = u.strip()
        return u if re.match(r"(?:[a-z]+:|/|#|\x00)", u) or not u else "/" + u
    if name.endswith("srcset"):
        val = ", ".join(" ".join([fix(p.split()[0])] + p.split()[1:]) for p in val.split(","))
    else:
        val = fix(val)
    return f"{name}={q}{val}{q}"
page = re.sub(r"\b(src|href|srcset|imagesrcset)=(['\"])(.*?)\2", absolute, page)
page = page.replace("<link rel='canonical' href='https://squishman.com/'>",
    "<link rel='canonical' href='https://squishman.com/es/'>"
    "<meta property='og:locale' content='es_US'>")
page = page.replace("<meta property='og:url' content='https://squishman.com/'>",
                    "<meta property='og:url' content='https://squishman.com/es/'>")
assert "href='https://squishman.com/es/'" in page and "lang-switch" not in page
# Header: the Spanish books first, and a way back to English.
page = page.replace("<a href='/es/' lang='es' hreflang='es'>Español</a><a class='nav-merch'",
    "<a href='#spanish'>Libros en español</a><a href='/' lang='en' hreflang='en' class='lang-switch'>English</a><a class='nav-merch'", 1)
assert "class='lang-switch'" in page, "English page header changed: update the nav replacement"
# Spanish books come right after the welcome map.
spanish = re.search(r"<section id='spanish'.*?</section>\n?", page, flags=re.S).group(0)
page = page.replace(spanish, "", 1)
page = page.replace("<section class='trust'>", spanish + "<section class='trust'>", 1)
# "Start with Book 1" points at the Spanish Book 1.
for old, new in [("/product.html?book=book-1", "/product.html?book=libro-1"),
                 ("/assets/covers/book-1-cover-320.webp", "/assets/covers/libro-1-cover-320.webp")]:
    page = page.replace(old, new)
page = page.replace("<a class='btn small' href='#books'>COMPRAR</a>", "<a class='btn small' href='#spanish'>COMPRAR</a>", 1)

# 5. Scripts: the contact and Squish Squad forms' messages.
FORM = [
    ("'SENDING…'", "'ENVIANDO…'"),
    ("'Too many tries in a short time. Please try again in a little while.'", "'Demasiados intentos en poco tiempo. Inténtalo de nuevo en un rato.'"),
    ("'Please check your name and email address and try again.'", "'Revisa tu nombre y tu correo electrónico e inténtalo de nuevo.'"),
    ("'Thank you! Your message is on its way, and we will reply by email.'", "'¡Gracias! Tu mensaje ya va en camino y te responderemos por correo electrónico.'"),
    ("'Welcome to the Squish Squad! Check your inbox for your free coloring page.'", "'¡Bienvenido al Squish Squad! Revisa tu correo: ahí está tu dibujo gratis para colorear.'"),
]
def script(i):
    s = scripts[i]
    for a, b in FORM:
        s = s.replace(a, b)
    s = re.sub(r"src=(['\"])(?!/|https?:)([^'\"]+)\1", lambda m: f"src={m.group(1)}/{m.group(2)}{m.group(1)}", s)
    return s
page = re.sub(r"\x00(\d+)\x00", lambda m: script(int(m.group(1))), page)

# 6. Shop product words: scripts/es/merch.es.json -> public/merch-es.js, which only
#    this page loads (before merch.js). Every name, description, "shown" note and
#    size/material line in merch.js must have Spanish.
MERCH = json.load(open(os.path.join(ROOT, "scripts", "es", "merch.es.json"), encoding="utf-8"))
merch_src = open(os.path.join(ROOT, "public", "merch.js"), encoding="utf-8").read()
need = set(re.findall(r"\b(?:name|desc|shown|facts):'((?:[^'\\]|\\.)*)'", merch_src))
need |= set(re.findall(r"const TRIO='([^']*)'", merch_src))
gap = sorted(t for t in need if t not in MERCH)
if gap:
    print("Missing Spanish in scripts/es/merch.es.json for:", *gap, sep="\n  ")
    sys.exit(1)
open(os.path.join(ROOT, "public", "merch-es.js"), "w", encoding="utf-8").write(
    "// Generated by scripts/es/build-es.py from scripts/es/merch.es.json. Loaded only by /es/.\n"
    "window.MERCH_ES=" + json.dumps(MERCH, ensure_ascii=False, separators=(",", ":")) + ";\n")
assert "<script src='/merch.js'></script>" in page
page = page.replace("<script src='/merch.js'></script>", "<script src='/merch-es.js'></script><script src='/merch.js'></script>", 1)

# 7. Policy pages: /es/privacy.html, /es/terms.html, /es/shipping-returns.html.
#    The Spanish text is in scripts/es/policies/<page>.html (hand-translated).
#    Each says which English version it translates; if the English page's
#    "Last updated" date changes, the build stops until the Spanish is updated.
POLICIES = {"privacy.html": ("Política de privacidad | Squish Man", "November 19, 2026"),
            "terms.html": ("Términos de uso | Squish Man", "October 26, 2026"),
            "shipping-returns.html": ("Envíos y devoluciones | Squish Man", "October 26, 2026")}
for name, (title, date) in POLICIES.items():
    en = open(os.path.join(ROOT, "public", name), encoding="utf-8").read()
    if f"Last updated {date}" not in en:
        print(f"public/{name} changed (no longer 'Last updated {date}'): update scripts/es/policies/{name} and POLICIES")
        sys.exit(1)
    es_body = open(os.path.join(ROOT, "scripts", "es", "policies", name), encoding="utf-8").read().strip()
    head, rest = en.split("<body", 1)
    head = head.replace("<html>", "<html lang='es'>", 1)
    head = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", head, count=1)
    head = head.replace("href='style.css'", "href='/style.css'")
    head = head.replace("</head>", f"<link rel='canonical' href='https://squishman.com/es/{name}'>"
                        f"<link rel='alternate' hreflang='en' href='https://squishman.com/{name}'>"
                        f"<link rel='alternate' hreflang='es' href='https://squishman.com/es/{name}'></head>", 1)
    m = re.search(r"<section class='policy'>.*?</section>", rest, flags=re.S)
    assert m, name
    section = ("<section class='policy'>" + es_body +
               "<p><a href='/es/'>← Volver a SquishMan.com en español</a></p></section>")
    rest = rest.replace(m.group(0), section, 1)
    rest = rest.replace("<a href='index.html' aria-label='Squish Man home'><img src='assets/",
                        "<a href='/es/' aria-label='Inicio de Squish Man'><img src='/assets/", 1)
    assert "aria-label='Inicio de Squish Man'" in rest, name
    out = ("<!doctype html><!-- Generated from ../" + name + " + scripts/es/policies/" + name +
           " by scripts/es/build-es.py; don't edit by hand. -->\n" + head[len("<!doctype html>"):] + "<body" + rest)
    open(os.path.join(ROOT, "public", "es", name), "w", encoding="utf-8").write(out)

# Collection checkouts bring Spanish buyers back here, with Stripe in Spanish.
page = re.sub(r"(/api/bundle/checkout\?bundle=[A-Z0-9-]+)'", r"\1&from=es'", page)
assert "&from=es'" in page

# The Spanish home page links to the Spanish policies.
for name in POLICIES:
    page = page.replace(f"href='/{name}'", f"href='/es/{name}'")

header = ("<!-- Generated from ../index.html by scripts/es/build-es.py. Edit the English page or "
          "scripts/es/home.es.json and rerun the script; don't edit this file by hand. -->\n")
page = page.replace("<!doctype html>", "<!doctype html>" + header, 1)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write(page)
print("Wrote", os.path.relpath(OUT, ROOT))
