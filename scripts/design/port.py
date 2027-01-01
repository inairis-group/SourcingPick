#!/usr/bin/env python3
"""Port the approved design (2026-10 export) into the app, artboard by artboard.

Why a generator rather than hand-written components: the canvas exports every
page as HTML with the design's own paddings, radii and hexes inline. Retyping
that by hand is where a redesign turns into an interpretation of a redesign.
Transcribing it cannot drift, and when Adam moves a section we re-run this
instead of hunting for the twelve places it was paraphrased.

Structure comes from the French artboard. The other three locales are the same
document with different strings, which the script proves before it trusts it:
identical tag-and-attribute signatures means the translated strings can be
zipped by position. Each page therefore compiles to one component plus one
table of four string arrays.

Usage:  python3 scripts/design/port.py [page ...]
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dcparse import (
    Element,
    L10N_ATTRS,
    find,
    kids,
    parse,
    signature,
    slots,
    text_of,
)
from emit import (
    Emitter,
    css_prop,
    fluid_image,
    needs_content_box,
    responsive,
    split_decls,
)
import localize

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CANVAS = os.environ.get(
    "SP_CANVAS",
    "/tmp/claude-1000/-home-caystone-dev-jobs-inairis-sourcingpick"
    "/95253e99-b7de-417f-8083-0e8caea5e861/scratchpad/artifact-files"
    "/3c9d3e95-ec5b-48a3-91f1-38be3d6748fb/project",
)
ASSETS = json.load(open(os.path.join(os.path.dirname(__file__), "asset-map.json")))

# The canvas ships twelve. French is its base layer and the one the porter
# reads structure from; the rest follow it.
LOCALES = (
    "fr", "en", "zh", "es", "de", "it", "pt", "nl", "ar", "ru", "tr", "pl",
)

class Page:
    """One artboard and where it lands.

    `key` is the module name (the artboard stem is not always an identifier —
    "404" and "A-propos" are not). `route` is the path under /[lang]; None
    means the page is mounted by hand, as the 404 board is.
    """

    def __init__(self, stem: str, comp: str, key: str, board: str, route: str | None):
        self.stem, self.comp, self.key, self.board, self.route = (
            stem, comp, key, board, route
        )


PAGES = {
    p.stem: p
    for p in [
        Page("Accueil", "HomeBoard", "home", "Main.dc.html", ""),
        Page("Services", "ServicesBoard", "services", "Site-Services.dc.html", "services"),
        Page("Comment-ca-marche", "HowItWorksBoard", "howItWorks",
             "Site-Comment-ca-marche.dc.html", "comment-ca-marche"),
        Page("Entrepot", "WarehouseBoard", "warehouse", "Site-Entrepot.dc.html", "entrepot"),
        # The canvas calls it Tarifs; the route has been /pricing since launch
        # and is linked from outside the site, so the route keeps its name.
        Page("Tarifs", "PricingBoard", "pricing", "Site-Tarifs.dc.html", "pricing"),
        Page("FAQ", "FaqBoard", "faq", "Site-FAQ.dc.html", "faq"),
        Page("Devis", "QuoteBoard", "quote", "Site-Devis.dc.html", "devis"),
        Page("Contact", "ContactBoard", "contact", "Site-Contact.dc.html", "contact"),
        Page("A-propos", "AboutBoard", "about", "Site-A-propos.dc.html", "about"),
        Page("Application", "AppBoard", "app", "Site-Application.dc.html", "application"),
        Page("Mentions-legales", "LegalBoard", "legal", "Site-Mentions-legales.dc.html",
             "legal/mentions-legales"),
        Page("Confidentialite", "PrivacyBoard", "privacy", "Site-Confidentialite.dc.html",
             "legal/privacy"),
        Page("Cookies", "CookiesBoard", "cookies", "Site-Cookies.dc.html", "legal/cookies"),
        Page("CGV", "TermsBoard", "terms", "Site-CGV.dc.html", "legal/terms"),
        # Drawn in French only; the other languages are translations of the
        # French artboard (translations/Livraisons, see localize.py).
        Page("Livraisons", "DeliveriesBoard", "deliveries", "Site-Livraisons.dc.html",
             "livraisons"),
        Page("404", "NotFoundBoard", "notFound", "Site-404.dc.html", None),
    ]
}


def locale_file(stem: str, locale: str) -> str:
    """The artboard for one page in one locale.

    French is the canvas's base layer and does not carry a prefix; the home
    page is additionally named `Main` there rather than `Accueil`.
    """
    if locale == "fr":
        return PAGES[stem].board
    return f"{locale}-{stem}.dc.html"


# --- routes ------------------------------------------------------------------

# The canvas wires every link to "#" — it is a picture, not a site. Anchors are
# matched on their French text, which is stable because structure is read from
# the French artboard only. An unmapped anchor raises rather than silently
# shipping a dead link, which is how the first pass ended up with a 404 on the
# hero's primary call to action.
ROUTES: dict[str, str] = {
    "Demander un devis": "/devis",
    "Demander un devis logistique": "/devis",
    "Décrire mon besoin": "/devis",
    "Services": "/services",
    "Comment ça marche": "/comment-ca-marche",
    "Entrepôt": "/entrepot",
    "Notre entrepôt": "/entrepot",
    "Tarifs": "/pricing",
    "Voir la grille de prix": "/pricing",
    "FAQ": "/faq",
    "À propos": "/about",
    "Contact": "/contact",
    "Application": "/application",
    "Sourcing": "/services",
    "Espace client": "~/connexion",
    "Mentions légales": "/legal/mentions-legales",
    "Confidentialité": "/legal/privacy",
    "Politique de confidentialité": "/legal/privacy",
    "politique de confidentialité": "/legal/privacy",
    "Cookies": "/legal/cookies",
    "politique de cookies": "/legal/cookies",
    "Conditions générales": "/legal/terms",
    "Réception": "/services",
    "Vérification": "/services",
    "Consolidation": "/services",
    "Renforcement bois": "/services",
    "Chargement": "/services",
    "Expédition maritime": "/services",
    "Retour à l’accueil": "/",
    "Transparence": "/#verite",
    "Bientôt surApp Store": "/application",
    "Bientôt surGoogle Play": "/application",
    "En constructionApp Store": "/application",
    "En constructionGoogle Play": "/application",
    "Voir notre commission": "/pricing#remuneration",
    "Réserver une visite": "/contact",
    "Réserver les trois jours": "/contact",
    "Demander les dates": "/contact",
    "Demander un devis test": "/devis",
    "Ouvrir l’espace client": "~/connexion",
    "Ouvrir mon espace client": "~/connexion",
    "Créer mon compte gratuit": "~/inscription",
    "J’ai déjà un compte": "~/connexion",
    "conditions générales de vente": "/legal/terms",
}

# Fragments that name a section of the home page. The header carries one of
# these and the header is shared, so they have to resolve absolutely or they
# scroll nowhere from /faq.
HOME_FRAGMENTS = {"#verite", "#etapes"}


def site_path(route: str) -> str:
    """A route's address in the page's language, as JSX: French pages are at
    the root under French addresses (/tarifs), the others at /<lang>/<route>
    — see src/lib/i18n/site-paths.ts, which owns the table."""
    return "{sitePath(lang, " + json.dumps(route) + ")}"


# Routes served by the other application on the same host (the forms the team
# reads, and the app page). Mirrors OTHER_APP_FRENCH in site-paths.ts. Emitted
# as plain anchors: the router cannot resolve them inside this app.
OTHER_APP_ROUTES = {"/contact", "/devis", "/application"}


def fragment(frag: str):
    if frag in HOME_FRAGMENTS:
        return site_path("/" + frag), True
    return json.dumps(frag), False


# Anchors that stay on the page they are drawn on.
IN_PAGE = {
    "Voir les 6 étapes": "#etapes",
    "En savoir plus": "#etapes",
    "Général": "#faq-general",
    "Logistique": "#faq-logistique",
    "Contrôle": "#faq-controle",
    "Paiement": "#faq-paiement",
}

# Anchors the canvas draws as links but which submit a form once the page is
# real. They keep the design's appearance and gain a type.
SUBMITS = {"Envoyer", "Envoyer ma demande", "Être prévenu au lancement", "Enregistrer mes choix"}


# Structure is read from one artboard per shape, and for the Turkish shape that
# artboard is Turkish — so its anchors say "Teklif isteyin", not "Demander un
# devis". Routes are therefore carried across by *position*: the nth anchor of a
# page is the nth anchor in every language. Position rather than text, because
# text is ambiguous — in English the FAQ's "Contrôle" tab and the footer's
# "Vérification" link both read "Inspection" and go to different places.


def anchors(nodes: list[Element]) -> list[Element]:
    out: list[Element] = []

    def walk(n):
        if isinstance(n, str):
            return
        if n.tag == "a":
            out.append(n)
        for c in n.children:
            walk(c)

    for n in nodes:
        walk(n)
    return out


def french_route(node: Element, label: str, raw: str) -> str | None:
    """Where a French anchor points, or None when we do not emit it as a link."""
    if node.attr("lang"):
        # One of the twelve language links along the foot of the page. Our own
        # LocaleRow stands in for the whole strip, so these are never emitted.
        return None
    if raw.startswith("mailto:") or raw.startswith("http"):
        return raw
    if not label:
        return "@home"  # the wordmark, the only anchor with no text
    if raw.startswith(("/", "~")):
        return raw  # the export wires every link to its route
    if label in IN_PAGE:
        return IN_PAGE[label]
    if raw.startswith("#") and raw != "#":
        return raw
    if label in SUBMITS:
        return None
    if label in ROUTES:
        return ROUTES[label]
    raise SystemExit(f"unmapped link: {label!r} (href={raw!r})")


def group_routes(stem: str, nodes_by_loc: dict[str, list[Element]]) -> list[str | None]:
    """One destination per anchor, read from one group's own leader.

    Locales that share a shape share their anchors position for position; a
    locale with a different shape (the pages whose French was redrawn before
    the translations) is a group of its own and carries its own routes.
    """
    leader = next(iter(nodes_by_loc))
    whole = nodes_by_loc[leader]
    own = anchors(whole)
    routes = [french_route(a, text_of(a), a.attr("href") or "") for a in own]

    # The category chips are a table of contents for this page, not navigation.
    # Resolved by text they went badly wrong: "Sourcing" and "App" matched the
    # site-wide route map and took the reader off the FAQ entirely.
    chips = faq_chip_anchors(whole)
    for n, chip in enumerate(chips, start=1):
        routes[next(i for i, a in enumerate(own) if a is chip)] = f"#faq-group-{n}"
    for loc, nodes in nodes_by_loc.items():
        n = len(anchors(nodes))
        if n != len(own):
            raise SystemExit(
                f"{stem}: the {loc} artboard has {n} links where {leader} has "
                f"{len(own)}; routes cannot be carried across by position"
            )
    return routes


def page_routes(stem: str) -> list[str | None]:
    return group_routes(stem, {"fr": _whole(stem, "fr")})


def element_ids(nodes: list[Element]) -> set[str]:
    found: set[str] = set()

    def walk(n):
        if isinstance(n, str):
            return
        got = n.attr("id")
        if got:
            found.add(got)
        for c in n.children:
            walk(c)

    for n in nodes:
        walk(n)
    return found


def check_fragments(stem: str, routes: list[str | None], page_ids: set[str],
                    home_ids: set[str]) -> None:
    """A link to `#thing` has to have a `thing` to land on.

    The existing guard catches an anchor with no mapping at all. It did not
    catch one mapped to a fragment that exists nowhere, which is how the FAQ
    shipped four chips that did nothing. Ids the porter adds itself count —
    they are collected from the decorated tree, not from the raw artboard.
    """
    for route in routes:
        if not route or not isinstance(route, str):
            continue
        if route in HOME_FRAGMENTS:
            # Mirrors `fragment()`: these name home-page sections and are
            # emitted as `/<lang>#…`, so they are checked against the home
            # page. The header carries one on every page.
            target, scope = route[1:], home_ids
        elif route.startswith("#"):
            target, scope = route[1:], page_ids
        elif route.startswith("/#"):
            target, scope = route[2:], home_ids
        else:
            continue
        if target not in scope:
            raise SystemExit(
                f"{stem}: a link points at #{target}, which nothing on the "
                f"{'home page' if scope is home_ids else 'page'} has as an id. "
                "Give the target an id in DECORATIONS, or change the route."
            )


def _whole(stem: str, loc: str) -> list[Element]:
    a, h, secs, f = board_parts(os.path.join(CANVAS, locale_file(stem, loc)))
    return [a, h, *secs, f]


def resolve_href(path: str | None, raw: str):
    """-> (jsx value, is_internal_route) | None"""
    if path is None:
        return None
    if path.startswith("mailto:") or path.startswith("http"):
        return json.dumps(path), False
    if path.startswith("~"):
        # A page another application serves on the same host (the client area):
        # written as it is, with no language prefix, and as a plain anchor so the
        # router does not try to resolve it inside this app.
        return json.dumps(path[1:]), False
    if path in ("@home", "/"):
        return site_path("/"), True
    if path.startswith("/#"):
        return site_path(path), True
    if path.startswith("#"):
        return fragment(path)
    return site_path(path), re.split(r"[?#]", path)[0] not in OTHER_APP_ROUTES


# --- locale-switching chrome -------------------------------------------------
#
# The canvas ships twelve languages. We ship four. This is the one place the
# port deliberately departs from the drawing, because the alternative is eleven
# links to pages that do not exist. The design's own styling is kept; only the
# list is ours, and the "12 langues" label keeps the designer's wording with
# the number swapped for the real one.


def is_lang_button(node: Element) -> bool:
    return node.tag == "button" and (node.attr("aria-label") or "").startswith(
        ("Changer de langue", "Change language", "切换语言", "تغيير اللغة")
    )


def is_lang_row(node: Element) -> bool:
    if node.tag != "div":
        return False
    langs = [c for c in kids(node) if c.tag == "a" and c.attr("lang")]
    return len(langs) >= 6


def chrome_replacer(node: Element, em: Emitter):
    # Both stand-ins swallow a subtree the attribute stream still counts, so the
    # attribute counter has to step over it too or every locale-varying value
    # after it lands on the wrong node (an icon's width read an arrow's path).
    if is_lang_button(node):
        em.i += em.count_slots(node)
        em.a += em.count_attrs(node)
        return ["<LocaleSwitch lang={lang} />"]
    if is_lang_row(node):
        label = em.i  # "12 langues"
        em.i += em.count_slots(node)
        em.a += em.count_attrs(node)
        return [f"<LocaleRow lang={{lang}} label={{{em.slot_expr(label)}}} />"]
    return None


# --- locale-varying attributes ----------------------------------------------


def attr_stream(nodes: list[Element]) -> list[tuple[str, str, str | None]]:
    """Every non-translatable attribute, in the emitter's own walk order."""
    out: list[tuple[str, str, str | None]] = []

    def walk(n):
        if isinstance(n, str):
            return
        for k, v in n.attrs:
            if k not in L10N_ATTRS:
                out.append((n.tag, k, v))
        for c in n.children:
            walk(c)

    for n in nodes:
        walk(n)
    return out


