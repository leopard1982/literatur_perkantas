"""SEO Litanas (Literatur Perkantas Nasional): meta tag, Open Graph, Twitter Card, JSON-LD, canonical.

Default per halaman diberikan oleh context processor `seo_defaults`; halaman dinamis (buku, blog)
menimpanya lewat block `seo_*` di template masing-masing.
"""
import json

from django.conf import settings
from django.templatetags.static import static
from django.utils.html import strip_tags
from django.utils.text import Truncator

SITE_NAME = "Litanas"
SITE_FULL_NAME = "Literatur Perkantas Nasional (Litanas)"
DEFAULT_DESCRIPTION = (
    "Litanas — toko & perpustakaan e-book Kristen dari Perkantas. Baca buku rohani, renungan, dan "
    "coretan pena secara online di web maupun aplikasi mobile, aman dan terjangkau."
)
DEFAULT_KEYWORDS = (
    "litanas, literatur perkantas, perkantas, e-book kristen, buku rohani, buku kristen online, "
    "toko buku kristen, renungan harian, baca buku online, ebook perkantas"
)

# url_name -> (judul, deskripsi). Halaman dinamis memakai block di template.
PAGES = {
    "main_page": (
        "Litanas — E-book Kristen & Buku Rohani Perkantas Online",
        DEFAULT_DESCRIPTION,
    ),
    "all_book_view": (
        "Katalog E-book Kristen & Buku Rohani",
        "Jelajahi katalog e-book Kristen dan buku rohani Perkantas di Litanas. Preview gratis, "
        "bayar mudah, langsung baca di web dan aplikasi mobile.",
    ),
    "all_blogs_view": (
        "Coretan Pena — Renungan & Kisah Buku",
        "Kumpulan renungan, kisah buku, dan coretan pena dari komunitas Litanas untuk memperkaya "
        "pertumbuhan iman Anda.",
    ),
    "blog_list": (
        "Blog & Pengumuman",
        "Berita, pengumuman, dan tulisan terbaru dari tim Literatur Perkantas Nasional.",
    ),
    "tentang_kami": (
        "Tentang Kami — Literatur Perkantas Nasional",
        "Kenali Litanas, pelayanan literatur Perkantas yang menghadirkan buku Kristen berkualitas "
        "dalam bentuk e-book untuk mahasiswa, alumni, dan gereja.",
    ),
    "melakukan_donasi": (
        "Donasi — Dukung Pelayanan Litanas",
        "Dukung pelayanan literatur Kristen Litanas melalui donasi. Setiap dukungan membantu "
        "menghadirkan buku rohani bagi lebih banyak orang.",
    ),
}

# Halaman pribadi / transaksional / utilitas: jangan diindeks.
NOINDEX = {
    "baca_buku", "baca_buku_koleksi", "semua_buku_koleksi", "logout_user", "reset_password",
    "verify_link_lupa_password", "verify_link_pendaftaran", "add_wish_list", "del_wish_list",
    "test123", "add_cart_list", "cart_view", "del_cart_list", "change_cart_status",
    "list_inbox_message", "delete_inbox_message", "payment_process", "profile_view",
    "ganti_password_page", "profile_update", "list_payment", "download_invoice",
    "pencarian_info", "delete_blog_comment", "delete_book_comment",
}


def site_root():
    return getattr(settings, "SITE_URL", "https://literatur.leopardos.tech/").rstrip("/")


def absolute_url(path_or_url):
    if not path_or_url:
        return ""
    if path_or_url.startswith(("http://", "https://")):
        return path_or_url
    return site_root() + "/" + path_or_url.lstrip("/")


def logo_image():
    return absolute_url(static("images/main-logo.png"))


def default_image():
    return absolute_url(static("images/og-default.jpg"))


def clean_text(value, limit=160):
    """Buang HTML & spasi berlebih lalu potong untuk meta description."""
    text = " ".join(strip_tags(value or "").split())
    return Truncator(text).chars(limit, truncate="…")


