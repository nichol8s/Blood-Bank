from django.utils.cache import add_never_cache_headers


def browser_policy(get_response):
    def protect(request):
        response = get_response(request)
        if response.get("Content-Type", "").startswith("text/html"):
            add_never_cache_headers(response)
        response["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; form-action 'self'; "
            "object-src 'none'; frame-ancestors 'none'; img-src 'self' data:"
        )
        response["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
        return response

    return protect
