import ctypes
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('TechGuyTool.USBRedirect')
from techguy_usb_redirect.app import main
if __name__ == '__main__':
    main()
