import logging
import math

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Exists, OuterRef, Prefetch, Subquery
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.text import slugify
from PIL import Image

from config.base_models import BaseModel

from . import covers
from .rendering import render_markdown

logger = logging.getLogger(__name__)

WORDS_PER_MINUTE = 200


def estimate_read_time(text):
    """Minutes to read a text at an average pace, never less than one."""
    return max(1, math.ceil(len(text.split()) / WORDS_PER_MINUTE))


def content_language():
    """Language of the content to show: posts exist in Spanish and English, anything else falls back to English."""
    return 'es' if translation.get_language() == 'es' else 'en'


def normalized_text(text):
    """A text as forms send it back: browsers turn line breaks into CRLF and Django's form fields strip the ends."""
    return (text or '').replace('\r\n', '\n').strip()


class TranslatedFieldsMixin:
    """For models that store each translatable field twice, as `<field>_es` and `<field>_en`."""

    def translated(self, field):
        return getattr(self, f'{field}_{content_language()}')


class CategoryQuerySet(models.QuerySet):
    def with_published_posts(self):
        """
        Categories readers can see: those with at least one published post. Empty ones stay in the admin, ready
        for future posts, and show up on their own once one is published. `latest_post` is the newest one's date.
        """
        return self._with_posts(Post.objects.published())

    def with_indexable_posts(self):
        """
        Categories worth offering to search engines: those with at least one published post that isn't kept out of
        search results. A category whose posts are all noindex is still shown to readers, but not to them.
        """
        return self._with_posts(Post.objects.indexable())

    def _with_posts(self, posts):
        posts = posts.filter(category=OuterRef('pk'))
        # Filtered on Exists rather than on the date: a post published without save() (a bulk update) has none
        newest = posts.order_by('-published_at').values('published_at')[:1]
        return self.annotate(latest_post=Subquery(newest)).filter(Exists(posts))

    def with_latest_posts(self, count):
        """Gives each category a `latest_posts` list: its newest published posts, at most `count`, in one query."""
        posts = Post.objects.published().order_by('-published_at')[:count]
        return self.prefetch_related(Prefetch('posts', queryset=posts, to_attr='latest_posts'))


class Category(TranslatedFieldsMixin, BaseModel):
    name_es = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120, unique=True)
    color = models.CharField(max_length=120)
    # Deleting a category moves the ones inside it to the top level. The field used to be `sub_category` and its
    # column keeps that name: renaming the column would break the code still running while a deploy migrates.
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        related_name='children',
        null=True,
        blank=True,
        db_column='sub_category_id',
        help_text='The broader category this one is part of, if any.',
    )

    objects = CategoryQuerySet.as_manager()

    def __str__(self):
        return self.name()

    def clean(self):
        # A category can't be inside itself, directly or through the ones above it. Remembering the ones already
        # seen also stops the walk at a loop saved some other way.
        seen = {self.pk}
        ancestor = self.parent
        while ancestor is not None:
            if ancestor.pk in seen:
                raise ValidationError({'parent': "A category can't be inside itself."})
            seen.add(ancestor.pk)
            ancestor = ancestor.parent

    def name(self):
        return self.translated('name')

    def get_absolute_url(self):
        return reverse('blog:category-detail', kwargs={'slug': self.slug})


class PostQuerySet(models.QuerySet):
    def published(self):
        """
        The posts readers can see, and the site's one definition of "published": every page, feed and list of posts
        starts here. Drafts stay in the admin and, for staff, in the API.
        """
        return self.filter(is_published=True)

    def indexable(self):
        """
        The published posts search engines are pointed to: all but those kept out of search results (noindex). The
        sitemap and the links between posts start here, so they don't send crawlers to pages that ask not to be
        indexed. Empty `noindex` (rows from before the field) means indexed.
        """
        return self.published().exclude(noindex=True)


