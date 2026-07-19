import base64
import threading
import usb.core
import usb.util
from utils import logger

_stream_thread = None
_stop_flag = threading.Event()


def detect():
    """Detect first available USB device."""
    try:
        devs = list(usb.core.find(find_all=True))
        if not devs:
            return None
        d = devs[0]
        return {
            "name": f"USB Device {hex(d.idVendor)}:{hex(d.idProduct)}",
            "id": f"USB\VID_{d.idVendor:04X}&PID_{d.idProduct:04X}",
            "vendor": d.idVendor,
            "product": d.idProduct,
        }
    except Exception as ex:
        logger.error(f"USB detect error: {ex}")
        return None


def start_stream(on_data, device_info=None):
    """Start reading USB data and call on_data(b64_payload) for each chunk."""
    global _stream_thread, _stop_flag
    _stop_flag.clear()

    def _read():
        try:
            if device_info:
                dev = usb.core.find(
                    idVendor=device_info.get("vendor"),
                    idProduct=device_info.get("product")
                )
            else:
                dev = usb.core.find(find_all=False)

            if dev is None:
                logger.error("USB device not found for streaming")
                return

            # Detach kernel driver if needed (Linux/Mac)
            try:
                if dev.is_kernel_driver_active(0):
                    dev.detach_kernel_driver(0)
            except Exception:
                pass

            dev.set_configuration()
            cfg = dev.get_active_configuration()
            intf = cfg[(0, 0)]

            # Find first IN endpoint
            ep = usb.util.find_descriptor(
                intf,
                custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
                == usb.util.ENDPOINT_IN,
            )

            if ep is None:
                logger.error("No IN endpoint found on USB device")
                return

            logger.info(f"USB stream started on endpoint {hex(ep.bEndpointAddress)}")

            while not _stop_flag.is_set():
                try:
                    data = ep.read(ep.wMaxPacketSize, timeout=500)
                    if data:
                        payload = base64.b64encode(bytes(data)).decode()
                        on_data(payload)
                except usb.core.USBTimeoutError:
                    continue
                except usb.core.USBError as ex:
                    logger.error(f"USB read error: {ex}")
                    break

        except Exception as ex:
            logger.error(f"USB stream error: {ex}")

    _stream_thread = threading.Thread(target=_read, daemon=True)
    _stream_thread.start()
    logger.info("USB stream thread started")


def stop_stream():
    """Stop the USB streaming thread."""
    global _stop_flag
    _stop_flag.set()
    if _stream_thread:
        _stream_thread.join(timeout=2)
    logger.info("USB stream stopped")