def variant_tables(per_locale: dict[str, list[Element]], tokens: set[str]):
    """Split attributes into "same everywhere" and "depends on the locale".

    Arabic mirrors the arrow glyphs and the absolute offsets of the hero's
    floating labels; Chinese and Arabic both retune the display font's size and
    tracking, which is a real typographic decision and not noise. Those values
    travel per locale; everything else is inlined once.
    """
    locales = list(per_locale)
    streams = {loc: attr_stream(per_locale[loc]) for loc in locales}
    n = len(streams[locales[0]])
    variants: dict[int, tuple[str, int]] = {}
    styles: list[dict[str, dict[str, str]]] = []
    values: list[dict[str, str]] = []

    for idx in range(n):
        tag, name, _ = streams[locales[0]][idx]
        vals = {loc: streams[loc][idx][2] for loc in locales}
        if len({v or "" for v in vals.values()}) == 1:
            continue
        if name == "style":
            variants[idx] = ("style", len(styles))
            base = vals["fr"] if "fr" in vals else vals[locales[0]]
            styles.append(
                {loc: dict(css_object(vals[loc] or "", tag, tokens, base)) for loc in locales}
            )
        else:
            variants[idx] = ("attr", len(values))
            values.append({loc: vals[loc] or "" for loc in locales})
    return variants, styles, values


def css_object(
    css: str, tag: str, tokens: set[str], base_css: str | None = None
) -> list[tuple[str, str]]:
    # Same box-model restoration and responsive seams as the inlined styles
    # take — a style that varies by locale is no less subject to Tailwind's
    # preflight, and the Arabic hero heading has to shrink on a phone too.
    css = responsive(needs_content_box(css), tag, tokens, base_css, _SIZES)
    return [(css_prop(k), v) for k, v in split_decls(css)]


# --- responsive tokens ---------------------------------------------------------
#
# The emitter wraps system-level values in `var(--sp-…, <artboard value>)` (see
# emit.responsive). The stylesheet is the one place those properties are
# defined, so it is also the list of values the design is known to use. Every
# token a board reads must be defined there: a re-export that introduces a
# 50px heading would otherwise render at 50px on a phone with nobody noticing.

STYLESHEET = "src/app/[lang]/(marketing)/_design/board.module.css"


def declared_tokens() -> set[str]:
    css = open(os.path.join(ROOT, STYLESHEET), encoding="utf-8").read()
    return set(re.findall(r"(--sp-[\w-]+)\s*:", css))


def declared_sizes() -> set[float]:
    """The type sizes the stylesheet has a phone value for."""
    return {
        float(t.removeprefix("--sp-fs-").replace("_", "."))
        for t in declared_tokens()
        if t.startswith("--sp-fs-")
    }


def check_tokens(used: set[str]) -> None:
    missing = sorted(used - declared_tokens())
    if missing:
        raise SystemExit(
            "the boards read custom properties the stylesheet never defines — "
            "a size, gap or grid the responsive tables do not know about:\n  "
            + "\n  ".join(missing)
            + f"\nDefine each one in {STYLESHEET} (every breakpoint that "
            "changes it) and port again."
        )


# --- fluid images ---------------------------------------------------------------


def _intrinsic(path: str) -> tuple[float, float] | None:
    full = os.path.join(ROOT, "public", path.lstrip("/"))
    if path.endswith(".svg"):
        head = open(full, encoding="utf-8").read(4000)
        m = re.search(r'viewBox="([\d.\s-]+)"', head)
        if m:
            _x, _y, w, h = (float(v) for v in m.group(1).split())
            return w, h
        return None
    if path.endswith(".png"):
        import struct
        with open(full, "rb") as fh:
            head = fh.read(24)
        return struct.unpack(">II", head[16:24])
    return None


_SIZES = declared_sizes()


_DRAWN_W = re.compile(r"(?<![-\w])width:\s*([\d.]+)px")
_DRAWN_H = re.compile(r"(?<![-\w])height:\s*([\d.]+)px")


def image_ratio_matches(src: str, css: str) -> bool:
    """Is the drawn box the image's own shape? See emit.fluid_image.

    Checked against the file we actually serve rather than trusted: the
    canvas draws the container-ship illustration at 360×300 on the pricing
    page and at 220×210 on the home page, and only one of those is its shape.
    """
    if not src.startswith("/_blob/"):
        return False
    w, h = _DRAWN_W.search(css), _DRAWN_H.search(css)
    if not (w and h):
        return False
    size = _intrinsic(ASSETS[src.rsplit("/", 1)[1]])
    if not size:
        return False
    drawn = float(w.group(1)) / float(h.group(1))
    real = size[0] / size[1]
    return abs(drawn - real) / real < 0.01


# --- behaviour attached to transcribed markup ---------------------------------
#
# The boards are a transcription and must stay one, so nothing is hand-edited
# into them. Where a page needs behaviour the canvas cannot draw — a scroll
# interaction, say — the porter adds a class and nothing else. The styling
# lives in globals.css beside the rest of the motion vocabulary.
#
# Each entry is (predicate, class, how many elements it must match). The count
# is checked on every run: if a re-export changes these cards, the port fails
# instead of quietly dropping the behaviour.


def _is_step_card(el: Element) -> bool:
    return el.tag == "article" and "border-radius: 26px" in (el.attr("style") or "")


# Components that stand in for a transcribed element, keeping its attributes
# and its children. The children stay server-rendered, so wrapping the quote
# form in a client component costs nothing in the browser bundle.


def _is_quote_form(el: Element) -> bool:
    return el.tag == "form"


