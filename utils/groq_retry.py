"""
Groq API retry logic with exponential backoff
"""
import time
import logging
from functools import wraps
from typing import Callable, Any

logger = logging.getLogger(__name__)


class GroqRetryError(Exception):
    """Raised when all retry attempts fail"""
    pass


def retry_on_groq_error(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 10.0,
    exponential_base: float = 2.0,
    exceptions: tuple = (Exception,)
):
    """
    Decorator that retries a function with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay between retries
        exponential_base: Base for exponential backoff
        exceptions: Tuple of exceptions to catch

    Example:
        @retry_on_groq_error(max_retries=3)
        def call_groq_api():
            # Your Groq API call here
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)

                except exceptions as e:
                    last_exception = e

                    # Don't retry on last attempt
                    if attempt == max_retries - 1:
                        break

                    # Calculate delay with exponential backoff
                    delay = min(initial_delay * (exponential_base ** attempt), max_delay)

                    logger.warning(
                        f"Groq API call failed (attempt {attempt + 1}/{max_retries}): {str(e)}"
                    )
                    logger.info(f"Retrying in {delay:.1f}s...")

                    time.sleep(delay)

            # All retries failed
            error_msg = f"Groq API call failed after {max_retries} attempts"
            logger.error(f"{error_msg}: {str(last_exception)}")
            raise GroqRetryError(error_msg) from last_exception

        return wrapper
    return decorator


def safe_groq_call(func: Callable, *args, **kwargs) -> Any:
    """
    Safely call a Groq API function with automatic retry.

    Args:
        func: Function to call
        *args: Positional arguments for the function
        **kwargs: Keyword arguments for the function

    Returns:
        Result of the function call

    Raises:
        GroqRetryError: If all retry attempts fail

    Example:
        result = safe_groq_call(agent.run, "Hello, Caroline!")
    """
    @retry_on_groq_error(max_retries=3)
    def _wrapped_call():
        return func(*args, **kwargs)

    return _wrapped_call()


class GroqAPIWrapper:
    """
    Wrapper class for Groq API calls with built-in retry logic.

    Example:
        wrapper = GroqAPIWrapper(max_retries=3)
        result = wrapper.call(agent.run, "Hello!")
    """

    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 10.0,
        exponential_base: float = 2.0
    ):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """Call a function with retry logic."""
        decorator = retry_on_groq_error(
            max_retries=self.max_retries,
            initial_delay=self.initial_delay,
            max_delay=self.max_delay,
            exponential_base=self.exponential_base
        )

        wrapped_func = decorator(func)
        return wrapped_func(*args, **kwargs)


# Convenience instance for quick usage
default_wrapper = GroqAPIWrapper(max_retries=3, initial_delay=1.0)


def groq_call(func: Callable, *args, **kwargs) -> Any:
    """
    Quick helper function for Groq API calls with default retry settings.

    Example:
        from utils.groq_retry import groq_call
        result = groq_call(agent.run, "Hello, Caroline!")
    """
    return default_wrapper.call(func, *args, **kwargs)
