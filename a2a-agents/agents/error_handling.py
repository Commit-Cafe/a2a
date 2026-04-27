"""统一错误处理模块"""
from typing import TypeVar, Generic, Union, Callable, Any
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')
E = TypeVar('E')


class ErrorCode(Enum):
    """错误代码枚举"""
    API_ERROR = "api_error"
    NETWORK_ERROR = "network_error"
    VALIDATION_ERROR = "validation_error"
    TIMEOUT_ERROR = "timeout_error"
    PERMISSION_ERROR = "permission_error"
    RESOURCE_ERROR = "resource_error"
    INTERNAL_ERROR = "internal_error"


@dataclass
class Error:
    """统一错误类型"""
    code: ErrorCode
    message: str
    details: dict = None

    def to_dict(self) -> dict:
        return {
            "error": self.message,
            "code": self.code.value,
            "details": self.details or {}
        }


@dataclass
class Result(Generic[T]):
    """Result 类型，表示成功或失败"""
    _value: Union[T, Error] = None
    _is_ok: bool = False

    @staticmethod
    def ok(value: T) -> 'Result[T]':
        """创建成功结果"""
        result = Result()
        result._value = value
        result._is_ok = True
        return result

    @staticmethod
    def err(error: Error) -> 'Result[T]':
        """创建失败结果"""
        result = Result()
        result._value = error
        result._is_ok = False
        return result

    def is_ok(self) -> bool:
        return self._is_ok

    def is_err(self) -> bool:
        return not self._is_ok

    def unwrap(self) -> T:
        """获取成功值，失败时抛出异常"""
        if not self._is_ok:
            raise ValueError(f"Called unwrap on error: {self._value}")
        return self._value

    def unwrap_or(self, default: T) -> T:
        """获取成功值，失败时返回默认值"""
        return self._value if self._is_ok else default

    def unwrap_err(self) -> Error:
        """获取错误值，成功时抛出异常"""
        if self._is_ok:
            raise ValueError("Called unwrap_err on ok value")
        return self._value

    def map(self, func: Callable[[T], Any]) -> 'Result':
        """映射成功值"""
        if self._is_ok:
            try:
                return Result.ok(func(self._value))
            except Exception as e:
                logger.error(f"Error in map: {e}")
                return Result.err(Error(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(e)
                ))
        return self

    def to_dict(self) -> dict:
        """转换为字典格式（兼容旧代码）"""
        if self._is_ok:
            if isinstance(self._value, dict):
                return self._value
            return {"result": self._value}
        return self._value.to_dict()


def handle_api_error(status_code: int, response_data: dict, api_name: str = "API") -> Error:
    """处理 API 错误响应"""
    error_detail = "Unknown error"

    if isinstance(response_data, dict):
        if "error" in response_data:
            err = response_data["error"]
            if isinstance(err, dict):
                error_detail = err.get("message", str(err))
            else:
                error_detail = str(err)
        elif "message" in response_data:
            error_detail = response_data["message"]

    return Error(
        code=ErrorCode.API_ERROR,
        message=f"{api_name} 错误 (HTTP {status_code}): {error_detail}",
        details={"status_code": status_code, "response": response_data}
    )


def handle_exception(e: Exception, context: str = "") -> Error:
    """处理异常"""
    error_type = type(e).__name__
    message = f"{context}: {error_type}: {e}" if context else f"{error_type}: {e}"

    code = ErrorCode.INTERNAL_ERROR
    if "timeout" in error_type.lower():
        code = ErrorCode.TIMEOUT_ERROR
    elif "connection" in error_type.lower() or "network" in error_type.lower():
        code = ErrorCode.NETWORK_ERROR
    elif "permission" in error_type.lower():
        code = ErrorCode.PERMISSION_ERROR

    logger.error(message, exc_info=True)

    return Error(
        code=code,
        message=message,
        details={"exception_type": error_type}
    )