class Post(TranslatedFieldsMixin, BaseModel):
    slug = models.SlugField(max_length=120, unique=True)
    title_es = models.CharField(max_length=60)
    title_en = models.CharField(max_length=60)
    body_es = models.TextField()
    body_en = models.TextField()
    description_es = models.CharField(max_length=160)
    description_en = models.CharField(max_length=160)
    cover = models.ImageField(upload_to='images/', blank=True, null=True)
    # The cover at each size in blog/covers.py: {'source': the cover they were made from, 'paths': {size: path}}
    cover_sizes = models.JSONField(default=dict, editable=False)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, related_name='posts', null=True, blank=True)
    # Minutes, worked out from the text on every save
    read_time = models.IntegerField(default=1, editable=False)

    is_published = models.BooleanField(default=False)
    # When readers first got the post, which is not when it was created: draft_article saves drafts that may be
    # rewritten for weeks. Set on the first publication; unpublishing keeps it, so a post taken down to fix it comes
    # back with its date and its place in the lists, and feed readers don't show it again as new.
    published_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Set when the post is first published. Change it only to correct the date readers see.',
    )

    # "In short": two or three sentences above the body (what, for whom, the result with a number), the first plain
    # statement search engines and AI assistants lift from the page. Optional: without it the block isn't shown.
    # Nullable (DJ001 on purpose): on SQLite a NOT NULL column makes the migration rebuild the table while the old
    # workers still run, a nullable one only adds columns (blog/migrations/0010). Empty and None both mean none. Left
    # out of CONTENT_FIELDS: it restates the body, so adding one doesn't make the post "updated".
    summary_es = models.TextField(  # noqa: DJ001
        null=True, blank=True, help_text='"En resumen": 2–3 sentences above the body.'
    )
    summary_en = models.TextField(  # noqa: DJ001
        null=True, blank=True, help_text='"In short": 2–3 sentences above the body.'
    )

    # Kept out of search results (a robots noindex, and left out of the sitemap) but still reachable by its address:
    # for posts off what the site is about. Nullable, so adding it only added a column (blog/migrations/0009); empty
    # means no. The admin shows it as a checkbox.
    noindex = models.BooleanField(
        null=True,
        blank=True,
        help_text='Keep this post out of search results. It stays published and reachable by its address.',
    )
    # When its title, description or body last changed, in either language: what readers and search engines are told
    # as its update date. `updated` moves on any save (a category, a cover, publishing), this one only with the text.
    content_updated = models.DateTimeField(null=True, blank=True, editable=False)

    objects = PostQuerySet.as_manager()

    # The fields whose change makes the post "updated"
    CONTENT_FIELDS = ('title_es', 'title_en', 'description_es', 'description_en', 'body_es', 'body_en')

    def __str__(self):
        return self.slug

    def save(self, *args, **kwargs):
        now = timezone.now()
        update_fields = kwargs.get('update_fields')
        # The only place slugs are made, whether a post comes from the admin, the API or draft_article
        if not self.slug:
            self.slug = self.unique_slug(self.title_en or self.title_es)
        # Both languages show the same figure, so use the longer text
        self.read_time = max(estimate_read_time(self.body_en), estimate_read_time(self.body_es))
        # Likewise the publication date, on the first save that publishes the post
        if self.is_published and self.published_at is None:
            self.published_at = now
            if update_fields is not None:
                update_fields = kwargs['update_fields'] = {*update_fields, 'published_at'}
        # Empty means no (the column is nullable only so adding it didn't rebuild the table)
        if self.noindex is None:
            self.noindex = False
            if update_fields is not None:
                update_fields = kwargs['update_fields'] = {*update_fields, 'noindex'}
        if self.content_changed(update_fields):
            self.content_updated = now
            if update_fields is not None:
                kwargs['update_fields'] = {*update_fields, 'content_updated'}

        super().save(*args, **kwargs)

        # After saving, so a new upload is already in storage under its final name. Covers the admin, the API and
        # draft_article alike, and does nothing while the cover stays the same.
        if self.cover_sizes.get('source', '') != (self.cover.name or ''):
            self.update_cover_sizes()

    def content_changed(self, update_fields=None):
        """Whether saving now changes the title, description or body (a new post has them all new)."""
        if update_fields is not None and not set(update_fields) & set(self.CONTENT_FIELDS):
            return False
        if self._state.adding or self.content_updated is None:
            return True
        stored = Post.objects.filter(pk=self.pk).values(*self.CONTENT_FIELDS).first()
        return stored is None or any(
            normalized_text(stored[field]) != normalized_text(getattr(self, field)) for field in self.CONTENT_FIELDS
        )

    @property
    def content_modified(self):
        """
        When readers last got new content: the content's last change, but never before the publication, since edits
        to a draft are part of what was first published.
        """
        dates = [date for date in [self.content_updated, self.published_at] if date is not None]
        return max(dates) if dates else self.updated

    @property
    def shows_updated_date(self):
        """Whether the post says it was updated: only when its content changed on a later day than it came out."""
        if self.published_at is None or self.content_updated is None:
            return False
        return timezone.localdate(self.content_updated) > timezone.localdate(self.published_at)

    def update_cover_sizes(self):
        """Makes the cover at every size, deletes the sizes of the previous cover and records the new ones."""
        old_paths = set(self.cover_sizes.get('paths', {}).values())
        self.cover_sizes = {}
        if self.cover:
            try:
                self.cover_sizes = {'source': self.cover.name, 'paths': covers.make_sizes(self.cover, self.slug)}
            except (OSError, Image.DecompressionBombError):
                # An image Pillow can't read or a missing file: the post keeps working with the original cover
                logger.exception('Could not make the sizes of the cover %s', self.cover.name)
        for path in old_paths - set(self.cover_sizes.get('paths', {}).values()):
            self.cover.storage.delete(path)
        Post.objects.filter(pk=self.pk).update(cover_sizes=self.cover_sizes)

    def get_absolute_url(self):
        return reverse('blog:post-detail', kwargs={'slug': self.slug})

    @classmethod
    def unique_slug(cls, title):
        base_slug = slugify(title)
        slug = base_slug
        counter = 1

        while cls.objects.filter(slug=slug).exists():
            slug = f'{base_slug}-{counter}'
            counter += 1

        return slug

    @property
    def cover_urls(self):
        """The cover's URL at each size, by name. The original stands in for any size that couldn't be made."""
        names = [*covers.SIZES, 'social']
        if not self.cover:
            return dict.fromkeys(names, '')
        paths = self.cover_sizes.get('paths', {})
        return {name: self.cover.storage.url(paths[name]) if name in paths else self.cover.url for name in names}

    def title(self):
        return self.translated('title')

    def description(self):
        return self.translated('description')

    def summary(self):
        """The "In short" block in the page's language, or '' when the post has none."""
        return normalized_text(self.translated('summary'))

    def rendered_body(self):
        return render_markdown(self.translated('body'))
