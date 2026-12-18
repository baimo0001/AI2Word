"""Register two named shortcuts. No keyboard monitoring or event taps."""
from __future__ import annotations

import ctypes as C
import sys

# Physical W and A positions on a US keyboard, Control + Option.
ACTIONS = {1: "export", 2: "append"}
SIGNATURE = int.from_bytes(b"AI2W", "big")
KEYBOARD = int.from_bytes(b"keyb", "big")
HOTKEY = int.from_bytes(b"hkid", "big")
DIRECT = int.from_bytes(b"----", "big")
PRESSED = 5


class EventType(C.Structure):
    _fields_ = [("event_class", C.c_uint32), ("kind", C.c_uint32)]


class HotKeyID(C.Structure):
    _fields_ = [("signature", C.c_uint32), ("number", C.c_uint32)]


class MacHotkeys:
    def __init__(self, callback):
        carbon = self.carbon = C.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        ptr, uint, status = C.c_void_p, C.c_uint32, C.c_int32
        handler_type = C.CFUNCTYPE(status, ptr, ptr, ptr)
        carbon.GetApplicationEventTarget.restype = ptr
        carbon.GetApplicationEventTarget.argtypes = []
        carbon.GetEventParameter.argtypes = [ptr, uint, uint, ptr, uint, ptr, ptr]
        carbon.InstallEventHandler.argtypes = [ptr, handler_type, uint, C.POINTER(EventType), ptr, C.POINTER(ptr)]
        carbon.RegisterEventHotKey.argtypes = [uint, uint, HotKeyID, ptr, uint, C.POINTER(ptr)]
        carbon.UnregisterEventHotKey.argtypes = [ptr]
        carbon.RemoveEventHandler.argtypes = [ptr]
        self.refs = []
        self.handler = ptr()
        self.unavailable = []
        target = carbon.GetApplicationEventTarget()

        @handler_type
        def receive(_, event, unused):
            identifier = HotKeyID()
            err = carbon.GetEventParameter(event, DIRECT, HOTKEY, None, C.sizeof(identifier),
                                           None, C.byref(identifier))
            if not err and identifier.signature == SIGNATURE and identifier.number in ACTIONS:
                callback(ACTIONS[identifier.number])
                return 0
            return -9874  # eventNotHandledErr

        self.receive = receive
        event_type = EventType(KEYBOARD, PRESSED)
        err = carbon.InstallEventHandler(target, receive, 1, C.byref(event_type), None, C.byref(self.handler))
        if err:
            self.unavailable = list(ACTIONS.values())
            return
        for i, key in ((1, 13), (2, 0)):
            ref = ptr()
            err = carbon.RegisterEventHotKey(key, (1 << 12) | (1 << 11), HotKeyID(SIGNATURE, i),
                                             target, 0, C.byref(ref))
            if err:
                self.unavailable.append(ACTIONS[i])
            else:
                self.refs.append(ref)

    def close(self):
        for ref in self.refs:
            self.carbon.UnregisterEventHotKey(ref)
        self.refs.clear()
        if self.handler:
            self.carbon.RemoveEventHandler(self.handler)
            self.handler = None


class NoHotkeys:
    unavailable = list(ACTIONS.values())

    def close(self):
        pass


def install(callback):
    if sys.platform == "darwin":
        try:
            return MacHotkeys(callback)
        except (AttributeError, OSError):
            return NoHotkeys()
    if sys.platform == "win32":
        from ctypes import wintypes
        from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

        class WinHotkeys(QAbstractNativeEventFilter):
            def __init__(self):
                super().__init__()
                self.user = C.windll.user32
                self.refs = []
                self.unavailable = []
                for idx, key in ((1, ord("W")), (2, ord("A"))):
                    if self.user.RegisterHotKey(None, idx, 0x4003, key):
                        self.refs.append(idx)
                    else:
                        self.unavailable.append(ACTIONS[idx])
                QCoreApplication.instance().installNativeEventFilter(self)

            def nativeEventFilter(self, event_type, message):
                event = wintypes.MSG.from_address(int(message))
                if event.message == 0x0312 and event.wParam in self.refs:
                    callback(ACTIONS[event.wParam])
                    return True, 0
                return False, 0

            def close(self):
                QCoreApplication.instance().removeNativeEventFilter(self)
                for idx in self.refs:
                    self.user.UnregisterHotKey(None, idx)

        return WinHotkeys()
    return NoHotkeys()
