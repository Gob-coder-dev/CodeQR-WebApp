import pytest

from qr_payload import build_qr_payload
from qr_service import QRCodeRequestError


def test_build_qr_payload_keeps_text_type_as_raw_value():
    assert build_qr_payload({"qr_type": "text", "text": "https://example.com"}) == (
        "https://example.com"
    )


def test_build_qr_payload_builds_wifi_payload():
    payload = build_qr_payload(
        {
            "qr_type": "wifi",
            "wifi_ssid": "Cafe;Demo",
            "wifi_security": "WPA",
            "wifi_password": "pa:ss",
            "wifi_hidden": "on",
        }
    )

    assert payload == "WIFI:T:WPA;S:Cafe\\;Demo;P:pa\\:ss;H:true;;"


def test_build_qr_payload_supports_wifi_without_password():
    payload = build_qr_payload(
        {
            "qr_type": "wifi",
            "wifi_ssid": "Open Network",
            "wifi_security": "nopass",
        }
    )

    assert payload == "WIFI:T:nopass;S:Open Network;P:;H:false;;"


def test_build_qr_payload_builds_email_payload():
    payload = build_qr_payload(
        {
            "qr_type": "email",
            "email_to": "contact@example.com",
            "email_subject": "Bonjour",
            "email_body": "Message de test",
        }
    )

    assert payload == "mailto:contact@example.com?subject=Bonjour&body=Message%20de%20test"


def test_build_qr_payload_builds_phone_payload():
    assert build_qr_payload({"qr_type": "phone", "phone_number": "+33 6 12 34 56 78"}) == (
        "tel:+33612345678"
    )


@pytest.mark.parametrize(("data", "expected"), [
    ({"qr_type": "phone", "phone_number": "02 1234 5678", "phone_number_region": "IT"}, "tel:+390212345678"),
    ({"qr_type": "sms", "sms_number": "06 12 34 56 78", "sms_number_region": "FR",
      "sms_message": "Café ?"}, "sms:+33612345678?body=Caf%C3%A9%20%3F"),
    ({"qr_type": "whatsapp", "whatsapp_number": "06 12 34 56 78",
      "whatsapp_number_region": "FR"}, "https://wa.me/33612345678"),
    ({"qr_type": "phone", "phone_number": "+44 20 8366 1177",
      "phone_number_region": "FR"}, "tel:+442083661177"),
])
def test_build_qr_payload_respects_the_selected_numbering_plan(data, expected):
    assert build_qr_payload(data) == expected


def test_build_qr_payload_rejects_a_number_missing_its_area_code():
    with pytest.raises(QRCodeRequestError, match="valid number for the selected country"):
        build_qr_payload({"qr_type": "phone", "phone_number": "5550123", "phone_number_region": "US"})


def test_build_contact_payload_includes_optional_details():
    card = build_qr_payload({
        "qr_type": "contact", "contact_first_name": "Jean", "contact_last_name": "Dupont",
        "contact_phone": "06 12 34 56 78", "contact_phone_region": "FR",
        "contact_second_phone": "020 8366 1177", "contact_second_phone_region": "GB",
        "contact_job_title": "Ingénieur, R&D",
        "contact_address_street": "1 rue du Port; bâtiment B", "contact_address_city": "Paris",
        "contact_address_postal_code": "75001", "contact_address_country": "France",
    })
    assert card.split("\r\n")[4:] == [
        "TEL;TYPE=CELL:+33612345678", "TITLE:Ingénieur\\, R&D", "TEL;TYPE=VOICE:+442083661177",
        "ADR:;;1 rue du Port\\; bâtiment B;Paris;;75001;France", "END:VCARD",
    ]


@pytest.mark.parametrize("language", ["fr", "en", "es"])
def test_build_qr_payload_keeps_local_phone_independent_of_language(language):
    assert build_qr_payload(
        {
            "qr_type": "phone",
            "phone_number": "06 12 34 56 78",
            "ui_language": language,
        }
    ) == "tel:0612345678"


def test_build_qr_payload_keeps_wifi_spaces_and_drops_password_for_open_networks():
    data = {"qr_type": "wifi", "wifi_ssid": " Network ", "wifi_password": " secret "}
    assert build_qr_payload(data) == "WIFI:T:WPA;S: Network ;P: secret ;H:false;;"
    assert build_qr_payload({**data, "wifi_security": "nopass"}) == "WIFI:T:nopass;S: Network ;P:;H:false;;"


def test_build_qr_payload_encodes_email_line_breaks_and_reserved_characters():
    assert build_qr_payload({
        "qr_type": "email", "email_to": "me+demo@example.com",
        "email_subject": "C++ & Python", "email_body": "One\nTwo\rThree",
    }) == "mailto:me+demo@example.com?subject=C%2B%2B%20%26%20Python&body=One%0D%0ATwo%0D%0AThree"


