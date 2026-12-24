"""
Custom logging levels (ANALYZE, METRIC, AUDIT, SECURITY), the @logging.metric decorator and the handler setup.

Importing this module is enough to install the levels: logging.analyze(), logging.audit(),
logging.security() and logging.metric() (message or decorator) become available everywhere.
"""
import functools
import inspect
import logging
import time

import rich.themes
from rich.theme import Theme


def clean_log(root):
    for children in root.getChildren():
        children.handlers.clear()
        children.propagate = True
        clean_log(children)


def add_logging_level(level_name, level_num):
    logging.addLevelName(level_num, level_name)

    def log_for_level(self, message, *args, **kwargs):
        if self.isEnabledFor(level_num):
            self._log(level_num, message, args, **kwargs)

    def log_to_root(message, *args, **kwargs):
        logging.log(level_num, message, *args, **kwargs)

    setattr(logging.Logger, level_name.lower(), log_for_level)
    setattr(logging, level_name.lower(), log_to_root)


add_logging_level("ANALYZE", 15)
add_logging_level("AUDIT", 60)
add_logging_level("METRIC", 16)
add_logging_level("SECURITY", 80)


def metric_root(arg=None, *args, **kwargs):
    if callable(arg):
        func = arg

        # async function: the wrapper must be async too, and await the call
        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*f_args, **f_kwargs):
                logging.info(f"Call {func.__name__}")
                start = time.perf_counter()
                try:
                    return await func(*f_args, **f_kwargs)
                except Exception as e:
                    logging.error(f"{func.__name__} : {e}")
                    raise
                finally:
                    logging.log(logging.getLevelName('METRIC'), f"Completed {func.__name__} in {time.perf_counter() - start:.2f} seconds")
            return async_wrapper

        # sync function: unchanged behaviour
        @functools.wraps(func)
        def wrapper(*f_args, **f_kwargs):
            logging.info(f"Call {func.__name__}")
            start = time.perf_counter()
            try:
                return func(*f_args, **f_kwargs)
            except Exception as e:
                logging.error(f"{func.__name__} : {e}")
                raise
            finally:
                logging.log(logging.getLevelName('METRIC'), f"Completed {func.__name__} in {time.perf_counter() - start:.2f} seconds")
        return wrapper
    else:
        return logging.log(logging.getLevelName('METRIC'), arg, *args, **kwargs)


logging.metric = metric_root

rich.themes.DEFAULT = Theme({
    "logging.level.audit": "purple",
    "logging.level.analyze": "grey66",
    "logging.level.metric": "dark_cyan",
    "logging.level.security": "magenta",
    "logging.level.error": "deep_pink2",
    "logging.level.critical": "bold red1"
})

