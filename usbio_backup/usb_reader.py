import time

def detect():
    try:
        import usb.core
        devs = list(usb.core.find(find_all=True))
        if not devs: return None
        d = devs[0]
        return {"name": f"USB Device {hex(d.idVendor)}:{hex(d.idProduct)}", "id": f"USB\VID_{d.idVendor:04X}&PID_{d.idProduct:04X}"}
    except: return None
