class AppException(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code


class BadRequestException(AppException):
    def __init__(self, message: str, error_code: str):
        super().__init__(code=error_code, message=message, status_code=400)


class UnauthorizedException(AppException):
    def __init__(self, message: str = "Unauthorized", error_code: str = "AUTH_001"):
        super().__init__(code=error_code, message=message, status_code=401)


class NotFoundException(AppException):
    def __init__(self, message: str = "Not Found", error_code: str = "COMMON_404"):
        super().__init__(code=error_code, message=message, status_code=404)
