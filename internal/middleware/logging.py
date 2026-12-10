import datetime
import threading


class AccessLogger:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self._fh = open(path, "a", encoding="utf-8")

    def _timestamp(self):
        return datetime.datetime.now().strftime("%d/%b/%Y:%H:%M:%S %z")

    def log(self, addr, method, path, status, size, extra=""):
        line = '%s - - [%s] "%s %s" %s %d %s\n' % (
            addr,
            self._timestamp(),
            method,
            path,
            status,
            size,
            extra,
        )
        with self.lock:
            self._fh.write(line)
            self._fh.flush()
        print(line, end="")

    def log_event(self, message):
        line = "%s - - [%s] EVENT %s\n" % ("-", self._timestamp(), message)
        with self.lock:
            self._fh.write(line)
            self._fh.flush()
        print(line, end="")

    def close(self):
        with self.lock:
            self._fh.close()
