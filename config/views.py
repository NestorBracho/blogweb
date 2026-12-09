"""Views for the whole site: the server error page."""

from django.conf import settings
from django.http import HttpResponseServerError
from django.template import loader
from django.views.decorators.csrf import requires_csrf_token


@requires_csrf_token
def server_error(request, template_name='500.html'):
    """Django's own 500 view, with one thing more: CLIO_URL, so "Ask Clio" can open the chat.

    Like Django's, it renders with no request and no context processors, so nothing here can touch the database or
    whatever just failed. The chat talks to Clio from the browser, so it works while this site is broken.
    """
    template = loader.get_template(template_name)
    return HttpResponseServerError(template.render({'clio_url': settings.CLIO_URL}))
