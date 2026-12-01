from django.http import HttpResponse
from django.template.loader import render_to_string


def handler404(request, exception):
    return HttpResponse(render_to_string("404.html"), status=404)


def handler500(request):
    return HttpResponse(render_to_string("500.html"), status=500)
