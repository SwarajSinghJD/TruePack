from django.urls import reverse

SAMPLE_PASSWORD = "Forest-river-sample!8790"


def csrf_token(client):
    return client.get(reverse("csrf")).json()["csrfToken"]
