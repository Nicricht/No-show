"""ASGI TestClient sin sockets de red: solo para entornos de pruebas restringidos.

Un bucle de eventos de prueba se despierta con threading.Event. No admite
operaciones de red, archivos registrados en selector ni servidores reales.
Starlette TestClient usa un transporte ASGI en memoria.
"""
import asyncio
import selectors
import threading

class MemorySelector(selectors.SelectSelector):
    def __init__(self):
        super().__init__()
        self.signal = threading.Event()

    def select(self, timeout=None):
        if self.get_map():
            raise RuntimeError("El selector de prueba no admite descriptores de E/S.")
        self.signal.wait(timeout)
        self.signal.clear()
        return []

class MemoryLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self.memory_selector=MemorySelector()
        super().__init__(selector=self.memory_selector)

    def _make_self_pipe(self):
        # Sin socketpair: las llamadas de otros hilos despiertan el selector.
        self._ssock=None
        self._csock=None

    def _close_self_pipe(self):
        pass

    def _write_to_self(self):
        self.memory_selector.signal.set()
