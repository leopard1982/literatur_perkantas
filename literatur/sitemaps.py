from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import BlogPost, Blogs, Books


class StaticViewSitemap(Sitemap):
    protocol = "https"
    priority = 0.7
    changefreq = "weekly"

    def priority(self, item):
        return 1.0 if item == "main_page" else 0.7

    def items(self):
        return [
            "main_page",
            "all_book_view",
            "all_blogs_view",
            "blog_list",
            "tentang_kami",
            "melakukan_donasi",
        ]

    def location(self, item):
        return reverse(item)


class BookSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Books.objects.filter(is_active=True).order_by("-updated_at").only("id", "updated_at")

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("sinopsis_buku", args=[obj.id])


class BlogSitemap(Sitemap):
    protocol = "https"
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return Blogs.objects.filter(is_active=True).order_by("-updated_at").only("id", "updated_at")

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("detail_blog", args=[obj.id])


class BlogPostSitemap(Sitemap):
    protocol = "https"
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return BlogPost.objects.filter(is_archived=False).order_by("-updated_at").only("id", "updated_at")

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("blog_detail", args=[obj.id])
