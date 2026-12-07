from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import quote, urlencode
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import phonenumbers

from qr_code.options import QRCodeRequestError, parse_bool


DEFAULT_QR_TYPE = "text"
SUPPORTED_QR_TYPES = {
    "text",
    "wifi",
    "email",
    "phone",
    "sms",
    "whatsapp",
    "contact",
    "location",
    "event",
}
WIFI_SECURITY_TYPES = {"WPA", "WEP", "nopass"}
DECIMAL_COORDINATE = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)")
PHONE_SEPARATORS = re.compile(r"[\s().-]+")
PHONE_NUMBER = re.compile(r"\+?[0-9]+")
INTERNATIONAL_PHONE_NUMBER = re.compile(r"\+[1-9][0-9]{1,14}")
LOCAL_DATETIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}")
EMAIL_ADDRESS = re.compile(
    r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*",
    re.IGNORECASE | re.ASCII,
)


def payload_value(payload, key: str) -> str:
    value = payload.get(key)
    return "" if value is None else str(value).strip()


def require_value(payload, key: str, message: str) -> str:
    value = payload_value(payload, key)
    if not value:
        raise QRCodeRequestError(message)

    return value


def build_qr_payload(payload) -> str:
    qr_type = payload_value(payload, "qr_type").lower() or DEFAULT_QR_TYPE
    if qr_type not in SUPPORTED_QR_TYPES:
        raise QRCodeRequestError("Selected QR code type is not supported.")

    if qr_type == "text":
        return require_value(
            payload,
            "text",
            "Please enter a text or a link before generating a QR code.",
        )

    if qr_type == "wifi":
        return build_wifi_payload(payload)

    if qr_type == "email":
        return build_email_payload(payload)

    if qr_type == "phone":
        phone_number = require_value(payload, "phone_number", "Please enter a phone number.")
        return f"tel:{normalize_phone_number(phone_number, payload_value(payload, 'phone_number_region'))}"

    if qr_type == "sms":
        return build_sms_payload(payload)

    if qr_type == "whatsapp":
        return build_whatsapp_payload(payload)

    if qr_type == "contact":
        return build_contact_payload(payload)

    if qr_type == "event":
        return build_event_payload(payload)

    return build_location_payload(payload)


def escape_wifi_value(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace('"', '\\"')
        .replace(":", "\\:")
    )


def build_wifi_payload(payload) -> str:
    ssid = payload.get("wifi_ssid")
    if not isinstance(ssid, str) or not ssid:
        raise QRCodeRequestError("Please enter a Wi-Fi network name.")
    raw_security = payload_value(payload, "wifi_security")
    if not raw_security:
        security = "WPA"
    elif raw_security.lower() in {"nopass", "none"}:
        security = "nopass"
    else:
        security = raw_security.upper()

    if security not in WIFI_SECURITY_TYPES:
        raise QRCodeRequestError("Selected Wi-Fi security type is not supported.")

    password = "" if security == "nopass" else payload.get("wifi_password")
    if password is None:
        password = ""
    if not isinstance(password, str):
        raise QRCodeRequestError("Wi-Fi password must be text.")
    hidden = "true" if parse_bool(payload.get("wifi_hidden")) else "false"

    return (
        f"WIFI:T:{security};"
        f"S:{escape_wifi_value(ssid)};"
        f"P:{escape_wifi_value(password)};"
        f"H:{hidden};;"
    )


def build_email_payload(payload) -> str:
    recipient = require_value(payload, "email_to", "Please enter an email recipient.")
    validate_email_address(recipient)
    address = quote(recipient, safe="@!$'()*+,-._~")
    subject = payload_value(payload, "email_subject")
    if "\r" in subject or "\n" in subject:
        raise QRCodeRequestError("Email subject must be a single line.")
    body = payload_value(payload, "email_body").replace("\r\n", "\n").replace("\r", "\n")
    query = {
        key: value
        for key, value in {
            "subject": subject,
            "body": body.replace("\n", "\r\n"),
        }.items()
        if value
    }

    if not query:
        return f"mailto:{address}"

    return f"mailto:{address}?{urlencode(query, quote_via=quote)}"


