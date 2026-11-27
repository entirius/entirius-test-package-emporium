# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Cookie banner demo (seed.sh Step 6): the module's opt-in `cookie_banner` fixture, published.

Run via:
    docker exec -i <service> python manage.py shell < scripts/seed-cookie-banner.py

The fixture is a global definition `cookie-banner` with one DRAFT version in pl and en. A global banner must cover
the languages of every channel (`version_service.publish_version` refuses otherwise) and the seed channel
`default-europe` also speaks es and de, so the missing languages are added to the draft (demo texts, like the
fixture's own: brand-free drafts for legal review) before it is published through the module's service.

Idempotent: a re-load of the fixture would turn the published version back into a draft, so an existing definition
is never loaded again; only an unpublished version (an interrupted run) is completed and published.
"""

from django.core.management import call_command
from django_agreements.models import AgreementDefinition, AgreementVersion
from django_agreements.services import version_service

SLUG = "cookie-banner"
EXTRA_LANGUAGES: dict[str, dict] = {
    "es": {
        "summary": "Usamos cookies. Las necesarias están siempre activas. Las analíticas y de marketing, incluida la personalización de anuncios, solo con tu consentimiento. Puedes cambiarlo en cualquier momento en el pie de página, en Tus consentimientos.",
        "labels": {"necessary": "Necesarias", "analytics": "Analíticas", "marketing": "Marketing"},
        "descriptions": {
            "necessary": "Mantienen el sitio en funcionamiento y recuerdan tu elección. No se pueden desactivar.",
            "analytics": "Nos muestran cómo se usa el sitio para poder mejorarlo.",
            "marketing": "Miden el rendimiento de los anuncios y permiten personalizarlos.",
        },
        "buttons": {
            "accept_all": "Aceptar todas",
            "reject_all": "Rechazar todas",
            "customize": "Ajustes",
            "save": "Guardar selección",
        },
        "texts": {"preferences_title": "Ajustes de cookies", "close_label": "Cerrar"},
    },
    "de": {
        "summary": "Wir verwenden Cookies. Notwendige Cookies sind immer aktiv. Analyse- und Marketing-Cookies, auch zur Personalisierung von Werbung, nur mit deiner Einwilligung. Du kannst sie jederzeit in der Fußzeile unter Deine Einwilligungen ändern.",
        "labels": {"necessary": "Notwendig", "analytics": "Analyse", "marketing": "Marketing"},
        "descriptions": {
            "necessary": "Halten die Seite am Laufen und merken sich deine Auswahl. Sie können nicht abgeschaltet werden.",
            "analytics": "Zeigen uns, wie die Seite genutzt wird, damit wir sie verbessern können.",
            "marketing": "Messen die Werbewirkung und erlauben es, Werbung zu personalisieren.",
        },
        "buttons": {
            "accept_all": "Alle akzeptieren",
            "reject_all": "Alle ablehnen",
            "customize": "Einstellungen",
            "save": "Auswahl speichern",
        },
        "texts": {"preferences_title": "Cookie-Einstellungen", "close_label": "Schließen"},
    },
}


def complete_languages(version: AgreementVersion) -> None:
    """Add the demo texts of every EXTRA_LANGUAGES entry the draft lacks."""
    summary = dict(version.summary_t9n)
    banner = version.cookie_banner
    for lang, texts in EXTRA_LANGUAGES.items():
        if lang in summary:
            continue
        summary[lang] = texts["summary"]
        banner["buttons_t9n"][lang] = texts["buttons"]
        banner["texts_t9n"][lang] = texts["texts"]
        for category in banner["categories"]:
            category["label_t9n"][lang] = texts["labels"][category["key"]]
            category["description_t9n"][lang] = texts["descriptions"][category["key"]]
    version_service.update_draft_version(pk=version.pk, summary_t9n=summary, cookie_banner=banner)


if not AgreementDefinition.objects.filter(slug=SLUG).exists():
    call_command("loaddata", "cookie_banner")
draft = AgreementVersion.objects.filter(definition__slug=SLUG, published_at__isnull=True).first()
if draft is None:
    print("seed-cookie-banner: banner present")
else:
    complete_languages(draft)
    version_service.publish_version(pk=draft.pk)
    print(f"seed-cookie-banner: published version {draft.pk}")