def _is_country_select(el: Element) -> bool:
    return el.tag == "select" and el.attr("id") == "q-country"


def _faq_group_counter():
    """Each FAQ category group, numbered, so a chip has somewhere to land.

    The canvas draws six groups — a heading beside its questions — and six
    chips above them, but gives the groups no ids, so the chips it draws point
    at nothing. The ids are added here rather than invented in the route map,
    which is what shipped four dead anchors.
    """
    n = [0]

    def decorate(el: Element):
        if not _is_faq_group(el):
            return None
        n[0] += 1
        return {"id": f"faq-group-{n[0]}", "className": "sp-faq-group"}

    return decorate


def _is_faq_group(el: Element) -> bool:
    if el.tag != "div" or "grid" not in (el.attr("style") or ""):
        return False
    first = next((c for c in el.children if not isinstance(c, str)), None)
    return first is not None and first.tag == "h2"


def _is_faq_chip_row(el: Element) -> bool:
    """The row of category chips: a wrapping flex of pill-shaped anchors."""
    if el.tag != "section":
        return False
    pills = [
        c
        for c in el.children
        if not isinstance(c, str)
        and c.tag == "a"
        and "border-radius: 999px" in (c.attr("style") or "")
    ]
    return len(pills) >= 6


def faq_chip_anchors(nodes: list[Element]) -> list[Element]:
    rows = []

    def walk(n):
        if isinstance(n, str):
            return
        if _is_faq_chip_row(n):
            rows.append(n)
            return
        for c in n.children:
            walk(c)

    for n in nodes:
        walk(n)
    return [c for r in rows for c in r.children if not isinstance(c, str) and c.tag == "a"]


def _is_file_drop(el: Element) -> bool:
    """The dashed panel the canvas draws for attachments.

    Matched on the dashed border, which is the only one on the page — the
    count check below is what stops that quietly becoming untrue.
    """
    return el.tag == "div" and "dashed" in (el.attr("style") or "")


def _holds_address(el: Element) -> bool:
    """The card that draws the warehouse address: the address in Chinese is
    one of its children, or sits inside one (the contact page draws it and its
    Latin spelling in a single span)."""
    if el.tag != "div":
        return False
    for c in kids(el):
        if c.attr("lang") == "zh-Hans":
            return True
        if c.tag == "span" and any(g.attr("lang") == "zh-Hans" for g in kids(c)):
            return True
    return False


def _is_faq_sourcing_list(el: Element) -> bool:
    """The list of the FAQ's sourcing questions, read by its first question."""
    return el.tag == "div" and any(
        any(g.tag == "button" for g in kids(c)) and text_of(c).startswith("Je n’ai pas encore de fournisseur")
        for c in kids(el)
    )


# The warehouse address is given to signed-up clients only (25 October): the
# card keeps its title and, on the warehouse page, its hours and contacts.
_ADDRESS_GATE = (_holds_address, "AddressGate", "../../address-gate", 1, True)

COMPONENTS: dict[str, list[tuple]] = {
    "Accueil": [_ADDRESS_GATE],
    "Contact": [_ADDRESS_GATE],
    "Entrepot": [_ADDRESS_GATE],
    "Devis": [
        # Owns the action and the pending/error state.
        (_is_quote_form, "QuoteForm", "../../quote-form", 1, True),
        # The canvas draws one placeholder option. A real select needs the
        # list, which is the app's existing ISO 3166 one rather than a new
        # invention; the designer's placeholder text is passed through.
        (_is_country_select, "CountrySelect", "../../form-controls", 1, True),
        # The canvas cannot draw a file having been chosen, so the previews,
        # sizes and remove buttons are added around the box it did draw.
        (_is_file_drop, "FileDrop", "../../file-drop", 1, True),
    ],
    "Livraisons": [
        # The drawn estimator is replaced by the live one: the carrier's rate
        # card for sea, air, truck and rail and its rules (src/lib/freight),
        # the price e-mailed once the visitor asks for it. Its drawn content
        # is not emitted.
        (lambda el: el.tag == "section" and el.attr("id") == "simulateur",
         "FreightSimulator", "../../freight-simulator", 1, True, True),
    ],
    "FAQ": [
        # The chips work as plain anchors with no JavaScript; this adds the
        # moving active state the canvas can only draw one frame of.
        (_is_faq_chip_row, "FaqCategories", "../../faq-categories", 1, False),
        # One question more than the canvas: suppliers that do not suit.
        (_is_faq_sourcing_list, "FaqExtraItem", "../../faq-extra-item", 1, True),
    ],
}

# Controls the canvas drew without an id, so the generic "name from id" rule
# has nothing to work from. One entry, and the count is checked: the consent
# tick has to post or the form cannot record that it was given.
FIELD_NAMES: dict[str, list[tuple]] = {
    "Devis": [
        (lambda el: el.tag == "input" and el.attr("type") == "checkbox",
         "consent", 1),
    ],
}


def field_namer(stem: str):
    rules = FIELD_NAMES.get(stem, [])
    seen = [0] * len(rules)

    def name_for(el: Element) -> str | None:
        for i, (pred, name, _n) in enumerate(rules):
            if pred(el):
                seen[i] += 1
                return name
        return None

    def check() -> None:
        for (_p, name, expected), got in zip(rules, seen):
            if got != expected:
                raise SystemExit(
                    f"{stem}: expected {expected} unnamed control(s) for "
                    f'name="{name}", matched {got}. Update FIELD_NAMES.'
                )

    return name_for, check


# Stand-ins produced by generic rules in the emitter rather than by a page
# entry above, so they can turn up on any board.
GENERIC_IMPORTS = {
    # An anchor the route map resolved to nothing is a submit control.
    "SubmitButton": "../../form-controls",
    # An element wrapping a button with aria-expanded is a disclosure.
    "Disclosure": "../../disclosure",
}


def component_for(stem: str):
    rules = COMPONENTS.get(stem, [])
    seen = [0] * len(rules)

    def retag(el: Element):
        """-> (component, extra attributes, replaces its content) for a matching element."""
        for i, (pred, name, _mod, _n, needs_lang, *replace) in enumerate(rules):
            if pred(el):
                seen[i] += 1
                # Only the stand-ins that render copy or a localised list are
                # handed the locale; the generic submit button has no use for
                # it and should not be asked to accept one.
                return name, (["lang={lang}"] if needs_lang else []), bool(replace and replace[0])
        return None

    def check() -> None:
        for (pred, name, _mod, expected, _l, *_r), got in zip(rules, seen):
            if got != expected:
                raise SystemExit(
                    f"{stem}: expected {expected} element(s) for <{name}>, "
                    f"matched {got}. The artboard changed — update COMPONENTS."
                )

    return retag, check


def component_imports(stem: str, used: set[str]) -> list[str]:
    """Import lines for whichever stand-ins the emitter actually produced."""
    table = {name: mod for _p, name, mod, _n, _l, *_r in COMPONENTS.get(stem, [])}
    table.update(GENERIC_IMPORTS)
    return [
        f'import {{ {name} }} from "{table[name]}";'
        for name in sorted(used)
        if name in table
    ]


# -- the seams the responsive stylesheet hangs on ------------------------------
#
# The artboards are drawn once, at 1440px. The compositions that cannot merely
# shrink — an illustration pinned by a pixel offset, two phones fanned across a
# 700px stage, a closing band with a mascot leaning out of it — are named here
# so `board.module.css` can recompose them by class instead of by guessing at
# their inline styles. Each predicate reads the design's own values; when the
# designer moves something the count fails and this table is updated, which is
# the only way a class here ever changes.


def _style(el: Element) -> str:
    return el.attr("style") or ""


def _has(el: Element, *frags: str) -> bool:
    st = _style(el)
    return all(f in st for f in frags)


def _is_cta_band(el: Element) -> bool:
    """The closing "Parlez-nous…" band: a 32px-radius blue box padded 72px."""
    return el.tag == "div" and _has(el, "border-radius: 32px", "background: #155DFC", "padding: 72px")


def _is_cta_mascot(el: Element) -> bool:
    """The 300px box the mascot and her speech bubble sit in, inside the band."""
    return el.tag == "div" and _has(el, "position: relative; width: 300px; height: 300px; flex-shrink: 0")


def _is_two_track(el: Element) -> bool:
    """A row of two blocks that the artboard never collapses.

    Four drawings share the fault on a phone: a section head with its
    caption beside it (heading column + paragraph, 64px apart), a sub-page
    hero with its figure beside it, the navy sourcing card with its 330px
    image panel, and the FAQ's closing card with its mail button. All are a
    row flex of a text column and one other block, set apart by a wide gap,
    a fixed-width panel or a call to action. Icon rows and button rows are
    not matched: they start with a span, or have small gaps.
    """
    if el.tag not in ("div", "article", "section"):
        return False
    st = _style(el)
    if "display: flex" not in st or "flex-direction: column" in st or "flex-wrap" in st:
        return False
    ch = [c for c in el.children if isinstance(c, Element)]
    if len(ch) != 2 or any(c.tag in ("svg", "span", "button", "input") for c in ch):
        return False
    # The first block is a column of text — an eyebrow, a heading and a
    # paragraph — or an illustration beside one (the app page's download
    # card). Icon-and-label rows start with a span and are not this.
    def is_text_column(c: Element) -> bool:
        return c.tag == "div" and "flex-direction: column" in _style(c)

    first = ch[0]
    if first.tag != "div" or not (
        is_text_column(first)
        or any(is_text_column(c) for c in first.children if isinstance(c, Element))
    ):
        return False
    panel = any(
        re.search(r"(?<![-\w])width: [3-9]\d\dpx", _style(c)) and "flex-shrink: 0" in _style(c)
        for c in ch
    )
    # A call to action beside the text — the FAQ's "Didn't find your answer?"
    # card — is the fourth drawing of the same row.
    cta = ch[1].tag == "a"
    gap = re.search(r"gap: (\d+)px", st)
    return panel or cta or bool(gap and int(gap.group(1)) >= 24)


def _is_hero_figure(el: Element) -> bool:
    """The pale-blue rounded box a sub-page hero draws its illustration in."""
    if el.tag != "div" or not _has(el, "background: #EEF3FF"):
        return False
    st = _style(el)
    return bool(re.search(r"(?<![-\w])width: \d+px; height: \d+px", st)) and (
        "flex-shrink: 0" in st or "position: relative" in st
    )