def test_build_whatsapp_payload_normalizes_number_and_prefills_message():
    data = {"qr_type": "whatsapp", "whatsapp_number": "00 33 6 12 34 56 78"}
    assert build_qr_payload(data) == "https://wa.me/33612345678"
    assert build_qr_payload({**data, "whatsapp_message": "Café & thé ?\r\nOui."}) == (
        "https://wa.me/33612345678?text=Caf%C3%A9%20%26%20th%C3%A9%20%3F%0AOui."
    )
    with pytest.raises(QRCodeRequestError, match="international format"):
        build_qr_payload({**data, "whatsapp_number": "06 12 34 56 78"})


def test_build_event_payload_converts_times_and_escapes_utf8_calendar_fields():
    data = {
        "qr_type": "event", "event_title": "Café, thé; " + "é" * 40,
        "event_start": "2027-07-14T18:00", "event_end": "2027-07-14T20:00",
        "event_timezone": "Europe/Paris", "event_location": "Paris",
        "event_description": "Première ligne\rDeuxième ligne\\",
    }
    calendar = build_qr_payload(data)
    assert all(len(line.encode("utf-8")) <= 75 for line in calendar.split("\r\n"))
    lines = calendar.replace("\r\n ", "").split("\r\n")
    assert lines[:4] == ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//QR Code Generator//EN", "BEGIN:VEVENT"]
    assert lines[4].startswith("UID:") and lines[4] in build_qr_payload(data)
    assert lines[5].startswith("DTSTAMP:") and lines[5].endswith("Z")
    assert lines[6:] == [
        "DTSTART:20270714T160000Z", "DTEND:20270714T180000Z",
        "SUMMARY:Café\\, thé\\; " + "é" * 40, "LOCATION:Paris",
        "DESCRIPTION:Première ligne\\nDeuxième ligne\\\\", "END:VEVENT", "END:VCALENDAR", "",
    ]


@pytest.mark.parametrize(("changes", "message"), [
    ({"event_start": "2027-03-28T02:30"}, "does not exist"),
    ({"event_start": "2027-02-29T02:30"}, "valid event date and time"),
    ({"event_end": "2027-01-01T11:00"}, "end must be after"),
    ({"event_timezone": "Europe/Nowhere"}, "valid event time zone"),
])
def test_build_event_payload_rejects_invalid_times(changes, message):
    data = {
        "qr_type": "event", "event_title": "Invitation",
        "event_start": "2027-01-01T12:00", "event_timezone": "Europe/Paris",
    }
    with pytest.raises(QRCodeRequestError, match=message):
        build_qr_payload({**data, **changes})


@pytest.mark.parametrize("invalid", ["NaN", float("inf"), "+inf", "1e10", True])
def test_build_qr_payload_rejects_non_decimal_location(invalid):
    with pytest.raises(QRCodeRequestError, match="Latitude must be a valid number"):
        build_qr_payload({"qr_type": "location", "location_latitude": invalid, "location_longitude": 0})


def test_build_qr_payload_normalizes_numeric_and_localized_coordinates():
    data = {"qr_type": "location", "location_latitude": 0, "location_longitude": "+002,35"}
    assert build_qr_payload(data) == "geo:0,2.35"
    assert build_qr_payload({**data, "location_latitude": 1e-7}) == "geo:0.0000001,2.35"


def test_build_qr_payload_builds_sms_payload():
    payload = build_qr_payload(
        {
            "qr_type": "sms",
            "sms_number": "+33 6 12 34 56 78",
            "sms_message": "Bonjour a tous",
        }
    )

    assert payload == "sms:+33612345678?body=Bonjour%20a%20tous"


def test_build_qr_payload_builds_contact_payload():
    payload = build_qr_payload(
        {
            "qr_type": "contact",
            "contact_first_name": "Jean",
            "contact_last_name": "Dupont",
            "contact_org": "Demo",
            "contact_phone": "+33 1 23 45 67 89",
            "contact_email": "mail@example.com",
            "contact_url": "https://example.com",
        }
    )

    assert payload == "\r\n".join(
        [
            "BEGIN:VCARD",
            "VERSION:3.0",
            "N:Dupont;Jean;;;",
            "FN:Jean Dupont",
            "ORG:Demo",
            "TEL;TYPE=CELL:+33123456789",
            "EMAIL;TYPE=INTERNET:mail@example.com",
            "URL:https://example.com",
            "END:VCARD",
        ]
    )


def test_build_qr_payload_keeps_legacy_contact_name_compatible():
    payload = build_qr_payload(
        {
            "qr_type": "contact",
            "contact_name": "Yanis Demo",
        }
    )

    assert "N:Demo;Yanis;;;" in payload
    assert "FN:Yanis Demo" in payload


def test_build_qr_payload_builds_location_payload():
    assert build_qr_payload(
        {
            "qr_type": "location",
            "location_latitude": "48.8566",
            "location_longitude": "2.3522",
        }
    ) == "geo:48.8566,2.3522"


def test_build_qr_payload_rejects_invalid_location():
    with pytest.raises(QRCodeRequestError):
        build_qr_payload(
            {
                "qr_type": "location",
                "location_latitude": "120",
                "location_longitude": "2.3522",
            }
        )


def test_build_qr_payload_rejects_unknown_type():
    with pytest.raises(QRCodeRequestError):
        build_qr_payload({"qr_type": "event"})