def book_description(book, limit=160):
    """Sinopsis bila cukup panjang; bila kosong/pendek, susun deskripsi unik dari data buku."""
    text = clean_text(book.sinopsis or book.deskripsi, limit)
    if len(text) >= 80:
        return text
    parts = [f"E-book \"{book.judul}\" karya {book.pengarang}"]
    try:
        parts.append(f"kategori {book.kategori.nama}")
    except Exception:
        pass
    if book.halaman:
        parts.append(f"{book.halaman} halaman")
    base = ", ".join(parts) + ". Baca preview gratis dan beli di Litanas, bisa dibaca di web maupun aplikasi mobile."
    if text:
        base = text.rstrip(".…") + ". " + base
    return clean_text(base, limit)


def book_cover_url(book):
    return absolute_url(f"/media/extract/pdf_full/{book.id}/1.jpg")


def media_url(field):
    try:
        return absolute_url(field.url) if field else ""
    except ValueError:
        return ""


def dumps(data):
    # Aman di dalam <script>: cegah penutupan tag lebih awal.
    out = json.dumps(data, ensure_ascii=False)
    for ch, esc in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"), ("\u2028", "\\u2028"), ("\u2029", "\\u2029")):
        out = out.replace(ch, esc)
    return out


def organization_jsonld():
    return [
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": SITE_FULL_NAME,
            "alternateName": "Litanas",
            "url": site_root() + "/",
            "logo": logo_image(),
            "description": DEFAULT_DESCRIPTION,
        },
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": SITE_NAME,
            "alternateName": SITE_FULL_NAME,
            "url": site_root() + "/",
            "inLanguage": "id-ID",
        },
    ]


def breadcrumb_jsonld(items):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": absolute_url(url)}
            for i, (name, url) in enumerate(items, 1)
        ],
    }


def book_jsonld(book, url):
    price = book.price
    try:
        sale = book.onsalebook
        if sale.is_active:
            price = int(sale.nett_price)
    except Exception:
        pass
    data = {
        "@context": "https://schema.org",
        "@type": "Book",
        "name": book.judul,
        "author": {"@type": "Person", "name": book.pengarang},
        "bookFormat": "https://schema.org/EBook",
        "inLanguage": "id",
        "url": url,
        "image": book_cover_url(book),
        "description": book_description(book, 300),
        "publisher": {"@type": "Organization", "name": SITE_FULL_NAME},
        "offers": {
            "@type": "Offer",
            "url": url,
            "priceCurrency": "IDR",
            "price": str(price),
            "availability": "https://schema.org/InStock" if book.is_active else "https://schema.org/OutOfStock",
        },
    }
    if book.isbn:
        data["isbn"] = book.isbn
    if book.halaman:
        data["numberOfPages"] = book.halaman
    try:
        data["genre"] = book.kategori.nama
    except Exception:
        pass
    return data


def article_jsonld(title, body, url, image, author, published, modified):
    data = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": Truncator(title).chars(110),
        "description": clean_text(body, 200),
        "mainEntityOfPage": url,
        "image": image or default_image(),
        "author": {"@type": "Person", "name": author or SITE_NAME},
        "publisher": {
            "@type": "Organization",
            "name": SITE_FULL_NAME,
            "logo": {"@type": "ImageObject", "url": logo_image()},
        },
        "inLanguage": "id",
    }
    if published:
        data["datePublished"] = published.isoformat()
    if modified:
        data["dateModified"] = modified.isoformat()
    return data


def seo_defaults(request):
    """Context processor: nilai SEO bawaan sesuai halaman."""
    match = getattr(request, "resolver_match", None)
    name = match.url_name if match else ""
    path = request.path
    if path.startswith("/cms/") or path.startswith("/api/"):
        return {"seo": {"noindex": True, "title": SITE_NAME, "description": DEFAULT_DESCRIPTION,
                        "canonical": "", "image": default_image(), "keywords": DEFAULT_KEYWORDS,
                        "site_name": SITE_NAME}}
    title, desc = PAGES.get(name, (SITE_FULL_NAME, DEFAULT_DESCRIPTION))
    return {
        "seo": {
            "title": title,
            "description": desc,
            "keywords": DEFAULT_KEYWORDS,
            "canonical": absolute_url(path),  # tanpa query string: hindari duplikat ?page= dll
            "image": default_image(),
            "noindex": name in NOINDEX or (match is None),
            "site_name": SITE_NAME,
            "home": name == "main_page",
        }
    }
