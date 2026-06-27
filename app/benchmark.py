from time import perf_counter
from functools import wraps


def timed_query(name: str):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = perf_counter()

            result = func(*args, **kwargs)

            end = perf_counter()

            print(f"\n{name}")
            print("-" * len(name))
            print(f"Runtime: {end - start:.4f} seconds")

            return result

        return wrapper

    return decorator
