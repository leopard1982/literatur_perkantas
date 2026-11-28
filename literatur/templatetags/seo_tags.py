from django import template
from django.utils.safestring import mark_safe

from .. import seo

register = template.Library()


def _tag(data):
    return mark_safe(f'<script type="application/ld+json">{seo.dumps(data)}</script>')


@register.simple_tag
def jsonld_organization():
    return mark_safe("".join(_tag(d) for d in seo.organization_jsonld()))


@register.simple_tag
def jsonld_book(book, request):
    url = seo.absolute_url(request.path)
    crumbs = [("Beranda", "/"), ("Semua Buku", "/books/"), (book.judul, request.path)]
    return mark_safe(_tag(seo.book_jsonld(book, url)) + _tag(seo.breadcrumb_jsonld(crumbs)))


@register.simple_tag
def jsonld_blog(blog, request):
    url = seo.absolute_url(request.path)
    data = seo.article_jsonld(
        blog.header, blog.body, url, seo.media_url(blog.image),
        getattr(blog.author, "get_full_name", lambda: "")() or blog.author.username,
        blog.created_at, blog.updated_at,
    )
    crumbs = [("Beranda", "/"), ("Coretan Pena", "/pena/"), (blog.header, request.path)]
    return mark_safe(_tag(data) + _tag(seo.breadcrumb_jsonld(crumbs)))


@register.simple_tag
def jsonld_post(post, request):
    url = seo.absolute_url(request.path)
    data = seo.article_jsonld(
        post.judul, post.isi, url, seo.media_url(post.cover), post.pengarang,
        post.created_at, post.updated_at,
    )
    crumbs = [("Beranda", "/"), ("Blog", "/blogs/"), (post.judul, request.path)]
    return mark_safe(_tag(data) + _tag(seo.breadcrumb_jsonld(crumbs)))


@register.simple_tag
def seo_excerpt(text, limit=160):
    return seo.clean_text(text, limit)


@register.simple_tag
def seo_book_cover(book):
    return seo.book_cover_url(book)


@register.simple_tag
def seo_media(field):
    return seo.media_url(field)


@register.simple_tag
def seo_book_description(book, limit=160):
    return seo.book_description(book, limit)
