from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from blog.models import Category, Post, content_language


def years_of_experience(today=None):
    """Whole years since his career started (settings.OWNER_CAREER_START), for "more than N years"."""
    # The site's date (TIME_ZONE), not the server's
    start, today = settings.OWNER_CAREER_START, today or timezone.localdate()
    return today.year - start.year - ((today.month, today.day) < (start.month, start.day))


# What search results and link previews show for the home and for pages without a description of their own; the
# home's structured data says the same (config/structured_data.py). Written in docs/home-cases.md, at its full length.
SITE_DESCRIPTION = _(
    '%(role)s with more than %(years)s years building web platforms with Python and Django. Three years for the World '
    'Bank Group; now freelance, with AI agent-driven development.'
)


def site_description():
    """The site's description in the active language."""
    return SITE_DESCRIPTION % {'role': settings.OWNER_ROLE, 'years': years_of_experience()}


def owner(request):
    # Personal contact details live in .env so they never end up in the public repo
    return {
        'owner': {
            'role': settings.OWNER_ROLE,
            'email': settings.OWNER_EMAIL,
            'phone': settings.OWNER_PHONE,
            'location': settings.OWNER_LOCATIONS[content_language()],
            'years': years_of_experience(),
            'description': site_description(),
            'github_url': settings.OWNER_GITHUB_URL,
            'linkedin_url': settings.OWNER_LINKEDIN_URL,
        }
    }


def newsletter(request):
    return {'newsletter_enabled': settings.NEWSLETTER_ENABLED}


def assistant(request):
    return {'clio_url': settings.CLIO_URL}


def sidebar(request):
    return {
        # On every page, so only what search engines are pointed to: posts and categories kept out of results stay
        # reachable from the blog's list, not linked site-wide
        'categories': Category.objects.with_indexable_posts().order_by('-latest_post'),
        # The home's "From the blog" (and the 500 page's footer): one queryset, so one query per page
        'latest_posts': Post.objects.indexable().order_by('-published_at')[:3],
    }