def build_sms_payload(payload) -> str:
    number = require_value(payload, "sms_number", "Please enter an SMS phone number.")
    phone_number = normalize_phone_number(number, payload_value(payload, "sms_number_region"))
    message = payload_value(payload, "sms_message")
    if not message:
        return f"sms:{phone_number}"

    return f"sms:{phone_number}?body={quote(message, safe='')}"


def build_whatsapp_payload(payload) -> str:
    error = "Please enter a WhatsApp number in international format."
    try:
        number = normalize_phone_number(
            payload_value(payload, "whatsapp_number"), payload_value(payload, "whatsapp_number_region"),
        )
    except QRCodeRequestError as exc:
        raise QRCodeRequestError(error) from exc
    if not INTERNATIONAL_PHONE_NUMBER.fullmatch(number):
        raise QRCodeRequestError(error)

    url = f"https://wa.me/{number[1:]}"
    message = payload_value(payload, "whatsapp_message").replace("\r\n", "\n").replace("\r", "\n")
    return f"{url}?text={quote(message, safe='')}" if message else url


def validate_email_address(value: str) -> None:
    if not EMAIL_ADDRESS.fullmatch(value):
        raise QRCodeRequestError("Please enter a valid email address.")


def normalize_phone_number(value: str, region: str = "") -> str:
    """Use the selected numbering plan for local input."""
    number = PHONE_SEPARATORS.sub("", value)
    if not PHONE_NUMBER.fullmatch(number):
        raise QRCodeRequestError("Please enter a valid phone number.")
    if number.startswith("00") and len(number) > 2:
        return f"+{number[2:]}"
    if number.startswith("+") or not region:
        return number

    region = region.upper()
    if region not in phonenumbers.SUPPORTED_REGIONS:
        raise QRCodeRequestError("Please select a valid phone country or region.")
    try:
        parsed = phonenumbers.parse(number, region)
    except phonenumbers.NumberParseException as exc:
        raise QRCodeRequestError("Please enter a valid number for the selected country or region.") from exc
    if phonenumbers.is_possible_number_with_reason(parsed) != phonenumbers.ValidationResult.IS_POSSIBLE:
        raise QRCodeRequestError("Please enter a valid number for the selected country or region.")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def escape_vcard_value(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def split_full_name(full_name: str) -> tuple[str, str]:
    name_parts = full_name.split()
    if len(name_parts) <= 1:
        return full_name, ""

    return " ".join(name_parts[:-1]), name_parts[-1]


def build_contact_payload(payload) -> str:
    first_name = payload_value(payload, "contact_first_name")
    last_name = payload_value(payload, "contact_last_name")
    legacy_full_name = payload_value(payload, "contact_name")
    if not first_name and not last_name and legacy_full_name:
        first_name, last_name = split_full_name(legacy_full_name)

    if not first_name or not last_name:
        raise QRCodeRequestError("Please enter a contact first name and last name.")

    full_name = f"{first_name} {last_name}".strip()
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{escape_vcard_value(last_name)};{escape_vcard_value(first_name)};;;",
        f"FN:{escape_vcard_value(full_name)}",
    ]

    optional_fields = [
        ("contact_org", "ORG"),
        ("contact_phone", "TEL;TYPE=CELL"),
        ("contact_email", "EMAIL;TYPE=INTERNET"),
        ("contact_url", "URL"),
        ("contact_job_title", "TITLE"),
        ("contact_second_phone", "TEL;TYPE=VOICE"),
    ]
    for field_name, vcard_name in optional_fields:
        value = payload_value(payload, field_name)
        if value:
            if field_name in {"contact_phone", "contact_second_phone"}:
                value = normalize_phone_number(value, payload_value(payload, f"{field_name}_region"))
            elif field_name == "contact_email":
                validate_email_address(value)
            lines.append(f"{vcard_name}:{escape_vcard_value(value)}")

    address = [
        payload_value(payload, f"contact_address_{part}")
        for part in ("street", "city", "region", "postal_code", "country")
    ]
    if any(address):
        lines.append("ADR:;;" + ";".join(escape_vcard_value(part) for part in address))
    lines.append("END:VCARD")
    return "\r\n".join(lines)