def _is_hero_illustration(el: Element) -> bool:
    """The Livraisons hero draws its ship in a bare 560px-wide frame (no pale
    box, no height): a fixed width beside the heading, clipped and bordered."""
    return (
        el.tag == "div"
        and _has(el, "flex-shrink: 0", "width: 560px", "overflow: hidden")
        and not _has(el, "height:")
    )


def _is_phone_stage(el: Element) -> bool:
    return el.tag == "div" and _has(el, "position: relative; height: 700px")


def _is_home_hero(el: Element) -> bool:
    return el.tag == "section" and _has(el, "min-height: 740px")


def _is_home_hero_copy(el: Element) -> bool:
    return el.tag == "div" and _has(el, "width: 580px; padding-top: 92px")


def _is_home_hero_art(el: Element) -> bool:
    return el.tag == "div" and _has(el, "position: absolute; z-index: 1", "width: 800px")


def _is_home_hero_label(el: Element) -> bool:
    """The three floating labels pinned over the hero illustration."""
    return el.tag == "div" and _has(el, "position: absolute", "white-space: nowrap", "box-shadow")


def _is_op_card(el: Element) -> bool:
    """The six operation cards on the home page: an article whose first child
    is the 210px illustration box."""
    if el.tag != "article":
        return False
    first = next((c for c in el.children if isinstance(c, Element)), None)
    return first is not None and first.tag == "div" and _has(first, "height: 210px")


def _is_steps_rail(el: Element) -> bool:
    return el.tag == "svg" and el.attr("width") == "1200"


def _is_steps_grid(el: Element) -> bool:
    return el.tag == "div" and _has(el, "grid-template-columns: repeat(6, minmax(0, 1fr))")


def _is_how_row(el: Element) -> bool:
    return el.tag == "article" and _has(el, "grid-template-columns: 76px")


def _is_contact_aside_art(el: Element) -> bool:
    """The mascot and bubble pinned to the corner of the contact page's aside."""
    return _has(el, "position: absolute", "bottom:") and el.tag in ("img", "div")


def _is_not_found_numeral(el: Element) -> bool:
    return el.tag == "span" and _has(el, "position: absolute", "font-size: 72px")


# Rules that hold on every page, with the pages each is expected on. Checked
# per page shape like the page rules: a page that gains or loses a closing
# band fails the port until this says so.
_CTA_PAGES = {"Accueil": 1, "Services": 1, "Comment-ca-marche": 1, "Entrepot": 1,
              "Tarifs": 1, "A-propos": 1, "Livraisons": 1}
_TWO_TRACK_PAGES = {"Accueil": 3, "Services": 2, "Comment-ca-marche": 1, "Tarifs": 1,
                    "FAQ": 2, "A-propos": 1, "Application": 1}


def _is_two_track_tail(el: Element) -> bool:
    """The store badges at the end of the app page's download card: a
    wrapping row pushed to the far end, which under its text on a phone
    should sit at the start."""
    return el.tag == "div" and _has(el, "flex-wrap: wrap; justify-content: flex-end")
_HERO_FIGURE_PAGES = {"Services": 1, "Comment-ca-marche": 1, "Tarifs": 1, "FAQ": 1,
                      "A-propos": 1, "404": 1}
def _is_scheme(el: Element) -> bool:
    """The "hors échelle" map of the four sites: 600×548, pins placed in pixels."""
    return (
        el.tag == "div"
        and el.attr("role") == "img"
        and _has(el, "position: relative", "width: 600px", "height: 548px")
    )


SITE_DECORATIONS: list[tuple] = [
    (_is_scheme, "sp-scheme", {"Entrepot": 1, "Livraisons": 1}),
    (_is_hero_illustration, "sp-hero-illustration", {"Livraisons": 1}),
    (_is_cta_band, "sp-cta-band", _CTA_PAGES),
    (_is_cta_mascot, "sp-cta-mascot", _CTA_PAGES),
    (_is_two_track, "sp-two-track", _TWO_TRACK_PAGES),
    (_is_two_track_tail, "sp-two-track-tail", {"Application": 1}),
    (_is_hero_figure, "sp-hero-figure", _HERO_FIGURE_PAGES),
    (_is_phone_stage, "sp-phone-stage", {"Accueil": 1, "Application": 1}),
]

def _sim_card(label: str):
    """A result card of the shipment simulator: three spans, the first its label."""
    def pred(el: Element) -> bool:
        spans = [c for c in kids(el) if isinstance(c, Element)]
        return (
            el.tag == "div"
            and len(spans) == 3
            and all(c.tag == "span" for c in spans)
            and text_of(spans[0]) == label
        )
    return pred


def _sim_volume(el: Element) -> bool:
    return el.tag == "span" and text_of(el).startswith("Volume total") and find(el, "b") is not None


def _offer_tag(el: Element) -> bool:
    """The type tag of an offer card ("Visite et négociation", "Pack
    sourcing", "Test de produits"), drawn pinned over the illustration's
    top-left corner. Transmission 4.5, point 12: "le repère de type (tag) des
    cartes d'offre est sous l'illustration" — so it is moved out of the
    illustration box to sit under it (and styled in flow by .sp-offer-tag)."""
    st = _style(el)
    return (
        el.tag == "span"
        and "position: absolute; top: 12px; left: 12px" in st
        and "JetBrains Mono" in st
        and "text-transform: uppercase" in st
    )


def _price_exclusions_card(el: Element) -> bool:
    """"Ce que le prix ne comprend pas". The artboard sets it beside the group
    prices card, which is omitted (D7, NON VALIDÉ): alone in a two-column
    grid it would leave the other column empty, so it spans both."""
    k = kids(el)
    return el.tag == "div" and bool(k) and k[0].tag == "h3" and text_of(k[0]).startswith(
        "Ce que le prix ne comprend pas"
    )


def _rate_row(el: Element) -> bool:
    """"Notre rémunération": the figures (2 %, 3 %, Prix annoncé, Aucun) drawn
    as a row of equal cards that never wraps. On a phone each card would be
    some 70px wide and its words would break letter by letter; .sp-rate-row
    stacks them."""
    if el.tag != "div" or not _has(el, "display: flex") or _has(el, "flex-direction: column"):
        return False
    cards = kids(el)

    def is_card(c: Element) -> bool:
        first = next(iter(kids(c)), None)
        return (
            c.tag == "div"
            and _has(c, "flex: 1", "min-width: 0")
            and first is not None
            and first.tag == "span"
            and "JetBrains Mono" in _style(first)
        )

    return len(cards) >= 3 and all(is_card(c) for c in cards)


def _mode_row(el: Element) -> bool:
    """"Prix de livraison": one transport mode (Avion, Camion, Bateau, Train)
    as a 44px icon, its name and line, then the price pinned right. On a phone
    the price leaves the text some 70px and "recommandons" breaks mid-word;
    .sp-mode-row drops the price under the text."""
    if el.tag != "div" or not _has(el, "display: flex") or _has(el, "flex-direction: column"):
        return False
    k = kids(el)
    return (
        len(k) == 3
        and k[0].tag == "span"
        and _has(k[0], "width: 44px", "height: 44px")
        and k[1].tag == "div"
        and _has(k[1], "flex: 1", "min-width: 0")
        and k[2].tag == "div"
        and _has(k[2], "flex-shrink: 0", "flex-direction: column", "align-items: flex-end")
    )


DECORATIONS: dict[str, list[tuple]] = {
    # Where DeliverySimulator writes the figures it computes.
    "Livraisons": [
        (_sim_card("Poids réel"), {"data-sim": "real"}, 1),
        (_sim_card("Poids volumétrique"), {"data-sim": "vol"}, 1),
        (_sim_card("Poids facturable"), {"data-sim": "bill"}, 1),
        (_sim_volume, {"data-sim": "volume"}, 1),
    ],
    # Six category groups, numbered so the six chips above them have
    # somewhere to land. Count-checked: if the canvas ever draws a
    # seventh category, the port stops rather than orphaning a chip.
    "FAQ": [(_is_faq_group, _faq_group_counter(), 6)],
    # The six operations read as one sequence, so they park and stack as you
    # scroll instead of scrolling past as six separate blocks.
    "Services": [(_is_step_card, "sp-step-card", 6)],
    "Accueil": [
        (_is_home_hero, "sp-hero", 1),
        (_is_home_hero_copy, "sp-hero-copy", 1),
        (_is_home_hero_art, "sp-hero-art", 1),
        (_is_home_hero_label, "sp-hero-label", 3),
        (_is_op_card, "sp-op-card", 6),
        (_is_steps_rail, "sp-steps-rail", 1),
        (_is_steps_grid, "sp-steps", 1),
    ],
    "Comment-ca-marche": [(_is_how_row, "sp-how-row", 6)],
    # Moved under their illustrations by MOVES; this keeps them in flow there.
    "Tarifs": [
        (_offer_tag, "sp-offer-tag", 3),
        (_price_exclusions_card, "sp-solo-card", 1),
        (_rate_row, "sp-rate-row", 1),
        (_mode_row, "sp-mode-row", 4),
    ],
    "Contact": [(_is_contact_aside_art, "sp-contact-art", 2)],
    "404": [(_is_not_found_numeral, "sp-404-numeral", 1)],
}

# Counts for a page whose shapes disagree: the French board was redrawn before
# the translations, so the same rule matches a different number of elements in
# the shape French leads and in the shape the other languages share. Keyed by
# (page, shape tag) and class name; anything not listed keeps the page-wide
# count above.
SHAPE_COUNTS: dict[tuple[str, str], dict[str, int]] = {
    # Five section heads (heading column + caption) now sit on the redrawn page.
    ("Tarifs", "fr"): {"sp-two-track": 3},
    # The download card was redrawn ("En construction", an e-mail sign-up): the
    # old two-track and badge-row signatures no longer match. Reviewed on the
    # new board before the zeros were accepted.
    ("Application", "fr"): {"sp-two-track": 0, "sp-two-track-tail": 0},
    # The other languages keep the old Entrepôt, which has no map of the sites.
    ("Entrepot", "en"): {"sp-scheme": 0},
}


