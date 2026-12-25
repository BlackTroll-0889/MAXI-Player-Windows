import threading
from PyQt6.QtCore import QObject, pyqtSignal

class MediaBridge(QObject):
    sig_play_pause = pyqtSignal()
    sig_next = pyqtSignal()
    sig_prev = pyqtSignal()
    sig_stop = pyqtSignal()

    def __init__(self, shell):
        super().__init__(shell)
        self.shell = shell
        self.sig_play_pause.connect(shell.toggle_p)
        self.sig_next.connect(shell.next_t)
        self.sig_prev.connect(shell.prev_t)
        self.sig_stop.connect(shell.stop_t)
        self._start_dbus()

    def _start_dbus(self):
        def run():
            try:
                import dbus, dbus.service, dbus.mainloop.glib
                from gi.repository import GLib
                dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
                bus = dbus.SessionBus()
                name = dbus.service.BusName("org.mpris.MediaPlayer2.maxiplayer", bus)

                class MprisObj(dbus.service.Object):
                    def __init__(self, bridge):
                        super().__init__(bus, "/org/mpris/MediaPlayer2")
                        self.b = bridge

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def PlayPause(self): self.b.sig_play_pause.emit()

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def Play(self): self.b.sig_play_pause.emit()

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def Pause(self): self.b.sig_play_pause.emit()

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def Next(self): self.b.sig_next.emit()

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def Previous(self): self.b.sig_prev.emit()

                    @dbus.service.method("org.mpris.MediaPlayer2.Player")
                    def Stop(self): self.b.sig_stop.emit()

                MprisObj(self)
                GLib.MainLoop().run()
            except Exception:
                pass

        threading.Thread(target=run, daemon=True).start()
