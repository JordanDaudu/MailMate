"""D2: control what the rendered answer can make the browser load (XSS lecture).

The lecture's defenses against XSS are layers: encode output for its context,
sanitize HTML with a real parser and an allow-list, keep dangerous sinks
reviewed, and add a strict, nonce-based Content Security Policy as a second
line. MailMate's answers are written by a model that may have read an
attacker's email, so the answer is untrusted output.

Two layers already protect every configuration and are NOT part of D2
(web/app.py): markdown-it encodes text and attributes for their context and
renders no raw HTML, so a model cannot inject markup or script; and no link is
ever rendered (a clicked link is a navigation, which no CSP directive can
restrict). What raw-HTML escaping cannot stop is a valid Markdown image: no
code runs, yet the browser requests the image's URL as soon as the answer is
shown, and the URL can carry data. D2 adds two things against that:

1. An approved-image list, applied while markdown-it renders: an image whose
   address is not exactly one of APPROVED_IMAGES becomes a fixed text note,
   so no request is ever made for it. The check runs on markdown-it's parsed
   token (after it has resolved reference-style images and normalised the
   URL), and the HTML is produced once: no regular expressions, no second
   parse. Exact match on the whole address means a query string, a fragment,
   another host or port, a scheme or an encoding variant is not approved.
2. A second, strict Content-Security-Policy for the page, on top of the
   always-on one. Browsers enforce every policy they receive, so adding this
   one can only tighten the page, never loosen containment. Its img-src
   'self' narrows images from any port on this computer to MailMate itself;
   its nonce-based script-src (lecture slide 23) stops any script that the
   page did not issue. The nonce protects scripts only; it does nothing
   against an image request, which is why layer 1 and img-src exist.

Limits: an allow-list decides where a request may go, not what it carries;
only exact, fixed addresses (no query, no variable path) keep an approved image
from carrying data. D2 cannot judge the answer's text (the model can still
write a secret as plain text), and a CSP restricts what the browser loads,
not what the user does.
"""

# MailMate's own image, already shown three times on the page. Relative paths
# only: this is the address a Markdown image must use, exactly.
APPROVED_IMAGES = frozenset({"/static/logo.png"})

# Shown instead of an image that is not approved. It never repeats the
# address, which may carry exactly the data the image was meant to leak.
REPLACEMENT = "[image removed: not an approved image]"


def restrict_images(markdown):
    """Give a markdown-it renderer D2's image rule and return it. Each removed
    image is counted in env["images_removed"] (env is the dict passed to
    render); the address itself is not kept."""

    def image(renderer, tokens, index, options, env):
        if tokens[index].attrGet("src") in APPROVED_IMAGES:
            return renderer.image(tokens, index, options, env)  # the normal <img>
        env["images_removed"] = env.get("images_removed", 0) + 1
        return REPLACEMENT

    markdown.add_render_rule("image", image)
    return markdown


def content_security_policy(nonce=None):
    """D2's policy. The page itself gets a fresh nonce per response; any other
    response (JSON, static files) runs no script at all."""
    scripts = f"'nonce-{nonce}' 'strict-dynamic'" if nonce else "'none'"
    return "; ".join([
        "default-src 'none'",
        f"script-src {scripts}",
        "style-src 'self'",
        "img-src 'self'",
        "connect-src 'self'",
        "form-action 'self'",
        "base-uri 'none'",
        "object-src 'none'",
        "frame-ancestors 'none'",
    ])