def decorator_for(stem: str, tag: str = "fr"):
    """A decorate hook for one page, plus the tally it must satisfy."""
    rules = [
        *DECORATIONS.get(stem, []),
        *((pred, cls, pages.get(stem, 0)) for pred, cls, pages in SITE_DECORATIONS),
    ]
    over = SHAPE_COUNTS.get((stem, tag), {})
    rules = [
        (pred, what, over.get(what if isinstance(what, str) else getattr(what, "__name__", ""), expected))
        for pred, what, expected in rules
    ]
    seen = [0] * len(rules)

    def decorate(el: Element):
        """-> a class name, or a dict of attributes, or None."""
        for i, (pred, what, _) in enumerate(rules):
            if pred(el):
                seen[i] += 1
                # A callable decoration numbers itself as it goes, which is how
                # six sibling groups get six distinct ids.
                return what(el) if callable(what) else what
        return None

    def check() -> None:
        bad = [
            f"{what if isinstance(what, str) else getattr(what, '__name__', what)}: expected {expected}, matched {got}"
            for (pred, what, expected), got in zip(rules, seen)
            if got != expected
        ]
        if bad:
            raise SystemExit(
                f"{stem} [{tag}]: " + "; ".join(bad) + ". The artboard changed — "
                "update DECORATIONS or SHAPE_COUNTS rather than shipping the page "
                "without its behaviour."
            )

    return decorate, check


# -- chrome ---------------------------------------------------------------------


def _is_announce(el: Element) -> bool:
    return el.tag == "div" and _has(el, "min-height: 44px", "background: #0E1A3D")


def _is_announce_dot(el: Element) -> bool:
    return el.tag == "span" and _has(el, "width: 8px; height: 8px; border-radius: 50%")


def _is_footer_grid(el: Element) -> bool:
    return el.tag == "div" and _has(el, "grid-template-columns: 340px repeat(4, minmax(0, 1fr))")


def _is_footer_meta(el: Element) -> bool:
    return el.tag == "div" and _has(el, "justify-content: space-between", "font-size: 13.5px")


CHROME_DECORATIONS: list[tuple] = [
    # `data-nosnippet`: Google reads this strip first on every page and was
    # quoting it in results instead of the page's own description. Visitors
    # still see it; search snippets skip it.
    (_is_announce, {"className": "sp-announce", "data-nosnippet": ""}, 1),
    (_is_announce_dot, "sp-announce-dot", 1),
    (_is_footer_grid, "sp-footer-grid", 1),
    (_is_footer_meta, "sp-footer-meta", 1),
]


def chrome_decorator():
    seen = [0] * len(CHROME_DECORATIONS)

    def decorate(el: Element) -> str | None:
        for i, (pred, cls, _) in enumerate(CHROME_DECORATIONS):
            if pred(el):
                seen[i] += 1
                return cls
        return None

    def check() -> None:
        for (pred, cls, expected), got in zip(CHROME_DECORATIONS, seen):
            if got != expected:
                raise SystemExit(
                    f"chrome: expected {expected} element(s) for .{cls}, matched {got}."
                )

    return decorate, check


def header_retag(el: Element):
    """The header becomes a client shell so a phone can have a menu.

    The canvas draws the header once, at 1440px, with five links in a row;
    its phone artboard draws a hamburger and no drawer. `HeaderShell` keeps
    the transcribed header — every attribute and child stays server-rendered
    — and adds the button and the drawer around them. It relies on the
    header's shape (logo, nav, actions) which `port_chrome` asserts.
    """
    if el.tag == "header":
        return "HeaderShell", ["lang={lang}"]
    return None


def assert_header_shape(header: Element) -> None:
    ch = [c for c in header.children if isinstance(c, Element)]
    tags = [c.tag for c in ch]
    if tags != ["a", "nav", "div"]:
        raise SystemExit(f"header is drawn as {tags}; HeaderShell expects [a, nav, div]")
    actions = [c.tag for c in ch[2].children if isinstance(c, Element)]
    if actions != ["button", "a", "a"]:
        raise SystemExit(
            f"header actions are drawn as {actions}; HeaderShell expects "
            "[language button, client-area link, quote link]"
        )


# --- emission ----------------------------------------------------------------

BANNER = """// GENERATED FROM THE 2026-10 DESIGN EXPORT — DO NOT EDIT BY HAND.
// Source: {src}
// Regenerate: npm run design:port
"""

BOARD_DOC = """/*
 * Markup, spacing and colour are the design's own, transcribed rather than
 * interpreted. Copy lives in ../content/{key}.ts as four arrays zipped by
 * position, which is sound because the four artboards were checked to have
 * identical tag-and-attribute structure before anything was written.
 */"""


