"""
network/upnp.py
Tries to open a port via UPnP (IGD) and returns the public IP.
Returns (public_ip, port) on success, None on failure.
No external dependencies — uses only stdlib sockets and urllib.
"""

import socket
import struct
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Optional, Tuple

# UPnP SSDP multicast
_SSDP_ADDR = "239.255.255.250"
_SSDP_PORT = 1900
_SSDP_TIMEOUT = 3

_SSDP_REQUEST = (
    "M-SEARCH * HTTP/1.1\r\n"
    f"HOST: {_SSDP_ADDR}:{_SSDP_PORT}\r\n"
    'MAN: "ssdp:discover"\r\n'
    "MX: 2\r\n"
    "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n"
    "\r\n"
)


def try_upnp(internal_port: int, external_port: int, description: str = "TechGuyTool") -> Optional[Tuple[str, int]]:
    """
    Attempt UPnP port mapping.
    Returns (public_ip, external_port) on success, None on failure.
    """
    try:
        location = _discover_gateway()
        if not location:
            return None

        control_url, service_type = _get_control_url(location)
        if not control_url:
            return None

        public_ip = _get_external_ip(control_url, service_type)
        if not public_ip or public_ip.startswith("192.") or public_ip.startswith("10.") or public_ip.startswith("172."):
            return None

        internal_ip = _get_local_ip()
        success = _add_port_mapping(
            control_url, service_type,
            external_port, internal_port, internal_ip, description
        )
        if success:
            return (public_ip, external_port)

        return None
    except Exception:
        return None


def remove_upnp(external_port: int) -> None:
    """Best-effort removal of a UPnP port mapping."""
    try:
        location = _discover_gateway()
        if not location:
            return
        control_url, service_type = _get_control_url(location)
        if not control_url:
            return
        _delete_port_mapping(control_url, service_type, external_port)
    except Exception:
        pass


def _discover_gateway() -> Optional[str]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(_SSDP_TIMEOUT)
    try:
        sock.sendto(_SSDP_REQUEST.encode(), (_SSDP_ADDR, _SSDP_PORT))
        while True:
            try:
                data, _ = sock.recvfrom(4096)
                response = data.decode(errors="ignore")
                for line in response.split("\r\n"):
                    if line.lower().startswith("location:"):
                        return line.split(":", 1)[1].strip()
            except socket.timeout:
                break
    finally:
        sock.close()
    return None


def _get_control_url(location: str) -> Tuple[Optional[str], Optional[str]]:
    try:
        with urllib.request.urlopen(location, timeout=5) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        ns = {"upnp": "urn:schemas-upnp-org:device-1-0"}

        # Walk through all serviceList entries
        base = urllib.parse.urlparse(location)
        base_url = f"{base.scheme}://{base.netloc}"

        for service in root.iter("{urn:schemas-upnp-org:device-1-0}service"):
            stype_el = service.find("{urn:schemas-upnp-org:device-1-0}serviceType")
            curl_el  = service.find("{urn:schemas-upnp-org:device-1-0}controlURL")
            if stype_el is None or curl_el is None:
                continue
            stype = stype_el.text or ""
            if "WANIPConnection" in stype or "WANPPPConnection" in stype:
                curl = curl_el.text or ""
                if not curl.startswith("http"):
                    curl = base_url + ("" if curl.startswith("/") else "/") + curl
                return curl, stype

    except Exception:
        pass
    return None, None


def _soap_call(control_url: str, service_type: str, action: str, args: dict) -> Optional[str]:
    args_xml = "".join(f"<{k}>{v}</{k}>" for k, v in args.items())
    body = (
        '<?xml version="1.0"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        "<s:Body>"
        f'<u:{action} xmlns:u="{service_type}">'
        f"{args_xml}"
        f"</u:{action}>"
        "</s:Body>"
        "</s:Envelope>"
    )
    req = urllib.request.Request(
        control_url,
        data=body.encode(),
        headers={
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": f'"{service_type}#{action}"',
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.read().decode(errors="ignore")
    except Exception:
        return None


def _get_external_ip(control_url: str, service_type: str) -> Optional[str]:
    resp = _soap_call(control_url, service_type, "GetExternalIPAddress", {})
    if not resp:
        return None
    try:
        root = ET.fromstring(resp)
        for el in root.iter():
            if "NewExternalIPAddress" in el.tag:
                return el.text
    except Exception:
        pass
    return None


def _add_port_mapping(control_url, service_type, ext_port, int_port, int_ip, desc) -> bool:
    resp = _soap_call(control_url, service_type, "AddPortMapping", {
        "NewRemoteHost": "",
        "NewExternalPort": str(ext_port),
        "NewProtocol": "TCP",
        "NewInternalPort": str(int_port),
        "NewInternalClient": int_ip,
        "NewEnabled": "1",
        "NewPortMappingDescription": desc,
        "NewLeaseDuration": "3600",
    })
    return resp is not None and "errorCode" not in resp


def _delete_port_mapping(control_url, service_type, ext_port) -> None:
    _soap_call(control_url, service_type, "DeletePortMapping", {
        "NewRemoteHost": "",
        "NewExternalPort": str(ext_port),
        "NewProtocol": "TCP",
    })


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
