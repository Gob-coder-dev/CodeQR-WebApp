from __future__ import annotations

import re
from decimal import Decimal
from urllib.parse import quote, urlencode

from qr_code.options import QRCodeRequestError, parse_bool


DEFAULT_QR_TYPE = "text"
SUPPORTED_QR_TYPES = {
    "text",
    "wifi",
    "email",
    "phone",
    "sms",
    "contact",
    "location",
}
WIFI_SECURITY_TYPES = {"WPA", "WEP", "nopass"}
DECIMAL_COORDINATE = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)")
PHONE_SEPARATORS = re.compile(r"[\s().-]+")
PHONE_NUMBER = re.compile(r"\+?[0-9]+")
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
        return f"tel:{normalize_phone_number(phone_number)}"

    if qr_type == "sms":
        return build_sms_payload(payload)

    if qr_type == "contact":
        return build_contact_payload(payload)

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
    phone_number = normalize_phone_number(number)
    message = payload_value(payload, "sms_message")
    if not message:
        return f"sms:{phone_number}"

    return f"sms:{phone_number}?body={quote(message, safe='')}"


def validate_email_address(value: str) -> None:
    if not EMAIL_ADDRESS.fullmatch(value):
        raise QRCodeRequestError("Please enter a valid email address.")


def normalize_phone_number(value: str) -> str:
    """Normalize phone formatting independently of the caller's locale."""
    number = PHONE_SEPARATORS.sub("", value)
    if not PHONE_NUMBER.fullmatch(number):
        raise QRCodeRequestError("Please enter a valid phone number.")
    if number.startswith("00") and len(number) > 2:
        return f"+{number[2:]}"
    return number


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
    ]
    for field_name, vcard_name in optional_fields:
        value = payload_value(payload, field_name)
        if value:
            if field_name == "contact_phone":
                value = normalize_phone_number(value)
            elif field_name == "contact_email":
                validate_email_address(value)
            lines.append(f"{vcard_name}:{escape_vcard_value(value)}")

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