def js(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def lead_paragraph(strings: list[str]) -> str:
    """The page's own opening sentence, for the meta description.

    The canvas has no meta tags, so the honest substitute is the first piece of
    prose on the page — which is what the designer wrote to introduce it.
    """
    for s in strings:
        if len(s) >= 80:
            return s[:300]
    return strings[1] if len(strings) > 1 else ""


BANNER = """// GENERATED FROM THE 2026-10 DESIGN EXPORT — DO NOT EDIT BY HAND.
// Source: {src}
// Regenerate: npm run design:port
"""

BOARD_DOC = """/*
 * Markup, spacing and colour are the design's own, transcribed rather than
 * interpreted. Copy lives in {content}, one array per locale, zipped by
 * position — sound because the artboards behind this file were checked to
 * have identical tag-and-attribute structure before anything was written.
 */"""


def write(path: str, body: str) -> None:
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(body)


# -- what the design draws but the site must not publish ------------------------
#
# The export carries the designer's working notes and one proposal that Adam has
# not validated. They are cut out of the tree before anything is counted, so the
# strings, the shapes and the routes all agree on what the page is. Each rule
# says how many French matches to expect: if the design moves, the port stops
# instead of silently publishing (or silently dropping) something else.
WORK_NOTES = {
    "Préciser ce que couvre Nansha",   # D5 — a question to Adam, drawn as a pastille
    "Orthographe de Zhongluotan ?",    # D5
    "Paliers proposés, à valider",     # D7
}


def _work_note(el: Element) -> bool:
    return (
        el.tag == "span"
        and "border: 1px dashed #D99A00" in _style(el)
        and text_of(el) in WORK_NOTES
    )


def _group_tiers_card(el: Element) -> bool:
    """D7 — group prices for the China programme are Claude's proposal, not Adam's."""
    return el.tag == "div" and any(
        c.tag == "h3" and text_of(c).startswith("Seul ou en groupe") for c in kids(el)
    )


def _group_faq_item(el: Element) -> bool:
    """The answer says prices fall with the number of people: it rests on D7."""
    k = kids(el)
    return (
        el.tag == "div"
        and bool(k)
        and k[0].tag == "button"
        and text_of(k[0]).startswith("Peut-on venir à plusieurs")
    )


OMIT: dict[str, list[tuple]] = {
    "Entrepot": [(_work_note, 2)],
    "Livraisons": [(_work_note, 2)],
    "Tarifs": [(_work_note, 1), (_group_tiers_card, 1), (_group_faq_item, 1)],
}


# -- moves ----------------------------------------------------------------------
#
# Elements the transmission places somewhere the artboard does not. Each entry
# is (predicate, how many it must move); the element leaves its parent and
# becomes the sibling right after it. Only the page's own board is counted,
# like OMIT: the other languages keep the older shape, which has none.


MOVES: dict[str, list[tuple]] = {
    "Tarifs": [(_offer_tag, 3)],
}


def _move_out(node: Element, pred) -> int:
    """Lift every element matching `pred` out of its parent, to just after it.

    One level, once: the lift is done before descending, so an element that
    has been moved is never seen again and cannot climb further."""
    moved = 0
    for c in list(node.children):
        if isinstance(c, str):
            continue
        lifted = [x for x in c.children if isinstance(x, Element) and pred(x)]
        if lifted:
            c.children = [x for x in c.children if not any(x is y for y in lifted)]
            at = next(i for i, x in enumerate(node.children) if x is c) + 1
            node.children[at:at] = lifted
            moved += len(lifted)
        moved += _move_out(c, pred)
    return moved


# -- French text that replaces the canvas's --------------------------------------
#
# The 2026-10 SEO pack rewrites some French headings (H1/H2) for search, and
# the indicative delivery prices follow the carrier's rate card ("Tarifs VIP
# Europe", 26 October, with our margin per kilo; see src/lib/freight): the
# parcel lines' range, the large-parcel lines from their lowest rate, and the
# full container, truck and rail on quote. They are applied over the canvas's
# text by position — slot n of the page's French strings — because the same
# word can be a heading and a tab ("Général" is both on the FAQ). Each entry
# names the canvas text it replaces: if the canvas changes there, the port
# stops instead of overwriting something else. The other languages carry the
# same prices in their translations (translations/<page>/<locale>.json).
FR_TEXT: dict[str, dict[int, tuple[str, str]]] = {
    "Accueil": {
        # H1: "Entre l'usine et le navire" carries the highlight.
        1: ("Vos marchandises de Chine,", ""),
        2: ("vérifiées", "Entre l’usine et le navire :"),
        3: ("avant d’embarquer.", "réception, contrôle, consolidation et fret maritime à Guangzhou"),
        15: ("Tout ce qui arrive à vos marchandises entre l’usine et le navire.",
             "Six opérations dans notre entrepôt de Guangzhou (Baiyun), une trace visuelle pour chacune"),
        51: ("Six étapes. Toutes visibles dans votre espace client.",
             "Un suivi étape par étape dans votre espace client, de l’usine jusqu’au port d’arrivée"),
        143: ("Des devis réels, pas des prix d’appel.",
              "Deux taux transparents, rien d’autre : 2 % sur le sourcing, 3 % sur le fret maritime"),
    },
    "Comment-ca-marche": {
        1: ("De votre demande au port d’arrivée, en six étapes.",
            "Comment importer de Chine en six étapes : de votre demande jusqu’au port d’arrivée"),
        52: ("Ce qu’il nous faut pour démarrer",
             "Ce qu’il nous faut pour démarrer votre dossier d’importation"),
        58: ("Ce que nous transmettons à vos fournisseurs",
             "Ce que nous transmettons à vos fournisseurs chinois (adresse à Baiyun et code client)"),
    },
    "Tarifs": {
        1: ("Des devis réels, ligne par ligne.",
            "Tarifs sourcing et logistique Chine : des devis réels ligne par ligne, deux taux fixes"),
        120: ("Ce que nous gagnons, noir sur blanc.",
              "Notre rémunération : 2 % sur la marchandise sourcée, 3 % sur le fret maritime, aucun frais caché"),
        136: ("Ce qui fait varier un devis", "Ce qui fait varier un devis logistique"),
        142: ("Ce que contient chaque devis", "Ce que contient exactement chaque devis"),
        148: ("Paiement",
              "Conditions de paiement sécurisées (acompte de 40 % à la commande, solde avant chargement)"),
        # Indicative delivery prices, from the carrier's rate card (taxes included).
        29: ("150 à 250", "44 à 53"),
        34: ("30 à 40", "Sur devis"),
        35: ("RMB / kg", "selon votre envoi"),
        39: ("25 à 30", "10,9 à 20,5"),
        43: ('Même prix que le camion. Nous ne le recommandons pas non plus.', 'Nous ne le recommandons pas non plus.'),
        44: ("30 à 40", "Sur devis"),
        45: ("RMB / kg", "selon votre envoi"),
        46: ('Prix indicatifs en RMB par kilo volumétrique : on compare le poids réel et le volume converti en kilos, le plus élevé sert de base. Le prix réel figure à part sur votre devis, au prix du marché du moment.',
             'Prix indicatifs en RMB par kilo facturable, livré droits et taxes compris : on compare le poids réel et le volume converti en kilos, le plus élevé sert de base. Grands colis et palettes : dès 10,3 RMB/kg en bateau et 47 RMB/kg en avion, selon la destination. Conteneur complet, camion et train : sur devis. Le prix réel figure à part sur votre devis.'),
        159: ("C’est le moins cher des quatre modes, entre 25 et 30 RMB le kilo volumétrique. Le camion est plus risqué et le train coûte le même prix que le camion : nous ne recommandons ni l’un ni l’autre. L’avion reste utile pour un petit colis urgent.",
              "C’est le mode le moins cher pour vos colis : 10,9 à 20,5 RMB le kilo, dès 10,3 RMB en grands colis et palettes. Le camion, plus risqué, et le train se font sur devis : nous ne recommandons ni l’un ni l’autre. L’avion reste utile pour un petit colis urgent."),
        # Pack sourcing: ten suppliers visited in six days, not three (12 December).
        63: ("10 fournisseurs en 3 jours",
             "10 fournisseurs en 6 jours"),
        66: ("De Shenzhen à Shantou, la province la plus industrielle de Chine travaille pour vous. Vous décrivez votre produit : en trois jours, nous allons voir dix fournisseurs à votre place et vous rapportons de quoi choisir.",
             "De Shenzhen à Shantou, la province la plus industrielle de Chine travaille pour vous. Vous décrivez votre produit : en six jours, nous allons voir dix fournisseurs à votre place et vous rapportons de quoi choisir."),
        67: ("Dix fournisseurs visités en trois jours, dans tout le Guangdong",
             "Dix fournisseurs visités en six jours, dans tout le Guangdong"),
        72: ("Réserver les trois jours",
             "Réserver les six jours"),
        130: ("Visite, 10 fournisseurs en 3 jours, accompagnement en Chine : le prix affiché sur cette page. Test de produits : sur devis.",
             "Visite, 10 fournisseurs en 6 jours, accompagnement en Chine : le prix affiché sur cette page. Test de produits : sur devis."),
        164: ("Les 10 fournisseurs en 3 jours comprennent-ils des visites ?",
             "Les 10 fournisseurs en 6 jours comprennent-ils des visites ?"),
        165: ("Oui. En trois jours, nous visitons dix fournisseurs du Guangdong à votre place, pour 1 900 €, nourriture, déplacements et hôtel compris. Pour chacun, vous recevez photos, vidéo, prix, quantité minimale et délais. Au-delà de dix fournisseurs, nous établissons un devis.",
             "Oui. En six jours, nous visitons dix fournisseurs du Guangdong à votre place, pour 1 900 €, nourriture, déplacements et hôtel compris. Pour chacun, vous recevez photos, vidéo, prix, quantité minimale et délais. Au-delà de dix fournisseurs, nous établissons un devis."),
    },
    "Livraisons": {
        3: ("Bateau, avion, camion ou train : comparez des prix indicatifs avant même de demander un devis, puis suivez votre marchandise étape par étape depuis votre espace client.",
            "Bateau, avion, conteneur complet, camion ou train : comparez des prix indicatifs avant même de demander un devis, puis suivez votre marchandise étape par étape depuis votre espace client."),
        12: ("25 à 30", "10,9 à 20,5"),
        17: ("150 à 250", "44 à 53"),
        23: ("30 à 40", "Sur devis"),
        24: ("RMB / kg", "selon votre envoi"),
        29: ("30 à 40", "Sur devis"),
        30: ("RMB / kg", "selon votre envoi"),
        31: ('Même prix que le camion. Nous ne le recommandons pas non plus.', 'Nous ne le recommandons pas non plus.'),
        32: ('Prix indicatifs en RMB par kilo volumétrique : on compare le poids réel et le volume converti en kilos, le plus élevé sert de base. Le prix réel figure à part sur votre devis, au prix du marché du moment.',
             'Prix indicatifs en RMB par kilo facturable, livré droits et taxes compris : on compare le poids réel et le volume converti en kilos, le plus élevé sert de base. Grands colis et palettes : dès 10,3 RMB/kg en bateau et 47 RMB/kg en avion, selon la destination. Conteneur complet, camion et train : sur devis. Le prix réel figure à part sur votre devis.'),
        136: ("C’est le mode le moins cher : 25 à 30 RMB le kilo. Le camion et le train coûtent 30 à 40 RMB et nous ne les recommandons pas ; le camion est plus risqué.",
              "C’est le mode le moins cher : 10,9 à 20,5 RMB le kilo pour vos colis, dès 10,3 RMB en grands colis et palettes. Le camion et le train se font sur devis et nous ne les recommandons pas ; le camion est plus risqué."),
    },
    "FAQ": {
        1: ("Les réponses, sans détour.",
            "Questions fréquentes sur nos services de logistique, contrôle et sourcing à Guangzhou"),
        # The section headings; slots 3-7 are the tabs above them, unchanged.
        9: ("Général", "Questions générales sur SourcingPick et notre entrepôt de Guangzhou"),
        18: ("Logistique", "Logistique, délais maritimes depuis les ports chinois, groupage et stockage à Baiyun"),
        29: ("Contrôle", "Contrôle qualité, photos, vidéos et gestion des écarts fournisseurs"),
        34: ("Sourcing", "Sourcing d’usines en Chine et fonctionnement de la commission de 2 %"),
        39: ("Paiement", "Paiement (acompte 40 % / solde), traçabilité des fonds et espace client"),
    },
    "A-propos": {
        1: ("Une équipe à Guangzhou, au service des importateurs.",
            "Une équipe sur le terrain à Guangzhou, au service des importateurs francophones"),
        3: ("Notre histoire",
            "Notre histoire : de la recherche d’usines en 2023 à la maîtrise complète entre l’usine et le navire"),
        7: ("Pourquoi on montre tout",
            "Pourquoi nous montrons tout : un vrai entrepôt à Baiyun et des preuves visuelles à chaque étape"),
        9: ("L’équipe", "L’équipe SourcingPick à Guangzhou (direction et techniciens d’entrepôt)"),
    },
    "Entrepot": {
        1: ("200 m² à Guangzhou, et une adresse que vous pouvez vérifier.",
            "Notre entrepôt de 200 m² à Guangzhou (district de Baiyun) : réception, contrôle et chargement"),
    },
}


def apply_fr_text(stem: str | None, strings: list[str]) -> list[str]:
    out = list(strings)
    for i, (old, new) in FR_TEXT.get(stem or "", {}).items():
        if i >= len(out) or out[i] != old:
            raise SystemExit(
                f"{stem}: French slot {i} should read {old!r} before the SEO "
                f"heading replaces it, and reads {out[i] if i < len(out) else None!r}. "
                "The canvas changed — update FR_TEXT."
            )
        out[i] = new
    return out


# -- corrections in every language ----------------------------------------------
#
# What was decided after the export, for all twelve languages at once: the
# departure ports (Nansha is the largest, not the only one), our own logistics
# in Dongguan and partners in China's large cities, the warehouse address given
# once a client has signed up, payment by bank transfer on invoice (no payment
# on the platform), and the clause on suppliers that do not suit (25 October).
# `rewrites/<page>.json` maps each locale to {slot: [what the slot reads, what
# replaces it]}, applied after FR_TEXT and the translations; as with FR_TEXT a
# slot that no longer reads what is expected stops the port. A language whose
# copy comes from translations/<page>/<locale>.json is corrected there, in its
# source, not here.
REWRITES = os.path.join(os.path.dirname(__file__), "rewrites")


def apply_rewrites(stem: str, body: dict[str, list[str]]) -> dict[str, list[str]]:
    path = os.path.join(REWRITES, f"{stem}.json")
    if not os.path.exists(path):
        return body
    with open(path, encoding="utf-8") as fh:
        table = json.load(fh)
    out = dict(body)
    for loc, slots in table.items():
        if loc not in out:
            raise SystemExit(f"rewrites/{stem}.json: unknown locale {loc!r}")
        if loc != "fr" and localize.load(stem, loc):
            raise SystemExit(
                f"rewrites/{stem}.json: {loc} comes from translations/{stem}/{loc}.json; "
                "correct it there instead."
            )
        strings = list(out[loc])
        for key, (old, new) in slots.items():
            i = int(key)
            if i >= len(strings) or strings[i] != old:
                raise SystemExit(
                    f"rewrites/{stem}.json: {loc} slot {i} should read {old!r} "
                    f"and reads {strings[i] if i < len(strings) else None!r}. "
                    "The canvas or a translation changed — update the rewrite."
                )
            strings[i] = new
        out[loc] = strings
    return out


def _stem_of(path: str) -> str | None:
    name = os.path.basename(path)
    for stem, page in PAGES.items():
        if name == page.board:
            return stem
    m = re.match(r"^[a-z]{2}-(.+)\.dc\.html$", name)
    return m.group(1) if m and m.group(1) in PAGES else None


def _omit(node: Element, pred) -> int:
    """Remove every descendant matching `pred`, and any wrapper left empty."""
    removed = 0
    for c in list(node.children):
        if isinstance(c, str):
            continue
        if pred(c):
            node.children.remove(c)
            removed += 1
            continue
        before = len(c.children)
        removed += _omit(c, pred)
        # A wrapper that only held the removed note goes with it.
        if before and c.tag == "div" and not any(
            isinstance(x, Element) or x.strip() for x in c.children
        ):
            node.children.remove(c)
    return removed


def _locale_of(path: str) -> str:
    m = re.match(r"^([a-z]{2})-.+\.dc\.html$", os.path.basename(path))
    return m.group(1) if m and m.group(1) in LOCALES else "fr"


def board_parts(path: str):
    """(announce strip, header, page sections, footer) for one artboard,
    with its translation from `translations/` written in, if it has one
    (see localize.py)."""
    a, h, secs, f = _canvas_parts(path)
    stem, loc = _stem_of(path), _locale_of(path)
    if loc == "fr":
        return a, h, secs, f
    chrome = localize.load("chrome", loc)
    if chrome:
        localize.write_text([a, h], chrome["header"], f"translations/chrome/{loc}.json (header)")
        localize.write_text([f], chrome["footer"], f"translations/chrome/{loc}.json (footer)")
    tr = localize.load(stem, loc) if stem else None
    if tr:
        where = f"translations/{stem}/{loc}.json"
        if tr["base"] == "fr":
            fr = _canvas_parts(os.path.join(CANVAS, locale_file(stem, "fr")))
            secs = localize.translated_sections(fr[2], loc, tr["text"], where)
        elif tr["base"] == "own":
            localize.write_text(secs, tr["text"], where)
        else:
            raise SystemExit(f"{where}: base must be \"fr\" or \"own\"")
    return a, h, secs, f


def _canvas_parts(path: str):
    """(announce strip, header, page sections, footer) as the canvas draws them."""
    frame = [c for c in kids(find(parse(path), "x-dc")) if c.tag == "div"][0]
    stem = _stem_of(path)
    for pred, expected in OMIT.get(stem, []):
        got = _omit(frame, pred)
        if os.path.basename(path) == PAGES[stem].board and got != expected:
            raise SystemExit(
                f"{stem}: expected {expected} element(s) to omit ({pred.__name__}), "
                f"found {got}. The artboard changed — update OMIT."
            )
    for pred, expected in MOVES.get(stem, []):
        got = _move_out(frame, pred)
        if os.path.basename(path) == PAGES[stem].board and got != expected:
            raise SystemExit(
                f"{stem}: expected {expected} element(s) to move ({pred.__name__}), "
                f"found {got}. The artboard changed — update MOVES."
            )
    parts = kids(frame)
    footer = parts[-1]
    ch = kids(parts[0])
    # A board can open with the <style> of its drawn illustrations, ahead of
    # the announcement strip. It travels with the first section instead, so the
    # strip and the header keep the positions every other page gives them.
    lead = []
    while ch and ch[0].tag == "style":
        lead.append(ch[0])
        ch = ch[1:]
    if lead:
        ch[2].children[:0] = lead
    # A page drawn on two artboards (Tarifs, 1/2 and 2/2) arrives glued: the
    # first wrapper, the second wrapper, then the footer. The second wrapper
    # opens with a bare spacer standing in for the seam; it carries nothing.
    for extra in parts[1:-1]:
        ch += [
            c for c in kids(extra)
            if not (c.tag == "div" and not kids(c) and _style(c).replace(" ", "") == "height:56px;")
        ]
    return ch[0], ch[1], ch[2:], footer


def page_title(path: str) -> str:
    stem, loc = _stem_of(path), _locale_of(path)
    tr = localize.load(stem, loc) if stem and loc != "fr" else None
    if tr and tr.get("title"):
        return tr["title"]
    el = find(parse(path), "title")
    return text_of(el) if el else ""


def aligned(stem: str):
    """Parse all twelve locales and group them by structure.

    Most pages come out of the canvas with one shape shared by every language,
    and their strings can be zipped by position. Some do not: Turkish puts the
    "to be confirmed" placeholder at the head of a sentence that French ends
    with, which moves a <span> and shifts every slot after it. Forcing those
    into one component is precisely how a translation ends up under the wrong
    heading, so each distinct shape gets its own transcription and the locales
    that share it.

    Returns (groups, text, titles) where a group is (locales, nodes-by-locale)
    and `text` holds every locale's own slot stream, whatever its length.
    """
    parts = {
        loc: board_parts(os.path.join(CANVAS, locale_file(stem, loc)))
        for loc in LOCALES
    }
    whole = {
        loc: [parts[loc][0], parts[loc][1], *parts[loc][2], parts[loc][3]]
        for loc in LOCALES
    }

    shapes: dict[tuple, list[str]] = {}
    for loc in LOCALES:
        sig = tuple(x for n in whole[loc] for x in signature(n))
        shapes.setdefault(sig, []).append(loc)
    # French's group first, so it stays the default variant.
    groups = sorted(shapes.values(), key=lambda g: 0 if "fr" in g else 1)

    text = {loc: [x for n in whole[loc] for x in slots(n)] for loc in LOCALES}
    titles = {
        loc: page_title(os.path.join(CANVAS, locale_file(stem, loc)))
        for loc in LOCALES
    }
    return [(g, {loc: whole[loc] for loc in g}) for g in groups], text, titles


def emit_part(nodes, *, per_locale_nodes, start_i, start_a, offset, hrefs,
              replacer=None, decorate=None, retag=None, name_for=None,
              tokens: set[str] | None = None):
    """Emit `nodes` as JSX whose slot reads are shifted by `offset`."""
    tokens = tokens if tokens is not None else set()
    variants, styles, values = variant_tables(per_locale_nodes, tokens)
    em = Emitter(
        assets=ASSETS,
        resolve_href=resolve_href,
        hrefs=hrefs,
        variants={k + start_a: v for k, v in variants.items()},
        slot_expr=lambda i: f"t[{i - offset}]",
        replace=replacer,
        decorate=decorate,
        retag=retag,
        name_for=name_for,
        image_ratio=image_ratio_matches,
        known_sizes=_SIZES,
    )
    em.tokens = tokens
    em.slot_offset = offset
    em.i, em.a = start_i, start_a
    lines = [ln for n in nodes for ln in em.emit(n, 3)]
    return lines, em, styles, values


def style_rows(styles: list) -> str:
    if not styles:
        return "[]"
    rows = [
        "    { "
        + ", ".join(
            f"{loc}: {{ " + ", ".join(f"{js(k)}: {js(v)}" for k, v in e[loc].items()) + " }"
            for loc in e
        )
        + " },"
        for e in styles
    ]
    return "[\n" + "\n".join(rows) + "\n  ]"


def value_rows(values: list) -> str:
    if not values:
        return "[]"
    rows = [
        "    { " + ", ".join(f"{loc}: {js(e[loc])}" for loc in e) + " },"
        for e in values
    ]
    return "[\n" + "\n".join(rows) + "\n  ]"


BOARD_DIR = "src/app/[lang]/(marketing)/_design"


# --- chrome ------------------------------------------------------------------


def port_chrome(tokens: set[str]) -> None:
    """Header and footer — one pair for the whole site.

    All thirteen artboards draw them identically in all twelve languages, which
    is asserted rather than assumed: if a language ever moved something in the
    header, two headers would be needed and this would say so.
    """
    parts = {
        loc: board_parts(os.path.join(CANVAS, locale_file("Accueil", loc)))
        for loc in LOCALES
    }
    head = {loc: [p[0], p[1]] for loc, p in parts.items()}
    foot = {loc: [p[3]] for loc, p in parts.items()}
    for label, group in (("header", head), ("footer", foot)):
        shapes = {
            tuple(x for n in v for x in signature(n)) for v in group.values()
        }
        if len(shapes) != 1:
            raise SystemExit(
                f"the {label} is not the same shape in every locale; it can no "
                "longer be a single component"
            )

    fr = head["fr"]
    n_head = sum(len(slots(n)) for n in fr)
    n_foot = len(slots(foot["fr"][0]))
    text = {
        loc: [x for n in [p[0], p[1], *p[2], p[3]] for x in slots(n)]
        for loc, p in parts.items()
    }
    a_total = len(attr_stream([parts["fr"][0], parts["fr"][1], *parts["fr"][2],
                               parts["fr"][3]]))

    routes = page_routes("Accueil")
    assert_header_shape(fr[1])
    decorate, check_chrome = chrome_decorator()
    lines, em, styles, values = emit_part(
        fr, per_locale_nodes=head, start_i=0, start_a=0, offset=0,
        hrefs=routes, replacer=chrome_replacer, decorate=decorate,
        retag=header_retag, tokens=tokens,
    )
    n_head_anchors = em.k
    write(f"{BOARD_DIR}/site-header.tsx", chrome_component(
        "SiteHeader", "chrome", lines, em, styles, values,
        extra='import { LocaleSwitch } from "./locale-switch";\n'
        'import { HeaderShell } from "./header-shell";',
        src="Main.dc.html — header; identical on every artboard",
    ))

    foot_i = len(text["fr"]) - n_foot
    flines, fem, fstyles, fvalues = emit_part(
        foot["fr"], per_locale_nodes=foot,
        start_i=foot_i, start_a=a_total - len(attr_stream(foot["fr"])),
        offset=foot_i,
        hrefs=routes[len(routes) - len(anchors(foot["fr"])):],
        replacer=chrome_replacer, decorate=decorate, tokens=tokens,
    )
    check_chrome()
    # The blog is not in the canvas: its link (French, once an article is
    # published) goes under the FAQ's.
    faq = next(i for i, l in enumerate(flines) if 'sitePath(lang, "/faq")' in l)
    end = next(i for i in range(faq, len(flines)) if flines[i].strip() == "</Link>")
    indent = flines[end][: len(flines[end]) - len(flines[end].lstrip())]
    flines.insert(end + 1, f"{indent}<BlogLink lang={{lang}} />")
    write(f"{BOARD_DIR}/site-footer.tsx", chrome_component(
        "SiteFooter", "chromeFooter", flines, fem, fstyles, fvalues,
        extra='import { LocaleRow } from "./locale-switch";\n'
        'import { BlogLink } from "../blog/_link";',
        src="Main.dc.html — footer; identical on every artboard",
    ))

    write(f"{BOARD_DIR}/content/chrome.ts", chrome_content(
        "chrome", "*-Accueil.dc.html (header)",
        {loc: text[loc][:n_head] for loc in LOCALES}, styles, values,
    ))
    write(f"{BOARD_DIR}/content/chromeFooter.ts", chrome_content(
        "chromeFooter", "*-Accueil.dc.html (footer)",
        {loc: text[loc][len(text[loc]) - n_foot:] for loc in LOCALES},
        fstyles, fvalues,
    ))
    print(f"  chrome: header {n_head} strings, footer {n_foot} strings, "
          f"{len(LOCALES)} locales")


def chrome_content(name, src, text, styles, values) -> str:
    rows = "\n".join(
        f"    {loc}: [\n      " + ",\n      ".join(js(x) for x in text[loc]) + ",\n    ],"
        for loc in LOCALES
    )
    return (
        BANNER.format(src=src)
        + 'import type { CSSProperties } from "react";\n'
        + 'import type { Locale } from "@/lib/i18n/config";\n\n'
        + f"export const {name} = {{\n"
        + "  text: {\n" + rows + "\n  } as Record<Locale, readonly string[]>,\n"
        + "  styles: " + style_rows(styles) + " as Record<Locale, CSSProperties>[],\n"
        + "  values: " + value_rows(values) + " as Record<Locale, string>[],\n"
        + "};\n"
    )


SITE_PATH_IMPORT = 'import { sitePath } from "@/lib/i18n/site-paths";'


def site_path_import(lines) -> list[str]:
    return [SITE_PATH_IMPORT] if any("sitePath(" in ln for ln in lines) else []


def chrome_component(name, key, lines, em, styles, values, *, extra, src) -> str:
    imports = []
    if em.needs_link:
        imports.append('import Link from "next/link";')
    imports.append('import type { Locale } from "@/lib/i18n/config";')
    imports.extend(site_path_import(lines))
    imports.append(f'import {{ {key} as content }} from "./content/{key}";')
    imports.append(extra)
    reads = ["  const t = content.text[lang];"]
    if styles:
        reads.append("  const s = content.styles;")
    if values:
        reads.append("  const v = content.values;")
    return (
        BANNER.format(src=src)
        + BOARD_DOC.format(content=f"./content/{key}.ts")
        + "\n\n"
        + "\n".join(imports)
        + "\n\n"
        + f"export function {name}({{ lang }}: {{ lang: Locale }}) {{\n"
        + "\n".join(reads)
        + "\n\n  return (\n    <>\n"
        + "\n".join("      " + ln for ln in lines)
        + "\n    </>\n  );\n}\n"
    )


# --- pages -------------------------------------------------------------------


def port_page(stem: str, tokens: set[str]) -> None:
    page = PAGES[stem]
    groups, text, titles = aligned(stem)

    variants = []
    for locs, nodes in groups:
        tag = locs[0]
        decorate, check_decorations = decorator_for(stem, tag)
        retag, check_components = component_for(stem)
        name_for, check_names = field_namer(stem)
        tag = locs[0]
        primary = nodes[tag]
        routes = group_routes(stem, nodes)
        sections = {loc: n[2:-1] for loc, n in nodes.items()}
        start_i = sum(len(slots(n)) for n in primary[:2])
        start_a = len(attr_stream(primary[:2]))

        lines, em, styles, values = emit_part(
            sections[tag], per_locale_nodes=sections,
            start_i=start_i, start_a=start_a, offset=start_i,
            hrefs=routes[len(anchors(primary[:2])):],
            decorate=decorate,
            retag=retag,
            name_for=name_for,
            tokens=tokens,
        )
        check_decorations()
        check_components()
        check_names()
        # Ids are read back out of what was actually emitted, not out of the
        # artboard: several of them are added by the decorations above, and a
        # guard that checked the input rather than the output would pass while
        # shipping a link to nothing.
        check_fragments(
            stem,
            routes,
            set(re.findall(r'id="([^"]+)"', "\n".join(lines))),
            element_ids(_whole("Accueil", "fr")),
        )
        variants.append((tag, locs, lines, em, styles, values))

    write(f"{BOARD_DIR}/boards/{page.key}/index.tsx", board_index(page, variants))
    for tag, locs, lines, em, styles, values in variants:
        write(f"{BOARD_DIR}/boards/{page.key}/{tag}.tsx",
              board_variant(page, tag, locs, lines, em, styles, values,
                            imports=component_imports(stem, em.components)))

    # A shape that no longer exists (a language that now follows French) must
    # not linger as a dead board that still carries the old copy.
    keep = {"index.tsx", *(f"{tag}.tsx" for tag, *_ in variants)}
    folder = os.path.join(ROOT, BOARD_DIR, "boards", page.key)
    for name in os.listdir(folder):
        if name.endswith(".tsx") and name not in keep:
            os.remove(os.path.join(folder, name))
            print(f"  removed stale board {page.key}/{name}")

    body = {}
    for tag, locs, *_ in variants:
        primary = groups[[g[0] for g in groups].index(locs)][1][tag]
        start_i = sum(len(slots(n)) for n in primary[:2])
        for loc in locs:
            end_i = len(text[loc]) - len(slots(groups[[g[0] for g in groups].index(locs)][1][loc][-1]))
            body[loc] = text[loc][start_i:end_i]
    body["fr"] = apply_fr_text(stem, body["fr"])
    body = apply_rewrites(stem, body)

    write(f"{BOARD_DIR}/content/{page.key}.ts",
          page_content(page, body, titles, variants))

    shapes = " + ".join(f"{tag}({len(locs)})" for tag, locs, *_ in variants)
    print(f"  {stem:<18} -> {page.key:<10} {len(variants)} shape(s) [{shapes}], "
          f"{len(body['fr'])} strings")


def board_index(page, variants) -> str:
    if len(variants) == 1:
        tag = variants[0][0]
        return (
            BANNER.format(src=page.board)
            + f'export {{ {page.comp} }} from "./{tag}";\n'
        )
    others = [v for v in variants if v[0] != variants[0][0]]
    imports = "\n".join(
        f'import {{ {page.comp}{v[0].upper()} }} from "./{v[0]}";' for v in variants
    )
    table = ", ".join(
        f"{loc}: {page.comp}{v[0].upper()}" for v in others for loc in v[1]
    )
    return (
        BANNER.format(src=page.board)
        + "/*\n"
        + " * Some languages do not have the same shape as French. Turkish puts\n"
        + " * the placeholder at the head of a sentence French ends with, which\n"
        + " * moves a <span> and shifts every string after it, so it is\n"
        + " * transcribed separately rather than bent into one component.\n"
        + " */\n\n"
        + 'import type { Locale } from "@/lib/i18n/config";\n'
        + imports
        + "\n\nconst BY_LOCALE: Partial<Record<Locale, typeof "
        + f"{page.comp}{variants[0][0].upper()}>> = {{ {table} }};\n\n"
        + f"export function {page.comp}({{ lang }}: {{ lang: Locale }}) {{\n"
        + f"  const Board = BY_LOCALE[lang] ?? {page.comp}{variants[0][0].upper()};\n"
        + "  return <Board lang={lang} />;\n}\n"
    )


def board_variant(page, tag, locs, lines, em, styles, values, *, imports=()) -> str:
    name = page.comp if len(locs) == len(LOCALES) else f"{page.comp}{tag.upper()}"
    extra = list(imports)
    imports = []
    if em.needs_link:
        imports.append('import Link from "next/link";')
    imports.append('import type { Locale } from "@/lib/i18n/config";')
    imports.extend(site_path_import(lines))
    imports.append(f'import {{ {page.key} as content }} from "../../content/{page.key}";')
    imports.extend(extra)
    reads = ["  const t = content.text[lang];"]
    if styles:
        reads.append(f"  const s = content.{tag}Styles;")
    if values:
        reads.append(f"  const v = content.{tag}Values;")
    note = (
        ""
        if len(locs) == len(LOCALES)
        else f" *\n * Locales using this shape: {', '.join(locs)}.\n"
    )
    return (
        BANNER.format(src=f"{tag}-{page.stem}.dc.html (and {len(locs) - 1} more)")
        + BOARD_DOC.format(content=f"../../content/{page.key}.ts")[:-3]
        + note
        + " */\n\n"
        + "\n".join(imports)
        + "\n\n"
        + f"export function {name}({{ lang }}: {{ lang: Locale }}) {{\n"
        + "\n".join(reads)
        + "\n\n  return (\n    <>\n"
        + "\n".join("      " + ln for ln in lines)
        + "\n    </>\n  );\n}\n"
    )


def page_content(page, body, titles, variants) -> str:
    rows = "\n".join(
        f"    {loc}: [\n      " + ",\n      ".join(js(x) for x in body[loc]) + ",\n    ],"
        for loc in LOCALES
    )
    extra = ""
    for tag, locs, lines, em, styles, values in variants:
        extra += (
            f"  {tag}Styles: " + style_rows(styles)
            + " as Record<Locale, CSSProperties>[],\n"
            + f"  {tag}Values: " + value_rows(values)
            + " as Record<Locale, string>[],\n"
        )
        if em.disclosures:
            # [question from, answer from, end) slots of each open/close
            # question, for structured data (the FAQ page's FAQPage).
            extra += (
                f"  {tag}Disclosures: ["
                + ", ".join(f"[{a}, {b}, {c}]" for a, b, c in em.disclosures)
                + "] as readonly (readonly [number, number, number])[],\n"
            )
    return (
        BANNER.format(src=page.board)
        + "//\n"
        + "// Position is the contract: within one locale, index n names the\n"
        + "// same slot as it does in every other locale that shares its shape.\n"
        + 'import type { CSSProperties } from "react";\n'
        + 'import type { Locale } from "@/lib/i18n/config";\n\n'
        + f"export const {page.key} = {{\n"
        + "  title: { "
        + ", ".join(f"{loc}: {js(titles[loc])}" for loc in LOCALES)
        + " } as Record<Locale, string>,\n"
        + "  description: { "
        + ", ".join(f"{loc}: {js(lead_paragraph(body[loc]))}" for loc in LOCALES)
        + " } as Record<Locale, string>,\n"
        + "  text: {\n" + rows + "\n  } as Record<Locale, readonly string[]>,\n"
        + extra
        + "};\n"
    )


if __name__ == "__main__":
    targets = sys.argv[1:] or list(PAGES)
    tokens: set[str] = set()
    port_chrome(tokens)
    for stem in targets:
        if stem not in PAGES:
            raise SystemExit(f"unknown page {stem!r}; known: {', '.join(PAGES)}")
        port_page(stem, tokens)
    check_tokens(tokens)
    print(f"  {len(tokens)} responsive tokens, all defined in {STYLESHEET}")
