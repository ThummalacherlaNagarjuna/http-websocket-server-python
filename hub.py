def log_event(self, level, event, message, details=None):
    self.logger.log(
        level,
        message,
        extra={
            "event": event,
            "details": details or {}
        }
    )