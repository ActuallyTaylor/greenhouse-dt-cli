from threading import Thread, Lock
from typing import Callable
from time import sleep


class RepeatTimerTask:
    """
    Schedules a repeated task to be triggered every X seconds.
    Runs in a separate thread to maintain UI responsiveness
    """
    def __init__(self, reset_value: int, fn: Callable, args: list = []):
        self.lock = Lock()
        self.step_timer = reset_value
        self.reset_value = reset_value
        self.fn = fn
        self.args = args
        self.thread = None
        self.running = False
        self.alive = True

    def run(self):
        if self.running or self.thread is not None:
            self.resume()
        self.thread = Thread(target=self._cycle)
        self.thread.start()
        self.running = True

    def resume(self):
        with self.lock:
            self.running = True

    def pause(self):
        with self.lock:
            self.running = False

    def get_timer(self) -> int:
        with self.lock:
            return self.step_timer

    def kill(self):
        with self.lock:
            self.alive = False

    def _cycle(self):
        while True:
            with self.lock:
                if not self.alive:
                    break
                if self.running:
                    self.step_timer -= 1
                    if self.step_timer <= 0:
                        self.step_timer = self.reset_value
                        if len(self.args) == 0:
                            self.fn.__call__()
                        else:
                            self.fn.__call__(*self.args)

            sleep(1)