def build_location_payload(payload) -> str:
    latitude = validate_coordinate(payload.get("location_latitude"), -90, 90, "Latitude")
    longitude = validate_coordinate(payload.get("location_longitude"), -180, 180, "Longitude")
    destination = f"{latitude},{longitude}"
    if payload.get("location_action") == "directions":
        query = urlencode({"api": 1, "destination": destination})
        return f"https://www.google.com/maps/dir/?{query}"
    return f"geo:{destination}"


def event_datetime_to_utc(value: str, zone: ZoneInfo) -> datetime:
    try:
        if not LOCAL_DATETIME.fullmatch(value):
            raise ValueError
        local_time = datetime.fromisoformat(value)
        # iCalendar uses the first occurrence when clocks go back.
        utc_time = local_time.replace(tzinfo=zone).astimezone(UTC)
        round_trip = utc_time.astimezone(zone).replace(tzinfo=None)
    except (ValueError, OverflowError) as exc:
        raise QRCodeRequestError("Please enter a valid event date and time.") from exc
    if round_trip != local_time:
        raise QRCodeRequestError("An event time does not exist in the selected time zone.")
    return utc_time


def build_event_payload(payload) -> str:
    title = require_value(payload, "event_title", "Please enter an event title.")
    try:
        zone = ZoneInfo(payload_value(payload, "event_timezone"))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise QRCodeRequestError("Please select a valid event time zone.") from exc

    start = event_datetime_to_utc(payload_value(payload, "event_start"), zone)
    end_value = payload_value(payload, "event_end")
    end = event_datetime_to_utc(end_value, zone) if end_value else None
    if end is not None and end <= start:
        raise QRCodeRequestError("The event end must be after its start.")
    lines = [f"DTSTART:{start.year:04d}{start:%m%dT%H%M%SZ}"]
    if end is not None:
        lines.append(f"DTEND:{end.year:04d}{end:%m%dT%H%M%SZ}")
    for key, value in (
        ("SUMMARY", title),
        ("LOCATION", payload_value(payload, "event_location")),
        ("DESCRIPTION", payload_value(payload, "event_description")),
    ):
        if value:
            if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value):
                raise QRCodeRequestError("Event text contains unsupported characters.")
            value = value.replace("\r\n", "\n").replace("\r", "\n")
            lines.append(f"{key}:{escape_vcard_value(value)}")

    # Keep the event identity stable when regenerating it with a different QR style.
    uid = uuid5(NAMESPACE_URL, "data:text/calendar," + "\r\n".join(lines))
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//QR Code Generator//EN", "BEGIN:VEVENT",
        f"UID:{uid}", f"DTSTAMP:{datetime.now(UTC):%Y%m%dT%H%M%SZ}",
        *(fold_calendar_line(line) for line in lines),
        "END:VEVENT", "END:VCALENDAR", "",
    ])


def fold_calendar_line(line: str) -> str:
    parts = []
    start = width = 0
    for index, character in enumerate(line):
        size = len(character.encode("utf-8"))
        if width + size > 75:
            parts.append(line[start:index])
            start, width = index, 1
        width += size
    parts.append(line[start:])
    return "\r\n ".join(parts)


def validate_coordinate(value: str | float | int | None, minimum: int, maximum: int, field_name: str) -> str:
    if value is None or value == "":
        raise QRCodeRequestError(f"Please enter a {field_name.lower()}.")
    if isinstance(value, float):
        coordinate = Decimal(str(value))
    else:
        text = str(value).strip()
        if len(text) > 32 or not DECIMAL_COORDINATE.fullmatch(text):
            raise QRCodeRequestError(f"{field_name} must be a valid number.")
        coordinate = Decimal(text.replace(",", "."))
    if not coordinate.is_finite():
        raise QRCodeRequestError(f"{field_name} must be a valid number.")
    if coordinate < minimum or coordinate > maximum:
        raise QRCodeRequestError(f"{field_name} is outside the valid range.")
    return format(coordinate, "f")
